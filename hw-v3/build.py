"""Generate the Pi-cemaker UPS v3 PCB (STM32G0B1: USB + two UCPD ports). Run with KiCad's bundled python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 hw-v3/build.py
Adapted from power-monitor/hw/build.py. The PCB is the source of truth: nets are assigned here and
schematic.py derives the schematic from it. See DESIGN.md for the circuit.
"""
import heapq, math, os, re, sys
import numpy as np
import pcbnew as K

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/"
mm = K.FromMM
def V(x, y): return K.VECTOR2I(mm(x), mm(y))
def xy(p): return (K.ToMM(p.x), K.ToMM(p.y))

W, H = 100.0, 58.0
SIG_W, CLEAR = 0.15, 0.15      # 0.4 mm-pitch BQ25798 needs fine signals; JLC min is 0.127/0.127
FP = {
    "r":    ("Resistor_SMD", "R_0603_1608Metric"),
    "c":    ("Capacitor_SMD", "C_0603_1608Metric"),
    "cb":   ("Capacitor_SMD", "C_0805_2012Metric"),
    "c6":   ("Capacitor_SMD", "C_0603_1608Metric"),
    "r6":   ("Resistor_SMD", "R_0603_1608Metric"),
    "c4":   ("Capacitor_SMD", "C_0402_1005Metric"),
    "r4":   ("Resistor_SMD", "R_0402_1005Metric"),
    "led":  ("LED_SMD", "LED_0603_1608Metric"),
    "l":    ("Inductor_SMD", "L_Bourns_SRP7028A_7.3x6.6mm"),
    "usbc": ("Connector_USB", "USB_C_Receptacle_HRO_TYPE-C-31-M-12"),
    "sw":   ("Button_Switch_SMD", "SW_Push_1P1T_XKB_TS-1187A"),
    "bat":  ("Battery", "BatteryHolder_Keystone_1042_1x18650"),
}
P = 1.6   # resistor stack pitch

b = K.BOARD()
b.SetCopperLayerCount(2)
ds = b.GetDesignSettings()
nc = ds.m_NetSettings.GetDefaultNetclass()
nc.SetClearance(mm(CLEAR)); nc.SetTrackWidth(mm(SIG_W)); nc.SetViaDiameter(mm(0.6)); nc.SetViaDrill(mm(0.3))

nets = {}
def net(name):
    if name not in nets:
        n = K.NETINFO_ITEM(b, name); b.Add(n); nets[name] = n
    return nets[name]

# ponytail: KiCad's 3D library lacks these models; similar-sized stand-ins so the STEP is usable for case design.
# J4's JST VH has no stand-in and is missing from the STEP.
MODEL_STANDIN = {
    "USB_C_Receptacle_HRO_TYPE-C-31-M-12": "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal",
    "L_Bourns_SRP7028A_7.3x6.6mm": "L_Coilcraft_XAL7030-102",
    "Texas_RQM0029A_VQFN-29_4x4mm_P0.4mm": "QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm",
}

def place(key, ref, value, x, y, rot=0, pads=None, name=None):
    lib, nm = (key, name) if name else FP[key]
    fp = K.FootprintLoad(LIB + lib + ".pretty", nm)
    ms = fp.Models()   # iterating yields copies; assign back by index
    for i in range(len(ms)):
        m = ms[i]
        for a, z in MODEL_STANDIN.items(): m.m_Filename = m.m_Filename.replace(a, z)
        ms[i] = m
    fp.SetReference(ref); fp.SetValue(value)
    fp.SetPosition(V(x, y)); fp.SetOrientationDegrees(rot)
    fp.Value().SetVisible(False)
    b.Add(fp)
    for num, n in (pads or {}).items():
        for p in fp.Pads():
            if p.GetNumber() == num: p.SetNet(net(n))
    return fp

def two(key, ref, value, x, y, rot, n1, n2):   # 2-pad part: pad 1 is -x at rot 0
    return place(key, ref, value, x, y, rot, {"1": n1, "2": n2})

def pad(fp, num): return [p for p in fp.Pads() if p.GetNumber() == num][0]

COPPER = []   # every track/via this script adds, so a routing pass can be ripped up

def track(pts, netname, layer=K.F_Cu, w=SIG_W):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if (x1, y1) == (x2, y2): continue
        t = K.PCB_TRACK(b); t.SetStart(V(x1, y1)); t.SetEnd(V(x2, y2))
        t.SetWidth(mm(w)); t.SetLayer(layer); t.SetNet(net(netname)); b.Add(t); COPPER.append(t)

def via(x, y, netname):
    v = K.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetDrill(mm(0.3)); v.SetWidth(mm(0.6))
    v.SetNet(net(netname)); b.Add(v); COPPER.append(v)

def silk(text, x, y, size=1.0, rot=0):
    t = K.PCB_TEXT(b); t.SetText(text); t.SetPosition(V(x, y)); t.SetLayer(K.F_SilkS)
    t.SetTextSize(V(size, size)); t.SetTextThickness(mm(size * 0.15)); t.SetTextAngleDegrees(rot)
    b.Add(t)

# ---------------------------------------------------------------- outline
# Corners rounded to R (centred on the mounting holes) so the board drops into a case with radiused inside corners.
R, D = 3.0, 3.0 * (1 - 0.5 ** 0.5)
for (x1, y1), (x2, y2) in [((R, 0), (W - R, 0)), ((W, R), (W, H - R)), ((W - R, H), (R, H)), ((0, H - R), (0, R))]:
    s = K.PCB_SHAPE(b); s.SetShape(K.SHAPE_T_SEGMENT); s.SetStart(V(x1, y1)); s.SetEnd(V(x2, y2))
    s.SetLayer(K.Edge_Cuts); s.SetWidth(mm(0.1)); b.Add(s)
for (x1, y1), (xm, ym), (x2, y2) in [((0, R), (D, D), (R, 0)), ((W - R, 0), (W - D, D), (W, R)),
                                     ((W, H - R), (W - D, H - D), (W - R, H)), ((R, H), (D, H - D), (0, H - R))]:
    s = K.PCB_SHAPE(b); s.SetShape(K.SHAPE_T_ARC); s.SetArcGeometry(V(x1, y1), V(xm, ym), V(x2, y2))
    s.SetLayer(K.Edge_Cuts); s.SetWidth(mm(0.1)); b.Add(s)

# ---------------------------------------------------------------- input: J1 USB-C -> STM32 UCPD1 (PD sink)
USB_PWR = {"A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS"}
USB_GND = {k: "GND" for k in ("A1", "A12", "B1", "B12", "SH")}
place("usbc", "J1", "USB-C in", 2.7, 22, -90, {**USB_PWR, **USB_GND, "A5": "CC1", "B5": "CC2"})   # mouth on the left edge
# ponytail: J1 D+/D- left open. They only feed BQ25798 BC1.2 detection for legacy 5 V chargers, and
# interleaved A6/A7/B6/B7 at 0.5 mm pitch can't be crossed on 2 layers here.
two("c6", "C1", "1u 25V", 11, 27.5, 0, "VBUS", "GND")

# ---------------------------------------------------------------- charger: BQ25798
BX, BY = 30.0, 20.0
BAT_X, BAT_Y1, BAT_Y2 = 49.0, 13.5, 36.5     # holder centres (back side); x dodges front parts with the locating holes
J4_X, J4_Y = 14.0, 52.5    # below the holders: its pins must not land under them
place("Package_DFN_QFN", "U2", "BQ25798", BX, BY, 0,
      {"2": "VBUS", "3": "VBUS", "4": "BTST1", "5": "REGN", "8": "VBUS", "9": "VBUS",
       "10": "GND", "11": "GND", "13": "CE", "14": "SCL", "15": "SDA", "16": "TS", "17": "ILIM", "18": "BATP",
       "19": "BTST2", "20": "PROG", "21": "CHG_INT", "22": "BAT", "23": "BAT", "24": "SDRV", "25": "SYS", "26": "SW2",
       "27": "GND", "28": "SW1", "29": "PMID"},
      "Texas_RQM0029A_VQFN-29_4x4mm_P0.4mm")   # STAT, QON open: no LED. No ship FET, so SDRV gets C29 (datasheet)
