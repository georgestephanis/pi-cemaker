"""Generate the Pi-cemaker UPS hand-solder kit PCB. Run with KiCad's bundled python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 hw-mod/build.py
Same flow as hw/build.py, but every part is through-hole or 1206 and the hard parts are off-the-shelf
modules on 0.1" headers. The PCB is the source of truth: nets are assigned here and schematic.py derives
the schematic from it. See DESIGN.md for the circuit.
"""
import heapq, math, os, re, sys
import numpy as np
import pcbnew as K

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/"
# Two variants. Pro (default): Adafruit HUSB238 + INA238 and a Pololu buck on module footprints.
# Budget (`build.py budget`): generic modules (CH224K/IP2721 trigger, INA226, Mini560) on wires to screw terminals,
# since their pinouts vary by seller.
BUDGET = "budget" in sys.argv[1:]
STEM = "pi-ups-mod" + ("-budget" if BUDGET else "")
mm = K.FromMM
def V(x, y): return K.VECTOR2I(mm(x), mm(y))
def xy(p): return (K.ToMM(p.x), K.ToMM(p.y))

W, H = (100.0 if BUDGET else 110.0), 64.0   # budget fits JLC's 100 x 100 mm price tier
# Budget: the right-hand column slides 10 mm left into the room the modules freed; J9, R10 and the logo move to make way.
MOVE = {r: (-10, 0, None) for r in ("J4", "Q1", "R5", "J6", "U1", "C3", "C4", "D3", "Q2", "R6", "J3")} if BUDGET else {}
MOVE.update({"J9": (-6, 0, None), "R10": (-9, -4.5, 0)} if BUDGET else {})
SIG_W, CLEAR = 0.3, 0.25       # nothing finer than a 0.1" header here: generous for any fab and an iron
FP = {
    "r":   ("Resistor_SMD", "R_1206_3216Metric"),
    "c":   ("Capacitor_SMD", "C_1206_3216Metric"),
    "led": ("LED_THT", "LED_D3.0mm"),
    "to92": ("Package_TO_SOT_THT", "TO-92_Inline_Wide"),
    "tb2": ("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal"),
    "tb3": ("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal"),
    "tb4": ("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MKDS-1,5-4-5.08_1x04_P5.08mm_Horizontal"),
    "do201": ("Diode_THT", "D_DO-201AD_P15.24mm_Horizontal"),
    "do41": ("Diode_THT", "D_DO-41_SOD81_P10.16mm_Horizontal"),
}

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

def place(key, ref, value, x, y, rot=0, pads=None, name=None):
    lib, nm = (key, name) if name else FP[key]
    fp = K.FootprintLoad(LIB + lib + ".pretty", nm)
    fp.SetReference(ref); fp.SetValue(value)
    dx, dy, r = MOVE.get(ref, (0, 0, None)); x, y, rot = x + dx, y + dy, rot if r is None else r
    fp.SetPosition(V(x, y)); fp.SetOrientationDegrees(rot)
    fp.Value().SetVisible(False)
    b.Add(fp)
    for num, n in (pads or {}).items():
        for p in fp.Pads():
            if p.GetNumber() == num: p.SetNet(net(n))
    return fp

def two(key, ref, value, x, y, rot, n1, n2):   # 2-pad part: pad 1 is -x at rot 0
    return place(key, ref, value, x, y, rot, {"1": n1, "2": n2})

COPPER = []   # every track/via this script adds, so a routing pass can be ripped up

def track(pts, netname, layer=K.F_Cu, w=SIG_W):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if (x1, y1) == (x2, y2): continue
        t = K.PCB_TRACK(b); t.SetStart(V(x1, y1)); t.SetEnd(V(x2, y2))
        t.SetWidth(mm(w)); t.SetLayer(layer); t.SetNet(net(netname)); b.Add(t); COPPER.append(t)

def via(x, y, netname):
    v = K.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetDrill(mm(0.3)); v.SetWidth(mm(0.6))
    v.SetNet(net(netname)); b.Add(v); COPPER.append(v)

