#undef NDEBUG
#include "../core/nmea.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static bool feed(gps_fix_t *f, const char *body) {
    char b[120]; uint8_t s = 0;
    for (const char *p = body; *p; p++) s ^= (uint8_t)*p;
    snprintf(b, sizeof b, "$%s*%02X", body, s);
    return nmea_line(f, b);
}

int main(void) {
    gps_fix_t f = {.hdop_x10 = 255};
    assert(!feed(&f, "GNGGA,120000.00,5130.0420,N,00007.4760,W,1,10,0.9,30,M,,M,,") && f.hdop_x10 == 9);
    assert(feed(&f, "GNRMC,120000.00,A,5130.0420,N,00007.4760,W,26.0,0,261226,,,A"));
    assert(f.valid && f.lat_e7 == 515007000 && f.lon_e7 == -1246000 && f.speed_kmh == 48);
    assert(f.time == 1798286400u);
    assert(feed(&f, "GPRMC,120001.00,A,3352.0000,S,15112.0000,E,0.0,,261226,,,A"));
    assert(f.lat_e7 == -338666667 && f.lon_e7 == 1512000000 && f.speed_kmh == 0);
    assert(feed(&f, "GNRMC,120002.00,V,,,,,,,261226,,,N") && !f.valid);
    assert(feed(&f, "GNRMC,,V,,,,,,,,,,N") && !f.valid);
    assert(feed(&f, "GNRMC,1,A,9999.0,N,1,W,x,,1,,,A") && !f.valid);
    assert(!nmea_line(&f, "$GNRMC,120000.00,A,5130.0420,N,00007.4760,W,26.0,0,261226,,,A*00"));
    assert(!nmea_line(&f, "") && !nmea_line(&f, "$*") && !nmea_line(&f, "$GNRMC,*") && !nmea_line(&f, "$GNRMC,1*4"));
    srand(1);
    for (int i = 0; i < 200000; i++) { // junk must never crash it
        char b[121]; int n = rand() % 120;
        for (int j = 0; j < n; j++) b[j] = "$GNRMCGA,,,,.*0123456789NSEWAV"[rand() % 30];
        b[n] = 0; nmea_line(&f, b);
        if (n > 6) { memcpy(b, "GNRMC,", 6); feed(&f, b); }
    }
    uint32_t d = gps_distance_m(515007000, -1246000, 515007000, -1100000);
    assert(d > 1005 && d < 1015);
    assert(gps_distance_m(0, 1799999000, 0, -1799999000) < 30);
    assert(liion_pct(3000) == 1 && liion_pct(3650) == 28 && liion_pct(4200) == 100);
    uint8_t k[28], a[6], v[31];
    for (int i = 0; i < 28; i++) k[i] = (uint8_t)(i + 0x81);
    findmy_advert(k, a, v);
    assert(a[0] == 0xC1 && a[5] == 0x86 && v[0] == 30 && v[7] == 0x87 && v[28] == 0x9C && v[29] == 2 && v[30] == 0);
    return 0;
}