two("l", "L1", "1u", BX, BY - 11.7, 0, "SW1", "SW2")
two("cb", "C2", "10u 25V", BX - 7.8, BY - 1.95, 90, "VBUS", "GND")
two("cb", "C3", "10u 25V", BX - 5.85, BY - 5.85, 180, "PMID", "GND")
two("cb", "C4", "10u 25V", BX - 9.1, BY - 9.1, 90, "PMID", "GND")
two("cb", "C5", "22u 16V", BX + 5.85, BY - 5.85, 0, "SYS", "GND")
two("cb", "C6", "22u 16V", BX + 9.1, BY - 9.1, 90, "SYS", "GND")
two("cb", "C7", "10u 16V", BX + 6.5, BY + 0.65, 90, "BAT", "GND")
two("c6", "C8", "4u7", BX - 5.2, BY + 1.95, 270, "REGN", "GND")
two("c6", "C9", "47n", BX - 5.2, BY - 3.25, 0, "BTST1", "SW1")
two("c6", "C10", "47n", BX + 5.2, BY - 2.6, 0, "SW2", "BTST2")
two("r6", "R3", "10k", BX - 1.3, BY + 5.85, 90, "CE", "GND")          # charge enabled; firmware can still stop it
two("r6", "R4", "PROG 2S", BX + 9.75, BY + 3.25, 0, "PROG", "GND")   # (verify): sets 2S at power-up
two("r6", "R5", "ILIM hi", BX + 9.75, BY + 5.33, 0, "REGN", "ILIM")
two("r6", "R6", "ILIM lo", BX + 9.75, BY + 7.41, 0, "ILIM", "GND")
two("r6", "R7", "5k23", BX + 9.75, BY + 9.49, 0, "REGN", "TS")
two("r6", "R8", "30k1", BX + 9.75, BY + 11.57, 0, "TS", "GND")
# Datasheet extras: BATP senses the cell through 100R, SDRV needs 1 nF with no ship FET, 100n at VBUS/PMID/SYS by the pins.
two("r4", "R29", "100R", BX + 3.1, BY + 5.6, 270, "BATP", "BAT")
two("c4", "C29", "1n 50V", BX + 3.05, BY - 3.6, 90, "SDRV", "GND")
two("c4", "C30", "100n", BX - 3.4, BY + 3.2, 0, "VBUS", "GND")
two("c4", "C31", "100n", BX - 2.6, BY - 3.4, 90, "PMID", "GND")
two("c4", "C32", "100n", BX + 1.4, BY - 4.1, 90, "SYS", "GND")

# ---------------------------------------------------------------- 5V1 buck: TPS565208
UX, UY = 48.0, 14.0
place("Package_TO_SOT_SMD", "U3", "TPS565208", UX, UY, 0,
      {"1": "GND", "2": "SW3", "3": "SYS", "4": "FB", "5": "5V_EN", "6": "BST3"}, "SOT-23-6")
two("l", "L2", "2u2", UX + 3, UY - 8, 0, "SW3", "+5V")
two("c", "C11", "100n", UX + 3.2, UY - 2.6, 0, "SW3", "BST3")
two("cb", "C12", "10u 25V", UX - 4, UY + 0.5, 90, "SYS", "GND")
two("cb", "C13", "10u 25V", UX - 6.5, UY + 0.5, 90, "SYS", "GND")
two("cb", "C14", "22u 10V", UX + 9, UY - 6.5, 90, "+5V", "GND")
two("cb", "C15", "22u 10V", UX + 11.5, UY - 6.5, 90, "+5V", "GND")
two("r", "R9", "57k6", UX + 4, UY + 0.5, 180, "+5V", "FB")
two("r", "R10", "10k", UX + 4, UY + 0.5 + P, 0, "FB", "GND")
# Pulled down: the Pi's 5 V stays off until the firmware drives PB12 high, so it only starts from J1 power once the MCU
# runs. (verify) TPS565208 EN has an internal pull-up current; 10k must still hold it below the EN low threshold.
two("r", "R11", "10k", UX + 4, UY + 0.5 + 2 * P, 180, "GND", "5V_EN")

# ---------------------------------------------------------------- 3V3 LDO (always on, from SYS)
place("Package_TO_SOT_SMD", "U7", "MCP1703A-3302", 44, 37, 0, {"1": "GND", "2": "+3V3", "3": "SYS"}, "SOT-23")
two("c", "C25", "1u 25V", 40.5, 37, 90, "SYS", "GND")
two("c", "C26", "1u", 47.5, 37, 90, "+3V3", "GND")

# ---------------------------------------------------------------- output: J2 USB-C to the Pi
j2 = place("usbc", "J2", "USB-C to Pi", W - 2.7, 22, 90, {"A4": "+5V", "A9": "+5V", "B4": "+5V", "B9": "+5V", **USB_GND,
      "A5": "CC1_OUT", "B5": "CC2_OUT", "A6": "DP_OUT", "B6": "DP_OUT", "A7": "DM_OUT", "B7": "DM_OUT"})
for p in j2.Pads():   # shell lugs sit on the board edge, where one thermal spoke is all that fits: tie them solid
    if p.GetNumber() == "SH": p.SetLocalZoneConnection(K.ZONE_CONNECTION_FULL)
# CC1_OUT/CC2_OUT go to UCPD2, which presents Rp and speaks PD as a source (5 V / 5 A PDO with a 5 A e-marked
# cable). VCONN for the e-marker: Q2/Q3 put 3V3 on the CC pin not used for comms (verify 3.0 V is enough
# for the cable). Gates pulled up: off while the MCU is in reset.
for q, r, y, rx, ry, rr, n in (("Q2", "R12", 15, 86, 11.5, 0, "1"), ("Q3", "R13", 32.5, 89.5, 32.5, 90, "2")):
    place("Package_TO_SOT_SMD", q, "AO3401A", 86, y, 0, {"1": f"VCONN{n}_EN", "2": "+3V3", "3": f"CC{n}_OUT"}, "SOT-23")
    two("r", r, "100k", rx, ry, rr, "+3V3", f"VCONN{n}_EN")
place("Package_TO_SOT_SMD", "U5", "USBLC6-2SC6", 86, 22, 0,
      {"1": "DP_OUT", "6": "DP_OUT", "3": "DM_OUT", "4": "DM_OUT", "2": "GND", "5": "+5V"}, "SOT-23-6")

# ---------------------------------------------------------------- STM32G0B1CBT6 (LQFP-48)
# Pin map in DESIGN.md. Crystal-less USB (HSI48 + CRS), flash on chip; an empty part boots the ROM DFU
# bootloader on PA11/PA12 (verify AN2606). UCPD1_DBCC1/2 tie to CC1/CC2 so the dead-battery Rd is there
# while the MCU is unpowered (verify).
MX, MY = 66.0, 28.0
st = {"4": "+3V3", "5": "+3V3", "6": "+3V3", "7": "GND", "10": "NRST",
      "11": "PA0", "12": "PA1", "13": "UART_TX", "14": "UART_RX", "15": "PA4", "16": "PA5", "17": "NTC_BRD",
      "19": "LED1", "20": "LED2", "21": "LED3", "22": "BTN", "23": "PWRBTN_DRV", "24": "5V_EN",
      "27": "CC2", "28": "CC1", "29": "CC1", "32": "CC2", "33": "DM_OUT", "34": "DP_OUT", "35": "SWDIO", "36": "SWCLK",
      "37": "VCONN1_EN", "38": "CC1_OUT", "40": "CC2_OUT", "42": "VCONN2_EN", "44": "CHG_INT", "45": "SCL", "46": "SDA"}