def box_outline(parent, x1, y1, x2, y2, layer, w):
    s = K.PCB_SHAPE(parent); s.SetShape(K.SHAPE_T_RECT); s.SetStart(V(x1, y1)); s.SetEnd(V(x2, y2))
    s.SetLayer(layer); s.SetWidth(mm(w)); parent.Add(s)

def text(parent, s, x, y, size, rot=0):
    t = K.PCB_TEXT(parent); t.SetText(s); t.SetPosition(V(x, y)); t.SetLayer(K.F_SilkS)
    t.SetTextSize(V(size, size)); t.SetTextThickness(mm(size * 0.15)); t.SetTextAngleDegrees(rot)
    parent.Add(t)

def module(ref, value, x0, y0, w, h, pins, labels):
    """A breakout board on 0.1" headers, drawn from its maker's top view: (x0, y0) is the module's top-left
    corner on this board; pins are (number, mx, my, net[, drill]) with the origin at the module's
    bottom-left and y up, as Adafruit and Pololu dimension them. Same number = same pin (both header rows,
    or a screw-terminal hole beside the header). labels: (text, mx, my) in silk inside the outline."""
    fp = K.FOOTPRINT(b)
    fp.SetFPID(K.LIB_ID(STEM, value.replace(" ", "_")))
    fp.SetReference(ref); fp.SetValue(value); fp.Value().SetVisible(False)
    fp.SetPosition(V(x0, y0))
    b.Add(fp)
    for num, mx, my, n, *d in pins:
        d = d[0] if d else 1.0
        p = K.PAD(fp); p.SetNumber(num); p.SetAttribute(K.PAD_ATTRIB_PTH); p.SetLayerSet(K.PAD.PTHMask())
        p.SetShape(K.PAD_SHAPE_CIRCLE); p.SetSize(V(d + 0.8, d + 0.8)); p.SetDrillSize(V(d, d))
        p.SetPosition(V(x0 + mx, y0 + h - my)); fp.Add(p)
        if n: p.SetNet(net(n))
    box_outline(fp, x0, y0, x0 + w, y0 + h, K.F_SilkS, 0.15)
    box_outline(fp, x0 - 0.25, y0 - 0.25, x0 + w + 0.25, y0 + h + 0.25, K.F_CrtYd, 0.05)
    text(fp, value, x0 + w / 2, y0 + 3, 1.0)
    for s, mx, my in labels:
        text(fp, s, x0 + mx, y0 + h - my, 0.7, 90)
    return fp

# ---------------------------------------------------------------- outline
for (x1, y1), (x2, y2) in [((0, 0), (W, 0)), ((W, 0), (W, H)), ((W, H), (0, H)), ((0, H), (0, 0))]:
    s = K.PCB_SHAPE(b); s.SetShape(K.SHAPE_T_SEGMENT); s.SetStart(V(x1, y1)); s.SetEnd(V(x2, y2))
    s.SetLayer(K.Edge_Cuts); s.SetWidth(mm(0.1)); b.Add(s)

# ---------------------------------------------------------------- A1: Raspberry Pi Pico / Pico 2 on headers
# Pin 1 top-left, micro-USB at the top edge: a cable from there to a Pi USB-A port is the HID data link.
PX, PY = 9.0, 6.0
GP = {1: "SDA", 2: "SCL", 19: "PWRBTN_DRV", 20: "EN_DRV", 21: "LED1", 22: "LED2", 24: "LED3", 25: "BTN",
      32: "VIN_SENSE", 34: "V5_SENSE", 36: "+3V3", 39: "VSYS"}   # GP0 GP1 GP14 GP15 GP16 GP17 GP18 GP19 GP27 GP28
GP.update({n: "GND" for n in (3, 8, 13, 18, 23, 28, 33, 38)})
place("Module", "A1", "Pico", PX, PY, 0, {str(k): v for k, v in GP.items()}, "RaspberryPi_Pico_Common_THT")

if BUDGET:   # any 12 V USB-C trigger board (or a 12 V barrel supply) on two wires
    place("tb2", "J1", "12V IN", 45, 8, 0, {"1": "VIN", "2": "GND"})
