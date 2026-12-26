// LILYGO T-SIM7670G-S3 Standard (H802)
#ifndef FW_H
#define FW_H
#include "nmea.h"
#include "tracker.h"
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

// On the board
#define PIN_MODEM_TX 4 // ESP32 to modem
#define PIN_MODEM_RX 5
#define PIN_MODEM_DTR 7
#define PIN_MODEM_KEY 46
#define PIN_POWER_MAX 42 // high: full supply current, low: power save
#define PIN_CELL_ADC 8   // half the cell voltage
#define PIN_GPS_A 45     // NMEA arrives on one of these two, found by listening
#define PIN_GPS_B 48
#define PIN_SDA 3
#define PIN_SCL 2
// Wired by you
#define PIN_IGNITION 9 // 5V input through 10k, with 20k to ground
#define PIN_MOTION 14  // LIS3DH INT1
// Not used yet. LoRa: 47, 21, 38, 39, 40, 16, 15. Switched always-live feed: 36.

typedef struct {
    char url[96];     // https://tracker.example.com
    char apn[48], apn_user[32], apn_pass[32];
    uint8_t key[32];
    bool has_key;
} settings_t;
extern settings_t cfg;

void settings_load(void);
bool settings_ready(void);
void settings_console(unsigned wait_s); // returns when nobody types, or on "go"
uint32_t settings_next_seq_block(uint32_t count);
bool settings_lost(void);
void settings_set_lost(bool on);

void beacon_burst(uint32_t ms);                 // send a few, then stop the radio
void beacon_run(uint32_t interval_ms);          // keep sending in the background, 0 stops
int beacon_keys(void);

bool modem_on(bool gps);        // power up and register
bool modem_online(void);        // open the data connection, if it is not open
void modem_offline(void);       // close it, keep the modem on
void modem_off(void);
const char *modem_state(void);

void gps_start(void);
void gps_stop(void);
bool gps_poll(gps_fix_t *f, uint32_t wait_ms); // true when a new second arrived
void gps_echo(bool on);

typedef struct { bool clear_alert, lost; } orders_t;
bool uplink_send(const uint8_t packet[TRK_PACKET_LEN], uint32_t seq, orders_t *o);
void uplink_close(void);

bool motion_start(void);  // false if no sensor is fitted
bool motion_taken(void);  // moved since the last call

uint16_t cell_mv(void);
void feed_watchdog(void);
void clock_set(uint32_t unix_s);
bool clock_ok(void);
#define say(...) printf(__VA_ARGS__)
#endif
