#undef NDEBUG
#include "fake/esp.h"
#include "../firmware/main/fw.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#undef time
#undef settimeofday

int64_t fake_us; int fake_cell = 4000, fake_reason; uint64_t fake_mask, fake_sleep; jmp_buf fake_reset;
settings_t cfg;
void app_main(void);

static int64_t clock_offset;
time_t fake_time(time_t *t) { (void)t; return (time_t)(fake_us / 1000000 + clock_offset); }
int fake_settime(const struct timeval *t, void *z) { (void)z; clock_offset = t->tv_sec - fake_us / 1000000; return 0; }

// The world
static bool ign, moving, sensor = true, network = true, srv_lost, srv_clear, latch, nv_lost, on, gps;
static int32_t lat = 515000000; static int speed;
static int64_t stop_at, modem_s, last_gps, burst_at, longest_gap;
static uint32_t nv_seq = 1; static int sent, fixes, bursts, starts; static trk_report_t last;

static void world(void) {
    static int64_t at; // the car travels whether or not anyone is watching
    if (fake_us - at >= 1000000) { lat += (int32_t)((fake_us - at) / 1000000 * speed * 25); at = fake_us; }
    if (moving && sensor) latch = true;
    if (fake_us >= stop_at) longjmp(fake_reset, 2); }
int gpio_get_level(int p) { world(); return p == PIN_IGNITION ? ign : p == PIN_MOTION ? latch : 0; }
void settings_load(void) {}
bool settings_ready(void) { return true; }
void settings_console(unsigned s) { (void)s; }
uint32_t settings_next_seq_block(uint32_t n) { nv_seq += n; return nv_seq - n; }
bool settings_lost(void) { return nv_lost; }
void settings_set_lost(bool v) { nv_lost = v; }
void beacon_burst(uint32_t ms) { if (burst_at && fake_us - burst_at > longest_gap) longest_gap = fake_us - burst_at; burst_at = fake_us; bursts++; fake_us += ms * 1000 + 100000; }
void beacon_run(uint32_t ms) { if (ms) burst_at = fake_us; }
int beacon_keys(void) { return 1; }
bool modem_on(bool g) { if (!on) starts++; on = true; gps = g; fake_us += 15000000; return network; }
bool modem_online(void) { assert(on); return network; }
void modem_offline(void) {}
void modem_off(void) { on = false; }
void gps_start(void) {}
void gps_stop(void) {}
bool gps_poll(gps_fix_t *f, uint32_t ms) {
    fake_us += ms * 1000; modem_s += ms; world();
    if (!gps || fake_us - last_gps < 1000000) return false;
    last_gps = fake_us;
    *f = (gps_fix_t){.valid = true, .lat_e7 = lat, .lon_e7 = 0, .speed_kmh = (uint8_t)speed, .hdop_x10 = 9, .time = 1798286400u + (uint32_t)(fake_us / 1000000)};
    return true;
}
bool motion_start(void) { return sensor; }
bool motion_taken(void) { bool l = latch; latch = moving && sensor; return l; }
bool uplink_send(const uint8_t p[TRK_PACKET_LEN], uint32_t seq, orders_t *o) {
    static uint32_t prev;
    trk_report_t r; assert(trk_decode(p, TRK_PACKET_LEN, &r)); assert(r.seq == seq && seq > prev); prev = seq;
    fake_us += 500000; if (!network) return false;
    last = r; sent++; fixes += r.flags & FLAG_FIX;
    *o = (orders_t){.clear_alert = srv_clear, .lost = srv_lost}; srv_clear = false;
    return true;
}