place("Package_QFP", "U4", "STM32G0B1CBT6", MX, MY, 0, st, "LQFP-48_7x7mm_P0.5mm")
two("c6", "C16", "100n", 59.2, 26.4, 90, "+3V3", "GND")
two("c6", "C17", "4u7", 57.6, 26.4, 90, "+3V3", "GND")
two("c6", "C18", "100n", 59.2, 29.6, 90, "+3V3", "GND")   # VREF+
two("c6", "C19", "100n", 57.6, 29.6, 90, "NRST", "GND")
two("r", "R18", "4k7", 36, 38, 0, "+3V3", "SDA")
two("r", "R19", "4k7", 36, 38 + P, 0, "+3V3", "SCL")
two("r", "R20", "10k", 36, 38 + 2 * P, 0, "+3V3", "CHG_INT")

# ---------------------------------------------------------------- Pi power button, LEDs, user button
place("Package_TO_SOT_SMD", "Q1", "2N7002", 88, 38, 0, {"1": "PWRBTN_DRV", "2": "GND", "3": "PI_PWR_BTN"}, "SOT-23")
two("r", "R21", "100k", 84, 38, 90, "PWRBTN_DRV", "GND")          # gate held off while the MCU is in reset
place("Connector_PinHeader_2.54mm", "J3", "Pi PWR_BTN", 95, 36, 0, {"1": "PI_PWR_BTN", "2": "GND"},
      "PinHeader_1x02_P2.54mm_Vertical")
for i, (n, colour) in enumerate([("LED1", "green"), ("LED2", "amber"), ("LED3", "red")]):
    two("led", f"D{i + 1}", colour, 76.6 + 2.6 * i, 55.6, 90, "GND", f"LED{i + 1}A")   # bottom edge: visible through a case slot
    two("r", f"R{22 + i}", "1k", 76.6 + 2.6 * i, 51.6, 90, f"LED{i + 1}A", n)
place("sw", "SW1", "TS-1187A-B-A-B", 88.6, 53.6, 0, {"1": "BTN", "2": "GND"})   # beside the LEDs, clear of H4. Held at boot: DFU

# ---------------------------------------------------------------- expansion: J6 header, SWD header J5, rail test pads
# J5 SWD: DNP 1x5 with the holes staggered +-0.127 mm so a bare header friction-fits for flashing, no solder.
j5 = place("Connector_PinHeader_2.54mm", "J5", "SWD", 87.0, 48.5, 90,
           {"1": "+3V3", "2": "GND", "3": "SWDIO", "4": "SWCLK", "5": "NRST"}, "PinHeader_1x05_P2.54mm_Vertical")
for p in j5.Pads():
    p.SetPosition(p.GetPosition() + V(0, 0.127 if int(p.GetNumber()) % 2 else -0.127))
# Below the holders, where THT pins don't hit them. USART2 (PA2/PA3), the I2C bus, four spare GPIO/ADC pins.
place("Connector_PinHeader_2.54mm", "J6", "EXP", 50, 53.5, 90,
      {"1": "+3V3", "2": "GND", "3": "UART_TX", "4": "UART_RX", "5": "SCL", "6": "SDA", "7": "PA0", "8": "PA1",
       "9": "PA4", "10": "PA5"}, "PinHeader_1x10_P2.54mm_Vertical")
# J7 HACK: DNP 1x5 for builders who wire things their own way. BTN parallels SW1 (front-panel button),
# INT is the charger interrupt, CE high stops charging (thermal switch, lid switch), EN low drops the Pi's 5 V
# whenever it's pulled low (the firmware drives PB12 high, so pull hard or use a switch). ponytail: no spare GPIO, PB8 starved the router.
place("Connector_PinHeader_2.54mm", "J7", "HACK", 31.5, 53.5, 90,
      {"1": "GND", "2": "BTN", "3": "CHG_INT", "4": "CE", "5": "5V_EN"}, "PinHeader_1x05_P2.54mm_Vertical")
b.FindFootprintByReference("J7").FindPadByNumber("1").SetLocalZoneConnection(K.ZONE_CONNECTION_FULL)  # tracks starve its spokes
for i, (n, x, y) in enumerate([("VBUS", 11, 31), ("SYS", 28, 52), ("BAT", 24, 52), ("+5V", 62, 7)]):
    place("TestPoint", f"TP{i + 1}", n, x, y, 0, {"1": n}, "TestPoint_Pad_D1.5mm")

# ---------------------------------------------------------------- cells: fit EITHER J4 (wired 2S pack) OR BT1+BT2
# Holders go on the back, under the electronics. Both on the same nets; fitting both puts two packs in parallel.
def back(fp): fp.Flip(fp.GetPosition(), K.FLIP_DIRECTION_TOP_BOTTOM); return fp
def dnp(fp):  # optional, hand-fitted: off the PCBA BOM and pos file
    fp.SetDNP(True); fp.SetExcludedFromBOM(True); fp.SetExcludedFromPosFiles(True); return fp
for r in ("J3", "J5", "J6", "J7"): dnp(b.FindFootprintByReference(r))   # headers: solder on if you use them
dnp(back(place("bat", "BT1", "18650", BAT_X, BAT_Y1, 0, {"1": "BAT_HOLDER", "2": "CELL_MID"})))
dnp(back(place("bat", "BT2", "18650", BAT_X, BAT_Y2, 180, {"1": "CELL_MID", "2": "BAT_N"})))
# 2S protector for bare holder cells: HY2120 opens back-to-back N-FETs in BT2's negative lead (B- -> Q4 -> Q5 -> GND).
# J4 lands straight on GND/BAT: a wired pack brings its own BMS. ponytail: no balancing, as with protected cells.
# OV 4.28 V, UV 2.9 V, overcurrent >= 10 A (200 mV across 2x AON7544), short circuit at 1.0 V.
SON = ("Package_SON", "VSON-8_3.3x3.3mm_P0.65mm_NexFET")   # pads 1-3 S, 4 G, 5 D (merged drain + tab)
place("Package_SON", "Q4", "AON7544", 14, 40, 0, {"1": "BAT_N", "2": "BAT_N", "3": "BAT_N", "4": "BMS_DO", "5": "BMS_D"}, SON[1])
place("Package_SON", "Q5", "AON7544", 19, 40, 180, {"1": "GND", "2": "GND", "3": "GND", "4": "BMS_CO", "5": "BMS_D"}, SON[1])
for q in ("Q4", "Q5"):   # stock pads leave 0.14 mm gaps; AON7544's own land pattern is 0.45 mm wide
    for p in b.FindFootprintByReference(q).Pads():
        if p.GetNumber() in ("1", "2", "3", "4"): p.SetSize(V(0.63, 0.48))
place("Package_TO_SOT_SMD", "U8", "HY2120-CB", 16.5, 45, 0,
      {"1": "BMS_DO", "2": "BMS_CO", "3": "BMS_CS", "4": "BMS_VC", "5": "BMS_VDD", "6": "BAT_N"}, "SOT-23-6")
two("r", "R25", "330", 24, 37, 0, "BAT_HOLDER", "BMS_VDD")
# JP1 (bridged): cut it to take the holder stack and its protector off BAT, e.g. when J4 carries a wired pack.
jp1 = place("Jumper", "JP1", "BAT holder", 13.5, 13.5, 90, {"1": "BAT_HOLDER", "2": "BAT"}, "SolderJumper-2_P1.3mm_Bridged2Bar_Pad1.0x1.5mm")
jp1.SetExcludedFromBOM(True); jp1.SetExcludedFromPosFiles(True)   # copper only, nothing to place
two("r", "R26", "330", 24, 37 + P, 0, "CELL_MID", "BMS_VC")
two("r", "R27", "2k", 24, 37 + 2 * P, 0, "BMS_CS", "GND")
two("c", "C27", "100n", 24, 37 + 3 * P, 0, "BMS_VDD", "BAT_N")
two("c", "C28", "100n", 24, 37 + 4 * P, 0, "BMS_VC", "BAT_N")
# Two NTCs on separate pins, so both can be fitted. TH1 (top, assembled) reads board temperature on PA6 through R28.
# TH2 (back, beside the cell ends, DNP, 1206 for the iron) is the optional cell NTC on the charger's TS pin. Without it
# TS sits at the R7/R8 divider (85 % REGN, reads below 0 °C), and firmware sets TS_IGNORE so charging still runs.
dnp(back(place("Resistor_SMD", "TH2", "10k NTC", 96.5, 30, 90, {"1": "TS", "2": "GND"}, "R_1206_3216Metric")))
place("Resistor_SMD", "TH1", "10k NTC", 65, 36.5, 0, {"1": "NTC_BRD", "2": "GND"}, "R_0603_1608Metric")
two("r", "R28", "10k", 65, 39, 0, "+3V3", "NTC_BRD")
# J4: 2S pack with its own BMS, P- / P+. VH (10 A) not XH (3 A): a Pi 5 can pull ~4 A from the pack.
# TH1 stays fitted and then reads board temperature, not the cells'.
dnp(place("Connector_JST", "J4", "2S pack", J4_X, J4_Y, 0, {"1": "GND", "2": "BAT"}, "JST_VH_B2P-VH_1x02_P3.96mm_Vertical"))  # THT: cheaper to hand-fit

