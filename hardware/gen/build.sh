#!/bin/sh
# Rebuilds everything in hardware/ from design.py. Needs KiCad 7 with its Python module, Java and freerouting 1.9.0.
# Usage: ./build.sh path/to/freerouting-1.9.0.jar
set -e
cd "$(dirname "$0")"; jar=$(realpath "$1"); T=$(mktemp -d); B=../board
python3 check_values.py; python3 schematic.py; python3 bom.py
(cd $B && kicad-cli sch export netlist --format kicadsexpr -o "$T/n.net" tracker.kicad_sch && kicad-cli sch export pdf -o tracker_schematic.pdf tracker.kicad_sch)
python3 check_netlist.py "$T/n.net"
python3 board.py "$T/placed.kicad_pcb"
python3 vias.py "$T/placed.kicad_pcb" "$T/fan.kicad_pcb"
python3 export_dsn.py "$T/fan.kicad_pcb" "$T/t.dsn"
java -jar "$jar" -de "$T/t.dsn" -do "$T/t.ses" -mp 25 -oit 20 -da        # needs a display, or xvfb-run
python3 finish.py "$T/fan.kicad_pcb" "$T/t.ses" "$T/r.kicad_pcb" "$T/drc.txt"
cp "$T/r.kicad_pcb" $B/tracker.kicad_pcb; cp "$T/r.kicad_pro" $B/tracker.kicad_pro; ./fab.sh
python3 check_board.py
echo "Rule check report: $T/drc.txt"
