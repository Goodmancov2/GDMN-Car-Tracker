// Find My beacon: one public key a day from the fmkeys partition, as an AirTag away from its owner does.
#include "fw.h"
#include "esp_bt.h"
#include "esp_partition.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include <string.h>
#include <time.h>

typedef struct { char magic[4]; uint32_t start_day, count; } keyfile_t;
static keyfile_t head;
static SemaphoreHandle_t done;
static uint16_t want_op;
static uint8_t status;
static bool on;
static uint32_t cur_day, cur_ms;

static const esp_partition_t *part(void) {
    return esp_partition_find_first(ESP_PARTITION_TYPE_DATA, 0x40, "fmkeys");
}

int beacon_keys(void) {
    const esp_partition_t *p = part();
    if (!p || esp_partition_read(p, 0, &head, sizeof head) != ESP_OK || memcmp(head.magic, "FMK1", 4) ||
        !head.count || head.count > (p->size - sizeof head) / 28)
        return head.count = 0;
    return (int)head.count;
}

static uint32_t today(void) { return clock_ok() ? (uint32_t)(time(NULL) / 86400) : 0; }

static bool key_today(uint8_t key[28]) {
    if (!beacon_keys()) return false;
    uint32_t day = today(), i = day > head.start_day ? (day - head.start_day) % head.count : 0;
    return esp_partition_read(part(), sizeof head + i * 28, key, 28) == ESP_OK;
}

static void can_send(void) {}
static int on_event(uint8_t *d, uint16_t n) {
    // Command Complete: 04 0E len credits opcode opcode status
    if (n >= 7 && d[0] == 4 && d[1] == 0x0E && (d[4] | d[5] << 8) == want_op) {
        status = d[6];
        xSemaphoreGive(done);
    }
    return 0;
}

static bool hci(uint16_t op, const uint8_t *data, uint8_t n) {
    uint8_t b[40] = {1, (uint8_t)op, (uint8_t)(op >> 8), n};
    if (n) memcpy(b + 4, data, n);
    for (int i = 0; !esp_vhci_host_check_send_available(); i++) {
        if (i > 50) return false;
        vTaskDelay(1);
    }
    want_op = op;
    xSemaphoreTake(done, 0);
    esp_vhci_host_send_packet(b, (uint16_t)(n + 4));
    return xSemaphoreTake(done, pdMS_TO_TICKS(500)) && status == 0;
}

static void stop(void) {
    if (!on) return;
    uint8_t off = 0;
    hci(0x200A, &off, 1);
    esp_bt_controller_disable();
    esp_bt_controller_deinit();
    on = false;
}

static bool start(uint32_t interval_ms) {
    uint8_t key[28], addr[6], adv[32];
    if (!key_today(key)) return false;
    static bool freed;
    if (!freed) freed = esp_bt_controller_mem_release(ESP_BT_MODE_CLASSIC_BT) == ESP_OK;
    if (!done) done = xSemaphoreCreateBinary();
    esp_bt_controller_config_t c = BT_CONTROLLER_INIT_CONFIG_DEFAULT();
    if (esp_bt_controller_init(&c) != ESP_OK) return false;
    if (esp_bt_controller_enable(ESP_BT_MODE_BLE) != ESP_OK) {
        esp_bt_controller_deinit();
        return false;
    }
    on = true;
    static const esp_vhci_host_callback_t cb = {.notify_host_send_available = can_send, .notify_host_recv = on_event};
    esp_vhci_host_register_callback(&cb);

    findmy_advert(key, addr, adv + 1);
    adv[0] = 31;
    uint8_t rev[6], yes = 1;
    for (int i = 0; i < 6; i++) rev[i] = addr[5 - i];
    uint16_t t = (uint16_t)(interval_ms * 8 / 5); // units of 0.625ms
    // non-connectable, random address, all three channels
    uint8_t p[15] = {(uint8_t)t, (uint8_t)(t >> 8), (uint8_t)t, (uint8_t)(t >> 8), 3, 1, 0, 0, 0, 0, 0, 0, 0, 7, 0};
    bool ok = hci(0x0C03, NULL, 0) && hci(0x2005, rev, 6) && hci(0x2006, p, 15) && hci(0x2008, adv, 32) && hci(0x200A, &yes, 1);
    if (!ok) stop();
    return ok;
}

void beacon_burst(uint32_t ms) {
    beacon_run(0);
    if (start(30)) vTaskDelay(pdMS_TO_TICKS(ms));
    stop();
}

void beacon_run(uint32_t interval_ms) {
    if (on && (!interval_ms || interval_ms != cur_ms || today() != cur_day)) stop();
    if (!interval_ms || on) return;
    cur_day = today();
    cur_ms = interval_ms;
    start(interval_ms);
}
