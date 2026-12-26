// Sleep, beacon, report. All decisions about when come from core/tracker.c.
#include "fw.h"
#include "driver/gpio.h"
#include "driver/rtc_io.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_attr.h"
#include "esp32s3/rtc.h"
#include "esp_sleep.h"
#include "esp_system.h"
#include "esp_task_wdt.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs_flash.h"
#include <stdio.h>
#include <sys/time.h>
#include <time.h>

#define SEQ_BLOCK 100
#define SETTLE_S 180    // ignore movement while people get out
#define BURST_MS 100    // about three beacons
#define NO_CELL_MV 2500
#define FLAT_MV 3300    // below this, only starting the car wakes it

// Survives deep sleep
static RTC_DATA_ATTR struct {
    trk_state_t st;
    bool sensor, lost, clear, have_fix, have_park, moved;
    gps_fix_t fix, park;                        // last position, and where it was parked
    int64_t fix_at, next_report, next_beacon, retry_at, parked_at, motion_from, last_motion;
    uint32_t seq, seq_end;
    uint8_t fails;
} m;
static int64_t ignition_at = -100;

static uint8_t cell_pct(void) { // 0: no cell fitted, running from USB
    uint16_t mv = cell_mv();
    return mv < NO_CELL_MV ? 0 : liion_pct(mv);
}

static int64_t now_s(void) { return (int64_t)(esp_rtc_get_time_us() / 1000000); } // not changed by setting the clock
void feed_watchdog(void) { esp_task_wdt_reset(); }
bool clock_ok(void) { return time(NULL) > 1766000000; }
void clock_set(uint32_t t) {
    long diff = (long)(t - (uint32_t)time(NULL));
    if (t > 1766000000 && (diff > 1 || diff < -1)) settimeofday(&(struct timeval){.tv_sec = (time_t)t}, NULL);
}

uint16_t cell_mv(void) {
    static adc_oneshot_unit_handle_t adc;
    static adc_cali_handle_t cal;
    adc_unit_t unit;
    adc_channel_t ch;
    adc_oneshot_io_to_channel(PIN_CELL_ADC, &unit, &ch);
    if (!adc) {
        adc_oneshot_unit_init_cfg_t u = {.unit_id = unit};
        adc_oneshot_chan_cfg_t c = {.atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_12};
        adc_cali_curve_fitting_config_t k = {.unit_id = unit, .chan = ch, .atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_12};
        ESP_ERROR_CHECK(adc_oneshot_new_unit(&u, &adc));
        ESP_ERROR_CHECK(adc_oneshot_config_channel(adc, ch, &c));
        if (adc_cali_create_scheme_curve_fitting(&k, &cal) != ESP_OK) cal = NULL;
    }
    int sum = 0, raw = 0, mv = 0;
    for (int i = 0; i < 8; i++) {
        adc_oneshot_read(adc, ch, &raw);
        sum += raw;
    }
    if (!cal || adc_cali_raw_to_voltage(cal, sum / 8, &mv) != ESP_OK) mv = sum / 8 * 3100 / 4095;
    return (uint16_t)(mv * 2);
}

static bool ignition(void) {
    if (gpio_get_level(PIN_IGNITION)) ignition_at = now_s();
    return now_s() - ignition_at < 5; // the supply dips while the engine cranks
}

static void sense_motion(void) {
    if (!m.sensor || !gpio_get_level(PIN_MOTION) || !motion_start() || !motion_taken()) return;
    int64_t t = now_s();
    if (t - m.parked_at < SETTLE_S) return;
    if (t - m.last_motion > 15) m.motion_from = t;
    m.last_motion = t;
    m.moved = true;
}

static bool parked(trk_mode_t mode) { return mode == MODE_PARKED || mode == MODE_PARKED_LOW; }

