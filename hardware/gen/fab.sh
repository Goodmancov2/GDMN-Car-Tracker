#!/bin/sh
# Exports Gerber, drill, placement and STEP files from the routed board.
set -e
cd "$(dirname "$0")/../board"; rm -rf fab; mkdir fab
kicad-cli pcb export gerbers -o fab/ -l F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts tracker.kicad_pcb
kicad-cli pcb export drill -o fab/ tracker.kicad_pcb
kicad-cli pcb export pos --format csv --units mm --side both -o fab/placement.csv tracker.kicad_pcb
