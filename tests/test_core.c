#undef NDEBUG
#include "../core/tracker.h"
#include <assert.h>
#include <stdio.h>

static trk_input_t base(void) {
    return (trk_input_t){.car_power = true, .car_mv = 12600, .cell_pct = 90, .cell_temp_c = 15};
}

int main(void) {
    trk_report_t r = {FLAG_FIX | FLAG_IGNITION, MODE_DRIVING, 70000, 1798243200, 515007000, -1246000, 48, 9, 14200, 3340, 77}, d;
    uint8_t b[TRK_PACKET_LEN];
    trk_encode(&r, b);
    assert(trk_decode(b, sizeof b, &d));
    assert(d.seq == r.seq && d.time == r.time && d.lat_e7 == r.lat_e7 && d.lon_e7 == r.lon_e7);
    assert(d.car_mv == 14200 && d.cell_mv == 3340 && d.speed_kmh == 48 && d.cell_pct == 77);
    assert(!trk_decode(b, 23, &d));

    trk_state_t s; trk_output_t o; trk_input_t i = base();
    trk_init(&s);
    o = trk_step(&s, &i);                       // parked: nothing from the car
    assert(s.mode == MODE_PARKED && !o.use_car_feed && !o.charge && o.report_s == 3600);

    i.ignition = true; o = trk_step(&s, &i);
    assert(s.mode == MODE_DRIVING && o.charge);
    i.cell_temp_c = 0; o = trk_step(&s, &i); assert(!o.charge && o.use_car_feed);
    i.cell_temp_c = 45; o = trk_step(&s, &i); assert(!o.charge);

    i = base(); i.cell_pct = 19; i.car_mv = 12500; o = trk_step(&s, &i);
    assert(s.mode == MODE_PARKED_LOW && !o.use_car_feed);          // car too low to start borrowing
    i.car_mv = 12600; o = trk_step(&s, &i); assert(o.use_car_feed);
    i.car_mv = 12450; o = trk_step(&s, &i); assert(o.use_car_feed); // hysteresis
    i.car_mv = 12399; o = trk_step(&s, &i); assert(!o.use_car_feed);
    i.car_mv = 12600; o = trk_step(&s, &i); assert(o.use_car_feed);
    i.cell_pct = 30; o = trk_step(&s, &i); assert(!o.use_car_feed && s.mode == MODE_PARKED);

    i = base(); i.motion_s = 59; trk_step(&s, &i); assert(s.mode == MODE_PARKED);
    i.motion_s = 60; o = trk_step(&s, &i); assert(s.mode == MODE_ALERT && o.report_s == 30);
    i = base(); i.ignition = true; trk_step(&s, &i); assert(s.mode == MODE_ALERT); // latched
    i.clear_alert = true; trk_step(&s, &i); assert(s.mode == MODE_DRIVING);
    i = base(); i.moved_m = 150; trk_step(&s, &i); assert(s.mode == MODE_ALERT);   // slow tow
    trk_init(&s); i = base(); i.car_power = false; o = trk_step(&s, &i);
    assert(s.mode == MODE_ALERT && !o.use_car_feed);                               // 12V cut
    i.clear_alert = true; trk_step(&s, &i); assert(s.mode == MODE_ALERT);          // still cut
    i.cell_pct = 10; o = trk_step(&s, &i); assert(o.report_s == 1800);

    trk_init(&s); i = base(); i.lost = true; o = trk_step(&s, &i);                 // lost: owner's switch
    assert(s.mode == MODE_LOST && o.report_s == 300);
    i.moving = true; o = trk_step(&s, &i); assert(o.report_s == 5);
    i.tamper = i.clear_alert = true; trk_step(&s, &i); assert(s.mode == MODE_LOST);
    i.tamper = false; i.cell_pct = 49; o = trk_step(&s, &i); assert(o.report_s == 30);
    i.cell_pct = 19; o = trk_step(&s, &i); assert(o.report_s == 3600);
    i.ignition = true; o = trk_step(&s, &i); assert(o.report_s == 5 && o.use_car_feed);
    i = base(); trk_step(&s, &i); assert(s.mode == MODE_PARKED);                    // turned off

    trk_links_t l = {true, true, true, 0};
    assert(trk_pick_link(&l) == LINK_WIFI); l.wifi_up = false;
    assert(trk_pick_link(&l) == LINK_4G); l.cell_up = false;
    assert(trk_pick_link(&l) == LINK_LORAWAN); l.lora_wait_s = 9;
    assert(trk_pick_link(&l) == LINK_NONE);

    for (int n = 0; n < TRK_PACKET_LEN; n++) printf("%02x", b[n]);  // read by test_server.py
    puts("");
    return 0;
}