static void run(int64_t seconds) {
    on = false;
    stop_at = fake_us + seconds * 1000000; sent = fixes = bursts = starts = 0; modem_s = longest_gap = 0;
    int why = setjmp(fake_reset);
    if (why == 2) return;
    if (why == 1) { // asleep: wait for the timer or a pin
        uint64_t left = fake_sleep;
        assert(fake_sleep <= 3600000000ull && !on); // never sleeps with the modem on
        for (;;) {
            world();
            if ((fake_mask >> PIN_IGNITION & 1 && ign) || (fake_mask >> PIN_MOTION & 1 && latch) || !left) break;
            uint64_t step = left > 1000000 ? 1000000 : left;
            left -= step; fake_us += (int64_t)step;
        }
        fake_us += 200000; fake_reason = ESP_RST_DEEPSLEEP; fake_mask = 0; on = false;
    }
    app_main();
}

#define CHECK(x) do { if (!(x)) { printf("line %d: %s\n  mode %d flags %d sent %d fixes %d bursts %d starts %d on %d lost %d\n", __LINE__, #x, last.mode, last.flags, sent, fixes, bursts, starts, on, nv_lost); exit(1); } } while (0)
int main(void) {
    run(86400); // a parked day
    printf("parked day: %d reports, %d beacons, longest gap %llds\n", sent, bursts, (long long)(longest_gap / 1000000));
    CHECK(last.mode == MODE_PARKED && sent >= 23 && sent <= 27 && bursts > 7000 && fixes == sent);

    ign = moving = true; speed = 50; run(1200); // drive
    printf("20 minute drive: %d reports\n", sent);
    CHECK(last.mode == MODE_DRIVING && sent > 65 && last.speed_kmh == 50 && starts == 1);
    ign = moving = false; speed = 0; run(120);
    CHECK(last.mode == MODE_PARKED && !on && (last.flags & FLAG_FIX) && last.lat_e7 == lat);

    run(600); moving = true; run(20); moving = false; run(3000); // a bump is not an alert
    CHECK(last.mode == MODE_PARKED);
    moving = true; speed = 30; run(300); // towed with the ignition off
    printf("towed: mode %d, %d reports\n", last.mode, sent);
    CHECK(last.mode == MODE_ALERT && sent >= 5);
    moving = false; speed = 0; srv_clear = true; run(300);
    CHECK(last.mode == MODE_PARKED && !on); // cleared, and it does not start again from the new place
    run(7200); CHECK(last.mode == MODE_PARKED);

    srv_lost = true; run(3700); // lost while parked: learns at the next check-in
    CHECK(last.mode == MODE_LOST && nv_lost);
    run(3600); printf("lost, still, 1 hour: %d reports\n", sent); CHECK(sent >= 9 && sent <= 13 && fixes == sent);
    moving = true; speed = 60; run(600); printf("lost, moving, 10 minutes: %d reports\n", sent);
    CHECK(sent > 80);
    ign = true; run(300); CHECK(sent > 45 && last.mode == MODE_LOST);
    fake_reason = ESP_RST_POWERON; run(60); CHECK(last.mode == MODE_LOST); // a restart does not forget
    ign = moving = false; speed = 0; srv_lost = false; run(900);
    CHECK(last.mode == MODE_PARKED && !on && !nv_lost); // found, no alert afterwards

    network = false; run(86400); printf("dead spot, 1 day: modem started %d times\n", starts); CHECK(starts > 20 && starts < 40);
    network = true; run(3700); CHECK(sent >= 1 && last.mode == MODE_PARKED);
    network = false; ign = moving = true; speed = 40; run(600); network = true; run(120); CHECK(sent >= 3); // comes back while driving
    ign = moving = false; speed = 0; run(600);
    sensor = false; fake_reason = ESP_RST_POWERON; run(7300); CHECK(fixes == sent && sent >= 2); // no sensor: looks every time
    speed = 80; run(3700); CHECK(last.mode == MODE_ALERT); // so it still notices being taken, late
    speed = 0; srv_clear = true; run(600);
    fake_cell = 3250; run(7300); CHECK(bursts == 0 && starts == 0); // nearly flat: saves itself
    fake_cell = 0; ign = false; run(7300); CHECK(sent >= 2 && last.cell_pct == 0); // no cell, on USB
    puts("ok");
    return 0;
}
