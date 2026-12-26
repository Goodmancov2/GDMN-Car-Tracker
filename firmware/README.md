# Firmware

For the LILYGO T-SIM7670G-S3 **Standard** only. It compiles and its decisions pass tests on a PC. It has not run on a real board yet.

| Works in code | Not written yet |
|---|---|
| Find My beacon, one key a day | LoRa |
| GPS, 4G reports, signed replies | WiFi reports |
| Sleep, motion alerts, lost mode | Updates over the air |

## Put it on the board
1. Fit both antennas and a SIM with its PIN lock off. Plug USB into the port marked **ESP-USB**.
2. Open https://espressif.github.io/esptool-js/ in Chrome or Edge and connect. If it will not connect, hold BOOT while you press reset.
3. Flash `car-tracker-full` at address `0x0`. Later updates: flash `car-tracker-app` at `0x20000`, which keeps the settings.
4. Open the console on that page, or any serial terminal, and press reset. Press Enter within 20 seconds to get the settings.

```
set url https://tracker.example.com
set key <DEVICE_KEY from the server>
set apn <your SIM's APN>
gps
go
```

After `go` it reports once, then sleeps, and USB disappears while it is asleep. Press reset to get back to the settings.
Without the ignition wire it always thinks it is parked, so it checks in hourly.

## Find My keys
1. At home: `pip install cryptography`, then `python3 firmware/tools/make_keys.py`.
2. Flash `fmkeys.bin` at `0x12000`.
3. Back up `find-my-private.json` and keep it off the VPS. Anyone with it can read the car's Find My locations.

A new key each day is what an AirTag away from its owner does, so people's stalking alerts still work.

## Good to know
- The device key is readable by anyone who takes the board and reads its flash. If the tracker is stolen, change `DEVICE_KEY`.
- The default 800 keys last over two years, then start again.

## Build it
Needs ESP-IDF 5.4: `idf.py -C firmware build`. Settings are typed in over USB, so no secrets are ever in the build.
