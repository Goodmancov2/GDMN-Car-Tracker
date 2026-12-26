"""BOM, pin map and pick-and-place list from design.py."""
import csv, collections, os
from design import P
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
g = collections.OrderedDict()
for p in P:
    if p["ref"].startswith("TP"): continue
    g.setdefault((p["value"], p["fp"], p["mpn"], p["dnp"]), []).append(p["ref"])
with open(f"{H}/bom.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["Qty", "Refs", "Value", "Part", "Footprint", "Fitted"])
    for (v, fp, m, d), r in g.items(): w.writerow([len(r), " ".join(r), v, m, fp.split(":")[1], "no" if d or v == "DNP" else "yes"])
with open(f"{H}/pinmap.md", "w") as f:
    f.write("# Pin map\n\nGenerated from `gen/design.py`. Net names match the schematic labels.\n")
    for r, t in (("U11", "nRF52840 (always on)"), ("U15", "ESP32-S3 (normally off)")):
        p = next(p for p in P if p["ref"] == r); f.write(f"\n## {t}\n\n| Pin | Net | Module pad |\n|---|---|---|\n")
        for k, n in p["pins"].items():
            if n and n not in ("GND", "V3_AON", "V3V3"): f.write(f"| {p['names'][k]} | {n} | {k} |\n")
print(len(g), "BOM lines")
