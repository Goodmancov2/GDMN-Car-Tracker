"""Compares the netlist KiCad reads from the drawn schematic with design.py, pin by pin."""
import re, sys; from design import P, nets
t = open(sys.argv[1]).read(); got = {}
for b in re.split(r'\(net \(code', t)[1:]:
    n = re.search(r'\(name "([^"]*)"', b)[1]
    for r, q in re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"', b): got[(r, q)] = n
want = {(r, q): n for n, v in nets().items() for r, q in v}
bad = [(k, v, got.get(k)) for k, v in want.items() if got.get(k) != v] + [(k, None, v) for k, v in got.items() if k not in want and not v.startswith("unconnected")]
print(f"{len(want)} connected pins in {len(set(want.values()))} nets, {len(bad)} mismatches"); print(*bad[:20], sep="\n"); sys.exit(bool(bad))
