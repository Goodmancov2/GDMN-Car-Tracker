"""Single source of truth for the tracker board. Everything else is generated from this."""
P = []          # parts
def part(ref, value, fp, pins, sheet, mpn="", near=None, at=None, dnp=False, names=None, note=""):
    P.append(dict(ref=ref, value=value, fp=fp, pins={str(k): v for k, v in pins.items()}, sheet=sheet,
                  mpn=mpn, near=near, at=at, dnp=dnp, names={str(k): v for k, v in (names or {}).items()}, note=note))
def ic(ref, value, fp, table, sheet, **kw):
    """table: 'num name net' per entry; net '-' means not connected."""
    pins, names = {}, {}
    for row in table.strip().split("\n"):
        nums, name, net = row.split()
        for n in nums.split(","):
            a, _, b = n.partition("..")
            for k in ([a] if not b else [str(i) for i in range(int(a), int(b) + 1)]):
                pins[k] = None if net == "-" else net; names[k] = name
    part(ref, value, fp, pins, sheet, names=names, **kw)
_n = {"R": 0, "C": 0, "TP": 0}
def R(v, a, b, sheet, near, size="0402", **kw):
    _n["R"] += 1; part(f"R{_n['R']}", v, f"Resistor_SMD:R_{size}_{dict([('0402','1005'),('0603','1608')])[size]}Metric", {1: a, 2: b}, sheet, near=near, **kw)
_M = {"0402": "1005", "0603": "1608", "0805": "2012", "1206": "3216", "1210": "3225"}
def C(v, a, sheet, near, size="0402", b="GND", **kw):
    _n["C"] += 1; part(f"C{_n['C']}", v, f"Capacitor_SMD:C_{size}_{_M[size]}Metric", {1: a, 2: b}, sheet, near=near, **kw)
def TP(net, near, sheet):
    _n["TP"] += 1; part(f"TP{_n['TP']}", net, "TestPoint:TestPoint_Pad_D1.0mm", {1: net}, sheet, near=near)
SOT6 = "Package_TO_SOT_SMD:SOT-23-6"; SOT3 = "Package_TO_SOT_SMD:SOT-23"
G = "GND"

# ---------------------------------------------------------------- 1 car input
S = "1 Car input"
part("J1", "Car: 12V / IGN / GND", "Connector_Molex:Molex_Micro-Fit_3.0_43045-0400_2x02_P3.00mm_Horizontal",
     {1: "CAR_12V", 2: G, 3: "CAR_IGN", 4: G}, S, mpn="Molex 43045-0400", at=(9.0, 16.5, 90),
     names={1: "+12V permanent", 2: "GND", 3: "Ignition", 4: "GND"}, note="Also needs a 1A in-line fuse at the car end of BOTH live wires")
part("F1", "1A", "Fuse:Fuse_1206_3216Metric", {1: "CAR_12V", 2: "V12_F"}, S, mpn="63V 1A slow 1206", near=("J1", 1))
part("D1", "SMCJ26CA", "Diode_SMD:D_SMC", {1: "V12_F", 2: G}, S, mpn="SMCJ26CA", near=("F1", 2), names={1: "K", 2: "A"})
part("Q1", "DMP6050SSD", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
     {1: "V12_MID", 2: "PGATE", 3: "V12_MID", 4: "PGATE", 5: "V12_SW", 6: "V12_SW", 7: "V12_F", 8: "V12_F"}, S,
     mpn="DMP6050SSD-13", near=("D1", 1), names={1: "S1", 2: "G1", 3: "S2", 4: "G2", 5: "D2", 6: "D2", 7: "D1", 8: "D1"},
     note="Back-to-back: blocks reversed wiring, and the car feed is fully off when not charging")