HOLES = [(3, 3), (W - 3, 3), (3, H - 3), (W - 3, H - 3)]
for i, (x, y) in enumerate(HOLES):
    place("MountingHole", f"H{i + 1}", "M2.5", x, y, 0, None, "MountingHole_2.7mm_M2.5")

silk("Pi-cemaker UPS v3", 79, 2.6, 1.2)

def logo(x0, y0):   # ../docs/logo.svg: mm units, stroked polylines only. Returns its silk bbox.
    svg = open(os.path.join(HERE, "..", "docs", "logo.svg")).read()
    xs, ys = [], []
    for w, pts in re.findall(r'stroke-width="([\d.]+)" points="([^"]+)"', svg):
        p = [(x0 + float(x), y0 + float(y)) for x, y in (q.split(",") for q in pts.split())]
        for (x1, y1), (x2, y2) in zip(p, p[1:]):
            s = K.PCB_SHAPE(b); s.SetShape(K.SHAPE_T_SEGMENT); s.SetStart(V(x1, y1)); s.SetEnd(V(x2, y2))
            s.SetLayer(K.F_SilkS); s.SetWidth(mm(float(w))); b.Add(s)
        xs += [x for x, _ in p]; ys += [y for _, y in p]
    return (min(xs), min(ys), max(xs), max(ys))
LOGO = logo(6.0, 2.0)   # top-left corner, clear of H1 and the PD IN block on both boards

# Bottom strip under the cells: OSHW logo (KiCad's own, drawn as board silk so it needs no footprint, BOM or pos line) and the repo URL.
def oshw(cx, cy):
    src = open(LIB + "Symbol.pretty/OSHW-Logo2_9.8x8mm_SilkScreen.kicad_mod").read()
    for pts in re.findall(r"\(fp_poly\s*\(pts(.*?)\)\s*\(stroke", src, re.S):
        p = K.SHAPE_POLY_SET(); p.NewOutline()
        for x, y in re.findall(r"\(xy ([-\d.]+) ([-\d.]+)\)", pts): p.Append(mm(cx - float(x)), mm(cy + float(y)))  # mirrored: read from below
        s = K.PCB_SHAPE(b); s.SetShape(K.SHAPE_T_POLY); s.SetPolyShape(p); s.SetFilled(True); s.SetWidth(0)
        s.SetLayer(K.B_SilkS); b.Add(s)
oshw(84, 52.5)   # left of the J6 row seen from below, clear of its holes
t = K.PCB_TEXT(b); t.SetText("github.com/georgestephanis/pi-cemaker"); t.SetPosition(V(38, 51.2)); t.SetLayer(K.B_SilkS)
t.SetMirrored(True); t.SetTextSize(V(1.0, 1.0)); t.SetTextThickness(mm(0.15)); b.Add(t)

# Function outlines: a plain rectangle round each block's courtyards where it touches no other part or block,
# else silk traced round the union of the courtyards (gaps under 2*CLOSE mm close up, square corners).
FPS = {f.GetReference(): f for f in b.GetFootprints()}
SQ, CLOSE, GAP = K.CORNER_STRATEGY_ALLOW_ACUTE_CORNERS, mm(0.8), mm(0.2)
def boxes(refs, m):
    u = K.SHAPE_POLY_SET()
    for r in (FPS[r].GetCourtyard(K.F_CrtYd).BBox() for r in refs if FPS[r].GetCourtyard(K.F_CrtYd).OutlineCount()):
        r.Inflate(m); u.NewOutline()
        for x, y in ((r.GetLeft(), r.GetTop()), (r.GetRight(), r.GetTop()), (r.GetRight(), r.GetBottom()), (r.GetLeft(), r.GetBottom())):
            u.Append(x, y)
    u.Simplify(); return u
def hits(a, c): x = K.SHAPE_POLY_SET(a); x.BooleanIntersection(c); return x.OutlineCount() > 0
GROUPS = [("SWD", ["J5"], ["3V3", "GND", "DIO", "CLK", "RST"]),
          ("PD IN", ["J1", "C1"], None),
          ("2S CHARGER", ["U2", "L1"] + [f"C{i}" for i in [*range(2, 11), *range(29, 33)]] + [f"R{i}" for i in (3, 4, 5, 6, 7, 8, 29)], None),
          ("5V1 BUCK", ["U3", "L2"] + [f"C{i}" for i in range(11, 16)] + ["R9", "R10", "R11"], None),
          ("3V3", ["U7", "C25", "C26"], None),
          ("STM32G0B1", ["U4"] + [f"C{i}" for i in range(16, 20)], None),
          ("EXP", ["J6"], ["3V3", "GND", "TX", "RX", "SCL", "SDA", "PA0", "PA1", "PA4", "PA5"]),
          ("HACK", ["J7"], ["GND", "BTN", "INT", "CE", "EN"]),
          ("I2C PULLUPS", ["R18", "R19", "R20"], None),
          ("TO PI + VCONN", ["J2", "U5", "Q2", "Q3", "R12", "R13"], None),
          ("PI PWR BTN", ["Q1", "R21", "J3"], None),
          ("STATUS", ["D1", "D2", "D3", "R22", "R23", "R24", "SW1"], None),
          ("BOARD NTC", ["TH1", "R28"], None),
          ("2S PROTECTION (BT1+BT2 ONLY)", ["Q4", "Q5", "U8", "JP1", "R25", "R26", "R27", "C27", "C28"], None),
          ("BATTERY: J4 OR BT1+BT2 (BACK), NEVER BOTH", ["J4"], None)]
def traced(refs, close):
    u = boxes(refs, mm(0.3) + mm(close)); u.Inflate(-mm(close), SQ, mm(0.01)); return u
def rect(refs):
    r = boxes(refs, mm(0.3)).BBox(); u = K.SHAPE_POLY_SET(); u.NewOutline()
    for x, y in ((r.GetLeft(), r.GetTop()), (r.GetRight(), r.GetTop()), (r.GetRight(), r.GetBottom()), (r.GetLeft(), r.GetBottom())):
        u.Append(x, y)
    return u
# Most regular first: the bounding rectangle, then traces that close ever smaller gaps. The last always fits.
LEVELS = [rect] + [lambda refs, c=c: traced(refs, c) for c in (4, 2.5, 1.5, 0.8)]
mine = {r for _, refs, _ in GROUPS for r in refs}
loose = boxes([r for r in FPS if r not in mine], GAP)     # parts in no block, plus the mounting holes
# a level that splits a block into more pieces than a loose trace does isn't more regular, so skip it
ok = {g: [i for i, f in enumerate(LEVELS) if f(refs).OutlineCount() <= traced(refs, 4).OutlineCount()] for g, refs, _ in GROUPS}
lvl = {g: ok[g][0] for g, _, _ in GROUPS}
def shape(g, refs): return LEVELS[lvl[g]](refs)
def crowded(g, refs):
    crowd = K.SHAPE_POLY_SET(loose)
    for h, hr, _ in GROUPS:
        if h != g: o = shape(h, hr); o.Inflate(GAP, SQ, mm(0.01)); crowd.BooleanAdd(o)
    return hits(shape(g, refs), crowd)
