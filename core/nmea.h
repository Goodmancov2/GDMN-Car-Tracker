// GPS sentences, Find My advert bytes and small sums. No hardware calls, so tests run on a PC.
#ifndef NMEA_H
#define NMEA_H
#include <stdbool.h>
#include <stdint.h>

typedef struct {
    bool valid;            // the last RMC sentence had a position
    int32_t lat_e7, lon_e7;
    uint8_t speed_kmh;
    uint8_t hdop_x10;      // 255 until a GGA sentence arrives
    uint32_t time;         // unix seconds, 0 if not known
} gps_fix_t;

// Feed one line without its line ending. True when it was an RMC sentence with a good checksum.
bool nmea_line(gps_fix_t *f, const char *line);
uint32_t gps_distance_m(int32_t lat1, int32_t lon1, int32_t lat2, int32_t lon2);
uint32_t unix_time(int year, int month, int day, int hour, int min, int sec);

// Rough Li-ion charge from resting voltage. 1 to 100, never 0, because 0 means unknown on the wire.
uint8_t liion_pct(uint16_t mv);

// 28-byte public key to a random static BLE address (most significant byte first) and a 31-byte advert.
void findmy_advert(const uint8_t key[28], uint8_t addr[6], uint8_t adv[31]);
#endif