part("D2", "12V", "Diode_SMD:D_SOD-123", {1: "V12_MID", 2: "PGATE"}, S, mpn="MMSZ5242B", near=("Q1", 1), names={1: "K", 2: "A"})
R("100k", "V12_MID", "PGATE", S, ("Q1", 2))
R("10k", "PGATE", "PG_PULL", S, ("Q1", 4))
part("Q2", "2N7002", SOT3, {1: "CAR_EN", 2: G, 3: "PG_PULL"}, S, mpn="2N7002", near=("Q1", 4), names={1: "G", 2: "S", 3: "D"})
R("100k", "CAR_EN", G, S, ("Q2", 1))
part("Q3", "2N7002", SOT3, {1: "IGN_G", 2: G, 3: "PG_PULL"}, S, mpn="2N7002", near=("Q1", 4), names={1: "G", 2: "S", 3: "D"})
R("180k", "CAR_IGN", "IGN_G", S, ("Q3", 1), "0603")
R("43k", "IGN_G", "IGN_SNS", S, ("Q3", 1))
R("56k", "IGN_SNS", G, S, ("Q3", 1))
C("100nF", "IGN_SNS", S, ("Q3", 1))
C("22uF 50V", "V12_SW", S, ("Q1", 5), "1210", mpn="50V X7R 1210")
# hardware low-voltage cut-off: works with no firmware
ic("U1", "TPS3808G01", SOT6, """1 RESET BUCK_EN
2 GND GND
3 MR VSUP
4 CT SUP_CT
5 SENSE V12_DIV
6 VDD VSUP""", S, mpn="TPS3808G01DBVR", near=("Q1", 6), note="Hardware cut-off: buck stops below about 12.3V, restarts at about 12.5V")
R("294k 1%", "V12_SW", "V12_DIV", S, ("U1", 5))
R("10.0k 1%", "V12_DIV", G, S, ("U1", 5))
C("10nF", "V12_DIV", S, ("U1", 5))
C("10nF", "SUP_CT", S, ("U1", 4))
R("47k", "V12_SW", "VSUP", S, ("U1", 6), "0603")
part("D3", "5.1V", "Diode_SMD:D_SOD-123", {1: "VSUP", 2: G}, S, mpn="MMSZ5231B", near=("U1", 6), names={1: "K", 2: "A"})
C("1uF", "VSUP", S, ("U1", 6))
R("100k", "VSUP", "BUCK_EN", S, ("U1", 1))
R("470k", "V12_SW", "VCAR_ADC", S, ("U1", 3))
R("100k", "VCAR_ADC", G, S, ("U1", 3))
C("100nF", "VCAR_ADC", S, ("U1", 3))
ic("U2", "LMR36510A", "Package_SO:Texas_HTSOP-8-1EP_3.9x4.9mm_P1.27mm_EP2.95x4.9mm_Mask2.4x3.1mm_ThermalVias", """1 PGND GND
2 VIN V12_SW
3 EN BUCK_EN
4 PG -
5 FB BUCK_FB
6 VCC BUCK_VCC
7 BOOT BUCK_BST
8 SW BUCK_SW
9 PAD GND""", S, mpn="LMR36510ADDAR", at=(27.0, 7.0, 0))
C("2.2uF 100V", "V12_SW", S, ("U2", 2), "1210")
C("220nF 100V", "V12_SW", S, ("U2", 2), "0805")
C("100nF", "BUCK_BST", S, ("U2", 7), b="BUCK_SW")
C("1uF 16V", "BUCK_VCC", S, ("U2", 6), "0603")
part("L1", "22uH", "Inductor_SMD:L_Bourns_SRN6045TA", {1: "BUCK_SW", 2: "V5"}, S, mpn="SRN6045TA-220M", near=("U2", 8))
C("22uF 25V", "V5", S, ("L1", 2), "1210"); C("22uF 25V", "V5", S, ("L1", 2), "1210")
R("100k 1%", "V5", "BUCK_FB", S, ("U2", 5)); R("24.9k 1%", "BUCK_FB", G, S, ("U2", 5))

