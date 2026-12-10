"""Generate a KiCad schematic from the built board, so the two can't disagree.

  python3 schematic.py pi-ups-v3.kicad_pcb   ->  pi-ups-v3.kicad_sch

Run with KiCad's bundled Python (needs pcbnew). Every symbol pin gets a net label taken from the
matching footprint pad, or a no-connect flag. Passives come from KiCad's stock libraries; ICs and
connectors get a generated box symbol whose pins are named after their nets.
Adapted from power-monitor/hw/schematic.py.
"""
import glob, os, re, subprocess, sys, tempfile, uuid
import pcbnew as K

SYMDIR = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols"
NS = uuid.UUID("0b7a3c1e-5d0e-4f4e-9a21-7c1d2e3f4a50")
FONT = "(effects (font (size 1.27 1.27))"


def fp_lib_id(fp):   # build.py loads footprints by file, so the board has no library nickname
    name = fp.GetFPID().GetLibItemName().wx_str()
    hit = glob.glob(f"{SYMDIR}/../footprints/*.pretty/{name}.kicad_mod")
    return f"{os.path.basename(os.path.dirname(hit[0]))[:-7]}:{name}" if hit else name


def uid(*k):   # stable uuids, so a rebuild only diffs where the design changed
    return str(uuid.uuid5(NS, "/".join(map(str, k))))


def sexpr_block(text, start):   # text[start] == "(" -> index past its matching ")"
    depth, i, q = 0, start, False
    while True:
        c = text[i]
        if q:
            if c == "\\": i += 1
            elif c == '"': q = False
        elif c == '"': q = True
        elif c == "(": depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0: return i + 1
        i += 1


_libs = {}
def lib_symbol(lib_id):
    """(text for lib_symbols, pins [(number, x, y, angle)] of unit 1 / body style 1)."""
    lib, name = lib_id.split(":")
    if lib not in _libs:
        _libs[lib] = open(f"{SYMDIR}/{lib}.kicad_sym").read()
    t = _libs[lib]
    m = re.search(r'\n\t\(symbol "%s"\n' % re.escape(name), t)
    body = t[m.start() + 1:sexpr_block(t, m.start() + 2)]
    assert "(extends" not in body, lib_id
    pins = []
    for sm in re.finditer(r'\(symbol "%s_(\d+)_(\d+)"' % re.escape(name), body):
        u, style = map(int, sm.groups())
        if u not in (0, 1) or style not in (0, 1): continue
        sub = body[sm.start():sexpr_block(body, sm.start())]
        for pm in re.finditer(r"\(pin ", sub):
            p = sub[pm.start():sexpr_block(sub, pm.start())]
            x, y, a = map(float, re.search(r"\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)", p).groups())
            pins.append((re.search(r'\(number "([^"]*)"', p).group(1), x, y, int(a)))
    return body.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1), pins


def box_symbol(lib_id, pads):
    """Rectangle with passive pins, half down each side. pads: {number: net}. ponytail: pin names
    are nets, not datasheet names; swap for a real symbol if anyone reads this for pin functions."""
    name = lib_id.split(":")[1]
    nums = sorted(pads, key=lambda n: (re.sub(r"\d", "", n), int(re.sub(r"\D", "", n) or 0)))
    half = (len(nums) + 1) // 2
    h = half * 2.54 / 2 + 1.27
    pins, pt = [], []
    for k, n in enumerate(nums):
        left = k < half
        y = h - 2.54 - 2.54 * (k if left else k - half)
        x, a = (-15.24, 0) if left else (15.24, 180)
        pins.append((n, x, round(y, 2), a))
        pt.append(f'(pin passive line (at {x} {y:.2f} {a}) (length 5.08) (name "{pads[n] or "NC"}" {FONT}))'
                  f' (number "{n}" {FONT})))')
    text = (f'(symbol "{lib_id}" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n'
            f'  (property "Reference" "U" (at 0 {h + 1.27:.2f} 0) {FONT}))\n'
            f'  (property "Value" "{name}" (at 0 {-h - 1.27:.2f} 0) {FONT}))\n'
            f'  (property "Footprint" "" (at 0 0 0) {FONT} (hide yes)))\n'
            f'  (property "Datasheet" "" (at 0 0 0) {FONT} (hide yes)))\n'
            f'  (symbol "{name}_0_1" (rectangle (start -10.16 {h:.2f}) (end 10.16 {-h:.2f})'
            f' (stroke (width 0.254) (type default)) (fill (type background))))\n'
            f'  (symbol "{name}_1_1" {" ".join(pt)}))')
    return text, pins


def pick(ref):
    p = re.sub(r"\d", "", ref)
    if ref in ("Q2", "Q3"): return "Transistor_FET:Q_PMOS_GSD"   # VCONN switches
    if ref in ("Q4", "Q5"): return None   # DFN with merged drain pads: a box keeps pad numbers
    return {"TP": "Connector:TestPoint", "R": "Device:R", "C": "Device:C", "L": "Device:L", "D": "Device:LED", "TH": "Device:Thermistor_NTC",
            "Y": "Device:Crystal_GND24", "Q": "Transistor_FET:Q_NMOS_GSD", "SW": "Switch:SW_Push", "JP": "Jumper:SolderJumper_2_Bridged",
            "BT": "Device:Battery_Cell", "H": "Mechanical:MountingHole"}.get(p)   # None -> box (U, J)


