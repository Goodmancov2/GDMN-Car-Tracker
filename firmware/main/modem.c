// SIM7670G: AT commands over the UART, then PPP on the same UART for data.
#include "fw.h"
#include "driver/gpio.h"
#include "driver/uart.h"
#include "esp_netif.h"
#include "esp_netif_sntp.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"
#include "freertos/task.h"
#include "netif/ppp/pppapi.h"
#include "netif/ppp/pppos.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define PORT UART_NUM_1
enum { UP = 1, DOWN = 2, READER_STOP = 4, READER_GONE = 8 };
static EventGroupHandle_t ev;
static ppp_pcb *ppp;
static struct netif nif;
static bool installed, powered, data_mode;
static const char *state = "off";

const char *modem_state(void) { return state; }
static void ms(uint32_t n) { vTaskDelay(pdMS_TO_TICKS(n)); }
static int64_t up_ms(void) { return esp_timer_get_time() / 1000; }

// Send a command and collect the answer until `want`, or an error, or the time runs out.
static bool at(const char *cmd, const char *want, uint32_t wait_ms, char *out, size_t size) {
    char own[256];
    if (!out) { out = own; size = sizeof own; }
    size_t n = 0;
    out[0] = 0;
    if (cmd) {
        uart_flush_input(PORT);
        uart_write_bytes(PORT, cmd, strlen(cmd));
        uart_write_bytes(PORT, "\r", 1);
    }
    for (int64_t end = up_ms() + wait_ms; up_ms() < end;) {
        char c;
        if (uart_read_bytes(PORT, &c, 1, pdMS_TO_TICKS(20)) != 1 || !c) continue;
        if (n == size - 1) memmove(out, out + 1, --n); // keep the end
        out[n++] = c;
        out[n] = 0;
        if (c != '\n') continue; // whole lines only
        if (strstr(out, want)) return true;
        if (strstr(out, "ERROR")) return false;
    }
    return false;
}
static bool ok(const char *cmd) { return at(cmd, "OK", 3000, NULL, 0); }

static bool answers(int tries) {
    while (tries--) if (at("AT", "OK", 400, NULL, 0)) return true;
    return false;
}

static void key(uint32_t pulse_ms) {
    gpio_set_level(PIN_MODEM_KEY, 1);
    ms(pulse_ms);
    gpio_set_level(PIN_MODEM_KEY, 0);
}

static void uart_setup(void) {
    if (installed) return;
    uart_config_t c = {.baud_rate = 115200, .data_bits = UART_DATA_8_BITS, .stop_bits = UART_STOP_BITS_1};
    ESP_ERROR_CHECK(uart_driver_install(PORT, 4096, 0, 0, NULL, 0));
    ESP_ERROR_CHECK(uart_param_config(PORT, &c));
    ESP_ERROR_CHECK(uart_set_pin(PORT, PIN_MODEM_TX, PIN_MODEM_RX, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE));
    gpio_config_t g = {.pin_bit_mask = 1ULL << PIN_MODEM_KEY | 1ULL << PIN_MODEM_DTR, .mode = GPIO_MODE_OUTPUT};
    gpio_config(&g);
    gpio_set_level(PIN_MODEM_KEY, 0);
    gpio_set_level(PIN_MODEM_DTR, 0); // low keeps the modem awake
    installed = true;
}

// "+CCLK: "26/12/26,20:00:00+00"" is local time with the offset in quarter hours.
static void network_time(void) {
    char r[128];
    int y, mo, d, h, mi, s, q;
    if (!at("AT+CCLK?", "OK", 1000, r, sizeof r)) return;
    char *p = strstr(r, "+CCLK:");
    if (p && sscanf(p, "+CCLK: \"%d/%d/%d,%d:%d:%d%d", &y, &mo, &d, &h, &mi, &s, &q) == 7 && y >= 25 && y < 80 && mo >= 1 && mo <= 12)
        clock_set(unix_time(2000 + y, mo, d, h, mi, s) - (uint32_t)(q * 900));
}

static bool registered(void) {
    char r[128], *p;
    if (!at("AT+CEREG?", "OK", 1000, r, sizeof r)) return false;
    p = strstr(r, "+CEREG:");
    p = p ? strchr(p, ',') : NULL;
    return p && (p[1] == '1' || p[1] == '5'); // home or roaming
}

bool modem_on(bool gps) {
    uart_setup();
    if (!powered) {
        state = "starting";
        gpio_set_level(PIN_POWER_MAX, 1);
        if (!answers(2)) {
            ms(1100); // it may still be in a data call from before a restart
            uart_write_bytes(PORT, "+++", 3);
            ms(1100);
            for (int i = 0; !answers(i ? 25 : 1); i++) {
                if (i == 3) {
                    state = "modem not answering";
                    say("Modem: not answering\n");
                    modem_off();
                    return false;
                }
                feed_watchdog();
                key(100);
                ms(3000);
            }
        }
        powered = true;
    }
    ok("ATE0");
    ok("AT+CTZU=1");
    char r[128], cmd[96];
    if (gps) {
        ok("AT+CGDRT=1,1"); // antenna supply
        ok("AT+CGSETV=1,1");
        if (at("AT+CGNSSPWR?", "OK", 1000, r, sizeof r) && !strstr(r, "+CGNSSPWR: 1") && !at("AT+CGNSSPWR=1", "READY", 15000, NULL, 0))
            say("GPS: did not start\n");
        ok("AT+CGNSSIPR=115200");
    }
    for (int i = 0; !at("AT+CPIN?", "OK", 1000, r, sizeof r) || !strstr(r, "READY"); i++) {
        if (i == 10 || strstr(r, "SIM PIN")) {
            state = strstr(r, "SIM PIN") ? "SIM has a PIN lock" : "no SIM";
            say("Modem: %s\n", state);
            return false;
        }
        ms(1000);
    }
    snprintf(cmd, sizeof cmd, "AT+CGDCONT=1,\"IP\",\"%s\"", cfg.apn);
    ok(cmd);
    ok("AT+CFUN=1");
    state = "searching for a network";
    for (int64_t end = up_ms() + 90000; !registered();) {
        feed_watchdog();
        if (up_ms() > end) {
            at("AT+CSQ", "OK", 1000, r, sizeof r);
            say("Modem: no network. %s\n", r);
            return false;
        }
        ms(1000);
    }
    if (!clock_ok()) network_time();
    state = "registered";
    return true;
}