else:
    # ---------------------------------------------------------------- M1: USB-C PD trigger (Adafruit HUSB238 #5807), set to 12 V
    module("M1", "HUSB238 PD", 41, 1, 20.32, 23.5,
           [("1", 2.54, 2.54, "SDA"), ("2", 5.08, 2.54, "SCL"), ("3", 7.62, 2.54, "VIN"), ("4", 12.70, 2.54, "GND"),
            ("5", 15.24, 2.54, None), ("6", 17.78, 2.54, None),
            ("3", 8.36, 4.57, "VIN", 1.2), ("4", 11.86, 4.57, "GND", 1.2)],   # its screw-terminal holes share the current
           [("SDA", 2.54, 8), ("SCL", 5.08, 8), ("VOUT", 8.0, 9), ("GND", 12.2, 9), ("D-", 15.24, 8), ("D+", 17.78, 8)])

if BUDGET:   # generic INA226 board: shunt and VBUS on J7, I2C on J8. Fit a 10 mOhm shunt, not the common R100.
    place("tb3", "J7", "INA226 power", 68, 8, 0, {"1": "PACK", "2": "BAT", "3": "BAT"})
    place("Connector_PinHeader_2.54mm", "J8", "INA226 I2C", 69, 18, 90, {"1": "+3V3", "2": "GND", "3": "SCL", "4": "SDA"},
          "PinHeader_1x04_P2.54mm_Vertical")
    # I2C pull-ups: pro gets them from the Adafruit module; generic INA226 boards may not have any. Omit if yours does.
    two("r", "R11", "4.7k", 84, 18, 90, "SDA", "+3V3")
    two("r", "R12", "4.7k", 87, 18, 90, "SCL", "+3V3")
else:
    # ---------------------------------------------------------------- M2: pack current + voltage (Adafruit INA238 #6349), high side
    module("M2", "INA238", 65, 1, 25.4, 20.32,
           [("1", 3.81, 2.54, "+3V3"), ("2", 6.35, 2.54, "GND"), ("3", 8.89, 2.54, "SCL"), ("4", 11.43, 2.54, "SDA"),
            ("5", 13.97, 2.54, None), ("6", 16.51, 2.54, "BAT"), ("7", 19.05, 2.54, "PACK"), ("8", 21.59, 2.54, None),
            ("6", 9.20, 16.38, "BAT", 1.2), ("5", 12.70, 16.38, None, 1.2), ("7", 16.20, 16.38, "PACK", 1.2)],
           [("VIN", 3.81, 6), ("GND", 6.35, 6), ("SCL", 8.89, 6), ("SDA", 11.43, 6), ("VBUS", 13.97, 6.5),
            ("IN-", 16.51, 6), ("IN+", 19.05, 6), ("ALRT", 21.59, 6.5)])
    # VBUS left open: the module's VBUS jumper (closed by default) ties it to IN+, so it reads the pack. Wiring it to IN-
    # as well would short the shunt.
# J4: 2S pack with its own BMS. VH (10 A), not XH (3 A): a Pi 5 can pull ~4 A from the pack.
place("Connector_JST", "J4", "2S pack", 104, 18, 90, {"1": "GND", "2": "PACK"}, "JST_VH_B2P-VH_1x02_P3.96mm_Vertical")

# ---------------------------------------------------------------- J5: TP5100 2S charger module, wired to a screw terminal
# ponytail: its pads aren't a stable 0.1" pattern across sellers, so it hangs on four short wires.
place("tb4", "J5", "TP5100", 41, 31, 0, {"1": "VIN", "2": "GND", "3": "BAT", "4": "GND"})

# ---------------------------------------------------------------- diode-OR into the buck: mains wins, the pack only covers gaps
# 12 V beats the pack's 8.4 V, so the pack carries no load while the charger tops it up and it terminates normally.
two("do201", "D1", "SB560", 78, 28, 180, "VBUCK", "VIN")
two("do201", "D2", "SB560", 78, 34.5, 180, "VBUCK", "BAT")

