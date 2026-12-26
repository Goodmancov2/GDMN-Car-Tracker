"""Places every part and writes the unrouted board. Board frame: 100 x 55 mm, KiCad y runs down (case y = 55 - y)."""
import pcbnew, math, sys, os
from design import P, nets
MM = pcbnew.FromMM; V = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y)); HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "fixed" else os.path.join(HERE, "../board/tracker.kicad_pcb"); LIB = "/usr/share/kicad/footprints/"
b = pcbnew.NewBoard(OUT); b.SetCopperLayerCount(4); ds = b.GetDesignSettings()
ds.SetBoardThickness(MM(1.6)); ds.m_TrackMinWidth = MM(.13); ds.m_ViasMinSize = MM(.45); ds.m_MinThroughDrill = MM(.2); ds.m_MinClearance = MM(.127)
ds.m_CopperEdgeClearance = MM(.3); ds.m_HoleClearance = MM(.2); ds.m_HoleToHoleMin = MM(.25)
b.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER); b.SetLayerName(pcbnew.In1_Cu, "GND"); b.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER); b.SetLayerName(pcbnew.In2_Cu, "PWR")
N = {}
for n in nets(): N[n] = pcbnew.NETINFO_ITEM(b, n); b.Add(N[n])
for a, c in (((0, 0), (100, 0)), ((100, 0), (100, 55)), ((100, 55), (0, 55)), ((0, 55), (0, 0))):
    s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(V(*a)); s.SetEnd(V(*c)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(.1)); b.Add(s)
taken, back = [], []                                   # occupied boxes x0,y0,x1,y1 on the front and back
def free(r, gap=0.0, L=None): return all(r[2] + gap <= t[0] or t[2] + gap <= r[0] or r[3] + gap <= t[1] or t[3] + gap <= r[1] for t in (taken if L is None else L))
for i, (x, y) in enumerate(((3.5, 3.5), (96.5, 3.5), (3.5, 51.5), (96.5, 51.5))):
    f = pcbnew.FootprintLoad(LIB + "MountingHole.pretty", "MountingHole_2.7mm_M2.5"); f.SetReference(f"H{i+1}"); f.SetPosition(V(x, y)); f.Reference().SetVisible(False); b.Add(f)
    taken.append((x - 2.9, y - 2.9, x + 2.9, y + 2.9)); back.append(taken[-1])
taken += [(93.8, 8, 100, 43), (46, 0, 58, 4.3)]          # antenna areas: no parts, no copper
back += [(93.8, 8, 100, 43), (46, 0, 58, 4.3)]
def load(p):
    l, n = p["fp"].split(":"); path = os.path.join(HERE, "../board/tracker.pretty") if l == "tracker" else LIB + l + ".pretty"
    f = pcbnew.FootprintLoad(path, n); assert f, p["fp"]
    f.SetReference(p["ref"]); f.SetValue(p["value"]); f.SetFPID(pcbnew.LIB_ID(l, n))
    f.SetPath(pcbnew.KIID_PATH("/" + p["ref"]) if False else f.GetPath())
    for z in list(f.Zones()): f.Remove(z)
    for q in f.Pads():
        n = p["pins"].get(q.GetNumber())
        if n: q.SetNet(N[n])
    f.Reference().SetTextSize(V(.6, .6)); f.Reference().SetTextThickness(MM(.1)); f.Value().SetVisible(False)
    if p["ref"][0] in "RCTD": f.Reference().SetLayer(pcbnew.F_Fab)     # small parts: labels on the assembly drawing, not the board
    if p["ref"] == "U15":                                              # library outline includes a 48mm antenna zone; use the module's own size
        for g in list(f.GraphicalItems()):
            if g.GetLayer() == pcbnew.F_CrtYd: f.Remove(g)
        g = pcbnew.FP_SHAPE(f, pcbnew.SHAPE_T_RECT); g.SetLayer(pcbnew.F_CrtYd); g.SetWidth(MM(.05)); g.SetStart0(V(-9.6, -12.8)); g.SetEnd0(V(9.6, 13.35)); g.SetDrawCoord(); f.Add(g)
    if p["dnp"]: f.SetAttributes(f.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    return f
def box(f, p):
    xs, ys = [], []
    for g in f.GraphicalItems():
        if g.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd) and not isinstance(g, pcbnew.PCB_TEXT if hasattr(pcbnew, "PCB_TEXT") else tuple()):
            r = g.GetBoundingBox(); xs += [r.GetLeft(), r.GetRight()]; ys += [r.GetTop(), r.GetBottom()]
    r = [min(xs) / 1e6 + .025, min(ys) / 1e6 + .025, max(xs) / 1e6 - .025, max(ys) / 1e6 - .025]
    return r
