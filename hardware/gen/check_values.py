"""Recomputes the board's set-points from the values in design.py and checks them against datasheet limits."""
import re; from design import P
val = {}
def num(v):
    m = re.match(r"([\d.]+)\s*([kMR]?)", v); return float(m[1]) * {"k": 1e3, "M": 1e6}.get(m[2], 1)
def r(a, b):
    q = [p for p in P if p["ref"][0] == "R" and set(p["pins"].values()) == {a, b}]; assert len(q) == 1, (a, b, len(q)); return num(q[0]["value"])
ok = True
def chk(name, v, lo, hi, unit):
    global ok; good = lo <= v <= hi; ok &= good; print(f"{'ok  ' if good else 'FAIL'} {name:46s} {v:8.3f} {unit:4s} (allowed {lo} to {hi})")
G = "GND"
v5 = 1 * (1 + r("V5", "BUCK_FB") / r("BUCK_FB", G)); chk("5V rail", v5, 4.75, 5.25, "V")
chk("ESP32/LoRa/GNSS rail", .5 * (1 + r("V3V3", "U7_FB") / r("U7_FB", G)), 3.15, 3.45, "V")
chk("Modem rail (needs 3.4-4.2)", .5 * (1 + r("V3V8", "U8_FB") / r("U8_FB", G)), 3.6, 4.0, "V")
k = 1 + r("V12_SW", "V12_DIV") / r("V12_DIV", G); cut = .405 * k
chk("Hardware car-battery cut-off", cut, 12.1, 12.4, "V"); chk("  worst case low (2% chip, 1% resistors)", .405 * .98 * (1 + (k - 1) * .98), 11.8, 12.4, "V"); chk("  restarts at (1.5% typ hysteresis)", cut * 1.015, 12.2, 12.6, "V")
chk("  sense pin at 42V surge (abs max 7)", 42 / k, 0, 6.5, "V")
chk("Charge current (1218/Riset)", 1218 / r("CHG_ISET", G), .2, .6, "A"); chk("  hours to fill a 6Ah cell", 6 / (1218 / r("CHG_ISET", G)), 6, 20, "h")
import math
rt, rp = r("VCHG", "CHG_TEMP"), r("CHG_TEMP", G); ntc = lambda t: 1e4 * math.exp(3950 * (1 / (t + 273.15) - 1 / 298.15)); f = lambda t: (lambda q: q / (q + rt))(rp * ntc(t) / (rp + ntc(t)))
cold = next(t / 10 for t in range(-300, 900) if f(t / 10) <= .80); hot = next(t / 10 for t in range(-300, 900) if f(t / 10) <= .45)
chk("Charging allowed above", cold, -1, 5, "C"); chk("Charging stops above", hot, 40, 50, "C")
a, m, b = r("CAR_IGN", "IGN_G"), r("IGN_G", "IGN_SNS"), r("IGN_SNS", G); s = a + m + b
chk("Ignition gate at 11V", 11 * (m + b) / s, 3, 20, "V"); chk("Ignition gate at 42V surge (max 20)", 42 * (m + b) / s, 0, 20, "V"); chk("Ignition logic at 11V (needs 2.1)", 11 * b / s, 2.1, 3.3, "V"); chk("Ignition logic at 14.8V (max 3.3)", 14.8 * b / s, 0, 3.3, "V")
q = r("VCAR_ADC", G) / (r("VCAR_ADC", G) + r("V12_SW", "VCAR_ADC")); chk("Car voltage at ADC, 16V in", 16 * q, 0, 3.0, "V")
# always-on current, microamps. Datasheet typicals except where marked estimate
idle = {"MCP1700 regulator": 1.6, "cell voltage divider": 3.3 / 2, "tamper pull-up": 3 / 2.2, "LIS3DH motion (low power)": 4, "two TPS63020 off (max)": 2, "charger leakage (estimate)": 3, "BAT54C leakage (estimate)": 2, "nRF52840 asleep + beacon (estimate)": 15}
tot = sum(idle.values()); chk("Parked current before any reports", tot, 0, 60, "uA"); chk("  power at 3.2V", tot * 3.2 / 1000, 0, .3, "mW")
raise SystemExit(0 if ok else 1)