# ---------------------------------------------------------------- M4: 5 V buck (Pololu D36V50F5, 5.5 A), on the diode-OR
# Pinout from Pololu's dimension drawing: VOUT, GND, VIN, VRP along the edge, both rows; EN / PG at the end column.
if BUDGET:   # Mini560 Pro 5 V / 5 A (or any buck with an active-high EN), on four wires
    place("tb4", "J9", "5V buck", 68, 52, 0, {"1": "VBUCK", "2": "GND", "3": "+5V", "4": "BUCK_EN"})
    two("r", "R10", "100k", 88, 47, 90, "BUCK_EN", "V5LDO")   # holds EN high in case the module's EN has no pull-up
else:
    module("M4", "D36V50F5", 66, 38, 25.4, 25.4,
           [(n, x, y, net_) for n, x, net_ in (("1", 6.35, "+5V"), ("2", 8.89, "GND"), ("2", 11.43, "GND"),
                                                ("3", 13.97, "VBUCK"), ("4", 16.51, None)) for y in (1.27, 3.81)]
           + [("5", 19.05, 1.27, "BUCK_EN"), ("6", 19.05, 3.81, None)],
           [("VOUT", 6.35, 7), ("GND", 10.16, 7), ("VIN", 13.97, 7), ("VRP", 16.51, 7), ("EN/PG", 19.05, 7.5)])
# Q1 pulls EN low to cut the Pi's 5 V (GP15 high). The 100k keeps it off, so a dead or unflashed Pico leaves the Pi powered.
place("to92", "Q1", "2N7000", 95, 47, 0, {"1": "GND", "2": "EN_DRV", "3": "BUCK_EN"})
two("r", "R5", "100k", 103.7, 47, 90, "EN_DRV", "GND")
place("tb2", "J6", "5V to Pi", 95, 58, 0, {"1": "+5V", "2": "GND"})   # to Pi GPIO 2/4 (5V) and 6 (GND)

# ---------------------------------------------------------------- Pico supply: its own 5 V, so it stays up while the buck is off
place("to92", "U1", "L78L05", 94, 30, 0, {"1": "V5LDO", "2": "GND", "3": "VBUCK"})
two("c", "C3", "330n", 96, 35, 0, "VBUCK", "GND")
two("c", "C4", "100n", 101, 35, 0, "V5LDO", "GND")
two("do41", "D3", "1N5819", 93, 24.5, 0, "VSYS", "V5LDO")   # into VSYS: OR'd with the Pico's own VBUS diode

# ---------------------------------------------------------------- Pi power button: open drain onto J3 (Pi 5 PWR_BTN pads)
place("to92", "Q2", "2N7000", 95, 40.5, 0, {"1": "GND", "2": "PWRBTN_DRV", "3": "PI_PWR_BTN"})
two("r", "R6", "100k", 103.7, 40.5, 90, "PWRBTN_DRV", "GND")
place("Connector_PinHeader_2.54mm", "J3", "PWR_BTN", 108, 40, 0, {"1": "PI_PWR_BTN", "2": "GND"}, "PinHeader_1x02_P2.54mm_Vertical")

# ---------------------------------------------------------------- ADC dividers: VIN 100k/15k (12 V -> 1.57 V), +5V 100k/100k
for i, (ref, val, a, z) in enumerate((("R1", "100k", "VIN", "VIN_SENSE"), ("R2", "15k", "VIN_SENSE", "GND"),
                                      ("C1", "100n", "VIN_SENSE", "GND"), ("R3", "100k", "+5V", "V5_SENSE"),
                                      ("R4", "100k", "V5_SENSE", "GND"), ("C2", "100n", "V5_SENSE", "GND"))):
    two(ref[0].lower(), ref, val, 32.5, 10 + 6 * i, 90, a, z)

# ---------------------------------------------------------------- status LEDs + button
for i, n in enumerate(("LED1", "LED2", "LED3")):
    x = 33 + 5 * i
    two("led", n, ("green", "yellow", "red")[i], x, 59, 0, "GND", n + "_A")
    two("r", f"R{7 + i}", "1k", x + 1.27, 53, 90, n + "_A", n)
