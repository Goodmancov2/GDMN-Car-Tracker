// Portable tracker logic: no hardware calls, so it runs on the nRF52, the ESP32 and a PC.
#ifndef TRACKER_H
#define TRACKER_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define TRK_PACKET_LEN 24
#define TRK_VERSION 1

typedef enum { MODE_DRIVING = 0, MODE_PARKED = 1, MODE_PARKED_LOW = 2, MODE_ALERT = 3, MODE_LOST = 4 } trk_mode_t;

enum {
    FLAG_FIX = 1 << 0,       // lat/lon are valid
    FLAG_UNTRUSTED = 1 << 1, // GPS disagrees with other evidence
    FLAG_IGNITION = 1 << 2,
    FLAG_CAR_POWER = 1 << 3, // permanent 12V feed present, or not monitored
    FLAG_CHARGING = 1 << 4,
    FLAG_TAMPER = 1 << 5,
};

// Little-endian on the wire, same bytes over 4G and LoRaWAN.
typedef struct {
    uint8_t flags;
    uint8_t mode;
    uint32_t seq;      // persisted, never reused
    uint32_t time;     // unix seconds
    int32_t lat_e7, lon_e7;
    uint8_t speed_kmh; // saturates at 255
    uint8_t hdop_x10;
    uint16_t car_mv;   // 100mV resolution on the wire, 0 if not measured
    uint16_t cell_mv;  // 20mV resolution on the wire
    uint8_t cell_pct;  // 0 if not known
} trk_report_t;

void trk_encode(const trk_report_t *r, uint8_t out[TRK_PACKET_LEN]);
bool trk_decode(const uint8_t *in, size_t len, trk_report_t *r);

typedef struct {
    bool ignition;
    bool car_power;
    bool tamper;
    bool clear_alert;     // authenticated command from the server
    bool lost;            // the owner turned lost mode on; stays set until they turn it off
    bool moving;          // motion or GPS speed in the last minute
    uint16_t motion_s;    // seconds of continuous motion
    uint32_t moved_m;     // distance from where it parked, 0 if unknown
    uint16_t car_mv;
    uint8_t cell_pct;
    int8_t cell_temp_c;
} trk_input_t;

typedef struct {
    trk_mode_t mode;
    bool borrowing;       // running from the car battery while parked
} trk_state_t;

typedef struct {
    uint32_t report_s;
    uint32_t beacon_ms;   // Find My advert interval
    bool use_car_feed;
    bool charge;
} trk_output_t;

// WiFi covers home and any future car LAN: same packet, same signature, same server.
typedef enum { LINK_NONE, LINK_WIFI, LINK_4G, LINK_LORAWAN } trk_link_t;
typedef struct {
    bool wifi_up, cell_up, lora_joined;
    uint32_t lora_wait_s; // airtime budget: seconds until LoRaWAN may send again
} trk_links_t;
trk_link_t trk_pick_link(const trk_links_t *l);

void trk_init(trk_state_t *s);
trk_output_t trk_step(trk_state_t *s, const trk_input_t *in);
#endif