def through(f):                                        # plated and bare holes block the back too
    for q in f.Pads():
        if q.GetDrillSize().x > 0:
            r = q.GetBoundingBox(); g = .25; back.append((r.GetLeft() / 1e6 - g, r.GetTop() / 1e6 - g, r.GetRight() / 1e6 + g, r.GetBottom() / 1e6 + g))
FP, pos = {}, {}
def pad(ref, num):
    for q in FP[ref].Pads():
        if q.GetNumber() == str(num): return q.GetPosition().x / 1e6, q.GetPosition().y / 1e6
    raise KeyError((ref, num))
for p in [p for p in P if p["at"]]:
    f = load(p); x, y, r = p["at"]; b.Add(f); f.SetPosition(V(x, y)); f.SetOrientationDegrees(r); FP[p["ref"]] = f
    bb = {"U15": (73.7, 17.85, 93.7, 37.15), "U11": (46.2, 4.35, 57.8, 16.5), "J1": (0, 9.2, 13.4, 20.8), "J3": (0, 37.6, 9.4, 48.4)}.get(p["ref"]) or box(f, p)
    if not free(bb): print("FIXED OVERLAP", p["ref"], [round(v, 1) for v in bb], [[round(v,1) for v in t] for t in taken if not (bb[2] <= t[0] or t[2] <= bb[0] or bb[3] <= t[1] or t[3] <= bb[1])])
    taken.append(bb); through(f)
if len(sys.argv) > 1 and sys.argv[1] == "fixed": print({k: box(f, None) for k, f in FP.items() if k != "U15"}); sys.exit()
big = lambda p: any(k in p["fp"] for k in ("SOT", "SOIC", "HTSOP", "SMC", "SMA", "L_", "XxL", "Fuse", "Tantalum", "LGA", "U.FL", "Tag", "Header", "Crystal", "1210"))
def score(f, p, target):
    """distance of each connected pad to its partner; decoupling loops and feedback stay tight"""
    q = {a.GetNumber(): a for a in f.Pads()}; s = 0; w = 0
    for num, a in q.items():
        n = p["pins"].get(num)
        if not n or n == "GND": continue
        d = [math.dist((a.GetPosition().x / 1e6, a.GetPosition().y / 1e6), c) for c in padnets.get(n, [])]
        if d: s += min(d); w += 1
    c = f.GetPosition(); s += .6 * math.dist((c.x / 1e6, c.y / 1e6), target)
    return s
padnets = {}
def note(f, p):
    for a in f.Pads():
        n = p["pins"].get(a.GetNumber())
        if n: padnets.setdefault(n, []).append((a.GetPosition().x / 1e6, a.GetPosition().y / 1e6))
for p in P:
    if p["at"]: note(FP[p["ref"]], p)