place("Button_Switch_THT", "SW1", "button", 36, 44, 0, {"1": "BTN", "2": "GND"}, "SW_PUSH_6mm")

HOLES = [(3, 3), (W - 3, 3), (3, H - 3), (W - 3, H - 3)]
for i, (x, y) in enumerate(HOLES):
    place("MountingHole", f"H{i + 1}", "M2.5", x, y, 0, None, "MountingHole_2.7mm_M2.5")

def silk(s, x, y, size=1.0): text(b, s, x, y, size)
silk("Pi-cemaker UPS mod " + ("budget" if BUDGET else "pro") + " v0.1", *((64, 61.5) if BUDGET else (55, 56)), 1.0)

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
LOGO = logo(*((52.9, 0.5) if BUDGET else (52.0, 41.0)))

FPS = {f.GetReference(): f for f in b.GetFootprints()}
def group(label, refs, m=0.3):
    bx = [f.GetCourtyard(K.F_CrtYd).BBox() for f in (FPS[r] for r in refs)]
    x1, y1 = min(K.ToMM(r.GetLeft()) for r in bx) - m, min(K.ToMM(r.GetTop()) for r in bx) - m
    x2, y2 = max(K.ToMM(r.GetRight()) for r in bx) + m, max(K.ToMM(r.GetBottom()) for r in bx) + m
    s = K.PCB_SHAPE(b); s.SetShape(K.SHAPE_T_RECT); s.SetStart(V(x1, y1)); s.SetEnd(V(x2, y2))
    s.SetLayer(K.F_SilkS); s.SetWidth(mm(0.12)); b.Add(s)
    t = K.PCB_TEXT(b); t.SetText(label); t.SetLayer(K.F_SilkS); t.SetTextSize(V(0.7, 0.7)); t.SetTextThickness(mm(0.12))
    t.SetHorizJustify(K.GR_TEXT_H_ALIGN_LEFT); t.SetVertJustify(K.GR_TEXT_V_ALIGN_BOTTOM)
    t.SetPosition(V(x1, max(y1 - 0.15, 0.9))); b.Add(t)
group("CHARGER: TP5100, SET BRIDGED (2S)", ["J5"])
# Terminal pin names: J5 has two GND slots next to BAT, and J6 goes to the Pi with no other polarity mark.
TERMS = [("J5", ("VIN", "GND", "BAT", "GND"), 1.2), ("J6", ("+5V", "GND"), -1.2)]
if BUDGET:
    TERMS += [("J1", ("+12V", "GND"), 1.2), ("J7", ("IN+", "IN-", "VBUS"), 1.2), ("J8", ("VCC", "GND", "SCL", "SDA"), 1.2),
              ("J9", ("VIN", "GND", "VOUT", "EN"), -1.2)]
for ref, names, dy in TERMS:
    fp = b.FindFootprintByReference(ref); bb = fp.GetBoundingBox(False)
    y = K.ToMM(bb.GetBottom() if dy > 0 else bb.GetTop()) + dy
    for pad in fp.Pads():
        text(b, names[int(pad.GetNumber()) - 1], K.ToMM(pad.GetPosition().x), y, 1.0 if fp.GetValue() != "INA226 I2C" else 0.7)   # 0.1" header: smaller
group("DIODE-OR", ["D1", "D2"])
group("PICO 5V", ["U1", "C3", "C4", "D3"])
group("PI PWR BTN", ["Q2", "R6", "J3"])
group("BUCK EN", ["Q1", "R5"])
group("ADC", ["R1", "R2", "R3", "R4", "C1", "C2"])
group("STATUS", ["LED1", "LED2", "LED3", "R7", "R8", "R9", "SW1"])
# ---------------------------------------------------------------- maze router (from power-monitor, 0.1 mm grid)
G = 0.1
NX, NY = int(W / G) + 1, int(H / G) + 1
GX, GY = np.meshgrid(np.arange(NX) * G, np.arange(NY) * G, indexing="ij")
owner = np.zeros((2, NX, NY), np.int32)        # 0 free, >0 net code, -1 blocked
LAYERS = (K.F_Cu, K.B_Cu)
INFL = CLEAR + SIG_W / 2 + 0.05                 # keep-out around foreign copper for SIG_W centrelines
PWR_W = 1.8   # 5 A on 1 oz copper; boxed-in header pins neck down to SIG_W
POWER = {"VIN", "PACK", "BAT", "VBUCK", "+5V"}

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
for f in b.GetFootprints():   # the Pico footprint's antenna keep-out (a Pico W fits the same headers)
    for z in f.Zones():
        r = z.GetBoundingBox(); sl = box(K.ToMM(r.GetLeft()) - INFL, K.ToMM(r.GetTop()) - INFL, K.ToMM(r.GetRight()) + INFL, K.ToMM(r.GetBottom()) + INFL)
        for li in (0, 1): owner[li][sl] = -1
