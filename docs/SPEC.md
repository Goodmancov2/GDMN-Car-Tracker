# Car tracker spec

Status: Rev A hardware designed, nothing built. Power, life and cost figures are estimates until measured.

## Shape
| Part | Job |
|---|---|
| nRF52840 module, always on | Motion, tamper, Find My beacon, wake-ups, power control |
| ESP32-S3 module, normally off | 4G, WiFi, GPS, LoRaWAN, signing, updates |
| VPS | Receives reports, stores history, web interface, Find My fetching |
| Home Assistant | Polls the VPS. Nothing at home is exposed |

## Links, in order
1. **WiFi:** home now, a car LAN later.
2. **4G:** Cat-1, no 2G-only parts. Its own SIM, whatever else is fitted.
3. **LoRaWAN:** SX1262, EU868, when 4G fails.
4. **Find My:** a separate beacon, always on. Rotate keys at AirTag-style timing; do not defeat stalking alerts.
   The seed stays at home and reports are decrypted there.

One report is 24 bytes. LoRaWAN airtime including its 13-byte header, against 30s a day on The Things Network:

| Spreading factor | Airtime | Reports a day |
|---|---|---|
| SF7 | 0.08s | 365 |
| SF9 | 0.27s | 112 |
| SF10 | 0.49s | 60 |
| SF12 | 1.97s | 15 |

The 1% legal duty cycle also applies.

## Joining a LAN later
WiFi is already a link, so no board change is needed. Every link sends the same report to the same server.
- Store several WiFi networks in the tracker: home, then the car router.
- 4G stays fitted and takes over when the router is off or unplugged.
- WiFi is on only while the ESP32 is awake, so joining a LAN does not change parked power.
- Firmware will add a small local page for setup, reachable only on a saved network and with its own password.
- Bring UART or SPI and one spare supply to a header, in case wired Ethernet or CAN is wanted later.

## Power
- One 32700 LiFePO4 cell (about 19Wh). Target 1-2mW average parked, 6+ months.
- Charge only from the car feed, above 0C and below 45C.
- Ignition off: car feed disconnected. Borrow from the car only when the cell is below 20% and the car is at 12.6V or
  more. Firmware stops at 12.4V, or when the cell reaches 30%.
- The board also cuts the car feed itself near 12.3V (11.8V at worst with part tolerances), so a firmware crash cannot
  keep draining the car. It can start again above about 12.5V.

| Mode | Reports |
|---|---|
| Driving | 15s |
| Parked | hourly |
| Parked, low cell | every 6 hours |
| Alert | 30s, then 5 minutes below 50%, 30 minutes below 20% |

| Lost, moving or ignition on | 5s, then 30s below 50%, hourly below 20% on the cell |
| Lost, still | 5 minutes, then 15 minutes below 50%, hourly below 20% |

Lost mode is switched on and off by the owner in the web page or Home Assistant, and nothing on the car can end it. The tracker
learns of it in the signed reply to its next report, so a parked car can take up to an hour, or six on a low cell. LoRaWAN reports
do not carry it yet.

Alert starts on 60s of motion or 150m of movement with the ignition off, on tamper, or on loss of car power. Only the
owner clears it. Disconnecting the car battery for servicing will therefore raise an alert.

## Hardware
Designed as Rev A in `hardware/`: circuit, 100 x 55mm four-layer board, parts list and printed case.
See `hardware/README.md` for what is checked and what is not.

## Antennas
4G, GPS and LoRa each have a U.FL socket, so any of them can be internal or external. Start internal. Move GPS outside the
box first if its fix is poor where the box is hidden. WiFi and the Find My beacon use antennas on the board, so they
survive a cut cable.

## Build order
1. Server, web interface, packet and power logic: done, tested on a PC.
2. Find My account test on the VPS.
3. Dev boards: 4G, GPS, LoRaWAN, beacon. Measure each.
4. Power prototype.
5. Board Rev A reviewed and ordered, bench tests, board v2, fit to the car from a permanent and an ignition-switched fuse. No CAN connection.
