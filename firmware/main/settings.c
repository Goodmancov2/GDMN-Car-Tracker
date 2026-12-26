#include "fw.h"
#include "driver/usb_serial_jtag.h"
#include "driver/usb_serial_jtag_vfs.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "nvs.h"
#include <stdio.h>
#include <string.h>
#include <time.h>

settings_t cfg;

static nvs_handle_t open_nvs(void) {
    nvs_handle_t h;
    ESP_ERROR_CHECK(nvs_open("car", NVS_READWRITE, &h));
    return h;
}

void settings_load(void) {
    nvs_handle_t h = open_nvs();
    memset(&cfg, 0, sizeof cfg);
    size_t n;
#define LOAD(f) (n = sizeof cfg.f, nvs_get_str(h, #f, cfg.f, &n))
    LOAD(url); LOAD(apn); LOAD(apn_user); LOAD(apn_pass);
    n = 32;
    cfg.has_key = nvs_get_blob(h, "key", cfg.key, &n) == ESP_OK && n == 32;
    nvs_close(h);
}

bool settings_ready(void) { return cfg.url[0] && cfg.apn[0] && cfg.has_key; }

// Numbers are reserved in flash before they are used, so a crash can skip some but never repeat one.
uint32_t settings_next_seq_block(uint32_t count) {
    nvs_handle_t h = open_nvs();
    uint32_t v = (uint32_t)(time(NULL) - 1766000000); // first use, or flash was wiped: stay ahead of old numbers
    nvs_get_u32(h, "seq", &v);
    ESP_ERROR_CHECK(nvs_set_u32(h, "seq", v + count));
    ESP_ERROR_CHECK(nvs_commit(h));
    nvs_close(h);
    return v;
}

bool settings_lost(void) {
    nvs_handle_t h = open_nvs();
    uint8_t v = 0;
    nvs_get_u8(h, "lost", &v);
    nvs_close(h);
    return v;
}

void settings_set_lost(bool on) {
    nvs_handle_t h = open_nvs();
    nvs_set_u8(h, "lost", on);
    nvs_commit(h);
    nvs_close(h);
}

static bool save(const char *name, const char *value) {
    static const struct { const char *name; size_t size; } text[] = {{"url", 96}, {"apn", 48}, {"apn_user", 32}, {"apn_pass", 32}};
    nvs_handle_t h = open_nvs();
    esp_err_t e = ESP_FAIL;
    if (!strcmp(name, "key")) {
        uint8_t k[32];
        unsigned v;
        bool good = strlen(value) == 64 && strspn(value, "0123456789abcdefABCDEF") == 64;
        for (int i = 0; good && i < 32; i++) {
            sscanf(value + i * 2, "%2x", &v);
            k[i] = (uint8_t)v;
        }
        if (good) e = nvs_set_blob(h, "key", k, 32);
        else say("The key is 64 hex characters: the DEVICE_KEY from the server\n");
    } else if (!strcmp(name, "url") && (strncmp(value, "https://", 8) || value[strlen(value) - 1] == '/')) {
        say("Use the form https://tracker.example.com with nothing after it\n");
    } else {
        for (unsigned i = 0; i < 4; i++)
            if (!strcmp(name, text[i].name) && strlen(value) < text[i].size && !strpbrk(value, "\"\\")) e = nvs_set_str(h, name, value);
    }
    if (e == ESP_OK) e = nvs_commit(h);
    nvs_close(h);
    settings_load();
    return e == ESP_OK;
}

static void show(void) {
    int keys = beacon_keys();
    say("\nurl       %s\napn       %s\napn_user  %s\napn_pass  %s\nkey       %s\nbeacon    ", cfg.url[0] ? cfg.url : "not set",
        cfg.apn[0] ? cfg.apn : "not set", cfg.apn_user, cfg.apn_pass[0] ? "set" : "", cfg.has_key ? "set" : "not set");
    if (keys) say("%d daily keys\n", keys);
    else say("no keys loaded\n");
    say("motion    %s\nbattery   %u mV\nlost mode %s\n\n", motion_start() ? "sensor found" : "no sensor", cell_mv(), settings_lost() ? "on" : "off");
}

static void help(void) {
    say("show                 settings and hardware\n"
        "set <name> <value>   url, key, apn, apn_user, apn_pass\n"
        "gps                  show satellites and position for 3 minutes\n"
        "beacon               send the Find My beacon for 1 minute\n"
        "motion               report movement for 20 seconds\n"
        "go                   start tracking\n");
}

static void run(char *s) {
    char *name = strtok(s, " "), *a = strtok(NULL, " "), *b = strtok(NULL, "");
    if (!name) return;
    if (!strcmp(name, "show")) show();
    else if (!strcmp(name, "set") && a && b) say(save(a, b) ? "Saved\n" : "Not saved\n");
    else if (!strcmp(name, "gps")) {
        gps_fix_t f = {0};
        modem_on(true); // position works without a network
        gps_start();
        gps_echo(true);
        for (int i = 0; i < 180; i++) {
            feed_watchdog();
            if (gps_poll(&f, 1000) && f.valid)
                say("Position %.6f, %.6f, accuracy factor %.1f\n", f.lat_e7 / 1e7, f.lon_e7 / 1e7, f.hdop_x10 / 10.0);
        }
        gps_echo(false);
        gps_stop();
        modem_off();
    } else if (!strcmp(name, "beacon")) {
        if (!beacon_keys()) say("No keys loaded\n");
        else for (int i = 0; i < 12; i++) { feed_watchdog(); beacon_burst(5000); }
    } else if (!strcmp(name, "motion")) {
        if (!motion_start()) say("No sensor found\n");
        else for (int i = 0; i < 20; i++) { say(motion_taken() ? "moving\n" : "still\n"); int64_t t = esp_timer_get_time(); char c; while (esp_timer_get_time() - t < 1000000) usb_serial_jtag_read_bytes(&c, 1, 10); }
        feed_watchdog();
    } else help();
}

void settings_console(unsigned wait_s) {
    usb_serial_jtag_driver_config_t c = {.tx_buffer_size = 1024, .rx_buffer_size = 256};
    ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&c));
    usb_serial_jtag_vfs_use_driver();
    if (wait_s) say("\nCar tracker. Press Enter within %u seconds for settings\n", wait_s);
    char line[160];
    size_t n = 0;
    bool used = !wait_s;
    if (used) { show(); help(); }
    for (int64_t start = esp_timer_get_time();;) {
        feed_watchdog();
        if (!used && esp_timer_get_time() - start > wait_s * 1000000LL) break;
        char ch;
        if (usb_serial_jtag_read_bytes(&ch, 1, pdMS_TO_TICKS(100)) != 1) continue;
        if (!used) { used = true; show(); help(); }
        if (ch == 8 || ch == 127) { if (n) { n--; say("\b \b"); fflush(stdout); } continue; }
        if (ch != '\r' && ch != '\n') {
            if (n < sizeof line - 1 && ch >= ' ') { line[n++] = ch; putchar(ch); fflush(stdout); }
            continue;
        }
        line[n] = 0;
        if (n) putchar('\n');
        n = 0;
        if (!strcmp(line, "go")) {
            if (settings_ready()) break;
            say("Set url, key and apn first\n");
            continue;
        }
        run(line);
    }
}