# ---------------------------------------------------------------- 2 cell and charger
S = "2 Cell and charger"
part("J2", "Cell: + / NTC / -", "Connector_JST:JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical", {1: "CELL_P", 2: "CHG_TEMP", 3: G}, S,
     mpn="B3B-XH-A", at=(13.0, 50.4, 0), names={1: "Cell +", 2: "NTC", 3: "Cell -"}, note="32700 LiFePO4 6Ah WITH protection board, 10k B3950 NTC taped to it")
part("F2", "4A", "Fuse:Fuse_1206_3216Metric", {1: "CELL_P", 2: "VBAT"}, S, mpn="32V 4A fast 1206", near=("J2", 1))
ic("U3", "TPS22917", SOT6, """1 VIN V5
2 GND GND
3 ON CHG_EN
4 CT CHG_CT
5 QOD VCHG
6 VOUT VCHG""", S, mpn="TPS22917DBVR", near=("L1", 2), note="Charger is off unless the nRF turns it on")
R("100k", "CHG_EN", G, S, ("U3", 3)); C("1nF", "CHG_CT", S, ("U3", 4)); C("1uF", "V5", S, ("U3", 1))
ic("U4", "CN3058E", "Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.3mm_ThermalVias", """1 TEMP CHG_TEMP
2 ISET CHG_ISET
3 GND GND
4 VIN VCHG
5 BAT VBAT
6 DONE CHG_DONE_N
7 CHRG CHG_ACT_N
8 FB VBAT
9 EP GND""", S, mpn="CN3058E", near=("U3", 6), note="LiFePO4 charger, 3.6V")
C("10uF", "VCHG", S, ("U4", 4), "0805"); C("10uF", "VBAT", S, ("U4", 5), "0805")
R("3.0k 1%", "CHG_ISET", G, S, ("U4", 2))
R("4.87k 1%", "VCHG", "CHG_TEMP", S, ("U4", 1)); R("48.7k 1%", "CHG_TEMP", G, S, ("U4", 1))
R("100k", "V3_AON", "CHG_DONE_N", S, ("U4", 6)); R("100k", "V3_AON", "CHG_ACT_N", S, ("U4", 7))
# USB service port
part("J3", "USB-C service", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
     {"A1": G, "A12": G, "B1": G, "B12": G, "A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS", "A5": "CC1", "B5": "CC2",
      "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DM", "B7": "USB_DM", "A8": None, "B8": None, "S1": G}, S, mpn="TYPE-C-31-M-12", at=(4.2, 43.0, 270),
     names={"A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS", "A5": "CC1", "B5": "CC2", "A6": "D+", "B6": "D+", "A7": "D-", "B7": "D-", "A8": "SBU1", "B8": "SBU2", "S1": "SHIELD"})
R("5.1k", "CC1", G, S, ("J3", "A5")); R("5.1k", "CC2", G, S, ("J3", "B5"))
ic("U5", "USBLC6-2SC6", SOT6, """1 IO1 USB_DP
2 GND GND
3 IO2 USB_DM
4 IO2 USB_DM
5 VBUS VBUS
6 IO1 USB_DP""", S, mpn="USBLC6-2SC6", near=("J3", "A6"))
part("D4", "SS14", "Diode_SMD:D_SMA", {1: "V5", 2: "VBUS"}, S, mpn="SS14", near=("J3", "A9"), names={1: "K", 2: "A"})

# ---------------------------------------------------------------- 3 supplies
S = "3 Supplies"
part("D5", "BAT54C", SOT3, {1: "V5", 2: "VBAT", 3: "AON_IN"}, S, mpn="BAT54C", near=("U6", 3), names={1: "A1", 2: "A2", 3: "K"},
     note="Lets a flat cell be recovered from the car feed")