while True:   # one block steps down a level per pass, so two neighbours don't both drop to the tightest trace
    bad = [(lvl[g], g) for g, refs, _ in GROUPS if lvl[g] < ok[g][-1] and crowded(g, refs)]
    if not bad: break
    g = max(bad)[1]; lvl[g] = min(i for i in ok[g] if i > lvl[g])   # the already-loosest offender gives way first
shape = {g: shape(g, refs) for g, refs, _ in GROUPS}
def text(s, x, y, h=K.GR_TEXT_H_ALIGN_LEFT, v=K.GR_TEXT_V_ALIGN_BOTTOM):
    t = K.PCB_TEXT(b); t.SetText(s); t.SetLayer(K.F_SilkS); t.SetTextSize(V(0.7, 0.7)); t.SetTextThickness(mm(0.12))
    t.SetHorizJustify(h); t.SetVertJustify(v); t.SetPosition(V(x, y)); b.Add(t); return t
def clear(t, g):   # the label keeps off other blocks' outlines and loose parts
    r = t.GetBoundingBox(); u = K.SHAPE_POLY_SET(); u.NewOutline()
    for x, y in ((r.GetLeft(), r.GetTop()), (r.GetRight(), r.GetTop()), (r.GetRight(), r.GetBottom()), (r.GetLeft(), r.GetBottom())):
        u.Append(x, y)
    crowd = K.SHAPE_POLY_SET(loose)
    for h, _, _ in GROUPS:
        if h != g: crowd.BooleanAdd(shape[h])
    return not hits(u, crowd)
for g, refs, pins in GROUPS:
    u = shape[g]
    for i in range(u.OutlineCount()):
        s = K.PCB_SHAPE(b); s.SetShape(K.SHAPE_T_POLY); s.SetPolyShape(K.SHAPE_POLY_SET(u.Outline(i)))
        s.SetFilled(False); s.SetLayer(K.F_SilkS); s.SetWidth(mm(0.12)); b.Add(s)
    pts = [(K.ToMM(p.x), K.ToMM(p.y)) for i in range(u.OutlineCount()) for p in (u.Outline(i).CPoint(j) for j in range(u.Outline(i).PointCount()))]
    y1 = max(min(y for _, y in pts) - 0.15, 0.9); x1 = max(min(x for x, y in pts if y < y1 + 0.16), 0.9)
    y2 = max(y for _, y in pts) + 0.15; x2 = max(min(x for x, y in pts if y > y2 - 0.16), 0.9)
    if pins:   # header blocks
        for r in refs:
            if r.startswith("TP"): FPS[r].Reference().SetVisible(False)   # the pin names replace TP6..TP9: each pin's name over its own hole, the block name under the outline
        pads = sorted((p for r in refs for p in FPS[r].Pads()), key=lambda p: (p.GetPosition().x, int(p.GetNumber())))
        for n, p in zip(pins, pads): text(n, K.ToMM(p.GetPosition().x), y1, K.GR_TEXT_H_ALIGN_CENTER)
        text(g, x2, y2, v=K.GR_TEXT_V_ALIGN_TOP); continue
    t = text(g, x1, y1)
    if not clear(t, g): b.Remove(t); text(g, x2, y2, v=K.GR_TEXT_V_ALIGN_TOP)   # crowded above: label underneath

t = K.PCB_TEXT(b); t.SetText("CELL NTC (OPT)"); t.SetPosition(V(94.6, 30)); t.SetLayer(K.B_SilkS); t.SetTextAngleDegrees(90)
t.SetTextSize(V(0.8, 0.8)); t.SetTextThickness(mm(0.12)); t.SetMirrored(True); b.Add(t)

# ---------------------------------------------------------------- maze router (from power-monitor, 0.1 mm grid)
G = 0.1
NX, NY = int(W / G) + 1, int(H / G) + 1
GX, GY = np.meshgrid(np.arange(NX) * G, np.arange(NY) * G, indexing="ij")
owner = np.zeros((2, NX, NY), np.int32)        # 0 free, >0 net code, -1 blocked
LAYERS = (K.F_Cu, K.B_Cu)
INFL = CLEAR + SIG_W / 2 + 0.05                 # keep-out around foreign copper for SIG_W centrelines
PWR_W = 0.6
POWER = {"VBUS", "PMID", "SYS", "BAT", "SW1", "SW2", "SW3", "+5V", "CELL_MID", "BAT_N", "BMS_D"}

def stamp(li, mask, code):
    o = owner[li]
    o[mask & (o == 0)] = code
    o[mask & (o != code) & (o != 0)] = -1

def box(x1, y1, x2, y2):
    i1, i2 = max(0, math.ceil(x1 / G)), min(NX, math.floor(x2 / G) + 1)
    j1, j2 = max(0, math.ceil(y1 / G)), min(NY, math.floor(y2 / G) + 1)
    return slice(i1, i2), slice(j1, j2)

def stamp_seg(li, a, bb, half, code):
    (x1, y1), (x2, y2) = a, bb
    r = half + INFL
    sl = box(min(x1, x2) - r, min(y1, y2) - r, max(x1, x2) + r, max(y1, y2) + r)
    px, py = GX[sl], GY[sl]
    dx, dy = x2 - x1, y2 - y1
    L = dx * dx + dy * dy
    t = np.clip(((px - x1) * dx + (py - y1) * dy) / L, 0, 1) if L else 0
    d = np.hypot(px - (x1 + t * dx), py - (y1 + t * dy))
    m = np.zeros((NX, NY), bool); m[sl] = d <= r
    stamp(li, m, code)

def pbox(p):
    bb = p.GetBoundingBox()
    x1, y1 = xy(bb.GetPosition()); return x1, y1, x1 + K.ToMM(bb.GetWidth()), y1 + K.ToMM(bb.GetHeight())

def stamp_pad(p):
    code = p.GetNetCode() or -1
    x1, y1, x2, y2 = pbox(p)
    m = np.zeros((NX, NY), bool); m[box(x1 - INFL, y1 - INFL, x2 + INFL, y2 + INFL)] = True
    for li, L in enumerate(LAYERS):
        if p.IsOnLayer(L) or p.GetAttribute() == K.PAD_ATTRIB_NPTH:
            stamp(li, m, code)

def pad_cells(p, s=0.0):   # grid cells inside the pad, shrunk by s so a wide track's end cap stays on the pad
    cells = []
    x1, y1, x2, y2 = pbox(p)
    for i in range(int(x1 / G), int(x2 / G) + 2):
        for j in range(int(y1 / G), int(y2 / G) + 2):
            x, y = i * G, j * G
            if all(p.HitTest(V(x + a, y + c)) for a, c in ((0, 0), (s, 0), (-s, 0), (0, s), (0, -s))):
                for li, L in enumerate(LAYERS):
                    if p.IsOnLayer(L): cells.append((li, i, j))
    return cells

ALL_PADS = [p for f in b.GetFootprints() for p in f.Pads()]
for p in ALL_PADS: stamp_pad(p)
edge = (GX < 0.6) | (GX > W - 0.6) | (GY < 0.6) | (GY > H - 0.6)
for li in (0, 1): owner[li][edge] = -1
for f in b.GetFootprints():   # netless copper in a footprint (JP1's bridge bar) keeps vias and tracks off
    for g in f.GraphicalItems():
        if g.GetLayer() == K.F_Cu:
            x1, y1, x2, y2 = pbox(g); m = np.zeros((NX, NY), bool); m[box(x1 - INFL, y1 - INFL, x2 + INFL, y2 + INFL)] = True
            stamp(0, m, -1)
for p in ALL_PADS:   # a pad's own copper is its net's, even where a 0.4 mm-pitch neighbour's halo overlaps it
    if p.GetNetCode():
        for li, i, j in pad_cells(p): owner[li, i, j] = p.GetNetCode()

def fixed(pts, name, li=0, w=SIG_W):   # hand-placed copper the router must route around (or join, same net)
    track(pts, name, LAYERS[li], w)
    for a, z in zip(pts, pts[1:]): stamp_seg(li, a, z, w / 2, net(name).GetNetCode())