for p in ALL_PADS:   # a pad's own copper is its net's, even where a 0.4 mm-pitch neighbour's halo overlaps it
    if p.GetNetCode():
        for li, i, j in pad_cells(p): owner[li, i, j] = p.GetNetCode()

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
    tree = pad_cells(first, s) or pad_cells(first)
    centers = {c: xy(first.GetPosition()) for c in tree}
    for p in sorted(pads[1:], key=lambda p: math.dist(xy(p.GetPosition()), xy(first.GetPosition()))):
        tc = pad_cells(p, s) or pad_cells(p)
        path, pw = astar(code, tree, tc, xy(p.GetPosition()), w), w
        if not path and w > SIG_W:   # boxed-in pad: fall back to a signal-width neck
            path, pw = astar(code, tree, pad_cells(p), xy(p.GetPosition()), SIG_W), SIG_W
        if not path:
            fails.append((name, p.GetParentFootprint().GetReference(), p.GetNumber())); continue
        emit(path, code, name, pw)
        s0, e = path[0], path[-1]
        if s0 in centers: track([centers[s0], (s0[1] * G, s0[2] * G)], name, LAYERS[s0[0]], pw)
        track([(e[1] * G, e[2] * G), xy(p.GetPosition())], name, LAYERS[e[0]], pw)
        for c in tc: centers[c] = xy(p.GetPosition())
        tree += path + tc

fps = {f.GetReference(): f for f in b.GetFootprints()}
by_net = {}
for p in ALL_PADS:
    if p.GetNetCode() and p.GetParentFootprint().GetReference()[0] != "H" and True:
        by_net.setdefault(p.GetNetname(), []).append(p)
def span(ps):
    xs, ys = [xy(p.GetPosition())[0] for p in ps], [xy(p.GetPosition())[1] for p in ps]
    return max(xs) - min(xs) + max(ys) - min(ys)
def width(name, ps):   # ponytail: power runs at the narrowest connector pad; R/C pads and boxed-in pins neck down
    if name not in POWER: return SIG_W
    ps = [p for p in ps if p.GetParentFootprint().GetReference()[0] not in "RC"] or ps   # dividers/decoupling take a neck
    return max(SIG_W, min(PWR_W, *(min(K.ToMM(p.GetSize().x), K.ToMM(p.GetSize().y)) for p in ps)))
order = sorted((n for n in by_net if n != "GND" and len({id(p) for p in by_net[n]}) > 1),
               key=lambda n: (n in POWER, span(by_net[n])))
# Rip-up and retry: nets that fail move to the front and the whole board routes again.
# ponytail: whole-board restart, not negotiated congestion; fine while a pass takes ~1 min.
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

def zone(L, name, rect, prio, conn):
    z = K.ZONE(b); z.SetLayer(L); z.SetNet(net(name)); z.SetAssignedPriority(prio)
    z.SetLocalClearance(mm(0.3)); z.SetMinThickness(mm(0.25)); z.SetPadConnection(conn)
    z.SetThermalReliefGap(mm(0.25)); z.SetThermalReliefSpokeWidth(mm(0.5))   # spokes fit between 0.1" header pins
    o = z.Outline(); o.NewOutline()
    x1, y1, x2, y2 = rect
    for x, y in [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]: o.Append(mm(x), mm(y))
    b.Add(z)