ic("U6", "MCP1700-3002", SOT3, """1 GND GND
2 VOUT V3_AON
3 VIN AON_IN""", S, mpn="MCP1700T-3002E/TT", at=(43.5, 4.0, 180))
C("1uF", "AON_IN", S, ("U6", 3)); C("10uF", "V3_AON", S, ("U6", 2), "0603")
def buckboost(u, l, en, out, pg, rb, at, sheet, extra=()):
    ic(u, "TPS63020", "tracker:TI_DSJ_VSON-14_3x4mm", f"""1 VINA {u}_VINA
2 GND GND
3 FB {u}_FB
4..5 VOUT {out}
6..7 L2 {u}_L2
8..9 L1 {u}_L1
10..11 VIN VBAT
12 EN {en}
13 PS GND
14 PG {pg}
15 PGND GND""", sheet, mpn="TPS63020DSJR", at=at)
    part(l, "1.5uH", "Inductor_SMD:L_Coilcraft_XxL4020", {1: f"{u}_L1", 2: f"{u}_L2"}, sheet, mpn="XFL4020-152MEC", near=(u, 7))
    C("10uF", "VBAT", sheet, (u, 10), "0805"); C("22uF", out, sheet, (u, 4), "0805")
    C("10uF", "VBAT", sheet, (u, 11), "0805"); C("22uF", out, sheet, (u, 5), "0805"); C("22uF", out, sheet, (u, 5), "0805")
    C("100nF", f"{u}_VINA", sheet, (u, 1))
    R("1M 1%", out, f"{u}_FB", sheet, (u, 3)); R(rb, f"{u}_FB", G, sheet, (u, 3)); R("100k", en, G, sheet, (u, 12))
buckboost("U7", "L2", "SYS_EN", "V3V3", "SYS_PG", "180k 1%", (24.0, 38.0, 180), S)
R("100k", "V3V3", "SYS_PG", S, ("U7", 14))
buckboost("U8", "L3", "MDM_EN", "V3V8", None or "-", "150k 1%", (67.0, 24.0, 0), S)
for i in "12": part(f"C{900+int(i)}", "330uF 6.3V", "Capacitor_Tantalum_SMD:CP_EIA-7343-31_Kemet-D", {1: "V3V8", 2: G}, S, mpn="T520D337M006ATE015", near=("U8", 4), names={1: "+", 2: "-"})
for u, on, out, near in (("U9", "GNSS_EN", "V3_GNSS", ("U13", 8)), ("U10", "LORA_EN", "V3_LORA", ("U14", 3))):
    ic(u, "TPS22917", SOT6, f"""1 VIN V3V3
2 GND GND
3 ON {on}
4 CT {u}_CT
5 QOD {out}
6 VOUT {out}""", S, mpn="TPS22917DBVR", near=near)
    R("100k", on, G, S, (u, 3)); C("1nF", f"{u}_CT", S, (u, 4)); C("1uF", "V3V3", S, (u, 1))

# ---------------------------------------------------------------- 4 always-on nRF52840
S = "4 Always-on nRF52840"
nrf = {1: G, 2: G, 15: G, 33: G, 55: G, 28: "V3_AON", 30: "V3_AON", 51: "SWDIO", 53: "SWDCLK", 40: "NRF_RST",
       17: "XL1", 18: "XL2", 3: "CAR_EN", 4: "TAMPER", 6: "IGN_SNS", 8: "NTC_DRV", 10: "VCAR_ADC", 12: "VBAT_ADC", 14: "NTC_ADC",
       16: "CHG_EN", 20: "CHG_ACT_N", 22: "CHG_DONE_N", 23: "ACC_INT", 24: "ACC_SDA", 26: "ACC_SCL",
       37: "PG_N", 39: "SYS_EN", 41: "N2E", 44: "E2N_N", 46: "WAKE", 48: "ALIVE_N"}
