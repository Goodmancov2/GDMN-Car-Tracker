#include "nmea.h"
#include <math.h>
#include <stdlib.h>
#include <string.h>

static int hex(char c) {
    return c >= '0' && c <= '9' ? c - '0' : c >= 'A' && c <= 'F' ? c - 'A' + 10 : c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1;
}

static bool digits(const char *s, int n) {
    while (n--) if (*s < '0' || *s++ > '9') return false;
    return true;
}
static int two(const char *s) { return (s[0] - '0') * 10 + s[1] - '0'; }

// "5130.0420" with 2 degree digits, or "00007.476" with 3, to degrees x 1e7.
static bool degrees(const char *s, int deg_digits, char hemi, int32_t *out) {
    if (!digits(s, deg_digits + 2)) return false;
    int deg = 0;
    for (int i = 0; i < deg_digits; i++) deg = deg * 10 + s[i] - '0';
    int64_t min = two(s + deg_digits) * 10000000LL, unit = 1000000;
    s += deg_digits + 2;
    if (*s == '.') for (s++; *s >= '0' && *s <= '9' && unit; s++, unit /= 10) min += (*s - '0') * unit;
    int64_t v = deg * 10000000LL + (min + 30) / 60;
    if (min >= 600000000LL || v > (deg_digits == 2 ? 900000000LL : 1800000000LL)) return false;
    bool neg = hemi == 'S' || hemi == 'W';
    if (!neg && hemi != 'N' && hemi != 'E') return false;
    *out = (int32_t)(neg ? -v : v);
    return true;
}

uint32_t unix_time(int y, int m, int d, int hh, int mm, int ss) {
    y -= m <= 2;
    int64_t era = y / 400, yoe = y - era * 400;
    int64_t doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
    int64_t days = era * 146097 + yoe * 365 + yoe / 4 - yoe / 100 + doy - 719468;
    return (uint32_t)(days * 86400 + hh * 3600 + mm * 60 + ss);
}

bool nmea_line(gps_fix_t *f, const char *line) {
    char b[100];
    const char *star = strchr(line, '*');
    if (line[0] != '$' || !star || star - line < 6 || star - line >= (long)sizeof b) return false;
    uint8_t sum = 0;
    for (const char *p = line + 1; p < star; p++) sum ^= (uint8_t)*p;
    int hi = hex(star[1]), lo = hi < 0 ? -1 : hex(star[2]);
    if (lo < 0 || (hi << 4 | lo) != sum) return false;

    size_t n = (size_t)(star - line);
    memcpy(b, line, n);
    b[n] = 0;
    char *v[16];
    int count = 0;
    for (char *p = b; p && count < 16; count++) {
        v[count] = p;
        p = strchr(p, ',');
        if (p) *p++ = 0;
    }
    if (!strcmp(b + 3, "GGA") && count > 8) {
        double h = atof(v[8]) * 10;
        f->hdop_x10 = !*v[8] || h > 254 ? 255 : (uint8_t)(h + .5);
        return false;
    }
    if (strcmp(b + 3, "RMC") || count < 10) return false;
    f->valid = false;
    if (digits(v[1], 6) && digits(v[9], 6) && two(v[9] + 4) >= 25)
        f->time = unix_time(2000 + two(v[9] + 4), two(v[9] + 2), two(v[9]), two(v[1]), two(v[1] + 2), two(v[1] + 4));
    int32_t lat, lon;
    if (v[2][0] == 'A' && degrees(v[3], 2, v[4][0], &lat) && degrees(v[5], 3, v[6][0], &lon)) {
        double k = atof(v[7]) * 1.852;
        f->lat_e7 = lat;
        f->lon_e7 = lon;
        f->speed_kmh = k > 255 ? 255 : k < 0 ? 0 : (uint8_t)(k + .5);
        f->valid = true;
    }
    return true;
}

uint32_t gps_distance_m(int32_t lat1, int32_t lon1, int32_t lat2, int32_t lon2) {
    const double r = 3.14159265358979 / 180;
    double dlon = ((double)lon2 - lon1) / 1e7;
    if (dlon > 180) dlon -= 360;
    if (dlon < -180) dlon += 360;
    double y = ((double)lat2 - lat1) / 1e7 * 111195, x = dlon * 111195 * cos(((double)lat1 + lat2) / 2e7 * r);
    return (uint32_t)(sqrt(x * x + y * y) + .5);
}

uint8_t liion_pct(uint16_t mv) {
    static const uint16_t t[][2] = {{3300, 1}, {3500, 8}, {3600, 18}, {3700, 38}, {3800, 55}, {3900, 68}, {4000, 80}, {4100, 92}, {4180, 100}};
    if (mv <= t[0][0]) return 1;
    for (unsigned i = 1; i < sizeof t / sizeof *t; i++)
        if (mv < t[i][0])
            return (uint8_t)(t[i - 1][1] + (mv - t[i - 1][0]) * (t[i][1] - t[i - 1][1]) / (t[i][0] - t[i - 1][0]));
    return 100;
}

void findmy_advert(const uint8_t key[28], uint8_t addr[6], uint8_t adv[31]) {
    memcpy(addr, key, 6);
    addr[0] |= 0xC0;
    static const uint8_t head[7] = {30, 0xFF, 0x4C, 0x00, 0x12, 0x19, 0x00};
    memcpy(adv, head, 7);
    memcpy(adv + 7, key + 6, 22);
    adv[29] = key[0] >> 6; // the two bits the address could not carry
    adv[30] = 0;
}
