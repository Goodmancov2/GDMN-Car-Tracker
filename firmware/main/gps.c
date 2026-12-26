#include "fw.h"
#include "driver/uart.h"
#include "esp_attr.h"
#include <stdio.h>
#include <string.h>

#define PORT UART_NUM_2
static RTC_DATA_ATTR int pin;     // 0 until found
static bool running, echo;
static char line[100];
static size_t len;
static uint32_t quiet_ms;
static gps_fix_t now;

static void listen_on(int p) {
    pin = p;
    quiet_ms = 0;
    uart_set_pin(PORT, UART_PIN_NO_CHANGE, p, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE);
    uart_flush_input(PORT);
}

void gps_start(void) {
    if (running) return;
    uart_config_t c = {.baud_rate = 115200, .data_bits = UART_DATA_8_BITS, .stop_bits = UART_STOP_BITS_1};
    ESP_ERROR_CHECK(uart_driver_install(PORT, 8192, 0, 0, NULL, 0)); // survives a slow network call
    ESP_ERROR_CHECK(uart_param_config(PORT, &c));
    listen_on(pin ? pin : PIN_GPS_A);
    now = (gps_fix_t){.hdop_x10 = 255};
    len = 0;
    running = true;
}

void gps_stop(void) {
    if (running) uart_driver_delete(PORT);
    running = false;
}

void gps_echo(bool on) { echo = on; }

bool gps_poll(gps_fix_t *f, uint32_t wait_ms) {
    if (!running) return false;
    uint8_t b[64];
    bool fresh = false;
    for (uint32_t waited = 0;;) {
        size_t ready = 0;
        uart_get_buffered_data_len(PORT, &ready);
        int n = uart_read_bytes(PORT, b, ready > sizeof b ? sizeof b : ready ? ready : 1, pdMS_TO_TICKS(ready ? 0 : 20));
        if (n <= 0) {
            waited += 20;
            quiet_ms += 20;
            if (quiet_ms > 4000) listen_on(pin == PIN_GPS_A ? PIN_GPS_B : PIN_GPS_A); // nothing here, try the other wire
            if (fresh || waited >= wait_ms) break;
            continue;
        }
        for (int i = 0; i < n; i++) {
            if (b[i] == '\n' || b[i] == '\r') {
                line[len] = 0;
                if (echo && len) puts(line);
                if (len && line[0] == '$') quiet_ms = 0;
                fresh |= nmea_line(&now, line);
                len = 0;
            } else if (len < sizeof line - 1) line[len++] = (char)b[i];
        }
    }
    *f = now;
    return fresh;
}
