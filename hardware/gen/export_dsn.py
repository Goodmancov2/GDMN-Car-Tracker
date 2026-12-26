"""Exports the placed board for the autorouter and sets track widths per net type."""
import pcbnew, re, sys
b = pcbnew.LoadBoard(sys.argv[1]); out = sys.argv[2]
print("export", pcbnew.ExportSpecctraDSN(b, out)); t = open(out).read()
wide = "CAR_12V V12_F V12_MID V12_SW V5 VBUS CELL_P VBAT VCHG V3V3 V3V8 BUCK_SW U7_L1 U7_L2 U8_L1 U8_L2 V3_LORA V3_GNSS".split()
rf = "RF_4G RF_4G_M RF_LORA RF_LORA_M RF_GNSS RF_GNSS_M".split()
i = t.index("(class kicad_default"); j = i; d = 0
while True:
    d += {"(": 1, ")": -1}.get(t[j], 0); j += 1
    if d == 0: break
names = re.findall(r'"[^"]*"|[^\s()]+', t[i:t.index("(circuit", i)])[2:]; names = [n.strip('"') for n in names]
via = re.search(r'\(use_via ([^)]+)\)', t[i:j])[1]
def cls(n, l, w, c): return f'(class {n} {" ".join(l)}\n (circuit (use_via {via}))\n (rule (width {w}) (clearance {c})))\n'
t = t[:i] + cls("kicad_default", [n for n in names if n not in wide + rf and n], 150, 130) + cls("power", wide, 250, 130) + cls("rf", rf, 350, 150) + t[j:]
t = t.replace("Via[0-3]_600:300_um", "Via[0-3]_450:200_um"); a = t.index('(padstack "Via[0-3]_450' if '(padstack "Via[0-3]_450' in t else "(padstack Via[0-3]_450"); e = t.index("(attach", a)
t = t[:a] + t[a:e].replace(" 600", " 450") + t[e:]
t = t.replace("(width 200)", "(width 150)").replace("(clearance 200.1)", "(clearance 130)").replace("(clearance 200.1 (type default_smd))", "(clearance 130 (type default_smd))")
open(out, "w").write(t); print(via, re.search(r"\(rule\s.*?\)\s*\)", t, re.S)[0][:200], len(names))