# U2 VBUS pins 2/3 sit between BTST1 and the corner: drop them straight to B.Cu.
fixed([(28.1, 19.0), (27.2, 19.0)], "VBUS", 0, 0.4); via(27.2, 19.0, "VBUS")
for li in (0, 1): stamp_seg(li, (27.2, 19.0), (27.2, 19.0), 0.3, net("VBUS").GetNetCode())
# U2 SW1/SW2 (pins 28/26, 0.45 mm pitch) to L1: narrow off the pin, then 0.6 mm. SYS (pin 25) escapes right
# under SW2 so the wide part never sits beside a 0.45 mm-pitch neighbour.
fixed([(29.55, 18.3), (29.55, 16.8)], "SW1", 0, 0.2); fixed([(29.55, 16.8), (28.3, 15.55), (28.3, 10.0)], "SW1", 0, PWR_W)
fixed([(30.45, 18.3), (30.45, 17.0)], "SW2", 0, 0.2); fixed([(30.45, 17.0), (30.45, 12.0), (31.9, 10.55), (31.9, 10.0)], "SW2", 0, PWR_W)
fixed([(30.9, 18.3), (30.9, 17.6), (31.5, 17.0)], "SYS", 0, 0.2)
# PGND (pin 27) is walled in by SW1/SW2 and the BQ25798 has no thermal pad: drop it under the chip to the B.Cu pour.
fixed([(30.0, 18.3), (30.0, 20.3)], "GND", 0, 0.2); fixed([(29.6, 20.3), (30.4, 20.3)], "GND", 0, 0.3)
for x in (29.6, 30.4):
    via(x, 20.3, "GND")
    for li in (0, 1): stamp_seg(li, (x, 20.3), (x, 20.3), 0.3, net("GND").GetNetCode())
# The vias end up boxed in on B.Cu, so tie them to GND pins 10/11 and on down to R3's GND pad, which the pour reaches.
fixed([(29.6, 20.3), (29.4, 20.5), (29.4, 21.9)], "GND", 0, 0.2); fixed([(29.0, 21.9), (29.4, 21.9)], "GND", 0, 0.2)
fixed([(29.2, 21.9), (29.2, 24.5), (28.7, 25.0)], "GND", 0, 0.2)
# BATP (pin 18) is boxed in by BTST2 and ILIM: drop it inside the pad ring to a via, down to R29 on B.Cu.
# C31's GND pad is boxed in by C9 and the PMID run: straight up to a via.
fixed([(27.4, 16.12), (27.4, 15.3)], "GND", 0, 0.3); via(27.4, 15.3, "GND")
for li in (0, 1): stamp_seg(li, (27.4, 15.3), (27.4, 15.3), 0.3, net("GND").GetNetCode())
# R29 sits right of the SCL/SDA escapes from pins 14/15.
fixed([(31.6, 20.8), (31.1, 20.8)], "BATP", 0, 0.2); fixed([(31.1, 20.8), (31.1, 23.1), (32.6, 24.6)], "BATP", 1, 0.2)
fixed([(32.6, 24.6), (33.1, 25.1)], "BATP", 0, 0.2)
for x, y in ((31.1, 20.8), (32.6, 24.6)):
    via(x, y, "BATP")
    for li in (0, 1): stamp_seg(li, (x, y), (x, y), 0.3, net("BATP").GetNetCode())
# U2 right side fan-out: BTST2 (pin 19) drops to a via just off the pin, ILIM and TS
# angle off below it, CHG_INT/PROG/BAT keep straight lanes out to the right.
fixed([(31.85, 21.2), (32.2, 21.2), (32.6, 21.6), (33.4, 22.4), (37.6, 26.6), (38.925, 27.41)], "ILIM");  # all the way to R6: routed, it lost every race
fixed([(31.85, 21.6), (32.0, 21.6), (32.6, 22.2), (37.6, 27.2), (37.6, 28.6), (40.2, 28.6), (40.575, 29.0)], "TS")  # to R7, beside ILIM
# U4 SCL (pin 45) sits between SDA and CHG_INT on the top edge: straight up to a via clear of both.
fixed([(64.75, 23.2), (64.75, 21.4)], "SCL"); via(64.75, 21.4, "SCL")
for li in (0, 1): stamp_seg(li, (64.75, 21.4), (64.75, 21.4), 0.3, net("SCL").GetNetCode())
fixed([(57.6, 28.825), (59.2, 28.825)], "GND")  # C19 GND to C18 GND: the pads face each other
fixed([(61.8375, 28.25), (59.6, 28.25), (59.2, 28.65)], "GND", 0, 0.2)  # U4 VSS joins them: the three share the via below
# U4 VSS via (66.6, 27.45, placed below) gets a reserved B.Cu run out to the open pour right of the LQFP,
# so signal escapes under U4 can't box it into a sliver.
fixed([(66.6, 27.45), (72.0, 27.45)], "GND", 1, 0.4)
# J6 GND (pin 2) drops to the bottom strip so traces along the J6 row can't wall its pour off from the rest.
fixed([(52.54, 53.5), (52.54, 56.0)], "GND", 0, 0.4); via(52.54, 56.0, "GND")
for li in (0, 1): stamp_seg(li, (52.54, 56.0), (52.54, 56.0), 0.3, net("GND").GetNetCode())
# Escapes the router keeps losing: U2 BTST2 (pin 19) drops to a via just off the pin.
for pts, n in (([(31.8625, 20.4), (32.4, 20.4), (32.9, 20.9)], "BTST2"),
              ([(40.575, 27.41), (41.5, 27.41)], "GND"),    # R6 GND: straight down to the B.Cu pour
              ([(40.575, 23.25), (41.5, 23.25)], "GND"),    # R4 and R8 GND: same
              ([(40.575, 31.57), (41.5, 31.57)], "GND"),
              ([(84.8625, 22.0), (83.6, 22.0)], "GND"),     # U5 GND: boxed in by the DP/DM pins
              ([(61.8375, 28.25), (63.6, 28.25), (64.4, 27.45), (66.6, 27.45)], "GND"),  # U4 VSS: across the LQFP middle to a via that reaches the open B.Cu pour
              ([(79.9, 28.85), (81.4, 28.85)], "GND"),      # SW1 GND pads: short stubs right
              ([(79.9, 35.15), (81.4, 35.15)], "GND")):
    fixed(pts, n); via(*pts[-1], n)
    for li in (0, 1): stamp_seg(li, pts[-1], pts[-1], 0.3, net(n).GetNetCode())
# BTST2 on to C10: the path v2's router found. Left to the router it loses the race once the U4 GND run is in.
fixed([(32.9, 20.9), (36.0, 24.0), (39.6, 24.0), (39.6, 20.9), (36.4, 17.7), (35.975, 17.4)], "BTST2")
PRE = {("U2", "10"), ("U2", "11"), ("U2", "27"), ("U2", "18"), ("U2", "17"), ("R29", "1"), ("C31", "2")}  # GND stubs above stay routable: their vias can land in fenced-off B.Cu cells

DIRS = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]

def dilate(m, k):
    d = m.copy()
    for _ in range(k):
        d |= np.roll(d, 1, 1) | np.roll(d, -1, 1)
    for _ in range(k):
        d |= np.roll(d, 1, 2) | np.roll(d, -1, 2)
    return d

