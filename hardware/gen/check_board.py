"""Checks the finished board against design.py: every pad on the right net, everything joined, rules respected."""
import pcbnew, sys, re, collections, tempfile, os
from design import P
b = pcbnew.LoadBoard(sys.argv[1] if len(sys.argv) > 1 else "../board/tracker.kicad_pcb"); bad = 0; n = 0
want = {(p["ref"], str(k)): v for p in P for k, v in p["pins"].items() if v}
got = collections.defaultdict(set)
for f in b.GetFootprints():
    for q in f.Pads(): got[f.GetReference(), q.GetNumber()].add(q.GetNetname())
for k, v in want.items():
    n += 1
    if got.get(k) != {v}: bad += 1; print("wrong net", k, v, got.get(k))
for k, v in got.items():
    if k not in want and any(x and "unconnected" not in x for x in v): bad += 1; print("extra net", k, v)
b.BuildConnectivity(); open_ = b.GetConnectivity().GetUnconnectedCount(False); r = tempfile.mktemp(); pcbnew.WriteDRCReport(b, r, pcbnew.EDA_UNITS_MILLIMETRES, True)
t = open(r).read(); os.remove(r); c = collections.Counter(re.findall(r"^\[(\w+)\]", t, re.M)); real = {k: v for k, v in c.items() if not k.startswith(("silk", "lib_footprint"))}
w = min(x.GetWidth() for x in b.GetTracks() if x.GetClass() == "PCB_TRACK") / 1e6
rf = {n: min(x.GetWidth() for x in b.GetTracks() if x.GetNetname() == n and x.GetClass() == "PCB_TRACK") / 1e6 for n in {x.GetNetname() for x in b.GetTracks()} if n.startswith("RF_")}
print(n, "pins checked,", bad, "wrong |", open_, "open connections | rule errors:", real or "none", "| cosmetic:", sum(c.values()) - sum(real.values()), "| thinnest track", w, "mm | antenna tracks", rf)
sys.exit(bool(bad or open_ or real))
