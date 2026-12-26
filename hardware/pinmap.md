# Pin map

Generated from `gen/design.py`. Net names match the schematic labels.

## nRF52840 (always on)

| Pin | Net | Module pad |
|---|---|---|
| P1.10 | CAR_EN | 3 |
| P1.11 | TAMPER | 4 |
| P1.13 | IGN_SNS | 6 |
| P1.15 | NTC_DRV | 8 |
| P0.29 | VCAR_ADC | 10 |
| P0.31 | VBAT_ADC | 12 |
| P0.30 | NTC_ADC | 14 |
| P0.27 | CHG_EN | 16 |
| P0.00 | XL1 | 17 |
| P0.01 | XL2 | 18 |
| P0.04 | CHG_ACT_N | 20 |
| P0.06 | CHG_DONE_N | 22 |
| P0.07 | ACC_INT | 23 |
| P0.08 | ACC_SDA | 24 |
| P1.09 | ACC_SCL | 26 |
| P0.13 | PG_N | 37 |
| P0.15 | SYS_EN | 39 |
| P0.18 | NRF_RST | 40 |
| P0.17 | N2E | 41 |
| P0.20 | E2N_N | 44 |
| P0.22 | WAKE | 46 |
| P0.24 | ALIVE_N | 48 |
| SWDIO | SWDIO | 51 |
| SWDCLK | SWDCLK | 53 |

## ESP32-S3 (normally off)

| Pin | Net | Module pad |
|---|---|---|
| EN | ESP_RST | 3 |
| IO4 | LORA_NSS | 4 |
| IO5 | LORA_SCK | 5 |
| IO6 | LORA_MOSI | 6 |
| IO7 | LORA_MISO | 7 |
| IO15 | LORA_RST | 8 |
| IO16 | LORA_BUSY | 9 |
| IO17 | LORA_DIO1 | 10 |
| IO18 | LORA_EN | 11 |
| IO19 | USB_DM | 13 |
| IO20 | USB_DP | 14 |
| IO9 | MDM_EN | 17 |
| IO10 | MDM_PWR | 18 |
| IO11 | MDM_RST | 19 |
| IO12 | MDM_TX33 | 20 |
| IO13 | MDM_RX33 | 21 |
| IO14 | MDM_RTS33 | 22 |
| IO21 | MDM_CTS33 | 23 |
| IO47 | N2E_E | 24 |
| IO48 | E2N | 25 |
| IO0 | ESP_BOOT | 27 |
| IO38 | GNSS_EN | 31 |
| IO39 | GNSS_TX | 32 |
| IO40 | GNSS_RX | 33 |
| IO41 | GNSS_PPS | 34 |
| IO42 | WAKE_E | 35 |
| RXD0 | DBG_RX | 36 |
| TXD0 | DBG_TX | 37 |
| IO2 | ALIVE | 38 |
| IO1 | EXT_CS | 39 |
