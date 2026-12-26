"""Imports the autorouter's tracks, pours copper, runs KiCad's design rule check and writes a summary."""
import pcbnew, sys, re, collections, math
from design import P
src, ses, out, rpt = sys.argv[1:5]; MM = pcbnew.FromMM
b = pcbnew.LoadBoard(src); nets = b.GetNetsByName()
def load_routes():
    old = {(round(t.GetPosition().x / 2e4), round(t.GetPosition().y / 2e4)) for t in b.GetTracks() if t.GetClass() == "PCB_VIA"}
    t = open(ses).read(); t = t[t.index("(routes"):]; k = float(re.search(r"\(resolution um (\d+)\)", t)[1]) * 1000      # units per mm
    lay = {"F.Cu": pcbnew.F_Cu, "B.Cu": pcbnew.B_Cu, "PWR": pcbnew.In2_Cu, "GND": pcbnew.In1_Cu}; P2 = lambda x, y: pcbnew.VECTOR2I(MM(float(x) / k), MM(-float(y) / k))
    for part in re.split(r"\(net ", t)[1:]:
        net = nets[re.match(r'"?([^"\s)]+)', part)[1]]
        for l, w, pts in re.findall(r'\(path "?([\w.]+)"? (\d+)([\s\d.-]+)\)', part):
            q = pts.split(); q = list(zip(q[::2], q[1::2]))
            for a, c in zip(q, q[1:]):
                s = pcbnew.PCB_TRACK(b); s.SetStart(P2(*a)); s.SetEnd(P2(*c)); s.SetWidth(MM(float(w) / k)); s.SetLayer(lay[l]); s.SetNet(net); b.Add(s)
        for x, y in re.findall(r'\(via "?[^\s"]+"? (-?[\d.]+) (-?[\d.]+)', part):
            q = P2(x, y)
            if any((round(q.x / 2e4) + i, round(q.y / 2e4) + j) in old for i in (-1, 0, 1) for j in (-1, 0, 1)): continue      # already on the board
            v = pcbnew.PCB_VIA(b); v.SetPosition(q); v.SetWidth(MM(.45)); v.SetDrill(MM(.2)); v.SetNet(net); b.Add(v)
load_routes()
ds = b.GetDesignSettings(); nc = ds.m_NetSettings.m_DefaultNetClass; nc.SetClearance(MM(.127)); nc.SetTrackWidth(MM(.15)); nc.SetViaDiameter(MM(.45)); nc.SetViaDrill(MM(.2)); ds.m_MinResolvedSpokes = 1; ds.m_MinSilkTextHeight = MM(.5); ds.m_MinSilkTextThickness = MM(.08)
W = [(.3, .3), (99.7, .3), (99.7, 54.7), (.3, 54.7)]
def zone(layer, pts, net, prio, clear=.2, solid=False):
    z = pcbnew.ZONE(b); z.SetLayer(layer); o = z.Outline(); o.NewOutline()
    for x, y in pts: o.Append(MM(x), MM(y))
    z.SetNet(nets[net]); z.SetAssignedPriority(prio); z.SetLocalClearance(MM(clear)); z.SetMinThickness(MM(.2)); z.SetThermalReliefGap(MM(.2)); z.SetThermalReliefSpokeWidth(MM(.35))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    if solid: z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    b.Add(z)
from vias import stitch
from close_gaps import close_all
close_all(b)
stitch(b)
for l in (pcbnew.F_Cu, pcbnew.B_Cu): zone(l, W, "GND", 0)
pads = collections.defaultdict(list)
for f in b.GetFootprints():
    for q in f.Pads():
        if not q.IsOnLayer(pcbnew.B_Cu) or q.IsOnLayer(pcbnew.F_Cu): pads[q.GetNetname()].append((q.GetPosition().x / 1e6, q.GetPosition().y / 1e6, f.GetReference()))
def around(net, prio, refs, m=.9):                      # wide copper joining the high-current pads of one net on the front
    q = [(x, y) for x, y, r in pads[net] if r in refs]
    if len(q) < 2: return
    x0, x1 = min(p[0] for p in q) - m, max(p[0] for p in q) + m; y0, y1 = min(p[1] for p in q) - m, max(p[1] for p in q) + m
    x0, y0, x1, y1 = max(x0, .4), max(y0, .4), min(x1, 99.6), min(y1, 54.6); zone(pcbnew.F_Cu, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], net, prio, .18, True)
ref = lambda *near: [p["ref"] for p in P if p["near"] and p["near"][0] in near] + list(near)
around("V12_F", 5, ["D1", "Q1", "F1"]); around("V12_SW", 6, ref("U2") + ["Q1"]); around("BUCK_SW", 9, ["U2", "L1"], .6); around("V5", 7, ref("L1") + ["D4"][:0])
for u, l, o in (("U7", "L2", "V3V3"), ("U8", "L3", "V3V8")):
    around(f"{u}_L1", 12, [u, l], .4); around(f"{u}_L2", 13, [u, l], .4); around("VBAT", 10, ref(u)); around(o, 11, ref(u))
b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(out, b)
print("unconnected:", b.GetConnectivity().GetUnconnectedCount(False), "tracks", sum(t.GetClass() == "PCB_TRACK" for t in b.GetTracks()), "vias", sum(t.GetClass() == "PCB_VIA" for t in b.GetTracks()))
pcbnew.WriteDRCReport(b, rpt, pcbnew.EDA_UNITS_MILLIMETRES, True)
t = open(rpt).read(); print(collections.Counter(re.findall(r"^\[(\w+)\]", t, re.M)).most_common())
