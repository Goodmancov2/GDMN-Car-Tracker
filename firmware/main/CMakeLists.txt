idf_component_register(
    SRCS main.c modem.c gps.c beacon.c uplink.c settings.c motion.c ../../core/tracker.c ../../core/nmea.c
    INCLUDE_DIRS . ../../core
    PRIV_REQUIRES bt nvs_flash esp_http_client esp-tls mbedtls lwip esp_netif esp_adc esp_partition
                  esp_driver_uart esp_driver_gpio esp_driver_i2c esp_driver_usb_serial_jtag esp_timer app_update)
target_compile_options(${COMPONENT_LIB} PRIVATE -Wall -Wextra -Werror)