todo = [p for p in P if not p["at"]]; order = {"C": 0}; fails = []
prio = ["Q1", "D1", "F1", "L1", "L2", "L3", "F2", "U1", "U3", "U4", "D4", "C901", "C902", "U12", "Y1", "J4", "J5", "J8", "J9"]
back += [(21.5, 38.05, 22.35, 38.95), (68.65, 23.05, 69.5, 23.95), (56.3, 7.5, 57.8, 9.9)]        # room for a via beside fine pins of U7, U8 and U11
C_pri = lambda p: (0 if p["ref"] in ("L1", "L2", "L3") else 1 if p["ref"][0] == "C" and p["near"][0] in ("U2", "U7", "U8", "U16", "U13", "U14") else 2 if big(p) else 3 if p["ref"][0] in "CR" else 5 if p["ref"].startswith("TP") else 4)
while todo:
    ready = [p for p in todo if p["near"][0] in FP]
    if not ready: print("stuck", [p["ref"] for p in todo]); break
    p = min(ready, key=lambda p: (C_pri(p), prio.index(p["ref"]) if p["ref"] in prio else 99)); todo.remove(p)
    f = load(p); b.Add(f); t = pad(*p["near"]); best = None
    hot = p["near"][0] in ("U2", "U7", "U8") and p["ref"][0] in "CL" or p["ref"][0] in "JQDUYF" and p["ref"] not in ("Q2", "Q3", "Q4", "Q5", "D5", "D3", "D2", "Y1", "U1") or p["ref"] in ("L1", "C901", "C902", "R46", "R47")
    for side in ((0,) if hot else (0, 1)):
        L = back if side else taken
        if side: f.SetOrientationDegrees(0); f.SetPosition(V(0, 0)); f.Flip(V(0, 0), False)
        for r in (0, 90, 180, 270):
            f.SetPosition(V(0, 0)); f.SetOrientationDegrees(r); bb = box(f, p); first = None
            for rad in [i * .25 for i in range(0, 110)]:
                if first is not None and rad > first + 2.5: break
                for k in range(max(1, int(rad * 14))):
                    a = 2 * math.pi * k / max(1, int(rad * 14)); x = round((t[0] + rad * math.cos(a)) * 20) / 20; y = round((t[1] + rad * math.sin(a)) * 20) / 20
                    rr = (bb[0] + x, bb[1] + y, bb[2] + x, bb[3] + y)
                    if rr[0] < .5 or rr[1] < .5 or rr[2] > 99.5 or rr[3] > 54.5 or not free(rr, .1, L): continue
                    if first is None: first = rad
                    f.SetPosition(V(x, y)); s = score(f, p, t) + 1.5 * side
                    if best is None or s < best[0]: best = (s, x, y, r, rad, rr, side)
    if not best: fails.append(p["ref"]); b.Remove(f); continue
    _, x, y, r, rad, rr, side = best
    if f.IsFlipped() and not side: f.SetPosition(V(0, 0)); f.Flip(V(0, 0), False)
    f.SetPosition(V(x, y)); f.SetOrientationDegrees(r); (back if side else taken).append(rr); FP[p["ref"]] = f; note(f, p)
    if not side: through(f)
    if rad > 7: print("far", p["ref"], p["value"], round(rad, 1), "mm from", p["near"])
print("unplaced:", fails, "| placed", len(FP), "of", len(P), "| on the back:", sum(f.IsFlipped() for f in FP.values()))
def zone(layer, pts, net, prio=0, clear=.2, thick=.2, rule=False, solid=False):
    z = pcbnew.ZONE(b); z.SetLayer(layer) if not rule else z.SetLayerSet(pcbnew.LSET.AllCuMask(4)); o = z.Outline(); o.NewOutline()
    for x, y in pts: o.Append(MM(x), MM(y))
    if rule: z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    else:
        z.SetNet(N[net]); z.SetAssignedPriority(prio); z.SetLocalClearance(MM(clear)); z.SetMinThickness(MM(thick)); z.SetThermalReliefGap(MM(.2)); z.SetThermalReliefSpokeWidth(MM(.3))
        if solid: z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    b.Add(z); return z
R = lambda x0, y0, x1, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
zone(None, R(94.0, 8, 100, 42.8), None, rule=True); zone(None, R(46, 0, 58, 4.2), None, rule=True)
zone(pcbnew.In1_Cu, R(.3, .3, 99.7, 54.7), "GND")
# inner power layer: areas do not overlap, so every via lands on one supply
zone(pcbnew.In2_Cu, [(12, 8), (45.5, 8), (45.5, 11.5), (73.3, 11.5), (73.3, 30), (67.15, 30), (67.15, 15.7), (23.85, 15.7), (23.85, 25.2), (20.2, 25.2), (20.2, 31), (23.85, 31), (23.85, 50), (12, 50)], "VBAT")
zone(pcbnew.In2_Cu, R(50.6, 16, 66.85, 30), "V3V8")
zone(pcbnew.In2_Cu, [(24.15, 16), (50.3, 16), (50.3, 30.3), (73.6, 30.3), (73.6, 11.2), (58.5, 11.2), (58.5, .4), (99.6, .4), (99.6, 54.6), (12, 54.6), (12, 50.3), (24.15, 50.3), (24.15, 30.7), (20.5, 30.7), (20.5, 25.5), (24.15, 25.5)], "V3V3")
b.SetFileName(OUT); pcbnew.SaveBoard(OUT, b)