static trk_output_t decide(void) {
    int64_t t = now_s();
    if (ignition()) { // movement only means something once the car is switched off
        m.parked_at = t;
        m.motion_from = m.last_motion = 0;
    }
    bool recent = m.last_motion && t - m.last_motion <= 15;
    if (m.clear) { // the owner says this is fine, so this is where it lives now
        m.park = m.fix;
        m.motion_from = m.last_motion = 0;
        recent = false;
    }
    trk_input_t in = {
        .ignition = ignition(),
        .car_power = true, // an ignition feed cannot tell "off" from "cut"
        .clear_alert = m.clear,
        .lost = m.lost,
        .moving = (m.last_motion && t - m.last_motion < 60) || (m.have_fix && t - m.fix_at < 60 && m.fix.speed_kmh > 5),
        .motion_s = recent ? (uint16_t)(m.last_motion - m.motion_from > 60000 ? 60000 : m.last_motion - m.motion_from) : 0,
        .moved_m = m.have_park && m.have_fix && m.fix.hdop_x10 <= 25
                       ? gps_distance_m(m.park.lat_e7, m.park.lon_e7, m.fix.lat_e7, m.fix.lon_e7) : 0,
        .cell_pct = cell_pct() ? cell_pct() : 100,
        .cell_temp_c = 20, // not measured: the board charges by itself
    };
    trk_mode_t was = m.st.mode;
    trk_output_t o = trk_step(&m.st, &in);
    m.clear = false;
    if (was != m.st.mode) m.next_report = 0; // tell the server straight away
    if (parked(m.st.mode) && !parked(was)) {
        m.park = m.fix;
        m.have_park = m.have_fix;
        m.parked_at = t;
        m.motion_from = m.last_motion = 0;
    }
    if (in.ignition) m.have_park = false;
    return o;
}

static void read_gps(uint32_t wait_ms) {
    gps_fix_t f;
    if (!gps_poll(&f, wait_ms)) return;
    if (f.time) clock_set(f.time);
    if (!f.valid || f.hdop_x10 > 50) return;
    m.fix = f;
    m.fix_at = now_s();
    m.have_fix = true;
    m.moved = false;
}

static bool report(void) {
    if (!modem_online() || !clock_ok()) return false;
    if (m.seq == m.seq_end) {
        m.seq = settings_next_seq_block(SEQ_BLOCK);
        m.seq_end = m.seq + SEQ_BLOCK;
    }
    uint16_t mv = cell_mv();
    bool ign = ignition(), fresh = m.have_fix && now_s() - m.fix_at <= 15;
    // An older position still counts if the sensor says nothing has moved since.
    bool still = m.have_fix && m.sensor && !m.moved && parked(m.st.mode);
    trk_report_t r = {
        .flags = (uint8_t)((fresh || still ? FLAG_FIX : 0) | (ign ? FLAG_IGNITION : 0) | FLAG_CAR_POWER |
                           (ign && mv < 4150 ? FLAG_CHARGING : 0)),
        .mode = m.st.mode, .seq = m.seq++, .time = (uint32_t)time(NULL),
        .lat_e7 = m.fix.lat_e7, .lon_e7 = m.fix.lon_e7,
        .speed_kmh = fresh ? m.fix.speed_kmh : 0, .hdop_x10 = m.fix.hdop_x10,
        .cell_mv = mv, .cell_pct = cell_pct(),
    };
    uint8_t packet[TRK_PACKET_LEN];
    trk_encode(&r, packet);
    orders_t o;
    if (!uplink_send(packet, r.seq, &o)) return false;
    say("Report %lu sent%s\n", (unsigned long)r.seq, fresh ? " with a new position" : "");
    m.clear = o.clear_alert;
    if (o.lost != m.lost) {
        m.lost = o.lost;
        settings_set_lost(o.lost);
        if (!o.lost) m.clear = true; // found: where it is now is where it is parked
        say("Lost mode %s\n", o.lost ? "on" : "off");
    }
    return true;
}

// Modem on: send what is due, and stay for as long as reports are a minute apart or less.
static void connected(void) {
    bool want_gps = !parked(m.st.mode) || !m.sensor || m.moved || !m.have_fix;
    bool up = modem_on(want_gps);
    if (up && want_gps) gps_start();
    int64_t start = now_s(), first_fix = 0;
    while (up) {
        feed_watchdog();
        read_gps(500);
        if (!want_gps) vTaskDelay(pdMS_TO_TICKS(200));
        sense_motion();
        trk_output_t o = decide();
        bool live = o.report_s <= 60;
        if (!want_gps && !parked(m.st.mode)) { // it was a quick check-in, and now it matters where the car is
            want_gps = true;
            start = now_s();
            modem_offline();
            if (!(up = modem_on(true))) break;
            gps_start();
        }
        if (live) beacon_run(o.beacon_ms);
        else beacon_run(0);

        int64_t t = now_s();
        bool got = m.have_fix && m.fix_at >= start;
        if (got && !first_fix) first_fix = t;
        bool ready = live ? t >= m.next_report
                          : !want_gps || (got && (m.fix.hdop_x10 <= 25 || t - first_fix > 15)) || t - start > 120;
        if (!ready) continue;
        if (report()) {
            m.fails = 0;
            m.next_report = now_s() + o.report_s;
            o = decide(); // the reply may have changed things
            if (o.report_s > 60 && m.next_report) break;
            if (m.next_report > now_s() + o.report_s) m.next_report = now_s() + o.report_s;
        } else {
            modem_offline();
            if (++m.fails % 4 == 0 || !live) up = false;
            m.next_report = now_s() + 15;
        }
    }
    beacon_run(0);
    gps_stop();
    modem_off();
    if (!up) { // back off, so a dead spot does not flatten the cell
        if (m.fails < 250) m.fails++;
        int64_t wait = 300LL << (m.fails < 8 ? m.fails / 2 : 4), most = parked(m.st.mode) ? 3600 : 600;
        m.retry_at = now_s() + (ignition() ? 30 : wait > most ? most : wait);
        m.next_report = m.retry_at;
    } else m.retry_at = 0;
}