static u32_t ppp_out(ppp_pcb *pcb, const void *data, u32_t len, void *ctx) {
    (void)pcb; (void)ctx;
    int n = uart_write_bytes(PORT, data, len);
    return n < 0 ? 0 : (u32_t)n;
}

static void ppp_status(ppp_pcb *pcb, int err, void *ctx) {
    (void)pcb; (void)ctx;
    xEventGroupClearBits(ev, err == PPPERR_NONE ? DOWN : UP);
    xEventGroupSetBits(ev, err == PPPERR_NONE ? UP : DOWN);
}

static void reader(void *arg) {
    (void)arg;
    static uint8_t b[512];
    while (!(xEventGroupGetBits(ev) & READER_STOP)) {
        size_t ready = 0;
        uart_get_buffered_data_len(PORT, &ready);
        int n = uart_read_bytes(PORT, b, ready > sizeof b ? sizeof b : ready ? ready : 1, pdMS_TO_TICKS(50));
        if (n > 0) pppos_input_tcpip(ppp, b, n);
    }
    xEventGroupSetBits(ev, READER_GONE);
    vTaskDelete(NULL);
}

bool modem_online(void) {
    if (data_mode && (xEventGroupGetBits(ev) & UP)) return true;
    modem_offline();
    if (!ev) {
        ev = xEventGroupCreate();
        ESP_ERROR_CHECK(esp_netif_init());
        ppp = pppapi_pppos_create(&nif, ppp_out, ppp_status, NULL);
        if (!ppp) return false;
    }
    if (!at("ATD*99#", "CONNECT", 20000, NULL, 0)) {
        say("Modem: the data call was refused. Check the APN\n");
        return false;
    }
    xEventGroupClearBits(ev, UP | DOWN | READER_STOP | READER_GONE);
    data_mode = true;
    xTaskCreate(reader, "ppp", 4096, NULL, 10, NULL);
    pppapi_set_default(ppp);
    if (cfg.apn_user[0]) ppp_set_auth(ppp, PPPAUTHTYPE_ANY, cfg.apn_user, cfg.apn_pass);
    ppp_set_usepeerdns(ppp, 1);
    if (pppapi_connect(ppp, 0) != ERR_OK || !(xEventGroupWaitBits(ev, UP | DOWN, 0, 0, pdMS_TO_TICKS(30000)) & UP)) {
        say("Modem: connected but got no address\n");
        modem_offline();
        return false;
    }
    state = "online";
    if (!clock_ok()) { // certificates cannot be checked without the date
        esp_sntp_config_t c = ESP_NETIF_SNTP_DEFAULT_CONFIG("pool.ntp.org");
        esp_netif_sntp_init(&c);
        esp_netif_sntp_sync_wait(pdMS_TO_TICKS(15000));
        esp_netif_sntp_deinit();
    }
    return true;
}

void modem_offline(void) {
    if (!data_mode) return;
    uplink_close();
    pppapi_close(ppp, 0);
    if (!(xEventGroupWaitBits(ev, DOWN, 0, 0, pdMS_TO_TICKS(3000)) & DOWN)) {
        pppapi_close(ppp, 1);
        xEventGroupWaitBits(ev, DOWN, 0, 0, pdMS_TO_TICKS(1000));
    }
    xEventGroupSetBits(ev, READER_STOP);
    xEventGroupWaitBits(ev, READER_GONE, 0, 0, pdMS_TO_TICKS(1000));
    data_mode = false;
    if (!answers(2)) {
        ms(1100);
        uart_write_bytes(PORT, "+++", 3);
        ms(1100);
        ok("ATH");
    }
    state = "registered";
}

// A modem left on would flatten the cell in days, so check that it really went off.
void modem_off(void) {
    uart_setup();
    modem_offline();
    if (!powered && !answers(1)) { // left in a data call by a restart?
        ms(1100);
        uart_write_bytes(PORT, "+++", 3);
        ms(1100);
    }
    if (answers(2)) {
        ok("AT+CGSETV=1,0");
        ok("AT+CPOF");
        ms(3000);
        if (answers(2)) {
            key(3000);
            ms(3000);
            if (answers(2)) say("Modem: would not switch off\n");
        }
    }
    gpio_set_level(PIN_POWER_MAX, 0);
    uart_driver_delete(PORT);
    installed = powered = false;
    state = "off";
}
