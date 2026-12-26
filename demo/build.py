#!/usr/bin/env python3
"""Make a copy of the web app that runs with no server: python3 demo/build.py OUT_FOLDER (needs Pillow)"""
import io, json, math, pathlib, shutil, sys, time, urllib.request
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
out = pathlib.Path(sys.argv[1])
shutil.copytree(ROOT / "web", out, dirs_exist_ok=True)
shutil.copy(ROOT / "demo/demo.css", out)

page = (ROOT / "web/index.html").read_text()
for old, new in (
    ("<title>Car tracker</title>", '<title>Car tracker</title>\n<meta name="claude:search" content="Demo of a car tracker web app with made-up drives. A dark '
     'map shows the car, with its status, battery, past drives and a timeline to play them back. Switch between parked, driving and stolen, or mark the car as lost.">'),
    ('<link rel="stylesheet" href="style.css">', '<link rel="stylesheet" href="style.css">\n<link rel="stylesheet" href="demo.css">'),
    ('<script src="app.js">', '<script src="demo.js"></script>\n<script src="app.js">')):
    assert page.count(old) == 1, old
    page = page.replace(old, new)
(out / "index.html").write_text(page)


def tile(lat, lon, z):
    r = math.radians(lat)
    return int((lon + 180) / 360 * 2**z), int((1 - math.asinh(math.tan(r)) / math.pi) / 2 * 2**z)


# A small area only: OpenStreetMap does not allow bulk downloads.
AREA = {13: (51.455, 51.58, -.21, 0), 14: (51.475, 51.56, -.17, -.03), 15: (51.488, 51.549, -.147, -.057)}
corners = {}
for z, (south, north, west, east) in AREA.items():
    (x0, y0), (x1, y1) = tile(north, west, z), tile(south, east, z)
    corners[z] = x0, y0
    if (out / f"map-{z}.png").exists():
        continue
    sheet = Image.new("RGB", ((x1 - x0 + 1) * 256, (y1 - y0 + 1) * 256))
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            req = urllib.request.Request(f"https://tile.openstreetmap.org/{z}/{x}/{y}.png", headers={"User-Agent": "car-tracker-demo/0.4"})
            with urllib.request.urlopen(req, timeout=20) as r:
                sheet.paste(Image.open(io.BytesIO(r.read())).convert("RGB"), ((x - x0) * 256, (y - y0) * 256))
            time.sleep(.05)
    sheet.quantize(64).save(out / f"map-{z}.png", optimize=True)
(out / "demo.js").write_text(f"'use strict';\nconst CORNERS = {json.dumps(corners)};\n" + (ROOT / "demo/demo.js").read_text())
print(f"Done. Open {out / 'index.html'} through a web server.")