static void sleep_until(int64_t when) {
    int64_t s = when - now_s();
    s = s < 1 ? 1 : s > 3600 ? 3600 : s;
    uint64_t mask = 0;
    if (!gpio_get_level(PIN_IGNITION)) mask |= 1ULL << PIN_IGNITION;
    // While something is moving, look every few seconds instead of waking on every bump.
    if (m.sensor && !gpio_get_level(PIN_MOTION) && now_s() - m.last_motion > 15) mask |= 1ULL << PIN_MOTION;
    for (int p = 0; p < 22; p++)
        if (mask >> p & 1) {
            rtc_gpio_pullup_dis(p);
            rtc_gpio_pulldown_en(p); // an unconnected pin must not wake it
        }
    if (mask) esp_sleep_enable_ext1_wakeup_io(mask, ESP_EXT1_WAKEUP_ANY_HIGH);
    esp_sleep_enable_timer_wakeup((uint64_t)s * 1000000);
    gpio_set_level(PIN_POWER_MAX, 0);
    gpio_hold_en(PIN_POWER_MAX);
    gpio_deep_sleep_hold_en();
    fflush(stdout);
    esp_deep_sleep_start();
}

void app_main(void) {
    bool woke = esp_reset_reason() == ESP_RST_DEEPSLEEP;
    esp_err_t e = nvs_flash_init();
    if (e == ESP_ERR_NVS_NO_FREE_PAGES || e == ESP_ERR_NVS_NEW_VERSION_FOUND) e = nvs_flash_erase() == ESP_OK ? nvs_flash_init() : e;
    ESP_ERROR_CHECK(e);
    ESP_ERROR_CHECK(esp_task_wdt_add(NULL));

    rtc_gpio_deinit(PIN_IGNITION);
    rtc_gpio_deinit(PIN_MOTION);
    gpio_config_t in = {.pin_bit_mask = 1ULL << PIN_IGNITION | 1ULL << PIN_MOTION, .mode = GPIO_MODE_INPUT, .pull_down_en = 1};
    gpio_config_t out = {.pin_bit_mask = 1ULL << PIN_POWER_MAX, .mode = GPIO_MODE_OUTPUT};
    gpio_config(&in);
    gpio_set_level(PIN_POWER_MAX, 0);
    gpio_config(&out);
    gpio_hold_dis(PIN_POWER_MAX);
    settings_load();

    if (!woke) {
        trk_init(&m.st);
        m.sensor = motion_start();
        m.lost = settings_lost();
        modem_off(); // nothing to do unless it was left on
        settings_console(settings_ready() ? 20 : 0);
        say("Tracking\n");
    }
    for (;;) {
        feed_watchdog();
        sense_motion();
        trk_output_t o = decide();
        int64_t t = now_s();
        bool flat = !ignition() && cell_pct() && cell_mv() < FLAT_MV;
        if (flat) sleep_until(t + 3600);
        if (m.next_report > t + o.report_s) m.next_report = t + o.report_s; // it became more urgent
        if (ignition() && m.retry_at > t + 30) m.retry_at = t + 30;
        if (t >= m.retry_at && (o.report_s <= 60 || t >= m.next_report)) {
            connected();
            continue;
        }
        if (t >= m.next_beacon) {
            if (beacon_keys()) beacon_burst(BURST_MS);
            m.next_beacon = t + o.beacon_ms / 1000;
        }
        int64_t next = m.next_report > m.retry_at ? m.next_report : m.retry_at;
        bool watching = now_s() - m.last_motion <= 15 && m.last_motion;
        if ((beacon_keys() || watching) && m.next_beacon < next) next = m.next_beacon;
        sleep_until(next);
    }
}
