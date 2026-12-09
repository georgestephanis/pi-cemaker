#!/usr/bin/env python3
"""Printed 18650 cradle for BT1/BT2 on the back of pi-ups-v2: writes pi-ups-v2-18650-cradle.step. No dependencies.

One part per cell, the same part for both (BT2 is BT1 turned 180°). It sits on the back of the board between the
holder's end pads. Solder a spring clip to each pad (BT1/BT2 pads 1 and 2); the clips hold the cell lengthwise and
the cradle holds it sideways, with a light snap at the top edges.
Fixing: two M3 self-tapping screws from the front through the holder's 3.45 mm holes into the blind pilots.
Frame: x along the cell and y as on the board, mm from the holder centre; z away from the board. Print as modelled,
base on the bed.
ponytail: planar faces only (the trough is a 10° polygon around the cell), so the STEP needs no CAD kernel.
"""
import math, os

R = 9.6              # trough radius: 18650s are 18.3-18.9 mm, protected ones at the top end
BASE = 2.0           # plastic under the cell
CZ = BASE + R        # cell axis height above the board: clips must touch the cell ends here
LIP = 2.5            # walls rise this far above the axis; opening 18.5 mm, so the cell clicks in
HW, HL = 11.0, 35.5  # half width (cells are 23 mm apart) and half length (pads start at 35.94)
HOLES = [(-27.62, -8.0), (27.62, 8.0)]   # holder's 3.45 mm holes, from pcbnew, same for BT1 and BT2
PILOT, DEPTH = 2.5, 4.0                  # M3 self-tap; the trough floor is 4.8 mm up at |y| = 6.75


def profile():
    """(y, z) outline, counter-clockwise: base, right wall, trough, left wall."""
    a0 = math.pi - math.asin(math.sqrt(R * R - LIP * LIP) / R)   # angle from straight down to the lip edge
    n = math.ceil(2 * a0 / math.radians(10))
    rc = R / math.cos(a0 / n)                                 # vertices outside the circle: facets never pinch the cell
    arc = [(rc * math.sin(a0 - 2 * a0 * i / n), CZ - rc * math.cos(a0 - 2 * a0 * i / n)) for i in range(n + 1)]
    top = arc[0][1]
    return [(-HW, 0), (HW, 0), (HW, top)] + arc + [(-HW, top)]


