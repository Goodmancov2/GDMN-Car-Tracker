#include "tracker.h"

#define CAR_BORROW_MV 12600  // may start borrowing at or above this
#define CAR_CUTOFF_MV 12400  // always stop below this; the board itself cuts off near 12.3V
#define CELL_LOW_PCT 20
#define CELL_OK_PCT 30
#define MOTION_ALERT_S 60
#define MOVED_ALERT_M 150

static void put16(uint8_t *p, uint16_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); }
static void put32(uint8_t *p, uint32_t v) { put16(p, (uint16_t)v); put16(p + 2, (uint16_t)(v >> 16)); }
static uint32_t get32(const uint8_t *p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}
static uint8_t scale(uint16_t mv, uint16_t step) {
    uint32_t v = ((uint32_t)mv + step / 2) / step;
    return v > 255 ? 255 : (uint8_t)v;
}

void trk_encode(const trk_report_t *r, uint8_t o[TRK_PACKET_LEN]) {
    o[0] = TRK_VERSION;
    o[1] = r->flags;
    o[2] = r->mode;
    put32(o + 3, r->seq);
    put32(o + 7, r->time);
    put32(o + 11, (uint32_t)r->lat_e7);
    put32(o + 15, (uint32_t)r->lon_e7);
    o[19] = r->speed_kmh;
    o[20] = r->hdop_x10;
    o[21] = scale(r->car_mv, 100);
    o[22] = scale(r->cell_mv, 20);
    o[23] = r->cell_pct;
}

bool trk_decode(const uint8_t *in, size_t len, trk_report_t *r) {
    if (len != TRK_PACKET_LEN || in[0] != TRK_VERSION || in[2] > MODE_LOST) return false;
    r->flags = in[1];
    r->mode = in[2];
    r->seq = get32(in + 3);
    r->time = get32(in + 7);
    r->lat_e7 = (int32_t)get32(in + 11);
    r->lon_e7 = (int32_t)get32(in + 15);
    r->speed_kmh = in[19];
    r->hdop_x10 = in[20];
    r->car_mv = (uint16_t)(in[21] * 100);
    r->cell_mv = (uint16_t)(in[22] * 20);
    r->cell_pct = in[23];
    return true;
}

void trk_init(trk_state_t *s) { s->mode = MODE_PARKED; s->borrowing = false; }

trk_output_t trk_step(trk_state_t *s, const trk_input_t *in) {
    bool threat = in->tamper || !in->car_power ||
                  (!in->ignition && (in->motion_s >= MOTION_ALERT_S || in->moved_m >= MOVED_ALERT_M));

    // Lost mode belongs to the owner, so nothing on the car can end it.
    // Alert latches: starting the car does not clear it, only the owner can.
    if (in->lost) s->mode = MODE_LOST;
    else if (threat) s->mode = MODE_ALERT;
    else if (s->mode == MODE_ALERT && !in->clear_alert) { /* stay */ }
    else if (in->ignition) s->mode = MODE_DRIVING;
    else if (in->cell_pct < CELL_LOW_PCT) s->mode = MODE_PARKED_LOW;
    else if (s->mode != MODE_PARKED_LOW || in->cell_pct >= CELL_OK_PCT) s->mode = MODE_PARKED;

    // Borrow from a parked car only when our cell is low and the car can spare it.
    if (in->ignition || !in->car_power || in->car_mv < CAR_CUTOFF_MV || in->cell_pct >= CELL_OK_PCT)
        s->borrowing = false;
    else if (in->cell_pct < CELL_LOW_PCT && in->car_mv >= CAR_BORROW_MV)
        s->borrowing = true;

    trk_output_t o;
    o.use_car_feed = in->car_power && (in->ignition || s->borrowing);
    // LiFePO4 must not charge at or below 0C, or when hot.
    o.charge = o.use_car_feed && in->cell_temp_c > 0 && in->cell_temp_c < 45 && in->cell_pct < 100;
    switch (s->mode) {
    case MODE_DRIVING:    o.report_s = 15;    o.beacon_ms = 2000; break;
    case MODE_PARKED:     o.report_s = 3600;  o.beacon_ms = 10000; break;
    case MODE_PARKED_LOW: o.report_s = 21600; o.beacon_ms = 10000; break;
    case MODE_LOST: // as live as the battery allows
        o.report_s = in->ignition ? 5
                   : in->cell_pct >= 50 ? (in->moving ? 5 : 300)
                   : in->cell_pct >= CELL_LOW_PCT ? (in->moving ? 30 : 900) : 3600;
        o.beacon_ms = in->ignition || in->moving ? 2000 : 10000;
        break;
    default: // live while there is power, then stretch what is left
        o.report_s = (in->ignition || in->cell_pct >= 50) ? 30 : in->cell_pct >= CELL_LOW_PCT ? 300 : 1800;
        o.beacon_ms = 2000;
    }
    return o;
}

trk_link_t trk_pick_link(const trk_links_t *l) {
    if (l->wifi_up) return LINK_WIFI;
    if (l->cell_up) return LINK_4G;
    if (l->lora_joined && l->lora_wait_s == 0) return LINK_LORAWAN;
    return LINK_NONE; // queue it and try again
}
