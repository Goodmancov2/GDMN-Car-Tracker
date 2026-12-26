# Dev board build

Same tracker, made from ready-made boards. The firmware is in `firmware/`. Nothing here has been wired or tested yet.

```
Ignition fuse -> 2A in-line fuse -> 12V to 5V converter -> 45C thermal switch -> LILYGO VBUS and GND
LILYGO -> SX1262 LoRa module (SPI) and LIS3DH motion sensor (I2C)
```

## Who does what
| Board | Job |
|---|---|
| LILYGO T-SIM7670G S3 Standard (H802) | ESP32-S3, Find My beacon, 4G, WiFi, GPS, battery and charger. Parked, it sleeps and wakes briefly for each beacon |
| SX1262 LoRa module | Sends reports over LoRaWAN when 4G and WiFi fail |
| LIS3DH motion sensor | Wakes the ESP32 when the parked car moves |

## Parts
| Part | About |
|---|---|
| LILYGO T-SIM7670G S3 **Standard**, with 4G antenna and active GPS antenna | $39 to 55 |
| SX1262 module, 3.3V SPI, for your region (868 or 915MHz), with antenna | $10, estimate |
| LIS3DH breakout, 3.3V, address 0x18 or 0x19 | $5, estimate |
| 12V to 5V 3A car hardwire kit | $9 to 13 |
| KSD9700 thermal switch, 45C, normally **closed**, 5A | $4 |
| Name-brand 18650 Li-ion cell, 3000mAh or more, 4.2V type | $8, estimate |
| 2A in-line fuse and holder, 0.5mm2 wire, 10k and 20k resistors, printed box, foam | $15, estimate |
| **Total** | **about $90 to 110** |

Plus a data SIM. The modem is 4G only, with no 2G or 3G fallback. Bands: 1/2/3/4/5/7/8/12/13/18/19/20/25/26/28/66 and 34/38/39/40/41.

### UK sources, December 2026
| Part | Where | Seen at |
|---|---|---|
| T-SIM7670G-S3 Standard | amazon.co.uk/dp/B0GJCGZX3Y or lilygo.cc | $39.45 at LILYGO |
| SX1262 868MHz module for Pico, with antenna | The Pi Hut | 14.40 GBP |
| SparkFun LIS3DH (Qwiic), SEN-29528 | The Pi Hut | 4.80 to 5.60 GBP |
| USB-C hardwire kit with fuse taps | dashcams.co.uk | price not seen |
| KSD9700, 45C, normally closed | ebay.co.uk/itm/402122639921 | about 9.53 GBP |
| Samsung 35E or 30Q | cellsupply.co.uk, nubattery.co.uk | 3.10 to 6.99 GBP |

## Wiring
| From | To | Note |
|---|---|---|
| SX1262 SCK, MISO, MOSI | LILYGO GPIO47, 21, 38 | |
| SX1262 CS, RESET | LILYGO GPIO39, 40 | |
| SX1262 BUSY, DIO1 | LILYGO GPIO16, 15 | |
| LIS3DH SDA, SCL | LILYGO GPIO3, GPIO2 | the QWIIC socket |
| LIS3DH INT1 | LILYGO GPIO14 | wakes from sleep |
| 5V input through 10k, with 20k from GPIO9 to ground | LILYGO GPIO9 | shows the ignition is on |

- These are camera pins, so they are free only with no camera fitted.
- GPS stays dead until the modem gets `AT+CGDRT=1,1` and `AT+CGSETV=1,1`.

## Power
- **Feed it from an ignition fuse only.** Parked, it then takes nothing from the car, and the 18650 does all the work. If the hardwire kit has
  separate permanent and ignition wires, join both to the ignition feed.
- Parked estimate: 0.15mA for the board (its maker's figure), about 0.8mA for a beacon every 10 seconds (0.2s awake at 40mA) and a report
  an hour (about 0.6mAh each) comes to about 1.1Ah a month. A 2.8Ah cell covers that. Without the motion sensor it has to
  run the GPS at every check-in, which could roughly double that. Measure it before trusting it.
- If it measures much higher, beacon less often, or add an nRF52840 board (about $12) just for the beacon.
- Live tracking in an alert would last roughly a day on the cell, then slow down.
- Charging is up to 0.5A, so an hour of driving replaces about two to three weeks of parking.

## Battery safety
- LILYGO says **no LiFePO4** on this board. Li-ion copes worse with heat, so the box must stay shaded, low in the cabin and out of the dashboard.
- Tape the thermal switch to the cell. It cuts the 5V when hot, and the tracker carries on from the cell. These switches vary by about 5C.
- Nothing here stops charging below 0C. Fit a 0C cut-off or accept the risk only where the cabin never freezes.
- Use a 2A fuse: 5V at 2A peaks draws close to 1A from the car, so a 1A fuse could blow in normal use. Fit it within 150mm of the tap. Pull the car fuse first. Have someone qualified check the wiring before it is fitted.

## Order of work
1. **Bench, 4G and GPS:** LILYGO on USB. Get a fix outdoors and one signed report on the server.
2. **Find My:** beacon on the ESP32, and see whether the VPS can log in and fetch a location. This is the riskiest part, so do it early.
3. **LoRa:** register with The Things Network and get one report through the webhook. Check coverage first.
4. **Fallback:** 4G off, to prove the switch to LoRa.
5. **Sleep:** motion wake, then a week on the cell with a current meter. Pass is 1.5mA or less on average.
6. **Car:** a week in the car on ignition power, then hide it.

## What carries over
The server, web page, packet format and modes in `core/` stay as they are. An ignition feed cannot tell "off" from "cut", so there is
no alert for a cut wire, and the car battery voltage is not measured. Still to do: LoRa, WiFi, updates over the air and a smaller case.

To charge from an always-live fuse as well, add a switch the ESP32 controls and separate ignition and car battery sensing. GPIO36 is
kept free for the switch. A plain always-live feed would draw from the car all the time.
