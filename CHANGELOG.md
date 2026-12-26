# Changelog

## Unreleased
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