nm = dict(l.split("=") for l in """1=GND 2=GND 3=P1.10 4=P1.11 5=P1.12 6=P1.13 7=P1.14 8=P1.15 9=P0.03 10=P0.29 11=P0.02 12=P0.31 13=P0.28 14=P0.30 15=GND
16=P0.27 17=P0.00 18=P0.01 19=P0.26 20=P0.04 21=P0.05 22=P0.06 23=P0.07 24=P0.08 25=P1.08 26=P1.09 27=P0.11 28=VDD 29=P0.12 30=VDDH 31=DCCH 32=VBUS 33=GND
34=D- 35=D+ 36=P0.14 37=P0.13 38=P0.16 39=P0.15 40=P0.18 41=P0.17 42=P0.19 43=P0.21 44=P0.20 45=P0.23 46=P0.22 47=P1.00 48=P0.24 49=P0.25 50=P1.02 51=SWDIO
52=P0.09 53=SWDCLK 54=P0.10 55=GND 56=P1.04 57=P1.06 58=P1.07 59=P1.05 60=P1.03 61=P1.01""".split())
part("U11", "MDBT50Q-1MV2", "RF_Module:Raytac_MDBT50Q", {i: nrf.get(i) for i in range(1, 62)}, S, mpn="MDBT50Q-1MV2", at=(52.0, 8.2, 0), names=nm)
C("100nF", "V3_AON", S, ("U11", 28)); C("4.7uF", "V3_AON", S, ("U11", 30), "0603")
part("Y1", "32.768kHz", "Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm", {1: "XL1", 2: "XL2"}, S, mpn="9pF 20ppm 3215", near=("U11", 17))
C("12pF", "XL1", S, ("Y1", 1)); C("12pF", "XL2", S, ("Y1", 2))
R("1M", "VBAT", "VBAT_ADC", S, ("U11", 12)); R("1M", "VBAT_ADC", G, S, ("U11", 12)); C("100nF", "VBAT_ADC", S, ("U11", 12))
part("TH1", "10k NTC", "Resistor_SMD:R_0402_1005Metric", {1: "NTC_ADC", 2: G}, S, mpn="NCP15XH103F03RC", near=("J2", 3), note="Board temperature, second check on charging")
R("10k 1%", "NTC_DRV", "NTC_ADC", S, ("U11", 14))
ic("U12", "LIS3DH", "Package_LGA:LGA-16_3x3mm_P0.5mm_LayoutBorder3x5y", """1 VDD_IO V3_AON
2..3 NC -
4 SCL ACC_SCL
5 GND GND
6 SDA ACC_SDA
7 SA0 GND
8 CS V3_AON
9 INT2 -
10 GND GND
11 INT1 ACC_INT
12 GND GND
13 ADC3 -
14 VDD V3_AON
15 ADC2 -
16 ADC1 -""", S, mpn="LIS3DHTR", near=("U11", 26))
C("100nF", "V3_AON", S, ("U12", 1)); C("10uF", "V3_AON", S, ("U12", 14), "0603")
R("10k", "V3_AON", "ACC_SDA", S, ("U12", 6)); R("10k", "V3_AON", "ACC_SCL", S, ("U12", 4))
part("SW1", "Lid tamper", "Button_Switch_SMD:SW_SPST_PTS645", {1: "TAMPER", 2: G}, S, mpn="PTS645 5.0mm tall, SMD", at=(50.0, 51.0, 0))
R("2.2M", "V3_AON", "TAMPER", S, ("U11", 4)); C("1nF", "TAMPER", S, ("U11", 4))
part("J4", "nRF SWD", "Connector:Tag-Connect_TC2030-IDC-NL_2x03_P1.27mm_Vertical", {1: "V3_AON", 2: "SWDIO", 3: "NRF_RST", 4: "SWDCLK", 5: G, 6: None}, S,
     mpn="none (TC2030-NL cable)", near=("U11", 53), names={1: "VCC", 2: "SWDIO", 3: "RESET", 4: "SWCLK", 5: "GND", 6: "SWO"})
R("1k", "SYS_PG", "PG_N", S, ("U11", 37)); R("1k", "E2N", "E2N_N", S, ("U11", 44)); R("1k", "ALIVE", "ALIVE_N", S, ("U11", 48))
R("1k", "N2E", "N2E_E", S, ("U11", 41)); R("1k", "WAKE", "WAKE_E", S, ("U11", 46))

