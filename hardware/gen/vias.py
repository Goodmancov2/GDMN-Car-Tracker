"""Vias for ground and the supply layers. Run on the placed board, before the autorouter, so signals cannot take their space."""
import pcbnew, math, sys
MM = pcbnew.FromMM; CU = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
KEEP = [(93.9, 7.9, 100, 42.9), (45.9, 0, 58.1, 4.3)]          # antenna areas

class Fan:
    def __init__(s, b):
        s.b, s.nets = b, b.GetNetsByName(); s.boxed = []
        for f in b.GetFootprints():
            for q in f.Pads(): s.note(q, [l for l in CU if q.IsOnLayer(l)], q.GetDrillSize().x > 0)
        for t in b.GetTracks(): v = t.GetClass() == "PCB_VIA"; s.note(t, list(CU) if v else [t.GetLayer()], v)
        s.planes = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetLayer() == pcbnew.In2_Cu]
    def note(s, i, layers, drilled): s.boxed.append((i, i.GetNetCode(), layers or [pcbnew.F_Cu], drilled, i.GetBoundingBox()))
    def near(s, x, y, r): return [e for e in s.boxed if e[4].GetLeft() - r < x < e[4].GetRight() + r and e[4].GetTop() - r < y < e[4].GetBottom() + r]
    def via_ok(s, x, y, code):
        if not (MM(.65) < x < MM(99.35) and MM(.65) < y < MM(54.35)) or any(MM(k[0] - .3) < x < MM(k[2] + .3) and MM(k[1] - .3) < y < MM(k[3] + .3) for k in KEEP): return False
        p = pcbnew.VECTOR2I(int(x), int(y)); c = pcbnew.SHAPE_CIRCLE(p, MM(.225)); h = pcbnew.SHAPE_CIRCLE(p, MM(.1))
        for i, n, ls, d, _ in s.near(x, y, MM(1)):
            if d and i.GetEffectiveHoleShape().Collide(h, MM(.26)): return False
            for l in ls:
                if n != code and i.GetEffectiveShape(l).Collide(c, MM(.14)): return False
                if n == code and i.GetClass() == "PAD" and not d and i.GetEffectiveShape(l).Collide(c, 0): return False     # no via in a pad
        return True
    def track_ok(s, a, c, l, code, w):
        g = pcbnew.SHAPE_SEGMENT(a, c, MM(w)); return not any(n != code and l in ls and i.GetEffectiveShape(l).Collide(g, MM(.14)) for i, n, ls, d, _ in s.near((a.x + c.x) / 2, (a.y + c.y) / 2, MM(2)))
    def via(s, x, y, net):
        v = pcbnew.PCB_VIA(s.b); v.SetPosition(pcbnew.VECTOR2I(int(x), int(y))); v.SetWidth(MM(.45)); v.SetDrill(MM(.2)); v.SetNet(s.nets[net]); s.b.Add(v); s.note(v, list(CU), True); return v
    def lands(s, x, y, net): return net not in ("VBAT", "V3V3", "V3V8") or any(z.GetNetname() == net and z.Outline().Contains(pcbnew.VECTOR2I(int(x), int(y)), -1, -MM(.3)) for z in s.planes)
    def pad(s, f, q, n, w, reach):
        """Up to n vias near one pad, each joined to it by a short track."""
        net, code, c, k = q.GetNetname(), q.GetNetCode(), q.GetPosition(), 0; l = pcbnew.B_Cu if f.IsFlipped() else pcbnew.F_Cu
        for r in [x * .05 for x in range(8, int(reach * 20))]:
            for a in range(24):
                x, y = c.x + MM(r * math.cos(a * math.pi / 12)), c.y + MM(r * math.sin(a * math.pi / 12)); e = pcbnew.VECTOR2I(int(x), int(y))
                if not s.lands(x, y, net) or not s.track_ok(c, e, l, code, w) or not s.via_ok(x, y, code): continue
                v = s.via(x, y, net); t = pcbnew.PCB_TRACK(s.b); t.SetStart(c); t.SetEnd(v.GetPosition()); t.SetWidth(MM(w)); t.SetLayer(l); t.SetNet(s.nets[net]); s.b.Add(t); s.note(t, [l], False); k += 1
                if k == n: return k
        return k

HEAVY = {("U8", "4"), ("U8", "5"), ("U16", "51"), ("U16", "52"), ("U16", "53"), ("C901", "1"), ("C902", "1"), ("U7", "10"), ("U8", "10"), ("U8", "11"), ("F2", "2"), ("C19", "1"), ("C25", "1"), ("U7", "4"), ("U7", "5"), ("U15", "2")}

ESCAPE = [("U7", "3"), ("U7", "12"), ("U8", "3"), ("U8", "12"), ("U11", "44"), ("U11", "46"), ("U11", "48")]    # fine power-chip pins that ground vias would box in: these go first

def fanout(b):
    s = Fan(b)
    for ref, num in ESCAPE:
        f = b.FindFootprintByReference(ref)
        for q in f.Pads():
            if q.GetNumber() == num: print("escape", ref, num, q.GetNetname(), s.pad(f, q, 1, .15, 2.5))
    todo = []; missed = []; done = 0
    for f in b.GetFootprints():
        ref = f.GetReference(); drilled = {q.GetNumber() for q in f.Pads() if q.GetDrillSize().x > 0}
        for q in f.Pads():
            if q.GetNetname() not in ("GND", "VBAT", "V3V3", "V3V8") or q.GetNumber() in drilled: continue
            todo.append(((ref, q.GetNumber()) not in HEAVY, min(q.GetSize().x, q.GetSize().y), ref, q.GetNumber(), f, q))
    for light, size, ref, num, f, q in sorted(todo, key=lambda t: t[:4]):
        w = .3 if not light else .25 if size >= MM(.3) else .15
        k = s.pad(f, q, 1 if light else 3, w, 2.6 if light else 3.4); done += k
        if not k: missed.append(f"{ref}.{num} {q.GetNetname()}")
    print("supply and ground vias:", done, "| pads left to the router:", len(missed), missed)

def stitch(b):
    s = Fan(b); code = s.nets["GND"].GetNetCode(); n = 0
    for i in range(1, 40):
        for j in range(1, 22):
            x, y = MM(i * 2.5), MM(j * 2.5)
            if s.via_ok(x, y, code) and not any(c == code and d for _, c, _, d, _ in s.near(x, y, MM(1.2))): s.via(x, y, "GND"); n += 1
    print("stitching vias:", n)

if __name__ == "__main__":
    b = pcbnew.LoadBoard(sys.argv[1]); fanout(b); pcbnew.SaveBoard(sys.argv[2], b)
