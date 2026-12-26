#include "fw.h"
#include "esp_crt_bundle.h"
#include "esp_http_client.h"
#include "mbedtls/constant_time.h"
#include "mbedtls/md.h"
#include <stdio.h>
#include <string.h>
#include <strings.h>

static esp_http_client_handle_t client;
static char reply_sig[65];

static void sign(const char *what, const uint8_t *data, size_t n, char out[65]) {
    uint8_t b[40], mac[32];
    size_t w = strlen(what);
    memcpy(b, what, w);
    memcpy(b + w, data, n);
    mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), cfg.key, 32, b, w + n, mac);
    for (int i = 0; i < 32; i++) sprintf(out + i * 2, "%02x", mac[i]);
}

static esp_err_t on_http(esp_http_client_event_t *e) {
    if (e->event_id == HTTP_EVENT_ON_HEADER && !strcasecmp(e->header_key, "X-Signature"))
        snprintf(reply_sig, sizeof reply_sig, "%s", e->header_value);
    return ESP_OK;
}

void uplink_close(void) {
    if (client) esp_http_client_cleanup(client);
    client = NULL;
}

static bool once(const uint8_t *packet, int *status) {
    char url[120], sig[65];
    snprintf(url, sizeof url, "%s/v1/uplink", cfg.url);
    if (!client) {
        esp_http_client_config_t c = {.url = url, .method = HTTP_METHOD_POST, .event_handler = on_http, .timeout_ms = 15000,
                                      .crt_bundle_attach = esp_crt_bundle_attach, .keep_alive_enable = true,
                                      .disable_auto_redirect = true};
        client = esp_http_client_init(&c);
        if (!client) return false;
    }
    sign("up", packet, TRK_PACKET_LEN, sig);
    reply_sig[0] = 0;
    esp_http_client_set_header(client, "X-Signature", sig);
    esp_http_client_set_header(client, "Content-Type", "application/octet-stream");
    esp_http_client_set_post_field(client, (const char *)packet, TRK_PACKET_LEN);
    feed_watchdog();
    esp_err_t e = esp_http_client_perform(client);
    feed_watchdog();
    if (e != ESP_OK) {
        say("Server: %s\n", esp_err_to_name(e));
        uplink_close();
        return false;
    }
    *status = esp_http_client_get_status_code(client);
    return true;
}

bool uplink_send(const uint8_t packet[TRK_PACKET_LEN], uint32_t seq, orders_t *o) {
    int status = 0;
    bool reused = client != NULL;
    // An idle connection may have been dropped, so try again on a new one.
    if (!once(packet, &status) && !(reused && once(packet, &status))) return false;
    if (status != 200) {
        say("Server answered %d%s\n", status, status == 401 ? ": the device key does not match" : "");
        return false;
    }
    // The signature covers our sequence number and one digit: 1 clears an alert, 2 means lost.
    uint8_t msg[5] = {(uint8_t)seq, (uint8_t)(seq >> 8), (uint8_t)(seq >> 16), (uint8_t)(seq >> 24)};
    for (int d = 0; d < 4; d++) {
        char want[65];
        msg[4] = (uint8_t)('0' + d);
        sign("down", msg, 5, want);
        if (strlen(reply_sig) == 64 && !mbedtls_ct_memcmp(want, reply_sig, 64)) {
            *o = (orders_t){.clear_alert = d & 1, .lost = d & 2};
            return true;
        }
    }
    say("The server's reply is not signed with our key, so it is ignored\n");
    return false;
}