# ---------------------------------------------------------------- 5 ESP32-S3
S = "5 ESP32-S3"
esp = {1: (G, "GND"), 2: ("V3V3", "3V3"), 3: ("ESP_RST", "EN"), 4: ("LORA_NSS", "IO4"), 5: ("LORA_SCK", "IO5"), 6: ("LORA_MOSI", "IO6"),
       7: ("LORA_MISO", "IO7"), 8: ("LORA_RST", "IO15"), 9: ("LORA_BUSY", "IO16"), 10: ("LORA_DIO1", "IO17"), 11: ("LORA_EN", "IO18"),
       12: (None, "IO8"), 13: ("USB_DM", "IO19"), 14: ("USB_DP", "IO20"), 15: (None, "IO3"), 16: (None, "IO46"), 17: ("MDM_EN", "IO9"),
       18: ("MDM_PWR", "IO10"), 19: ("MDM_RST", "IO11"), 20: ("MDM_TX33", "IO12"), 21: ("MDM_RX33", "IO13"), 22: ("MDM_RTS33", "IO14"),
       23: ("MDM_CTS33", "IO21"), 24: ("N2E_E", "IO47"), 25: ("E2N", "IO48"), 26: (None, "IO45"), 27: ("ESP_BOOT", "IO0"),
       28: (None, "IO35"), 29: (None, "IO36"), 30: (None, "IO37"), 31: ("GNSS_EN", "IO38"), 32: ("GNSS_TX", "IO39"), 33: ("GNSS_RX", "IO40"),
       34: ("GNSS_PPS", "IO41"), 35: ("WAKE_E", "IO42"), 36: ("DBG_RX", "RXD0"), 37: ("DBG_TX", "TXD0"), 38: ("ALIVE", "IO2"), 39: ("EXT_CS", "IO1"),
       40: (G, "GND"), 41: (G, "EP")}
part("U15", "ESP32-S3-WROOM-1-N16R8", "RF_Module:ESP32-S3-WROOM-1", {k: v[0] for k, v in esp.items()}, S, mpn="ESP32-S3-WROOM-1-N16R8",
     at=(87.1, 27.5, 270), names={k: v[1] for k, v in esp.items()})
C("22uF", "V3V3", S, ("U15", 2), "0805"); C("100nF", "V3V3", S, ("U15", 2)); R("10k", "V3V3", "ESP_RST", S, ("U15", 3)); C("1uF", "ESP_RST", S, ("U15", 3))
part("J5", "LAN / CAN expansion", "Connector_PinHeader_2.54mm:PinHeader_2x04_P2.54mm_Vertical",
     {1: "V3V3", 2: G, 3: "LORA_SCK", 4: "LORA_MISO", 5: "LORA_MOSI", 6: "EXT_CS", 7: "DBG_TX", 8: "DBG_RX"}, S, mpn="not fitted", at=(64.6, 8.0, 0), dnp=True,
     names={1: "3V3", 2: "GND", 3: "SCK", 4: "MISO", 5: "MOSI", 6: "CS", 7: "TX", 8: "RX"}, note="Future wired Ethernet or CAN board")

# ---------------------------------------------------------------- 6 modem
S = "6 4G modem"
lena = {4: "V1V8", 12: "MDM_TX18", 13: "MDM_RX18", 10: "MDM_RTS18", 11: "MDM_CTS18", 15: "MDM_PWR_N", 17: "MDM_VUSB", 18: "MDM_RST_N", 28: "MDM_UDM", 29: "MDM_UDP",
        33: "MDM_BOOT", 38: "SIM_CLK", 39: "SIM_IO", 40: "SIM_RST", 41: "SIM_VCC", 51: "V3V8", 52: "V3V8", 53: "V3V8", 56: "RF_4G_M"}