# ponytail: no power pours, the 1.8 mm tracks carry it. Stitch the two GND pours on a 3 mm grid wherever both layers are clear,
# so islands boxed in by tracks on one side still reach ground through the other.
gc = net("GND").GetNetCode()
for x in np.arange(1.5, W - 1, 3.0):
    for y in np.arange(1.5, H - 1, 3.0):
        sl = box(x - 0.35, y - 0.35, x + 0.35, y + 0.35)
        if all(np.isin(owner[li][sl], (0, gc)).all() for li in (0, 1)):
            x, y = float(x), float(y); via(x, y, "GND")
            for li in (0, 1): stamp_seg(li, (x, y), (x, y), 0.3, gc)
for L in LAYERS:
    zone(L, "GND", (0.3, 0.3, W - 0.3, H - 0.3), 0, K.ZONE_CONNECTION_THERMAL)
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

out = os.path.join(HERE, STEM + ".kicad_pcb")
b.Save(out)
# DRC reads its rules from the project file, and BOARD() doesn't write one: without it kicad-cli checks KiCad's
# 0.2 mm defaults instead of the 0.25 mm this board routes at.
import json
with open(out[:-3] + "pro", "w") as fh:
    json.dump({"board": {"design_settings": {"rules": {"min_clearance": CLEAR, "min_track_width": SIG_W,
               "min_hole_clearance": 0.2, "min_via_diameter": 0.6, "min_through_hole_diameter": 0.3}}},
               "net_settings": {"classes": [{"name": "Default", "clearance": CLEAR, "track_width": SIG_W,
               "via_diameter": 0.6, "via_drill": 0.3}]}, "meta": {"filename": STEM + ".kicad_pro", "version": 1}}, fh, indent=1)
# M4's four GND pins sit in a 2x2 block walled in by the 5 V and VIN tracks: one spoke each, plus the block itself, is plenty,
# and a thermal (not a solid pour) keeps them solderable with an ordinary iron.
with open(out[:-3] + "dru", "w") as fh:
    fh.write('(version 1)\n(rule "buck GND block" (condition "A.Parent == \'M4\'") (constraint min_resolved_spokes 1))\n')
print("saved", out)

# BOM grouped by value + footprint. Inductor MPNs are keyed "L:<value>" so a cap of the same value doesn't take one. ponytail: MPNs only where the part isn't generic; fab picks R/C.
import csv, itertools
MPN = {"Pico": "SC0915 (Pico) / SC1631 (Pico 2)", "HUSB238 PD": "Adafruit 5807", "INA238": "Adafruit 6349",
       "D36V50F5": "Pololu 4091", "SB560": "SB560", "1N5819": "1N5819", "L78L05": "L78L05ACZ", "2N7000": "2N7000",
       "2S pack": "B2P-VH", "TP5100": "TP5100 2S module + MKDS 1,5/4-5,08", "5V to Pi": "MKDS 1,5/2-5,08",
       "button": "6x6 mm tact", "12V IN": "MKDS 1,5/2-5,08 + CH224K/IP2721 12 V trigger",
       "INA226 power": "MKDS 1,5/3-5,08 + INA226 module (10 mOhm shunt)", "INA226 I2C": "2.54 mm 1x4 header",
       "5V buck": "MKDS 1,5/4-5,08 + Mini560 Pro 5 V", "PWR_BTN": "2.54 mm 1x2 header"}
parts = sorted(((f.GetValue(), f.GetFPIDAsString(), f.GetReference()) for f in b.GetFootprints() if f.GetReference()[0] != "H"),
               key=lambda t: (t[0], t[1]))
with open(os.path.join(HERE, STEM + "-bom.csv"), "w", newline="") as fh:
    wr = csv.writer(fh); wr.writerow(["Qty", "Value", "Footprint", "MPN", "Refs"])
    for (val, fpid), grp in itertools.groupby(parts, key=lambda t: (t[0], t[1])):
        refs = [g[2] for g in grp]
        wr.writerow([len(refs), val, fpid, MPN.get(f"{refs[0][0]}:{val}", MPN.get(val, "")), " ".join(refs)])