def faces():
    """[(outward normal, [outer loop, *holes])], loops as 3D points."""
    P = profile(); out = []
    for i, (a, b) in enumerate(zip(P, P[1:] + P[:1])):
        loops = [[(-HL, *a), (HL, *a), (HL, *b), (-HL, *b)]]
        if i == 0: loops += [[(x + sx * PILOT / 2, y + sy * PILOT / 2, 0) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                             for x, y in HOLES]
        out.append(((0, b[1] - a[1], a[0] - b[0]), loops))
    for x in (-HL, HL):
        out.append(((x, 0, 0), [[(x, y, z) for y, z in P]]))
    for x, y in HOLES:   # pilot walls and roof; normals point into the hole
        c = [(x + sx * PILOT / 2, y + sy * PILOT / 2) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for a, b in zip(c, c[1:] + c[:1]):
            out.append(((x - (a[0] + b[0]) / 2, y - (a[1] + b[1]) / 2, 0), [[(*a, 0), (*b, 0), (*b, DEPTH), (*a, DEPTH)]]))
        out.append(((0, 0, -1), [[(*p, DEPTH) for p in c]]))
    return out


def sub(a, b): return tuple(p - q for p, q in zip(a, b))
def dot(a, b): return sum(p * q for p, q in zip(a, b))
def newell(L): return tuple(sum((L[i][j] - L[i - 1][j]) * (L[i][k] + L[i - 1][k]) for i in range(len(L))) for j, k in ((1, 2), (2, 0), (0, 1)))
def unit(v): n = math.sqrt(dot(v, v)); return tuple(c / n for c in v)


def step(name, fcs):
    ents, ids = [], {}
    def e(s): ents.append(s); return f"#{len(ents)}"
    def pt(p): return e("CARTESIAN_POINT('',(%s))" % ",".join(f"{c:.6f}" for c in p))
    def dr(d): return e("DIRECTION('',(%s))" % ",".join(f"{c:.9f}" for c in d))
    verts, edges, uses = {}, {}, {}
    def vx(p):
        k = tuple(round(c, 6) for c in p)
        if k not in verts: verts[k] = e(f"VERTEX_POINT('',{pt(k)})")
        return k
    def oe(a, b):
        a, b = vx(a), vx(b); k = (min(a, b), max(a, b))
        if k not in edges:
            d = sub(k[1], k[0]); ln = math.sqrt(dot(d, d))
            line = e(f"LINE('',{pt(k[0])},{e(f'VECTOR({chr(39)}{chr(39)},{dr(unit(d))},{ln:.6f})')})")
            edges[k] = e(f"EDGE_CURVE('',{verts[k[0]]},{verts[k[1]]},{line},.T.)")
        uses[(a, b)] = uses.get((a, b), 0) + 1
        return e(f"ORIENTED_EDGE('',*,*,{edges[k]},{'.T.' if a == k[0] else '.F.'})")
    afs = []
    for nrm, loops in fcs:
        nrm = unit(nrm); bounds = []
        for j, L in enumerate(loops):
            if (dot(newell(L), nrm) > 0) != (j == 0): L = L[::-1]   # outer loop CCW about the normal, holes CW
            el = e("EDGE_LOOP('',(%s))" % ",".join(oe(L[i], L[(i + 1) % len(L)]) for i in range(len(L))))
            bounds.append(e(f"{'FACE_OUTER_BOUND' if j == 0 else 'FACE_BOUND'}('',{el},.T.)"))
        ref = unit(sub(loops[0][1], loops[0][0]))
        plane = e(f"PLANE('',{e(f'AXIS2_PLACEMENT_3D({chr(39)}{chr(39)},{pt(loops[0][0])},{dr(nrm)},{dr(ref)})')})")
        afs.append(e(f"ADVANCED_FACE('',({','.join(bounds)}),{plane},.T.)"))
    bad = [k for k in uses if uses[k] != 1 or uses.get(k[::-1]) != 1]
    assert not bad, f"open or non-manifold edges: {bad[:3]}"
    solid = e(f"MANIFOLD_SOLID_BREP('{name}',{e("CLOSED_SHELL('',(%s))" % ','.join(afs))})")
    mm = e("(LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.))")
    rad = e("(NAMED_UNIT(*) PLANE_ANGLE_UNIT() SI_UNIT($,.RADIAN.))")
    sr = e("(NAMED_UNIT(*) SI_UNIT($,.STERADIAN.) SOLID_ANGLE_UNIT())")
    unc = e(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-06),{mm},'distance_accuracy_value','')")
    ctx = e(f"(GEOMETRIC_REPRESENTATION_CONTEXT(3) GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT(({unc})) "
            f"GLOBAL_UNIT_ASSIGNED_CONTEXT(({mm},{rad},{sr})) REPRESENTATION_CONTEXT('',''))")
    ax = e(f"AXIS2_PLACEMENT_3D('',{pt((0, 0, 0))},{dr((0, 0, 1))},{dr((1, 0, 0))})")
    rep = e(f"ADVANCED_BREP_SHAPE_REPRESENTATION('{name}',({ax},{solid}),{ctx})")
    app = e("APPLICATION_CONTEXT('automotive design')")
    e(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,{app})")
    prod = e(f"PRODUCT('{name}','{name}','',({e(f'PRODUCT_CONTEXT({chr(39)}{chr(39)},{app},{chr(39)}mechanical{chr(39)})')}))")
    pdf = e(f"PRODUCT_DEFINITION_FORMATION('','',{prod})")
    pd = e(f"PRODUCT_DEFINITION('design','',{pdf},{e(f'PRODUCT_DEFINITION_CONTEXT({chr(39)}part definition{chr(39)},{app},{chr(39)}design{chr(39)})')})")
    e(f"SHAPE_DEFINITION_REPRESENTATION({e(f'PRODUCT_DEFINITION_SHAPE({chr(39)}{chr(39)},{chr(39)}{chr(39)},{pd})')},{rep})")
    data = "\n".join(f"#{i + 1}={s};" for i, s in enumerate(ents))
    return (f"ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('{name}'),'2;1');\nFILE_NAME('{name}.step','',(''),(''),'cradle.py','','');\n"
            f"FILE_SCHEMA(('AUTOMOTIVE_DESIGN {{ 1 0 10303 214 1 1 1 1 }}'));\nENDSEC;\nDATA;\n{data}\nENDSEC;\nEND-ISO-10303-21;\n")


if __name__ == "__main__":
    arc = profile()[3:-1]   # trough never smaller than R: every facet midpoint is outside the circle
    assert min(math.hypot((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - CZ) for a, b in zip(arc, arc[1:])) >= R - 1e-9
    assert BASE + R - math.sqrt(R * R - (8 - PILOT / 2) ** 2) > DEPTH + 0.5     # pilots stay blind
    name = "pi-ups-v2-18650-cradle"
    open(os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".step"), "w").write(step(name, faces()))
    print(f"wrote {name}.step: cell axis {CZ} mm above the board, {2 * HL} x {2 * HW} x {profile()[2][1]:.1f} mm")
