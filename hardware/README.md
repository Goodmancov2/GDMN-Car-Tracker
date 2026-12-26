# Tracker hardware, Rev A

**Don't order this board yet.** It is a paper design. Nothing has been built, and someone qualified in electronics, batteries and
automotive wiring should review it first.

| | |
|---|---|
| Board | 100 x 55 x 1.6mm, 4 layers, 177 parts on both sides |
| Always on | nRF52840 module: Find My beacon, motion, tamper, battery watch, switches everything else |
| Normally off | ESP32-S3 (WiFi), 4G modem, LoRa radio, GPS |
| Power | 12V car feed, or a 32700 LiFePO4 cell (3.2V, 6Ah) with its own protection board |
| Case | 110 x 112 x 40mm printed box in `case/` |

## Files
- `board/tracker.kicad_pcb`, `.kicad_sch`: board and drawing, for KiCad 7 or later. `tracker_schematic.pdf` opens anywhere.
- `board/fab/`: Gerber, drill and placement files, for a reviewer to look at.
- `bom.csv`: parts list. `COST.md`: rough prices. `pinmap.md`: every microcontroller pin, for the firmware.
- `case/`: STEP and STL for the base, lid and USB cover. The STEP assembly uses simple blocks for the electronics.
- `gen/`: scripts that make all of the above. `gen/design.py` holds the whole circuit, so change that first.

## What has been checked
- The drawing and the board both match `gen/design.py`: 604 pins, 122 nets, no differences.
- KiCad's rule check: nothing unconnected, no spacing or short-circuit errors. It still lists 25 label overlaps on the silkscreen, and 181 notes
  that this machine has no library table.
- `gen/check_values.py`: supply voltages, battery cut-off, charge limits and parked current, from data sheet figures. The parked current is an estimate.
- Case: no clashes in the 3D model. Nothing printed.

![Front](board/front.png)

## Antennas
4G, GPS and LoRa have U.FL sockets. Start with internal ones. The case has three thin discs that push out from the inside for
SMA sockets: from the cell side, GPS, 4G, LoRa. The GPS socket supplies 3.3V for an active antenna.

## Wiring to the car
- Permanent 12V, ignition 12V and ground. **Each live wire needs a 1A in-line fuse within 150mm of where it is tapped.** The fuse on the
  board does not protect the lead, and the ignition wire has no fuse on the board.
- Mount it in shade, low in the cabin, away from airbags, pedals and heater ducts. Never on the dashboard or parcel shelf.
- Pad the cell at both ends so it cannot slide, and tape the thermistor to it. Charging stays off without the thermistor.

## Rules for the firmware
- Keep every pin that goes to an unpowered chip low or floating.
- Refuse to charge if the board temperature sensor (`TH1`) is outside 0 to 45C. The charger may treat a shorted cell sensor as
  "no sensor", so this is the second check.
- LoRa module: switch the antenna with DIO2 and use the crystal, not a TCXO.
- ESP32-S3: IO35 to IO37 belong to its memory.
- Modem serial is 1.8V, through the level shifter.

## Still open
1. **CN3058E charger:** its figures came from excerpts, not the full data sheet. Check battery leakage, the pad underneath and the shorted-sensor case.
2. **Modem:** u-blox's LENA-R8 integration manual was not available, only the data sheet. Check the power and antenna layout against it.
3. **Antenna tracks:** 50 ohm widths and matching parts need the board maker's layer stack and a network analyser.
4. **Footprints drawn from data sheets:** TPS63020 and Ra-01SH. Print them 1:1 and lay the parts on top.
5. **Not checked at all:** heat, radio emissions, load-dump surge tests, real sleep current, vibration.
