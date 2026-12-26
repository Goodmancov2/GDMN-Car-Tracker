// Just enough of the ESP32 to run firmware/main/main.c on a PC against a pretend car, modem and server.
#ifndef FAKE_ESP_H
#define FAKE_ESP_H
#include <setjmp.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <sys/time.h>
#include <time.h>
#define RTC_DATA_ATTR
#define ESP_OK 0
#define ESP_ERR_NVS_NO_FREE_PAGES 1
#define ESP_ERR_NVS_NEW_VERSION_FOUND 2
#define ESP_ERROR_CHECK(x) do { if ((x) != 0) abort(); } while (0)
typedef int esp_err_t, adc_unit_t, adc_channel_t, adc_oneshot_unit_handle_t;
typedef void *adc_cali_handle_t;
typedef struct { int unit_id; } adc_oneshot_unit_init_cfg_t;
typedef struct { int atten, bitwidth; } adc_oneshot_chan_cfg_t;
typedef struct { int unit_id, chan, atten, bitwidth; } adc_cali_curve_fitting_config_t;
typedef struct { uint64_t pin_bit_mask; int mode, pull_down_en; } gpio_config_t;
enum { ADC_ATTEN_DB_12, ADC_BITWIDTH_12, GPIO_MODE_INPUT, GPIO_MODE_OUTPUT, ESP_EXT1_WAKEUP_ANY_HIGH, ESP_RST_POWERON, ESP_RST_DEEPSLEEP };
extern int64_t fake_us;
extern int fake_cell, fake_reason;
extern uint64_t fake_mask, fake_sleep;
extern jmp_buf fake_reset;
int gpio_get_level(int pin);
static inline uint64_t esp_rtc_get_time_us(void) { return (uint64_t)fake_us; }
static inline int esp_reset_reason(void) { return fake_reason; }
static inline int nvs_flash_init(void) { return 0; }
static inline int nvs_flash_erase(void) { return 0; }
static inline int esp_task_wdt_add(void *t) { (void)t; return 0; }
static inline void esp_task_wdt_reset(void) {}
static inline void adc_oneshot_io_to_channel(int p, int *u, int *c) { (void)p; *u = *c = 0; }
static inline int adc_oneshot_new_unit(void *a, int *h) { (void)a; *h = 1; return 0; }
static inline int adc_oneshot_config_channel(int h, int c, void *k) { (void)h; (void)c; (void)k; return 0; }
static inline int adc_cali_create_scheme_curve_fitting(void *k, void **h) { (void)k; *h = &fake_cell; return 0; }
static inline void adc_oneshot_read(int h, int c, int *raw) { (void)h; (void)c; *raw = fake_cell / 2; }
static inline int adc_cali_raw_to_voltage(void *h, int raw, int *mv) { (void)h; *mv = raw; return 0; }
static inline void gpio_config(void *c) { (void)c; }
static inline void gpio_set_level(int p, int v) { (void)p; (void)v; }
static inline void gpio_hold_en(int p) { (void)p; }
static inline void gpio_hold_dis(int p) { (void)p; }
static inline void gpio_deep_sleep_hold_en(void) {}
static inline void rtc_gpio_deinit(int p) { (void)p; }
static inline void rtc_gpio_pullup_dis(int p) { (void)p; }
static inline void rtc_gpio_pulldown_en(int p) { (void)p; }
static inline void esp_sleep_enable_ext1_wakeup_io(uint64_t m, int l) { (void)l; fake_mask = m; }
static inline void esp_sleep_enable_timer_wakeup(uint64_t us) { fake_sleep = us; }
static inline void esp_deep_sleep_start(void) { longjmp(fake_reset, 1); }
#define pdMS_TO_TICKS(x) (x)
static inline void vTaskDelay(int ms) { fake_us += ms * 1000LL; }
time_t fake_time(time_t *t);
int fake_settime(const struct timeval *t, void *z);
#define time(x) fake_time(x)
#define settimeofday(a, b) fake_settime(a, b)
#endif
