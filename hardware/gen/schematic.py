"""Writes the KiCad 7 schematic (one root, one sheet per block). Pins are joined by global labels."""
import os, uuid, collections
from design import P, nets
N = nets(); OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../board")
U = lambda *a: str(uuid.uuid5(uuid.NAMESPACE_URL, "car-tracker/" + "/".join(map(str, a))))
esc = lambda s: str(s).replace('"', "'")
g = lambda v: round(v * 1.27, 4)
def kind(p):
    r = p["ref"].rstrip("0123456789")
    return {"R": "R", "C": "C", "L": "L", "F": "F", "Y": "Y", "TH": "R", "TP": "TP"}.get(r, "D" if r == "D" and len(p["pins"]) == 2 else "IC")
def geometry(p):
    """pin -> (x, y, side) in 1.27mm units, y down. Two-pin parts are horizontal."""
    k, pins = kind(p), list(p["pins"])
    if k == "TP": return {pins[0]: (-2, 0, "L")}, (0, 0)
    if k != "IC": return {pins[0]: (-3, 0, "L"), pins[1]: (3, 0, "R")}, (0, 0)
    groups = collections.OrderedDict()          # stack GND pins on one symbol position to keep big modules readable
    left, right = pins[: (len(pins) + 1) // 2], pins[(len(pins) + 1) // 2:]
    if len(pins) > 40:                           # modules: signals only drawn individually, grounds/unused listed at the end
        sig = [q for q in pins if p["pins"][q] and p["pins"][q] != "GND"]; rest = [q for q in pins if q not in sig]
        o = sig + rest; left, right = o[: (len(o) + 1) // 2], o[(len(o) + 1) // 2:]
    w = max(8, (max(len(p["names"].get(q, q)) for q in left) + max([len(p["names"].get(q, q)) for q in right] or [0])) // 2 * 2 // 2 + 6)
    h = max(len(left), len(right)); pos = {}
    for side, col in (("L", left), ("R", right)):
        for i, q in enumerate(col): pos[q] = ((-w - 2 if side == "L" else w + 2), i * 2 - (h - 1) // 1, side)
    return pos, (w, h)
def lib_symbol(p):
    pos, (w, h) = geometry(p); k = kind(p); n = "tracker:" + p["ref"]
    ln = lambda *q: "(polyline (pts " + " ".join(f"(xy {g(a)} {g(b)})" for a, b in q) + ") (stroke (width 0.2) (type default)) (fill (type none)))"
    art = {"R": f"(rectangle (start {g(-2)} {g(.6)}) (end {g(2)} {g(-.6)}) (stroke (width 0.2) (type default)) (fill (type none)))",
           "F": f"(rectangle (start {g(-2)} {g(.6)}) (end {g(2)} {g(-.6)}) (stroke (width 0.2) (type default)) (fill (type none)))" + ln((-2, 0), (2, 0)),
           "C": ln((-.4, 1.2), (-.4, -1.2)) + ln((.4, 1.2), (.4, -1.2)) + ln((-2, 0), (-.4, 0)) + ln((.4, 0), (2, 0)),
           "L": ln((-2, 0), (-1.5, .8), (-1, 0), (-.5, .8), (0, 0), (.5, .8), (1, 0), (1.5, .8), (2, 0)),
           "D": ln((-1, 1), (-1, -1)) + ln((-1, 0), (1, 1), (1, -1), (-1, 0)) + ln((-2, 0), (-1, 0)) + ln((1, 0), (2, 0)),
           "Y": ln((-1, 1), (-1, -1)) + ln((1, 1), (1, -1)) + ln((-2, 0), (-1, 0)) + ln((1, 0), (2, 0)) + f"(rectangle (start {g(-.6)} {g(1)}) (end {g(.6)} {g(-1)}) (stroke (width 0.2) (type default)) (fill (type none)))",
           "TP": f"(circle (center 0 0) (radius {g(.6)}) (stroke (width 0.2) (type default)) (fill (type none)))"}.get(k) or \
          f"(rectangle (start {g(-w)} {g(h+.6)}) (end {g(w)} {g(-h-.6)}) (stroke (width 0.25) (type default)) (fill (type background)))"
    s = f'(symbol "{n}" (pin_names (offset 0.5){"" if k=="IC" else " hide"}) {"" if k=="IC" else "(pin_numbers hide)"} (in_bom yes) (on_board yes)\n'
    for i, (a, b) in enumerate((("Reference", p["ref"].rstrip("0123456789")), ("Value", p["value"]), ("Footprint", p["fp"]), ("Datasheet", ""))):
        s += f' (property "{a}" "{esc(b)}" (at 0 0 0) (effects (font (size 1.27 1.27)){"" if i<2 else " hide"}))\n'
    s += f' (symbol "{p["ref"]}_0_1" {art})\n (symbol "{p["ref"]}_1_1"\n'
    for q, (x, y, side) in pos.items():
        L = 1 if k != "IC" else 2
        s += f'  (pin passive line (at {g(x)} {g(-y)} {0 if side=="L" else 180}) (length {g(L)}) (name "{esc(p["names"].get(q, q))}" (effects (font (size 1 1)))) (number "{q}" (effects (font (size 0.9 0.9)))))\n'
    return s + " ))\n"
ROOT = U("root"); sheets = list(dict.fromkeys(p["sheet"] for p in P))
def sheet_file(name): return "sheet_" + name.split()[0] + ".kicad_sch"
def make_sheet(name, idx):
    parts = [p for p in P if p["sheet"] == name]; SU = U("sheet", name); W, H = 320, 150
    big = sorted([p for p in parts if kind(p) == "IC"], key=lambda p: -geometry(p)[1][1]); small = [p for p in parts if kind(p) != "IC"]
    body, x, y, rowh = [], 25.4, 27.94, 0; placed = []
    lab = lambda p: 3 + 1.05 * max([len(n) for n in p["pins"].values() if n] or [1])
    snap = lambda v: round(v / 1.27) * 1.27
    for p in big + small:
        pos, (w, h) = geometry(p); k = kind(p)
        hw = g((w + 2) if k == "IC" else 3) + lab(p) + 3; hh = g(h if k == "IC" else 0) + (6 if k == "IC" else 5)
        if x + 2 * hw > W - 20: x = 25.4; y += rowh + 1; rowh = 0
        placed.append((p, snap(x + hw), snap(y + hh))); x += 2 * hw; rowh = max(rowh, 2 * hh)
    H = max(H, y + rowh + 48)
    s = f'(kicad_sch (version 20230121) (generator tracker)\n (uuid {U("file", name)})\n (paper "User" {W} {round(H)})\n (title_block (title "Car tracker: {name[2:]}") (rev "A") (comment 1 "Rev A - prototype, review before ordering"))\n (lib_symbols\n'
    s += "".join(lib_symbol(p) for p in parts) + ' )\n'
    for p, cx, cy in placed:
        pos, (w, h) = geometry(p); k = kind(p); dy = g(h) + 2.4 if k == "IC" else 2.6
        for q, (px, py, side) in pos.items():
            X, Y, net = round(cx + g(px), 4), round(cy + g(py), 4), p["pins"][q]
            if net: body.append(f'(global_label "{net}" (shape passive) (at {X} {Y} {180 if side=="L" else 0}) (effects (font (size 1 1)) (justify {"right" if side=="L" else "left"})) (uuid {U(p["ref"], q, "l")}))')
            else: body.append(f'(no_connect (at {X} {Y}) (uuid {U(p["ref"], q, "n")}))')
        t = f'(symbol (lib_id "tracker:{p["ref"]}") (at {round(cx,4)} {round(cy,4)} 0) (unit 1) (in_bom yes) (on_board yes) (dnp {"yes" if p["dnp"] else "no"}) (uuid {U(p["ref"])})\n'
        for a, b, yy, hide in (("Reference", p["ref"], cy - dy, 0), ("Value", p["value"], cy + dy, 0), ("Footprint", p["fp"], cy, 1), ("Datasheet", "", cy, 1), ("MPN", p["mpn"], cy, 1), ("Note", p["note"], cy, 1)):
            t += f'  (property "{a}" "{esc(b)}" (at {round(cx,3)} {round(yy,3)} 0) (effects (font (size 1.1 1.1)){" hide" if hide else ""}))\n'
        t += "".join(f'  (pin "{q}" (uuid {U(p["ref"], q)}))\n' for q in p["pins"])
        body.append(t + f'  (instances (project "tracker" (path "/{ROOT}/{SU}" (reference "{p["ref"]}") (unit 1)))))')
    notes = [f'{p["ref"]}: {p["note"]}' for p in parts if p["note"]]
    for i, n in enumerate(notes): body.append(f'(text "{esc(n)}" (at 25.4 {round(H-12-4*(len(notes)-i),2)} 0) (effects (font (size 1.8 1.8)) (justify left)) (uuid {U(name, "t", i)}))')
    open(f"{OUT}/{sheet_file(name)}", "w").write(s + "\n".join(body) + "\n)\n")
for i, n in enumerate(sheets): make_sheet(n, i)
s = f'(kicad_sch (version 20230121) (generator tracker)\n (uuid {ROOT})\n (paper "A4")\n (title_block (title "Car tracker") (rev "A") (comment 1 "Rev A - prototype, review before ordering"))\n (lib_symbols)\n'
for i, n in enumerate(sheets):
    x, y = 30 + (i % 3) * 80, 35 + (i // 3) * 45
    s += f'''(sheet (at {x} {y}) (size 60 25) (stroke (width 0.2) (type solid)) (fill (color 0 0 0 0.0)) (uuid {U("sheet", n)})
 (property "Sheetname" "{n}" (at {x} {y-1} 0) (effects (font (size 1.8 1.8)) (justify left bottom)))
 (property "Sheetfile" "{sheet_file(n)}" (at {x} {y+26} 0) (effects (font (size 1.2 1.2)) (justify left top)))
 (instances (project "tracker" (path "/{ROOT}" (page "{i+2}")))))\n'''
s += f'(text "All sheets are joined by the net names on the labels.\\nBoard and BOM come from gen/design.py, the same source as these sheets." (at 30 175 0) (effects (font (size 2 2)) (justify left)) (uuid {U("rt")}))\n(sheet_instances (path "/" (page "1")))\n)\n'
open(f"{OUT}/tracker.kicad_sch", "w").write(s)