def main(pcb):
    board = K.LoadBoard(pcb)
    stem = os.path.splitext(os.path.basename(pcb))[0]
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    nets = {r: {p.GetNumber(): p.GetNetname() for p in fp.Pads() if p.GetNumber()} for r, fp in fps.items()}

    libs = {}
    for ref in fps:
        lib_id = pick(ref) or f"pi-ups-v3:{fps[ref].GetValue().replace(' ', '_')}_{ref}"
        if lib_id not in libs:
            libs[lib_id] = box_symbol(lib_id, nets[ref]) if lib_id.startswith("pi-ups-v3:") else lib_symbol(lib_id)

    # ---- placement: boxes along the top, the rest on a grid below, grouped by prefix ----
    # ponytail: shelf packing by reference, not by function; labels carry the connectivity.
    key = lambda r: (pick(r) is not None, re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0))
    pos, x, y, row_h, prev = {}, 25.4, 30.48, 0, None
    for ref in sorted(fps, key=key):
        lib_id = pick(ref) or f"pi-ups-v3:{fps[ref].GetValue().replace(' ', '_')}_{ref}"
        pins = libs[lib_id][1]
        boxed = lib_id.startswith("pi-ups-v3:")
        hh = (max([abs(p[2]) for p in pins] + [2.54]) * 2 + 10.16) if boxed else 17.78
        ww = 66.04 if boxed else 22.86
        pre = re.sub(r"\d", "", ref)
        if x + ww > 560 or (prev and pre != prev):   # one row per prefix
            x, y, row_h = 25.4, y + row_h, 0
        prev = pre
        top = max([p[2] for p in pins] + [0]) if boxed else 0
        pos[ref] = (x + (ww / 2 if boxed else 5.08), y + top + 5.08)
        x, row_h = x + ww, max(row_h, hh)

    root = uid(stem, "root")
    out, items = [], []
    for ref in sorted(fps, key=key):
        fp, (sx, sy) = fps[ref], pos[ref]
        lib_id = pick(ref) or f"pi-ups-v3:{fp.GetValue().replace(' ', '_')}_{ref}"
        pins = libs[lib_id][1]
        xmax = max([p[1] for p in pins] + [0])
        tx, ty = sx + xmax + 2.54, sy - 1.27          # text beside the part (vertical 2-pin parts)
        if all(p[2] == 0 for p in pins) and len(pins) == 2:
            tx, ty = sx - 2.54, sy - 5.08             # horizontal: above it
        elif xmax > 2.54:
            tx, ty = sx - 10.16, sy - min(p[2] for p in pins) + 1.27   # boxes: under the bottom pin
        props = [("Reference", ref, tx, ty, ""),
                 ("Value", fp.GetValue(), tx, ty + 2.54, ""),
                 ("Footprint", fp_lib_id(fp), sx, sy, " (hide yes)")]
        s = [f'(symbol (lib_id "{lib_id}") (at {sx:.2f} {sy:.2f} 0) (unit 1) (exclude_from_sim no)'
             f' (in_bom {"no" if ref.startswith("H") else "yes"}) (on_board yes) (dnp no) (uuid "{uid(stem, ref)}")']
        s += [f'  (property "{k}" "{v}" (at {x:.2f} {y:.2f} 0) {FONT} (justify left){h}))' for k, v, x, y, h in props]
        seen = set()
        for num, px, py, a in pins:
            if num in seen: continue   # stacked duplicate
            seen.add(num)
            s.append(f'  (pin "{num}" (uuid "{uid(stem, ref, "pin", num)}"))')
            x, y = sx + px, sy - py
            net = nets[ref].get(num, "")
            if net:
                la = {0: 180, 180: 0, 90: 270, 270: 90}[a]
                just = "right" if la in (180, 270) else "left"
                items.append(f'(label "{net}" (at {x:.2f} {y:.2f} {la}) {FONT} (justify {just} bottom))'
                             f' (uuid "{uid(stem, ref, "lbl", num)}"))')
            else:
                items.append(f'(no_connect (at {x:.2f} {y:.2f}) (uuid "{uid(stem, ref, "nc", num)}"))')
        s.append(f'  (instances (project "{stem}" (path "/{root}" (reference "{ref}") (unit 1)))))')
        out.append("\n".join(s))

    sch = f"{os.path.dirname(pcb) or '.'}/{stem}.kicad_sch"
    with open(sch, "w") as f:
        f.write(f'(kicad_sch (version 20250114) (generator "pi-ups-v3-schematic.py") (generator_version "9.0")\n'
                f' (uuid "{root}") (paper "A2")\n'
                f' (title_block (title "Pi UPS {stem}") (rev "0.1") (comment 1 "Generated from {stem}.kicad_pcb by hw-v3/schematic.py - do not edit"))\n'
                f' (lib_symbols\n' + "\n".join(v[0] for v in libs.values()) + ")\n"
                + "\n".join(out) + "\n" + "\n".join(items) +
                '\n (sheet_instances (path "/" (page "1")))\n (embedded_fonts no)\n)\n')

    # Check: the netlist KiCad reads back from the schematic must match the board pad for pad.
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "-o", f"{d}/n.net", sch],
                       check=True, capture_output=True)
        nl = open(f"{d}/n.net").read()
    got = {}
    for nm in re.finditer(r'\(net\s+\(code "\d+"\)\s+\(name "([^"]*)"\)', nl):
        blk = nl[nm.start():sexpr_block(nl, nm.start())]
        name = nm.group(1).lstrip("/")
        for r, p in re.findall(r'\(node\s+\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)', blk):
            if not r.startswith("#"): got[(r, p)] = "" if name.startswith("unconnected-") else name
    want = {(r, p): n for r, d in nets.items() for p, n in d.items()}
    bad = {k: (want.get(k), got.get(k)) for k in set(want) | set(got) if want.get(k, "") != got.get(k, "")}
    assert not bad, f"schematic/board mismatch: {sorted(bad.items())[:10]}"
    print(f"{sch}: {len(want)} pads match")


if __name__ == "__main__":
    main(sys.argv[1])