def astar(code, sources, targets, tcenter, w):
    blk = ~((owner == 0) | (owner == code))
    ok = ~dilate(blk, math.ceil((w - SIG_W) / 2 / G)) if w > SIG_W else ~blk
    for li, i, j in list(sources) + list(targets): ok[li, i, j] = True
    vd = dilate(blk, 3)
    via_ok = ~(vd[0] | vd[1])
    tset = set(targets)
    tx, ty = tcenter[0] / G, tcenter[1] / G
    def h(i, j):
        a, c = abs(i - tx), abs(j - ty)
        return max(a, c) + 0.414 * min(a, c)
    openq, came, g = [], {}, {}
    for s in sources:
        g[s] = 0; came[s] = None; heapq.heappush(openq, (h(s[1], s[2]), 0, s, None))
    pops = 0
    while openq and pops < 600000:   # ponytail: cap so a hopeless net fails fast instead of flooding the board
        pops += 1
        f, gc, cur, dirn = heapq.heappop(openq)
        if gc > g.get(cur, 1e18): continue
        if cur in tset:
            path = []
            while cur is not None: path.append(cur); cur = came[cur]
            return path[::-1]
        li, i, j = cur
        steps = [((li, i + di, j + dj), c + (2.0 if dirn not in (None, (di, dj)) else 0), (di, dj)) for di, dj, c in DIRS]
        if via_ok[i, j]: steps.append(((1 - li, i, j), 15, dirn))
        for nxt, c, nd in steps:
            l2, i2, j2 = nxt
            if not (0 <= i2 < NX and 0 <= j2 < NY) or not ok[l2, i2, j2]: continue
            if nd and nd[0] and nd[1] and l2 == li and not (ok[li, i + nd[0], j] and ok[li, i, j + nd[1]]): continue
            ng = gc + c
            if ng < g.get(nxt, 1e18):
                g[nxt] = ng; came[nxt] = cur
                heapq.heappush(openq, (ng + h(i2, j2), ng, nxt, nd))
    return None

def emit(path, code, name, w):
    runs, cur = [], [path[0]]
    for c in path[1:]:
        if c[0] != cur[-1][0]:
            runs.append(cur); via(c[1] * G, c[2] * G, name)
            for li in (0, 1): stamp_seg(li, (c[1] * G, c[2] * G), (c[1] * G, c[2] * G), 0.3, code)
            cur = [c]
        else: cur.append(c)
    runs.append(cur)
    for run in runs:
        pts = [(c[1] * G, c[2] * G) for c in run]
        simp = [pts[0]]
        for k in range(1, len(pts) - 1):
            a, m, z = simp[-1], pts[k], pts[k + 1]
            if (m[0] - a[0]) * (z[1] - m[1]) != (m[1] - a[1]) * (z[0] - m[0]): simp.append(m)
        if len(pts) > 1: simp.append(pts[-1])
        li = run[0][0]
        track(simp, name, LAYERS[li], w)
        for a, z in zip(simp, simp[1:]): stamp_seg(li, a, z, w / 2, code)

def route(name, pads, w):
    code = net(name).GetNetCode()
    s = w / 2 if w > SIG_W else 0
    first = pads[0]
    # A pad too small for the wide end cap (0.6 mm USB-C VBUS pins, off-grid centres) only takes a signal-width neck.
    tree = pad_cells(first, s)
    narrow = set() if tree or w == SIG_W else set(pad_cells(first))
    tree = tree or list(narrow)
    centers = {c: xy(first.GetPosition()) for c in tree}
    for p in sorted(pads[1:], key=lambda p: math.dist(xy(p.GetPosition()), xy(first.GetPosition()))):
        tc = pad_cells(p, s)
        nar = not tc and w > SIG_W
        tc = tc or pad_cells(p)
        src = [c for c in tree if c not in narrow]
        path, pw = (astar(code, src, tc, xy(p.GetPosition()), w), w) if src and not nar else ([], w)
        if not path and w > SIG_W:   # boxed-in pad: fall back to a signal-width neck
            path, pw = astar(code, tree, pad_cells(p), xy(p.GetPosition()), SIG_W), SIG_W
        if not path:
            fails.append((name, p.GetParentFootprint().GetReference(), p.GetNumber())); continue
        emit(path, code, name, pw)
        s0, e = path[0], path[-1]
        if s0 in centers: track([centers[s0], (s0[1] * G, s0[2] * G)], name, LAYERS[s0[0]], pw)
        track([(e[1] * G, e[2] * G), xy(p.GetPosition())], name, LAYERS[e[0]], pw)
        for c in tc: centers[c] = xy(p.GetPosition())
        if nar: narrow |= set(tc)
        tree += path + tc

fps = {f.GetReference(): f for f in b.GetFootprints()}
by_net = {}
for p in ALL_PADS:
    if p.GetNetCode() and p.GetParentFootprint().GetReference()[0] != "H" and (p.GetParentFootprint().GetReference(), p.GetNumber()) not in PRE:
        by_net.setdefault(p.GetNetname(), []).append(p)
def span(ps):
    xs, ys = [xy(p.GetPosition())[0] for p in ps], [xy(p.GetPosition())[1] for p in ps]
    return max(xs) - min(xs) + max(ys) - min(ys)
def width(name, ps):   # ponytail: power runs at the narrowest pad it lands on; zones below carry the rest
    if name not in POWER | {"BAT_HOLDER"}: return SIG_W
    return max(SIG_W, min(PWR_W, *(min(K.ToMM(p.GetSize().x), K.ToMM(p.GetSize().y)) for p in ps)))
order = sorted((n for n in by_net if n != "GND" and len({id(p) for p in by_net[n]}) > 1),
               key=lambda n: (n in POWER, span(by_net[n])))
# Supplies first: many pins all round the board, route before signals wall them in.
FIRST = ["+3V3", "CHG_INT", "5V_EN", "ILIM", "SCL", "LED3"]   # boxed-in pins, found with a DUMP of the grid
# Rip-up and retry: nets that fail move to the front and the whole board routes again.
# ponytail: whole-board restart, not negotiated congestion; fine while a pass takes ~1 min.
order = FIRST + [n for n in order if n not in FIRST]
base, keep = owner.copy(), len(COPPER)
hard, best = [], (10**9, order)
for attempt in range(10):
    fails = []
    for n in order + ["GND"]:
        route(n, by_net[n], width(n, by_net[n]))
    bad = list(dict.fromkeys(f[0] for f in fails if f[0] != "GND"))   # GND stragglers usually land in the pour
    print(f"  pass {attempt + 1}: {len(fails)} unrouted", " ".join(sorted(set(f[0] for f in fails))))
    if not bad: break
    if len(bad) < best[0]: best = (len(bad), order)
    if attempt == 9: break                         # keep the replayed copper
    for c in COPPER[keep:]: b.Remove(c)
    del COPPER[keep:]
    owner[:] = base
    if attempt == 8: order = best[1]; continue     # last pass replays the best order found
    hard = bad + [n for n in hard if n not in bad]   # every net that ever failed stays up front
    order = hard + [n for n in order if n not in hard]
for f in fails: print("  UNROUTED", *f)
if os.environ.get("DUMP"): np.savez(os.environ["DUMP"], owner=owner, **{"n_" + k: v.GetNetCode() for k, v in nets.items()})

# ---------------------------------------------------------------- copper: power zones on F.Cu, GND on both
# ponytail: one rectangle per power net around its pads; smaller rectangles win overlaps. Hand-drawn
# polygons when current density matters more than regeneration.
pz = []
for n in POWER:
    x1 = min(pbox(p)[0] for p in by_net[n]) - 1; y1 = min(pbox(p)[1] for p in by_net[n]) - 1
    x2 = max(pbox(p)[2] for p in by_net[n]) + 1; y2 = max(pbox(p)[3] for p in by_net[n]) + 1
    pz.append(((x2 - x1) * (y2 - y1), n, (max(x1, 0.5), max(y1, 0.5), min(x2, W - 0.5), min(y2, H - 0.5))))
def zone(L, name, rect, prio, conn):
    z = K.ZONE(b); z.SetLayer(L); z.SetNet(net(name)); z.SetAssignedPriority(prio)
    z.SetLocalClearance(mm(0.3)); z.SetMinThickness(mm(0.25)); z.SetPadConnection(conn)
    o = z.Outline(); o.NewOutline()
    x1, y1, x2, y2 = rect
    for x, y in [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]: o.Append(mm(x), mm(y))
    b.Add(z)
for prio, (_, n, rect) in enumerate(sorted(pz, reverse=True), start=1):
    zone(K.F_Cu, n, rect, prio, K.ZONE_CONNECTION_FULL)
