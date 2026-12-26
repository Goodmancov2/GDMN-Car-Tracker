"""Footprints KiCad 7 lacks. Pad positions: LENA from the datasheet dimensions table (cross-checked with KiCad's own),
Ra-01SH and TPS63020 DSJ from their datasheet drawings, SIM8060 from KiCad's current library."""
import os
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../board/tracker.pretty"); os.makedirs(D, exist_ok=True)
def pad(n, x, y, w, h, extra=""):
    return f'  (pad "{n}" smd rect (at {x:.3f} {y:.3f}) (size {w} {h}) (layers "F.Cu" "F.Paste" "F.Mask"){extra})\n'
def rect(layer, x0, y0, x1, y1, w):
    return f'  (fp_rect (start {x0} {y0}) (end {x1} {y1}) (stroke (width {w}) (type solid)) (fill none) (layer "{layer}"))\n'
def write(name, pads, body, court, descr, p1):
    x0, y0, x1, y1 = body
    s = f'(footprint "{name}" (version 20221018) (generator tracker) (layer "F.Cu")\n  (descr "{descr}")\n  (attr smd)\n'
    s += f'  (fp_text reference "REF**" (at 0 {court[1]-1}) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))\n'
    s += f'  (fp_text value "{name}" (at 0 {court[3]+1}) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))\n'
    s += rect("F.Fab", x0, y0, x1, y1, 0.1) + rect("F.CrtYd", *court, 0.05)
    s += f'  (fp_circle (center {p1[0]} {p1[1]}) (end {p1[0]+0.15} {p1[1]}) (stroke (width 0.3) (type solid)) (fill none) (layer "F.SilkS"))\n'
    open(f"{D}/{name}.kicad_mod", "w").write(s + "".join(pads) + ")\n")
# LENA-R8: 27 x 30 body, 1.1 pitch
q = [pad(i + 1, -6.95, -11 + 1.1 * i, 1.5, .8) for i in range(21)] + [pad(22 + i, -5.5 + 1.1 * i, 11.95, .8, 1.5) for i in range(11)]
q += [pad(33 + i, 6.95, 11 - 1.1 * i, 1.5, .8) for i in range(21)] + [pad(54 + i, 5.5 - 1.1 * i, -11.95, .8, 1.5) for i in range(11)]
n = 65
six = [-5.25, -3.15, -1.05, 1.05, 3.15, 5.25]
for y, xs in ((-10.25, six), (-8.45, six), (-6.65, (-5.25, 5.25)), (-3.05, (-5.25, 5.25)), (3.05, (-5.25, 5.25)), (6.65, (-5.25, 5.25)), (8.45, six), (10.25, six)):
    for x in xs: q.append(pad(n, x, y, 1.1, 1.1)); n += 1
q += [pad(97, -1.05, -6.65, 1.1, 1.1), pad(98, 1.05, -6.65, 1.1, 1.1), pad(99, -1.05, 6.65, 1.1, 1.1), pad(100, 1.05, 6.65, 1.1, 1.1)]
write("ublox_LENA-R8", q, (-13.5, -15, 13.5, 15), (-13.6, -15.1, 13.6, 15.1), "u-blox LENA-R8, 27x30mm", (-9, -11))
X = (13.8284 + 1.5358) / 2
q = [pad(i + 1, -X, -7 + 2 * i, 1.536, 1) for i in range(8)] + [pad(9 + i, X, 7 - 2 * i, 1.536, 1) for i in range(8)]
write("AiThinker_Ra-01SH", q, (-8.03, -8.5, 8.03, 8.5), (-8.7, -8.75, 8.7, 8.75), "Ai-Thinker Ra-01SH, 16x17mm", (-9, -8))
q = [pad(i + 1, -1.425, -1.5 + .5 * i, .8, .28) for i in range(7)] + [pad(8 + i, 1.425, 1.5 - .5 * i, .8, .28) for i in range(7)]
q += [pad(15, 0, 0, 1.58, 2.85)]
q += [f'  (pad "15" thru_hole circle (at {x} {y}) (size 0.5 0.5) (drill 0.2) (layers "*.Cu"))\n' for x in (-.5, .5) for y in (-1, 0, 1)]
write("TI_DSJ_VSON-14_3x4mm", q, (-1.5, -2, 1.5, 2), (-2.05, -2.25, 2.05, 2.25), "TI DSJ VSON-14 3x4mm 0.5mm pitch", (-2.1, -2.2))
q = [pad(k, x, -6.8, .9, 1.2) for k, x in (("1", -3.17), ("2", -.63), ("3", 1.91), ("5", -1.9), ("6", .64), ("7", 3.18))]
q += [pad("SH", x, y, 1.3, 1.8) for x in (-6.15, 6.15) for y in (-2.7, 6.1)]
write("GCT_SIM8060", q, (-6.6, -7.2, 6.6, 7.2), (-7.05, -7.65, 7.05, 7.45), "GCT SIM8060 hinged nano SIM", (-4.5, -7.4))
