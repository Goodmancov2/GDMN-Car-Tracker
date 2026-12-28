# Changelog

## Unreleased
- Added a licence: free for non-commercial use only (PolyForm Noncommercial 1.0.0).
- Added a demo of the web app with made-up drives that needs no server, and screenshots in the README.
- The timeline shows the tracker's battery when the car battery is not wired.

## 0.4.0
- **Lost mode:** a button in the web page and a Home Assistant switch. The tracker then reports every 5 seconds while moving and every 5 minutes while still, and slows down as its battery drops.
- First firmware for the LILYGO T-SIM7670G-S3 Standard: Find My beacon, GPS, 4G, sleep, motion alerts and lost mode. Compiles, but has not run on a real board.
- Parked check-ins are now hourly instead of daily, so lost mode starts within about an hour.
- The tracker battery shows a percentage. The car battery says "No reading" when it is not wired.
- The firmware's decisions are tested on a PC against a pretend car.
- Plan for a cheaper build from ready-made boards: `docs/DEV_BOARD_BUILD.md`.

## 0.3.0
- Tracker hardware, Rev A: circuit, four-layer board, parts list, pin map and printed case. Not built, and needs a review before ordering.
- Car battery cut-off in the board itself, at about 12.3V. The firmware now lets go earlier, at 12.4V.
- Case has push-out discs for external 4G, GPS and LoRa antennas.
- Hardware scripts regenerate the drawing, board and parts list from one file.

## 0.2.0
- New look: flat, square and dark, with the status as the loudest thing on screen.
- Timeline with status, signal and car battery lanes. Drag it, or press play, to replay the route.
- List of drives with times and distance.
- Copy location button. Clear alert now asks for a second tap and shows when it is pending.
- Batteries say whether they are healthy. The map follows the car until you move it.
- Simulator sends a full day, including LoRaWAN reports.

## 0.1.0
- Web interface for phone and desktop: live map, route by link, alerts, batteries, contact timeline.
- VPS server: signed 4G and WiFi reports, LoRaWAN webhook, duplicate and GPS-jump checks, silence detection.
- Tracker logic in C: packet format, driving, parked and alert modes, battery protection, link choice.
- Home Assistant package, simulator, deployment files and hardware spec.