# Stitch the two GND pours on a 3 mm grid wherever both layers are clear and no power zone sits on top,
# so islands boxed in by tracks on one side still reach ground through the other.
gc = net("GND").GetNetCode(); STITCH = []
for x in np.arange(1.5, W - 1, 3.0):
    for y in np.arange(1.5, H - 1, 3.0):
        sl = box(x - 0.35, y - 0.35, x + 0.35, y + 0.35)
        if any(r[0] - 0.5 < x < r[2] + 0.5 and r[1] - 0.5 < y < r[3] + 0.5 for _, _, r in pz): continue
        if all(np.isin(owner[li][sl], (0, gc)).all() for li in (0, 1)):
            x, y = float(x), float(y); via(x, y, "GND"); STITCH.append(COPPER[-1])
            for li in (0, 1): stamp_seg(li, (x, y), (x, y), 0.3, gc)
for L in LAYERS:
    zone(L, "GND", (0.3, 0.3, W - 0.3, H - 0.3), 0, K.ZONE_CONNECTION_THERMAL)
K.ZONE_FILLER(b).Fill(b.Zones())
# A stitch via that lands on an island on both layers makes an orphan pair that KiCad keeps (the via counts as
# a connection) and DRC flags. Drop those, then refill so island removal clears the copper.
mains = {}
for L in LAYERS:
    f = next(z for z in b.Zones() if z.GetNetCode() == gc and z.IsOnLayer(L)).GetFilledPolysList(L)
    mains[L] = max((f.Outline(i) for i in range(f.OutlineCount())), key=lambda o: o.Area())
for v in STITCH:
    if not any(mains[L].PointInside(v.GetPosition()) for L in LAYERS): b.Remove(v)
K.ZONE_FILLER(b).Fill(b.Zones())

# ---------------------------------------------------------------- reference labels
# Upright, one size, first free spot around each part (below, above, right, left, then sliding).
# ponytail: greedy bbox test, not glyph shapes; a ref with no free spot is hidden and printed.
REF_H, GAP_ = 0.8, 0.25
def bbox(it):
    r = it.GetBoundingBox(); return (K.ToMM(r.GetLeft()), K.ToMM(r.GetTop()), K.ToMM(r.GetRight()), K.ToMM(r.GetBottom()))
def grow(a, c): return (min(a[0], c[0]), min(a[1], c[1]), max(a[2], c[2]), max(a[3], c[3]))
def hit(a, c): return a[0] < c[2] + GAP_ and c[0] < a[2] + GAP_ and a[1] < c[3] + GAP_ and c[1] < a[3] + GAP_
body, crt, obst = {}, {}, [bbox(t) for t in b.GetDrawings() if t.GetLayer() == K.F_SilkS and isinstance(t, K.PCB_TEXT)] + [LOGO]
for f in b.GetFootprints():   # a ref may sit over a neighbour's courtyard, never its own
    hard = [bbox(p) for p in f.Pads()] + [bbox(g) for g in f.GraphicalItems() if g.GetLayer() == K.F_SilkS]
    crt[f.GetReference()] = [bbox(g) for g in f.GraphicalItems() if g.GetLayer() == K.F_CrtYd]
    obst += hard
    boxes = hard + crt[f.GetReference()]
    body[f.GetReference()] = boxes[0]
    for c in boxes[1:]: body[f.GetReference()] = grow(body[f.GetReference()], c)
hidden = []
for f in sorted(b.GetFootprints(), key=lambda f: (body[f.GetReference()][2] - body[f.GetReference()][0]) * (body[f.GetReference()][3] - body[f.GetReference()][1])):
    t = f.Reference()
    t.SetTextSize(V(REF_H, REF_H)); t.SetTextThickness(mm(0.15)); t.SetTextAngleDegrees(0)
    t.SetHorizJustify(K.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(K.GR_TEXT_V_ALIGN_CENTER)
    if f.GetReference()[0] == "H" or f.IsFlipped():   # back parts keep their default B.Silk ref
        t.SetVisible(False); continue
    t.SetPosition(V(0, 0)); tb = bbox(t); hw, hh = (tb[2] - tb[0]) / 2, (tb[3] - tb[1]) / 2
    x1, y1, x2, y2 = body[f.GetReference()]; cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    d = GAP_ + 0.05
    spots = [(cx, y2 + d + hh), (cx, y1 - d - hh), (x2 + d + hw, cy), (x1 - d - hw, cy)]
    spots += [(x + s, y) for s in (0.5, -0.5, 1, -1, 1.5, -1.5, 2, -2) for x, y in spots[:2]]
    spots += [(x, y + s) for s in (0.5, -0.5, 1, -1, 1.5, -1.5, 2, -2) for x, y in spots[2:4]]
    for x, y in spots:
        r = (x - hw, y - hh, x + hw, y + hh)
        if r[0] > 0.5 and r[1] > 0.5 and r[2] < W - 0.5 and r[3] < H - 0.5 and not any(hit(r, o) for o in obst + crt[f.GetReference()]):
            t.SetPosition(V(x, y)); obst.append(r); break
    else:
        t.SetVisible(False); hidden.append(f.GetReference())
if hidden: print("  refs hidden (no room):", " ".join(hidden))

out = os.path.join(HERE, f"pi-ups-v3.kicad_pcb")
b.Save(out)
# DRC reads its rules from the project file, and BOARD() doesn't write one: without it kicad-cli checks KiCad's
# 0.2 mm defaults instead of the 0.15 mm this board routes at.
import json
with open(out[:-3] + "pro", "w") as fh:
    json.dump({"board": {"design_settings": {"rules": {"min_clearance": CLEAR, "min_track_width": SIG_W,
               "min_hole_clearance": 0.2, "min_via_diameter": 0.6, "min_through_hole_diameter": 0.3}}},
               "net_settings": {"classes": [{"name": "Default", "clearance": CLEAR, "track_width": SIG_W,
               "via_diameter": 0.6, "via_drill": 0.3}]}, "meta": {"filename": f"pi-ups-v3.kicad_pro", "version": 1}}, fh, indent=1)
print("saved", out)

# BOM grouped by value + footprint. Inductor MPNs are keyed "L:<value>" so a cap of the same value doesn't take one. ponytail: MPNs only where the part isn't generic; fab picks R/C.
import csv, itertools
MPN = {"BQ25798": "BQ25798RQMR", "TPS565208": "TPS565208DDCR", "STM32G0B1CBT6": "STM32G0B1CBT6",
       "AO3401A": "AO3401A", "USBLC6-2SC6": "USBLC6-2SC6", "MCP1703A-3302": "MCP1703AT-3302E/CB",
       "2N7002": "2N7002", "18650": "Keystone 1042", "USB-C in": "TYPE-C-31-M-12",
       "USB-C to Pi": "TYPE-C-31-M-12", "L:1u": "SRP7028A-1R0M", "L:2u2": "SRP7028A-2R2M", "TS-1187A-B-A-B": "TS-1187A-B-A-B", "10k NTC": "NCP18XH103F03RB",
       "HY2120-CB": "HY2120-CB", "AON7544": "AON7544"}
LCSC = {"TS-1187A-B-A-B": "C318884"}   # (verify) JLC stock
parts = sorted(((f.GetValue(), f.GetFPIDAsString(), f.GetReference()) for f in b.GetFootprints() if not f.IsExcludedFromBOM() and f.GetReference()[0] != "H" and f.GetReference()[:2] != "TP"),
               key=lambda t: (t[0], t[1]))
with open(os.path.join(HERE, f"pi-ups-v3-bom.csv"), "w", newline="") as fh:
    wr = csv.writer(fh); wr.writerow(["Qty", "Value", "Footprint", "MPN", "LCSC", "Refs"])
    for (val, fpid), grp in itertools.groupby(parts, key=lambda t: (t[0], t[1])):
        refs = [g[2] for g in grp]
        wr.writerow([len(refs), val, fpid, MPN.get(f"{refs[0][0]}:{val}", MPN.get(val, "")), LCSC.get(val, ""), " ".join(refs)])
