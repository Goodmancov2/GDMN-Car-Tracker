"""Joins the few connections the autorouter leaves open, with a grid search on the two outer layers."""
import pcbnew, heapq, collections
from vias import Fan, MM
STEP = .1; L = (pcbnew.F_Cu, pcbnew.B_Cu)

def groups(b, code):
    """Pieces of one net that are not joined yet: lists of (item, layers)."""
    items = [i for i in list(b.GetPads()) + list(b.GetTracks()) if i.GetNetCode() == code]; parent = list(range(len(items)))
    def root(i):
        while parent[i] != i: i = parent[i]
        return i
    layers = [[l for l in (pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In2_Cu) if i.IsOnLayer(l)] for i in items]
    for i in range(len(items)):
        for j in range(i):
            if root(i) != root(j) and any(items[i].GetEffectiveShape(l).Collide(items[j].GetEffectiveShape(l), 0) for l in layers[i] if l in layers[j]): parent[root(i)] = root(j)
    g = collections.defaultdict(list)
    for i, it in enumerate(items): g[root(i)].append((it, layers[i]))
    return sorted(g.values(), key=len)

def close(b, net, w=.15):
    s = Fan(b); code = s.nets[net].GetNetCode(); g = groups(b, code)
    if len(g) < 2: return
    src, dst = g[0], [e for x in g[1:] for e in x]; box = src[0][0].GetBoundingBox()
    for i, _ in src: box.Merge(i.GetBoundingBox())
    P = lambda n: pcbnew.VECTOR2I(MM(n[0] * STEP), MM(n[1] * STEP)); memo = {}
    def free(n):
        if n not in memo:
            p = P(n); c = pcbnew.SHAPE_CIRCLE(p, MM(w / 2)); memo[n] = .5 < n[0] * STEP < 99.5 and .5 < n[1] * STEP < 54.5 and not (93.8 < n[0] * STEP and 7.8 < n[1] * STEP < 43) \
                and not any((q != code and L[n[2]] in ls and i.GetEffectiveShape(L[n[2]]).Collide(c, MM(.135))) or (q != code and d and i.GetEffectiveHoleShape().Collide(c, MM(.25))) for i, q, ls, d, _ in s.near(p.x, p.y, MM(.6)))
        return memo[n]
    def on(group, n):
        c = pcbnew.SHAPE_CIRCLE(P(n), MM(.01)); return any(L[n[2]] in ls and i.GetEffectiveShape(L[n[2]]).Collide(c, 0) for i, ls in group)
    x0, x1, y0, y1 = [int(v / 1e6 / STEP) for v in (box.GetLeft(), box.GetRight(), box.GetTop(), box.GetBottom())]
    start = [(x, y, l) for x in range(x0, x1 + 2) for y in range(y0, y1 + 2) for l in (0, 1) if on(src, (x, y, l))]
    dbox = [(i, ls, i.GetBoundingBox()) for i, ls in dst]
    def goal(n):
        p = P(n); return any(q.Contains(p) for _, _, q in dbox) and on(dst, n)
    dist = {n: 0 for n in start}; came = {}; heap = [(0, n) for n in start]; end = None; heapq.heapify(heap)
    while heap and len(dist) < 400000:
        d, n = heapq.heappop(heap)
        if d > dist[n]: continue
        if goal(n): end = n; break
        x, y, l = n; near = [((x + i, y + j, l), 1 if not i or not j else 1.414) for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j]
        if s.via_ok(P(n).x, P(n).y, code): near.append(((x, y, 1 - l), 12))
        for m, c in near:
            if d + c < dist.get(m, 1e9) and free(m): dist[m] = d + c; came[m] = n; heapq.heappush(heap, (d + c, m))
    if not end: print("gap not closed:", net); return
    path = [end]
    while path[-1] in came: path.append(came[path[-1]])
    a = path[0]
    for i in range(1, len(path)):
        p, q = path[i - 1], path[i]
        if p[2] != q[2]: s.via(P(p).x, P(p).y, net)
        last = i == len(path) - 1
        if p[2] != q[2]: a = q
        elif last or path[i + 1][2] != q[2] or (path[i + 1][0] - q[0], path[i + 1][1] - q[1]) != (q[0] - p[0], q[1] - p[1]):
            t = pcbnew.PCB_TRACK(b); t.SetStart(P(a)); t.SetEnd(P(q)); t.SetWidth(MM(w)); t.SetLayer(L[q[2]]); t.SetNet(s.nets[net]); b.Add(t); a = q
    print("closed a gap in", net, "with", round(len(path) * STEP, 1), "mm of track")

def close_all(b):
    PLANES = ("GND", "VBAT", "V3V3", "V3V8", "")            # these also join through the inner layers, so they are left to the rule check
    for name, net in b.GetNetsByName().items():
        name = str(name)
        for _ in range(4):
            if name in PLANES or len(groups(b, net.GetNetCode())) < 2: break
            close(b, name)