ln = {2: "V_BCKP", 4: "V_INT", 6: "DSR", 7: "RI", 8: "DCD", 9: "DTR", 10: "RTS", 11: "CTS", 12: "TXD(in)", 13: "RXD(out)", 15: "PWR_ON", 16: "GPIO1", 17: "VUSB_DET", 18: "RESET_N",
      19: "GPIO6", 23: "GPIO2", 24: "GPIO3", 25: "GPIO4", 26: "SDA", 27: "SCL", 28: "USB_D-", 29: "USB_D+", 33: "USB_BOOT", 34: "I2S_WA", 35: "I2S_TXD", 36: "I2S_CLK", 37: "I2S_RXD",
      38: "SIM_CLK", 39: "SIM_IO", 40: "SIM_RST", 41: "VSIM", 42: "GPIO5", 51: "VCC", 52: "VCC", 53: "VCC", 56: "ANT", 59: "ANT_DET", 97: "RFCTRL1", 98: "RFCTRL2",
      **{i: "RSVD" for i in (21, 31, 44, 45, 46, 47, 48, 49, 62, 99, 100)}}
part("U16", "LENA-R8001", "tracker:ublox_LENA-R8", {i: (lena.get(i) if i in ln else G) for i in range(1, 101)}, S, mpn="LENA-R8001-00C", at=(45.0, 32.4, 0),
     names={i: ln.get(i, "GND") for i in range(1, 101)})
C("100nF", "V3V8", S, ("U16", 53)); C("56pF", "V3V8", S, ("U16", 52)); C("10uF", "V3V8", S, ("U16", 51), "0805")
C("100nF", "V1V8", S, ("U17", 1))
ic("U17", "TXB0104", "Package_SO:TSSOP-14_4.4x5mm_P0.65mm", """1 VCCA V1V8
2 A1 MDM_TX18
3 A2 MDM_RX18
4 A3 MDM_RTS18
5 A4 MDM_CTS18
6 NC -
7 GND GND
8 OE V1V8
9 NC -
10 B4 MDM_CTS33
11 B3 MDM_RTS33
12 B2 MDM_RX33
13 B1 MDM_TX33
14 VCCB V3V3""", S, mpn="TXB0104PWR", at=(24.0, 25.5, 180))
C("100nF", "V3V3", S, ("U17", 14))
part("Q4", "2N7002", SOT3, {1: "MDM_PWR", 2: G, 3: "MDM_PWR_N"}, S, mpn="2N7002", near=("U16", 15), names={1: "G", 2: "S", 3: "D"}); R("100k", "MDM_PWR", G, S, ("Q4", 1))
part("Q5", "2N7002", SOT3, {1: "MDM_RST", 2: G, 3: "MDM_RST_N"}, S, mpn="2N7002", near=("U16", 18), names={1: "G", 2: "S", 3: "D"}); R("100k", "MDM_RST", G, S, ("Q5", 1))
part("J6", "nano SIM", "tracker:GCT_SIM8060", {1: "SIM_VCC", 2: "SIM_RST", 3: "SIM_CLK", 5: G, 6: None, 7: "SIM_IO", "SH": G}, S, mpn="GCT SIM8060-6-0-14-00", at=(67.0, 46.0, 0),
     names={1: "VCC", 2: "RST", 3: "CLK", 5: "GND", 6: "VPP", 7: "IO", "SH": "SHIELD"})
C("100nF", "SIM_VCC", S, ("J6", 1))
ic("U18", "ESDA6V1BC6", SOT6, """1 T1 SIM_VCC
2 COM GND
3 T2 SIM_RST
4 T3 SIM_CLK
5 COM GND
6 T4 SIM_IO""", S, mpn="ESDA6V1BC6", near=("J6", 5))
UFL = "Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical"
def rf(j, name, mod, conn, at, near):
    part(j, name, UFL, {1: conn, 2: G}, S, mpn="U.FL-R-SMT-1", at=at, names={1: "RF", 2: "GND"})
    R("0R", mod, conn, S, near, mpn="0R RF link"); C("DNP", mod, S, near, dnp=True); C("DNP", conn, S, (j, 1), dnp=True)
rf("J7", "4G antenna", "RF_4G_M", "RF_4G", (41.0, 12.5, 90), ("U16", 64))

