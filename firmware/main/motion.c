#include "fw.h"
#include "driver/i2c_master.h"

static i2c_master_dev_handle_t dev;

static bool wr(uint8_t reg, uint8_t v) { return i2c_master_transmit(dev, (uint8_t[]){reg, v}, 2, 50) == ESP_OK; }
static bool rd(uint8_t reg, uint8_t *v) { return i2c_master_transmit_receive(dev, &reg, 1, v, 1, 50) == ESP_OK; }

// Safe to call on every wake: it only writes the settings when they are not there yet.
bool motion_start(void) {
    if (dev) return true;
    i2c_master_bus_handle_t bus;
    i2c_master_bus_config_t b = {.i2c_port = I2C_NUM_0, .sda_io_num = PIN_SDA, .scl_io_num = PIN_SCL,
                                 .clk_source = I2C_CLK_SRC_DEFAULT, .glitch_ignore_cnt = 7, .flags.enable_internal_pullup = true};
    if (i2c_new_master_bus(&b, &bus) != ESP_OK) return false;
    for (uint8_t a = 0x18; a <= 0x19; a++) {
        uint8_t id = 0, set = 0;
        i2c_device_config_t d = {.dev_addr_length = I2C_ADDR_BIT_LEN_7, .device_address = a, .scl_speed_hz = 100000};
        if (i2c_master_probe(bus, a, 50) != ESP_OK || i2c_master_bus_add_device(bus, &d, &dev) != ESP_OK) continue;
        if (rd(0x0F, &id) && id == 0x33 && rd(0x30, &set) &&
            (set == 0x2A ||
             (wr(0x20, 0x2F) &&       // 10 readings a second, low power, x y z
              wr(0x21, 0x01) &&       // ignore gravity for the interrupt
              wr(0x22, 0x40) &&       // interrupt on the INT1 pin
              wr(0x23, 0x00) &&       // 2g
              wr(0x24, 0x08) &&       // hold the pin high until it is read
              wr(0x32, 5) &&          // 80mg
              wr(0x33, 1) &&          // for two readings
              rd(0x26, &set) &&       // zero the filter where it sits now
              wr(0x30, 0x2A))))       // any axis
            return true;
        i2c_master_bus_rm_device(dev);
        dev = NULL;
    }
    i2c_del_master_bus(bus);
    return false;
}

bool motion_taken(void) {
    uint8_t src = 0;
    return dev && rd(0x31, &src) && (src & 0x40);
}
