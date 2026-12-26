# Dev board build

Same tracker, made from ready-made boards. Plan only: nothing here has been bought, wired or tested.

```
Ignition fuse -> 1A in-line fuse -> 12V to 5V converter -> 45C thermal switch -> LILYGO VBUS and GND
LILYGO VBAT and GND -> XIAO BAT pads        LILYGO <-> XIAO: two serial wires and one wake wire
```

## Who does what
| Board | Job |
|---|---|
| LILYGO T-SIM7670G S3 Standard (H802) | ESP32-S3, 4G, WiFi, GPS, battery and charger. Sleeps unless driving, moved, or a daily report is due |
| XIAO nRF52840 with Wio-SX1262 kit | Always on. Find My beacon, and sends reports over LoRaWAN when 4G and WiFi fail |
| LIS3DH motion sensor | Wakes the ESP32 when the parked car moves |

## Parts
| Part | About |
|---|---|
| LILYGO T-SIM7670G S3 **Standard**, with 4G antenna and active GPS antenna | $39 to 55 |
| XIAO nRF52840 and Wio-SX1262 kit, for your region (868 or 915MHz), with antenna | $16 |
| LIS3DH breakout, 3.3V, address 0x18 or 0x19 | $5, estimate |
| 12V to 5V 3A car hardwire kit | $9 to 13 |
| KSD9700 thermal switch, 45C, normally **closed**, 5A | $4 |
| Name-brand 18650 Li-ion cell, 3000mAh or more, 4.2V type | $8, estimate |
| 1A in-line fuse and holder, 0.5mm2 wire, 1k resistors, printed box, foam | $15, estimate |
| **Total** | **about $95 to 115** |

Plus a data SIM. The modem is 4G only, with no 2G or 3G fallback. Bands: 1/2/3/4/5/7/8/12/13/18/19/20/25/26/28/66 and 34/38/39/40/41.

## Wiring
| From | To | Note |
|---|---|---|
| XIAO D6 (TX) | LILYGO GPIO16 | 1k in series |
| XIAO D7 (RX) | LILYGO GPIO15 | 1k in series |
| XIAO D0 | LILYGO GPIO14 | wake, 1k in series |
| LIS3DH SDA, SCL | LILYGO GPIO3, GPIO2 | the QWIIC socket |
| LIS3DH INT1 | LILYGO GPIO9 | wakes from sleep |
| LILYGO VBAT, GND | XIAO BAT+, BAT- | leave the XIAO's 5V pin empty, so only one charger is connected |

- GPIO9, 14, 15 and 16 are camera pins. They are free as long as no camera is fitted.
- In this kit LoRa uses XIAO D1 to D5 and D8 to D10. D0, D6 and D7 are the only pins left.
- GPS stays dead until the modem gets `AT+CGDRT=1,1` and `AT+CGSETV=1,1`.
- The ESP32 knows the ignition is on from the 5V input, read through a divider on a free ADC pin.

## Power
- **Feed it from an ignition fuse only.** Parked, it then takes nothing from the car, and the 18650 does all the work. If the hardwire kit has
  separate permanent and ignition wires, join both to the ignition feed.
- Parked estimate: 0.15mA for the LILYGO (its maker's figure), 0.05mA for the beacon and one report a day comes to about 0.3Ah a month.
  A 3Ah cell covers that with room to spare. Measure it before trusting it.
- Live tracking in an alert would last roughly a day on the cell, then slow down.
- Charging is up to 0.5A, so an hour of driving replaces about a month of parking.

## Battery safety
- LILYGO says **no LiFePO4** on this board. Li-ion copes worse with heat, so the box must stay shaded, low in the cabin and out of the dashboard.
- Tape the thermal switch to the cell. It cuts the 5V when hot, and the tracker carries on from the cell. These switches vary by about 5C.
- Nothing here stops charging below 0C. Fit a 0C cut-off or accept the risk only where the cabin never freezes.
- Fuse within 150mm of the tap. Pull the car fuse first. Have someone qualified check the wiring before it is fitted.

## Order of work
1. **Bench, 4G and GPS:** LILYGO on USB. Get a fix outdoors and one signed report on the server.
2. **Find My:** beacon on the XIAO, and see whether the VPS can log in and fetch a location. This is the riskiest part, so do it early.
3. **LoRa:** register with The Things Network and get one report through the webhook. Check coverage first.
4. **Join them:** serial link, then 4G off to prove the switch to LoRa.
5. **Sleep:** motion wake, then a week on the cell with a current meter. Pass is 0.3mA or less on average.
6. **Car:** a week in the car on ignition power, then hide it.

## What carries over
The server, web page, packet format and modes in `core/` stay as they are. Set `car_power` to follow ignition, so the borrowing logic never runs.
New work is the firmware for both boards and a smaller case.