# ---------------------------------------------------------------- 7 GNSS and LoRa
S = "7 GNSS and LoRa"
ic("U13", "MAX-M10S", "RF_GPS:ublox_MAX", """1 GND GND
2 TXD GNSS_TX
3 RXD GNSS_RX
4 TIMEPULSE GNSS_PPS
5 EXTINT -
6 V_BCKP GNSS_BK
7 V_IO V3_GNSS
8 VCC V3_GNSS
9 RESET_N -
10 GND GND
11 RF_IN RF_GNSS_M
12 GND GND
13 LNA_EN -
14 VCC_RF GNSS_VRF
15 VIO_SEL -
16 SDA -
17 SCL -
18 SAFEBOOT_N -""", S, mpn="MAX-M10S-00B", at=(84.0, 46.5, 0))
C("100nF", "V3_GNSS", S, ("U13", 8)); C("10uF", "V3_GNSS", S, ("U13", 7), "0603")
R("0R", "V3_AON", "GNSS_BK", S, ("U13", 6)); C("100nF", "GNSS_BK", S, ("U13", 6))
part("J8", "GNSS antenna", UFL, {1: "RF_GNSS", 2: G}, S, mpn="U.FL-R-SMT-1", at=(94.0, 45.6, 0), names={1: "RF", 2: "GND"})
C("47pF", "RF_GNSS_M", S, ("U13", 11), b="RF_GNSS")
R("10R", "GNSS_VRF", "GNSS_BIAS", S, ("U13", 14)); part("L4", "27nH", "Inductor_SMD:L_0402_1005Metric", {1: "GNSS_BIAS", 2: "RF_GNSS"}, S, mpn="LQG15HS27NJ02", near=("U13", 12))
C("10nF", "GNSS_BIAS", S, ("L4", 1))
ic("U14", "Ra-01SH", "tracker:AiThinker_Ra-01SH", """1 ANT RF_LORA_M
2 GND GND
3 3V3 V3_LORA
4 RESET LORA_RST
5 TXEN -
6 DIO1 LORA_DIO1
7 DIO2 -
8 DIO3 -
9 GND GND
10 BUSY LORA_BUSY
11 RXEN -
12 SCK LORA_SCK
13 MISO LORA_MISO
14 MOSI LORA_MOSI
15 NSS LORA_NSS
16 GND GND""", S, mpn="Ra-01SH", at=(83.0, 9.05, 0), note="Module switches its own antenna from DIO2, so TXEN and RXEN must stay unconnected")
C("10uF", "V3_LORA", S, ("U14", 3), "0805"); C("100nF", "V3_LORA", S, ("U14", 3))
rf("J9", "LoRa antenna", "RF_LORA_M", "RF_LORA", (66.0, 3.6, 90), ("U14", 1))

for n, near in (("V12_SW", ("U2", 2)), ("V5", ("L1", 2)), ("VBAT", ("F2", 2)), ("V3_AON", ("U6", 2)), ("V3V3", ("U7", 4)), ("V3V8", ("U8", 4)), ("GND", ("U7", 2)), ("GND", ("U8", 2)),
                ("ESP_BOOT", ("U15", 27)), ("ESP_RST", ("U15", 3)), ("DBG_TX", ("U15", 37)), ("DBG_RX", ("U15", 36)),
                ("V1V8", ("U16", 4)), ("MDM_UDP", ("U16", 29)), ("MDM_UDM", ("U16", 28)), ("MDM_VUSB", ("U16", 17)), ("MDM_BOOT", ("U16", 33)), ("MDM_PWR_N", ("U16", 15))):
    TP(n, near, "5 ESP32-S3" if n[:3] in ("ESP", "DBG") else "6 4G modem" if n[:3] in ("MDM", "V1V") else "3 Supplies")

def nets():
    d = {}
    for p in P:
        for k, n in p["pins"].items():
            if n and n != "-": d.setdefault(n, []).append((p["ref"], k))
            elif n == "-": p["pins"][k] = None
    return d
if __name__ == "__main__":
    d = nets(); single = {n: v for n, v in d.items() if len(v) < 2}
    refs = [p["ref"] for p in P]; assert len(refs) == len(set(refs))
    print(len(P), "parts", len(d), "nets; single-pin nets:", single)
