"""Fit assembly: lidblock case + the keyboard PCB + the uDB C4 daughterboard, with interference checks.

Run after ./build.sh (needs build/lidblock.FCStd):  ./build.sh assembly
Inputs : parts/bakenko_65_iso.step (keyboard PCB), parts/uDB-C4-implementation-example.step (uDB C4 + example case),
         parts/plate_iso.step (plate), parts/SW_Cherry_MX_Plate.stp (switch, kiswitch library, CC-BY-SA 4.0),
         parts/keycaps/cherry_<w>u_R<row>.stl (Cherry profile keycaps, ConstantinoSchillebeeckx/cherry-mx-keycaps, MIT)
Output : build/lidblock_assembly.FCStd (Case, Lid, KeyboardPCB, uDB, Plate, Switches, Keycaps and half sections),
         build/lidblock_assembly.json (checks). All coordinates are the case frame (see lidblock.py).

Placement
  keyboard PCB: centred in the cavity, TOP face flush with the stud tops (z = -9.0); the studs pass through
                the board's edge notches (o-ring mount).
  plate       : aligned to the PCB by its 14 x 14 switch cutouts (onto the PCB's switch centre holes), top face
                PLATE_ABOVE_PCB above the PCB top (MX standard).
  switches    : one Cherry MX plate-mount model per switch cutout (model origin = PCB top).
  keycaps     : DSA profile (KEYCAPS = "dsa", generated with KeyV2 by tools/keyv2_dsa.scad into parts/keycaps_dsa/,
                one uniform shape for every row, KeyV2's ISO Enter) or the Cherry set (KEYCAPS = "cherry", rows R1-R4,
                generated ISO Enter); seated on the stems (KEYCAP_SEAT above the PCB top); widths follow from the
                switch spacing in each row.
  uDB C4      : taken from the example assembly (whose "up" is +Y and whose USB edge is -Z), turned into
                the case frame and aligned by its 4 mounting holes to the case's M2 holes, bottom face
                on the platform tops.
"""
import os, json, math
from collections import Counter as Counter_
import FreeCAD as App, Part, Import

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
BUILD = os.path.join(HERE, "build")
STUD_TOP_Z = -6.5          # stud tops (inner_height - stud_height below the rim; 12.0 mm below the case top face)
# stud tops (= PCB top) below the finished case's top face: 12.0 at the original 4.0 mm wall raise (user 2026-09-27);
# since the 2.5 mm bottom shave (user 2026-09-28, option 1) the walls rise until the rest is flush, so it follows the raise.
# The top face is the step top; the 2.0 mm step (was 1.5) adds 0.5, read from the build report.
_lb = json.load(open(os.path.join(BUILD, "lidblock.json")))
_raise = _lb["wall_raise_mm"]   # solved by lidblock.py
TOP_FACE_TO_STUDS_AT_RAISE4 = 12.0 + (_lb.get("step_height_mm", 1.5) - 1.5)
PLATFORM_TOP_Z = -18.2     # uDB platform tops (cable gate -17.7, pocket -1.0, platforms +0.5)
ANGLE = 6.0                # the block's tilt about X to the desk (lidblock.py)
UDB_LEVEL = False          # the uDB seat: False = the master's platforms as they are (restored 2026-12-04, user);
                           # True = lidblock.py's desk-level rework of 2026-12-03
UDB_SEAT_Y, UDB_PAD_Z = 48.1, -18.2   # (level seat only) it passes through this point (rear pad edge)
SCREWS = [(sx * 7.0, y) for sx in (1, -1) for y in (45.85, 33.35)]   # the master's M2 pattern
PLATE_ABOVE_PCB = 5.0      # plate top above the PCB top (MX)
KEYCAP_SEAT = 11.6         # keycap stem bottom above the PCB top (on the MX slider shoulder, from the switch model)
KEY_CLEAR = 16.0           # lid keycap pocket ceiling (case frame z), from lidblock.py
U = 19.05                  # 1u key pitch
TAB = (86.2, 94.78, -48.1, -29.05)   # front-wall tab footprint (x0, x1, y0, y1), from the master
FLOOR_Z = -12.2            # cavity floor (inner_height below the rim); the tab runs from here up to the rim
WIDTHS = (1, 1.25, 1.5, 1.75, 2, 2.25, 2.5, 2.75, 6.25)
KEYCAPS = "dsa"            # "dsa" (KeyV2, parts/keycaps_dsa) or "cherry" (parts/keycaps, Constantino Schillebeeckx, MIT)


def keycap_mesh(w, row, cx, cy, z):
    """A keycap STL placed with its stem at (cx, cy, z). DSA (KeyV2): z up, stem and skirt bottom at the origin, the
    same for every row. Cherry: height along +Y, back towards +Z, one model per row."""
    import Mesh
    w = min(WIDTHS, key=lambda v: abs(v - w))
    if KEYCAPS == "dsa":
        m = Mesh.Mesh(os.path.join(HERE, "parts", "keycaps_dsa", f"dsa_{w:g}u.stl"))
        m.translate(cx, cy, z)
        return m
    m = Mesh.Mesh(os.path.join(HERE, "parts", "keycaps", f"cherry_{w:g}u_R{row}.stl"))
    rot = App.Rotation(App.Vector(0, 0, 1), 180).multiply(App.Rotation(App.Vector(1, 0, 0), 90))   # (x,y,z)->(-x,z,y)
    m.transform(App.Placement(App.Vector(cx, cy, z), rot).toMatrix())
    return m


def iso_enter_mesh(sx, sy, z, height=9.0, wall=1.2):
    """One-piece ISO Enter keycap (the downloaded Cherry set has none): the ISO L-shape (1.5u wide on the upper
    row, 1.25u on the lower, 2u tall, right-aligned) with the same 0.525 mm gap per side, sides drafted inwards
    by 2.8 mm to a flat top at `height` (Cherry R2/R3 height), hollow underneath. Stem at (sx, sy), skirt at z."""
    import MeshPart
    V = App.Vector
    # outline in the switch's frame (x to the right, y to the back); the switch sits at the corner between rows
    pts = [(-0.875, 1.0), (0.625, 1.0), (0.625, -1.0), (-0.625, -1.0), (-0.625, 0.0), (-0.875, 0.0)]
    face = Part.Face(Part.makePolygon([V(sx + x * U, sy + y * U, 0) for x, y in pts] + [V(sx + pts[0][0] * U, sy + pts[0][1] * U, 0)]))
    # join=2 (intersection): every ring keeps six sharp corners, so the ruled loft pairs matching edges. With the
    # default arc join only the concave inner corner was rounded, with a different radius per ring, which twisted
    # the side there (the odd inside corner in the renders).
    ring = lambda d, zz: face.makeOffset2D(-d, 2).OuterWire.translated(V(0, 0, zz))
    outer = Part.makeLoft([ring(0.525, 0), ring(0.525 + 2.8, height)], True)
    inner = Part.makeLoft([ring(0.525 + wall, -0.01), ring(0.525 + 2.8 + wall, height - wall)], True)
    try:                                          # round the six upright corners a little, like the Cherry caps
        ups = [e for e in outer.Edges if e.BoundBox.ZLength > height * 0.9]
        rounded = outer.makeFillet(0.8, ups)
        if rounded.isValid() and len(rounded.Solids) == 1:
            outer = rounded
    except Part.OCCError:
        pass
    cap = outer.cut(inner)
    cap.translate(V(0, 0, z))
    return MeshPart.meshFromShape(Shape=cap, LinearDeflection=0.05, AngularDeflection=0.3, Relative=False)


FONT_DIR, FONT_FILE = "/usr/share/fonts/TTF/", "DejaVuSans-Bold.ttf"   # user 2026-09-28: DejaVu Sans Bold
LEGEND_STYLE = "keyv2"     # DSA: legends cut into the dish by KeyV2 (tools/keyv2_dsa.scad), plus a flush dark fill
KEYV2_FONT = "DejaVu Sans:style=Bold"
KEYV2_SCAD = os.path.join(os.path.dirname(HERE), "tools", "keyv2_dsa.scad")
KEYV2_CACHE = os.path.join(HERE, "parts", "keycaps_dsa_legends")
LEGEND_DEPTH = 0.25        # legend solids: 0.12 mm sunk into the keycap top, 0.13 mm proud of it
LEGEND_OFFSET = (0.8, -0.8)  # nudge all legends right (+x) and down/towards the user (-y), mm


def read_kle(path):
    """Keyboard-layout-editor JSON (unquoted keys allowed) -> [(row, x_centre_u, width_u, legends, tall)]."""
    import re
    txt = re.sub(r'([{,])\s*([A-Za-z0-9]+)\s*:', r'\1"\2":', open(path, encoding="utf-8").read())
    rows = json.loads("[" + txt + "]")
    keys = []
    for r, row in enumerate(rows):
        x, w, h = 0.0, 1.0, 1.0
        for item in row:
            if isinstance(item, dict):
                x += item.get("x", 0); w = item.get("w", w); h = item.get("h", h)
                continue
            keys.append((r, x + w / 2, w, item.split("\n"), h > 1.5))
            x += w; w, h = 1.0, 1.0
    return keys


def legend_solid(text, size, mesh, anchor, corner, max_w):
    """Legend text as a thin solid lying on the keycap mesh's top surface.
    anchor = (x, y) of the text box corner named by corner ('tl', 'bl', 'tr')."""
    chars = Part.makeWireString(text, FONT_DIR, FONT_FILE, size, 0)
    faces = []
    for ch in chars:
        if ch:
            try:
                faces.append(Part.makeFace(ch, "Part::FaceMakerBullseye"))
            except Exception:
                pass
    if not faces:
        return None
    f = Part.makeCompound(faces)
    bb = f.BoundBox
    if bb.XLength > max_w:                       # shrink words that are too wide for the keycap top
        f.scale(max_w / bb.XLength); bb = f.BoundBox
    f.translate(App.Vector(-bb.Center.x, -bb.Center.y, 0))
    ax, ay = anchor
    cx = ax + bb.XLength / 2 if corner in ("tl", "bl") else ax - bb.XLength / 2
    cy = ay - bb.YLength / 2 if corner in ("tl", "tr") else ay + bb.YLength / 2
    def top_at(x, y):
        hits = mesh.nearestFacetOnRay((x, y, 60.0), (0, 0, -1))
        return max(pt[2] for pt in hits.values()) if hits else None
    pts = [(cx - bb.XLength / 2, cy - bb.YLength / 2), (cx + bb.XLength / 2, cy - bb.YLength / 2), (cx, cy + bb.YLength / 2)]
    zs = [top_at(x, y) for x, y in pts]
    if None in zs:
        return None
    P = [App.Vector(x, y, z) for (x, y), z in zip(pts, zs)]
    n = (P[1] - P[0]).cross(P[2] - P[0]); n.normalize()
    if n.z < 0: n = -n
    zc = top_at(cx, cy) or sum(zs) / 3
    solid = f.extrude(App.Vector(0, 0, LEGEND_DEPTH))
    solid.translate(App.Vector(0, 0, -LEGEND_DEPTH / 2))
    solid.Placement = App.Placement(App.Vector(cx, cy, zc - 0.005), App.Rotation(App.Vector(0, 0, 1), n))
    return solid


def text_width(text, size):
    """Width of a legend in the legend font (FreeCAD's text tool; the same DejaVu Sans Bold file OpenSCAD uses)."""
    wires = [w for ch in Part.makeWireString(text, FONT_DIR, FONT_FILE, size, 0) for w in ch]
    return Part.makeCompound(wires).BoundBox.XLength if wires else 0.0


def keyv2_caps(keys, iso, cap_list, specs, zc):
    """Replace every keycap that has legends by its KeyV2 twin with the legends cut 0.2 mm into the dish, and collect
    the matching legend fills. STLs are cached in KEYV2_CACHE by a hash of the key, its legends, the font and the
    generator, so only new or changed keys run OpenSCAD (about 10 s per part, 4 in parallel)."""
    import Mesh, hashlib, subprocess
    from concurrent.futures import ThreadPoolExecutor
    os.makedirs(KEYV2_CACHE, exist_ok=True)
    gen_hash = hashlib.sha1(open(KEYV2_SCAD, "rb").read()).hexdigest()[:10]
    esc = lambda t: t.replace("\\", "\\\\").replace('"', '\\"')
    ids = [(x, y) for x, y, w, r in keys] + (["iso"] if iso else [])
    widths = [w for x, y, w, r in keys] + ([None] if iso else [])
    jobs, parts_of = [], {}
    for kid, w in zip(ids, widths):
        legs = specs.get(kid)
        if not legs:
            continue
        spec = {"w": "iso" if kid == "iso" else w, "legends": legs, "font": KEYV2_FONT, "gen": gen_hash}
        h = hashlib.sha1(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:16]
        paths = {m: os.path.join(KEYV2_CACHE, f"{h}_{m}.stl") for m in ("body", "legends")}
        parts_of[kid] = paths
        base = ["openscad", "-D", f'$font="{KEYV2_FONT}"'] + (["-D", "ISO=true"] if kid == "iso" else ["-D", f"W={w:g}"])
        for i in range(3):
            t, x, y, sz, ha, va = legs[i] if i < len(legs) else ["", 0, 0, 3, "left", "top"]
            base += ["-D", f'T{i}="{esc(t)}"', "-D", f"X{i}={x}", "-D", f"Y{i}={y}", "-D", f"S{i}={sz}",
                     "-D", f'H{i}="{ha}"', "-D", f'V{i}="{va}"']
        for m, path in paths.items():
            if not os.path.exists(path):
                jobs.append(base + ["-D", f'MODE="{m}"', "-o", path, KEYV2_SCAD])
    def run(a):
        r = subprocess.run(a, capture_output=True, text=True)
        if r.returncode or not os.path.exists(a[-2]):
            raise RuntimeError(f"openscad failed for {a[-2]}: {r.stderr[-400:]}")
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(run, jobs))
    caps, legends, legend_half, new_list = Mesh.Mesh(), Mesh.Mesh(), Mesh.Mesh(), []
    for kid, (cx, m) in zip(ids, cap_list):
        if kid in parts_of:
            sx, sy = (iso[0], iso[1]) if kid == "iso" else kid
            m = Mesh.Mesh(parts_of[kid]["body"]); m.translate(sx, sy, zc)
            f = Mesh.Mesh(parts_of[kid]["legends"]); f.translate(sx, sy, zc)
            legends.addMesh(f)
            if m.BoundBox.XMax < 0.5:
                legend_half.addMesh(f)
        caps.addMesh(m); new_list.append((cx, m))
    return caps, new_list, legends, legend_half, len(jobs)


def layout(centres, rows_u=16):
    """Rows (back to front) and key widths from switch centres: [(x, y, width_u, row_profile)] plus ISO Enter.
    Each width comes from the chain from the left, capped by where the next key starts (the next key is at least
    1u) and, for the last key, by the rows_u board edge, so gaps (for example before the arrows) are kept as gaps."""
    ys = sorted({round(y, 1) for _, y in centres}, reverse=True)
    rows = []
    for y in ys:
        if not any(abs(r - y) < 3 for r in rows):
            rows.append(y)
    main = sorted(rows, key=lambda y: -sum(1 for _, cy in centres if abs(cy - y) < 3))[:5]
    main.sort(reverse=True)
    profile = {main[0]: 1, main[1]: 2, main[2]: 3, main[3]: 4, main[4]: 4}
    keys, iso = [], None
    x_left = min(x for x, y in centres if abs(y - main[0]) < 3) - U / 2
    x_right = x_left + rows_u * U
    snap = lambda w: min(WIDTHS, key=lambda v: abs(v - w))
    for ry in main:
        row = sorted(c for c in centres if abs(c[1] - ry) < 3)
        right = x_left
        for i, (x, y) in enumerate(row):
            w_left = 2 * (x - right) / U
            w_cap = 2 * (row[i + 1][0] - x) / U - 1 if i + 1 < len(row) else 2 * (x_right - x) / U
            w = snap(max(1.0, min(w_left, w_cap)))
            keys.append((x, ry, w, profile[ry]))
            right = x + w * U / 2
    for x, y in centres:                                  # a switch between two rows = ISO Enter
        if all(abs(y - ry) >= 3 for ry in main):
            iso = (x, y)
    return keys, iso, main


def import_step(path):
    d = App.newDocument("imp")
    Import.insert(path, d.Name)
    return d


def solids_of(o):
    return Part.makeCompound([s.copy() for s in o.Shape.Solids])


def main():
    case_doc = App.openDocument(os.path.join(BUILD, "lidblock.FCStd"))
    case = case_doc.getObject("Case").Shape.copy()
    lid = case_doc.getObject("Lid").Shape.copy()
    lid_rest = case_doc.getObject("LidRest").Shape.copy()      # the lid turned into the wrist rest (open pose)

    # keyboard PCB: the board solid plus its components ('bakenko_65_iso 1' holds all 109 solids)
    kd = import_step(os.path.join(HERE, "parts", "bakenko_65_iso.step"))
    kb_obj = max((o for o in kd.Objects if hasattr(o, "Shape") and not o.Shape.isNull() and len(o.Shape.Solids) > 50),
                 key=lambda o: len(o.Shape.Solids))
    kb = solids_of(kb_obj)
    board = max(kb.Solids, key=lambda s: s.Volume)                    # the bare PCB
    bb = board.BoundBox
    kb.translate(App.Vector(-bb.Center.x, -bb.Center.y, STUD_TOP_Z - bb.ZMax))
    board = max(kb.Solids, key=lambda s: s.Volume)

    # uDB C4 from the example assembly
    ud = import_step(os.path.join(HERE, "parts", "uDB-C4-implementation-example.step"))
    udb = solids_of(ud.getObject("UDB_C4_v4"))
    udb_pcb = max(udb.Solids, key=lambda s: s.Volume)
    holes = sorted({(round(f.Surface.Center.x, 2), round(f.Surface.Center.z, 2)) for f in udb_pcb.Faces
                    if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - 1.1) < 0.01})
    # example frame -> case frame: rotate +90 deg about X ((x, y, z) -> (x, -z, y)), then translate so the
    # hole pattern centre lands on the case's M2 pattern centre and the PCB bottom on the platform tops
    udb.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), 90)
    udb_pcb = max(udb.Solids, key=lambda s: s.Volume)
    hc = App.Vector(sum(h[0] for h in holes) / len(holes), -sum(h[1] for h in holes) / len(holes), 0)
    target = App.Vector(0, sum(y for _, y in SCREWS) / 4, 0)
    udb.translate(App.Vector(target.x - hc.x, target.y - hc.y, PLATFORM_TOP_Z - udb_pcb.BoundBox.ZMin))
    udb_pcb = max(udb.Solids, key=lambda s: s.Volume)
    if UDB_LEVEL:
        # lidblock.py: the uDB seat is square to the desk (user 2026-12-03), so the board is tipped level about its own
        # mid-plane (the hole pattern stays on the M2 pattern in plan) and then set down on the level seat
        udb.rotate(App.Vector(0.0, target.y, PLATFORM_TOP_Z + 0.8), App.Vector(1, 0, 0), -ANGLE)
        udb_pcb = max(udb.Solids, key=lambda s: s.Volume)
        n = App.Vector(0.0, math.sin(math.radians(ANGLE)), math.cos(math.radians(ANGLE)))
        p0 = App.Vector(0.0, UDB_SEAT_Y, UDB_PAD_Z)
        low = min((v.Point.dot(n) for v in udb_pcb.Vertexes), default=None)
        udb.translate(n * (p0.dot(n) - low))
    udb_pcb = max(udb.Solids, key=lambda s: s.Volume)

    rep = {}
    # interference (overlapping volume, mm^3)
    rep["overlap_case_keyboard_mm3"] = round(sum(case.common(s).Volume for s in kb.Solids), 4)
    rep["overlap_case_udb_mm3"] = round(sum(case.common(s).Volume for s in udb.Solids), 4)
    rep["overlap_keyboard_udb_mm3"] = round(sum(a.common(b).Volume for a in kb.Solids for b in udb.Solids
                                                if a.BoundBox.intersect(b.BoundBox)), 4)
    rep["overlap_lid_keyboard_mm3"] = round(sum(lid.common(s).Volume for s in kb.Solids), 4)
    # clearances (mm)
    others = lambda comp, main: [s for s in comp.Solids if not s.isSame(main)]   # the components, not the bare PCB
    bb = board.BoundBox
    rep["gap_keyboard_pcb_to_walls_mm"] = round(min(152.875 - bb.XMax, bb.XMin + 152.875, 48.1 - bb.YMax, bb.YMin + 48.1), 3)
    rep["gap_keyboard_parts_to_case_mm"] = round(min(case.distToShape(s)[0] for s in others(kb, board)), 3)
    rep["gap_udb_parts_to_case_mm"] = round(min(case.distToShape(s)[0] for s in others(udb, udb_pcb)), 3)
    rep["gap_udb_top_to_keyboard_bottom_mm"] = round(kb.distToShape(udb)[0], 3)
    rep["keyboard_pcb_z_mm"] = [round(board.BoundBox.ZMin, 2), round(board.BoundBox.ZMax, 2)]
    rep["udb_pcb_z_mm"] = [round(udb_pcb.BoundBox.ZMin, 2), round(udb_pcb.BoundBox.ZMax, 2)]
    if UDB_LEVEL:                       # the board must sit on the level seat, i.e. its underside in one desk plane
        _n = App.Vector(0.0, math.sin(math.radians(ANGLE)), math.cos(math.radians(ANGLE)))
        _p0 = App.Vector(0.0, UDB_SEAT_Y, UDB_PAD_Z)
        _d = [v.Point.dot(_n) - _p0.dot(_n) for v in udb_pcb.Vertexes]
        rep["udb_board_desk_tilt_deg"] = 0.0
        rep["udb_seat_gap_mm"] = round(min(_d), 3)
        rep["udb_board_seat_plane_spread_mm"] = round(max(_d), 3)
    # uDB mounting holes vs the case's M2 holes
    if UDB_LEVEL:
        # the board is tipped level, so compare the holes where their axes cross the seat plane (a raw cylinder
        # "centre" is a point anywhere along the tilted axis)
        _n = App.Vector(0.0, math.sin(math.radians(ANGLE)), math.cos(math.radians(ANGLE)))
        _p0 = App.Vector(0.0, UDB_SEAT_Y, UDB_PAD_Z)
        def _plan(f):
            ax = f.Surface.Axis
            c = f.Surface.Center
            t = (_p0.dot(_n) - c.dot(_n)) / ax.dot(_n)
            q = c + ax * t
            return round(q.x, 2), round(q.y, 2)
        uh = sorted({_plan(f) for f in udb_pcb.Faces
                     if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - 1.1) < 0.01})
    else:
        uh = sorted({(round(f.Surface.Center.x, 2), round(f.Surface.Center.y, 2)) for f in udb_pcb.Faces
                     if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - 1.1) < 0.01})
    rep["udb_hole_offset_mm"] = round(max(min(((x - sx) ** 2 + (y - sy) ** 2) ** 0.5 for sx, sy in SCREWS) for x, y in uh), 3)
    # USB-C receptacle vs the case opening (the receptacle is the uDB's widest part at the back edge)
    rec = max(others(udb, udb_pcb), key=lambda s: s.BoundBox.YMax)
    rb = rec.BoundBox
    rep["usb_receptacle_xz_mm"] = [round(rb.XMin, 2), round(rb.XMax, 2), round(rb.ZMin, 2), round(rb.ZMax, 2)]
    rep["usb_receptacle_to_back_wall_mm"] = round(48.1 - rb.YMax, 3)
    # studs vs the board's edge notches (the notches must clear the studs)
    master = App.openDocument(os.path.join(HERE, "bakekeko65case.FCStd")).Body.Shape
    studs = sorted({(round(f.Surface.Center.x, 2), round(f.Surface.Center.y, 2)) for f in master.Faces
                    if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - 2.5) < 0.01
                    and f.BoundBox.ZMin > -15 and f.BoundBox.ZMax <= -8.9})
    notches = sorted({(round(f.Surface.Center.x, 2), round(f.Surface.Center.y, 2), round(f.Surface.Radius, 2)) for f in board.Faces
                      if isinstance(f.Surface, Part.Cylinder) and f.Surface.Radius > 3 and abs(abs(f.Surface.Center.y) - 47.75) < 0.5})
    rep["studs_vs_notches"] = []
    for x, y in studs:
        nx, ny, nr = min(notches, key=lambda n: (n[0] - x) ** 2 + (n[1] - y) ** 2)
        off = ((nx - x) ** 2 + (ny - y) ** 2) ** 0.5
        stud = Part.makeCylinder(2.25, 6.0, App.Vector(x, y, STUD_TOP_Z - 6.0))      # stud_radius (master)
        rep["studs_vs_notches"].append({"stud": [x, y], "nearest_notch": [nx, ny], "offset_mm": round(off, 2),
                                        "clearance_mm": round(nr - 2.5 - off, 2),
                                        "overlap_with_board_mm3": round(stud.common(board).Volume, 2)})
    # --- plate: register its switch cutouts onto the PCB's switch centre holes
    plate = Part.read(os.path.join(HERE, "parts", "plate_iso.step"))
    ptop = max((f for f in plate.Faces if isinstance(f.Surface, Part.Plane) and f.normalAt(0, 0).z > 0.9), key=lambda f: f.Area)
    holes_p = [w for w in ptop.Wires if not w.isSame(ptop.OuterWire)]
    cut = [w.BoundBox.Center for w in holes_p if abs(w.BoundBox.XLength - 14) < 0.05 and abs(w.BoundBox.YLength - 14) < 0.05]
    # combined cutouts that also hold a switch: 2u Backspace with stabilizer (about 33 x 16) and ISO Enter (about 18 x 31)
    big = [w.BoundBox.Center for w in holes_p if (w.BoundBox.XLength > 30 and w.BoundBox.YLength > 14)
           or (w.BoundBox.YLength > 28 and w.BoundBox.XLength > 14)]
    mx_holes = [f.Surface.Center for f in board.Faces if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - 1.994) < 0.01]
    coarse = board.BoundBox.Center - plate.BoundBox.Center
    diffs = []
    for c in cut:
        h = min(mx_holes, key=lambda q: (q.x - c.x - coarse.x) ** 2 + (q.y - c.y - coarse.y) ** 2)
        diffs.append(h - c)
    med = lambda vals: sorted(vals)[len(vals) // 2]
    t = App.Vector(med([d_.x for d_ in diffs]), med([d_.y for d_ in diffs]), 0)
    plate.translate(App.Vector(t.x, t.y, STUD_TOP_Z + PLATE_ABOVE_PCB - plate.BoundBox.ZMax))
    centres = [(c.x + t.x, c.y + t.y) for c in cut]
    rep["plate_registration_error_mm"] = round(max(min(((q.x - x) ** 2 + (q.y - y) ** 2) ** 0.5 for q in mx_holes)
                                                   for x, y in centres), 3)
    for c in big:                             # snap the combined cutouts' switches onto the PCB's switch holes
        q = min(mx_holes, key=lambda q: (q.x - c.x - t.x) ** 2 + (q.y - c.y - t.y) ** 2)
        centres.append((q.x, q.y))
    rep["plate_z_mm"] = [round(plate.BoundBox.ZMin, 2), round(plate.BoundBox.ZMax, 2)]
    pb = plate.BoundBox
    rep["gap_plate_to_walls_mm"] = round(min(152.875 - pb.XMax, pb.XMin + 152.875, 48.1 - pb.YMax, pb.YMin + 48.1), 3)
    rep["overlap_case_plate_mm3"] = round(case.common(plate).Volume, 4)
    tab_prism = Part.makeBox(TAB[1] - TAB[0], TAB[3] - TAB[2], 100, App.Vector(TAB[0], TAB[2], -50))
    rep["plate_blocks_tab_mm3"] = round(plate.common(tab_prism).Volume, 3)      # > 0: the plate cannot drop past the tab
    rep["pcb_blocks_tab_mm3"] = round(board.common(tab_prism).Volume, 3)
    # the tab must be solid from the cavity floor up to the case's top face, flush with the surround next to it
    # (probe its middle, clear of the R1.5 fillets; the surround is probed inside the front wall, 1 mm in front of it)
    tx, ty = (TAB[0] + TAB[1]) / 2, (TAB[2] + TAB[3]) / 2

    def top_of(x, y, z0):
        z = z0
        while case.isInside(App.Vector(x, y, z + 0.01), 1e-6, True) and z < 60:
            z += 0.01
        return round(z, 2)
    zs = [FLOOR_Z + 0.05 + i * 0.25 for i in range(int(-FLOOR_Z / 0.25))]
    tab_top, surround_top = top_of(tx, ty, 0.0), top_of(tx, TAB[2] - 1.0, 0.0)
    rep["tab_top_z_mm"], rep["surround_top_z_mm"] = tab_top, surround_top
    z = 0.0                                       # the case's real stud top (back-left stud, on its PCB notch)
    while not case.isInside(App.Vector(-133.35, 47.85, z), 1e-6, True) and z > -20:
        z -= 0.01
    rep["stud_top_probe_z_mm"] = round(z, 2)
    rep["stud_top_to_top_face_mm"] = round(surround_top - z, 2)
    rep["tab_solid_floor_to_top"] = (all(case.isInside(App.Vector(tx, ty, z), 1e-6, True) for z in zs)
                                     and abs(tab_top - surround_top) < 0.05)

    # --- switches
    sw = Part.makeCompound(Part.read(os.path.join(HERE, "parts", "SW_Cherry_MX_Plate.stp")).Solids)
    switches = []
    for x, y in centres:
        c = sw.copy(); c.translate(App.Vector(x, y, STUD_TOP_Z)); switches.append(c)
    near_wall = [c for c in switches if c.BoundBox.XMin < -150 or c.BoundBox.XMax > 150 or c.BoundBox.YMin < -45
                 or c.BoundBox.YMax > 45 or c.BoundBox.intersect(tab_prism.BoundBox)]
    rep["overlap_case_switches_mm3"] = round(sum(case.common(c).Volume for c in near_wall), 4)
    # the MX clips snap onto the plate: a small designed engagement, reported but not an interference
    rep["switch_clip_engagement_mm3_per_switch"] = round(plate.common(switches[0]).Volume, 3)
    rep["switch_count"] = len(switches)
    import MeshPart, Mesh
    sw_mesh = MeshPart.meshFromShape(Shape=sw, LinearDeflection=0.4, AngularDeflection=0.6, Relative=False)   # display only
    try:
        sw_mesh.decimate(0.3, 0.9)          # display only: ~10 % of the triangles is plenty for a render
    except Exception:
        pass
    rep["switch_display_triangles"] = sw_mesh.CountFacets
    sw_all, sw_half = Mesh.Mesh(), Mesh.Mesh()
    for x, y in centres:
        m = sw_mesh.copy(); m.translate(x, y, STUD_TOP_Z)
        sw_all.addMesh(m)
        if x < 0:
            sw_half.addMesh(m)

    # --- keycaps (Cherry profile)
    import Mesh
    keys, iso, rows = layout(centres)
    caps = Mesh.Mesh()
    cap_list = []
    zc = STUD_TOP_Z + KEYCAP_SEAT
    for x, y, w, row in keys:
        m = keycap_mesh(w, row, x, y, zc); cap_list.append((x, m)); caps.addMesh(m)
    if iso:                                   # ISO Enter: one generated L-shaped cap (see iso_enter_mesh)
        if KEYCAPS == "dsa":                     # KeyV2's ISO Enter: wide part at +y, stem at the origin (same convention)
            import Mesh
            m = Mesh.Mesh(os.path.join(HERE, "parts", "keycaps_dsa", "dsa_iso_enter.stl")); m.translate(iso[0], iso[1], zc)
            rep["iso_enter_keycap"] = "KeyV2 DSA ISO Enter (parts/keycaps_dsa/dsa_iso_enter.stl)"
        else:
            m = iso_enter_mesh(iso[0], iso[1], zc)
            rep["iso_enter_keycap"] = "generated one-piece L-shape (flat top, 9.0 mm), not a downloaded Cherry model"
        cap_list.append((iso[0], m)); caps.addMesh(m)
    # --- legends from the KLE layout, lying on the keycap tops
    legends, legend_half, unmatched = [], [], []
    keyv2 = KEYCAPS == "dsa" and LEGEND_STYLE == "keyv2"
    specs, n_legends = {}, 0                      # keyv2: key id -> [[text, x, y, size, halign, valign]]
    kle_path = os.path.join(HERE, "parts", "keyboard-layout_bakenko_ISO.json")
    if os.path.exists(kle_path):
        mesh_at = {}
        for (x, y, w, row), (cx, m) in zip(keys, cap_list):
            mesh_at[(x, y)] = (w, m)
        x_left = min(x for x, y, w, r in keys if abs(y - rows[0]) < 3) - U / 2
        iso_mesh = cap_list[-1][1] if iso else None
        for r, xc_u, w_u, texts, tall in read_kle(kle_path):
            texts = [t for t in texts]
            if not any(t.strip() for t in texts):
                continue
            if tall and iso:                      # ISO Enter: legends on the upper (1.5u) part
                cx, cy, w, m = iso[0] - 0.125 * U, iso[1] + 0.5 * U, 1.5, iso_mesh
            else:
                cand = [(x, y) for x, y, w, row in keys if abs(y - rows[r]) < 3]
                x0 = x_left + xc_u * U
                kx, ky = min(cand, key=lambda k: abs(k[0] - x0))
                if abs(kx - x0) > 3:
                    unmatched.append(texts); continue
                w, m = mesh_at[(kx, ky)]
                cx, cy = kx, ky
            if KEYCAPS == "dsa":                   # KeyV2 DSA: bottom 18.24 (+19.05 per extra u), top 6 mm smaller
                hw = ((w - 1) * U + 18.24) / 2 - 3.0   # half width of the keycap's top face
                hd = 18.24 / 2 - 3.0                   # half depth of the top face
                edge = 1.4                             # keeps legends >= 0.6 mm inside it, with LEGEND_OFFSET
            else:
                hw = (w * U - 1.05) / 2 - 2.6
                hd = 6.0
                edge = 0.9
            filled = [t for t in texts if t.strip()]
            single = len(filled) == 1
            for i, t in enumerate(texts[:3]):
                if not t.strip():
                    continue
                if keyv2:                          # multi-legend keys: single symbols a size larger (the dead keys)
                    size = (3.6 if len(t) == 1 else 2.2) if single else (3.0 if len(t) == 1 else 2.6)
                else:
                    size = (3.6 if len(t) == 1 else 2.2) if single else 2.6
                corner, anchor = {0: ("tl", (cx - hw + edge, cy + hd - edge)),
                                  1: ("bl", (cx - hw + edge, cy - hd + edge + 0.2)),
                                  2: ("tr", (cx + hw - edge, cy + hd - edge))}[i]
                anchor = (anchor[0] + LEGEND_OFFSET[0], anchor[1] + LEGEND_OFFSET[1])
                if keyv2:
                    width = text_width(t, size)
                    if width > 2 * hw - 1.8:            # shrink words that are too wide for the keycap top
                        size *= (2 * hw - 1.8) / width
                    kid, stem = ("iso", (iso[0], iso[1])) if (tall and iso) else ((cx, cy), (cx, cy))
                    specs.setdefault(kid, []).append(
                        [t, round(anchor[0] - stem[0], 3), round(anchor[1] - stem[1], 3), round(size, 3),
                         "right" if corner == "tr" else "left", "bottom" if corner == "bl" else "top"])
                    n_legends += 1
                    continue
                sol = legend_solid(t, size, m, anchor, corner, max_w=2 * hw - 1.8)
                if sol is not None:
                    legends.append(sol)
                    if m.BoundBox.XMax < 0.5:
                        legend_half.append(sol)
        if keyv2:                                 # swap in the KeyV2 caps with cut-in legends and their fills
            caps, cap_list, legends, legend_half, gen = keyv2_caps(keys, iso, cap_list, specs, zc)
            rep["legends"] = {"count": n_legends, "unmatched_kle_keys": unmatched, "font": KEYV2_FONT,
                              "method": "KeyV2 inset 0.2 mm + fill", "keys_generated_now": gen}
        else:
            rep["legends"] = {"count": len(legends), "unmatched_kle_keys": unmatched, "font": FONT_FILE}
    kbb = caps.BoundBox
    rep["keycaps"] = {"count": len(keys) + (1 if iso else 0), "widths_u": sorted(Counter_(w for _, _, w, _ in keys).items()),
                      "iso_enter": bool(iso), "top_z_mm": round(kbb.ZMax, 2), "bottom_z_mm": round(kbb.ZMin, 2)}
    rep["gap_keycaps_to_lid_pocket_mm"] = round(KEY_CLEAR - kbb.ZMax, 2)
    rep["gap_keycaps_to_walls_mm"] = round(min(152.875 - kbb.XMax, kbb.XMin + 152.875, 48.1 - kbb.YMax, kbb.YMin + 48.1), 3)
    gaps = []                                     # plan-view clearance from each keycap to the tab footprint
    for comp in caps.getSeparateComponents():
        b = comp.BoundBox
        gaps.append(max(TAB[0] - b.XMax, b.XMin - TAB[1], TAB[2] - b.YMax, b.YMin - TAB[3]))
    rep["gap_keycaps_to_tab_mm"] = round(min(gaps), 3)

    rep["ok"] = (all(rep[k] < 0.01 for k in rep if k.startswith("overlap"))
                 and rep["udb_hole_offset_mm"] < (0.12 if UDB_LEVEL else 0.05)
                 and (not UDB_LEVEL or -0.02 <= rep["udb_seat_gap_mm"] <= 0.05)
                 and rep["plate_registration_error_mm"] < 0.1 and rep["gap_keycaps_to_lid_pocket_mm"] > 0
                 and rep["gap_keycaps_to_walls_mm"] > 0 and rep["tab_solid_floor_to_top"]
                 and abs(rep["stud_top_probe_z_mm"] - STUD_TOP_Z) < 0.05
                 and abs(rep["stud_top_to_top_face_mm"] - (TOP_FACE_TO_STUDS_AT_RAISE4 + _raise - 4.0)) < 0.1
                 and rep["gap_keycaps_to_tab_mm"] > 0.3
                 and rep["plate_blocks_tab_mm3"] < 0.01 and rep["pcb_blocks_tab_mm3"] < 0.01)

    out = App.newDocument("lidblock_assembly")
    half = Part.makeBox(1000, 1000, 1000, App.Vector(-1000, -500, -500))      # keep x < 0 for the section
    for name, shp in (("Case", case), ("Lid", lid), ("KeyboardPCB", kb), ("uDB", udb), ("Plate", plate)):
        out.addObject("Part::Feature", name).Shape = shp
        out.addObject("Part::Feature", name + "_half").Shape = shp.common(half)
    out.addObject("Mesh::Feature", "Switches").Mesh = sw_all
    out.addObject("Mesh::Feature", "Switches_half").Mesh = sw_half
    out.addObject("Mesh::Feature", "Keycaps").Mesh = caps
    if isinstance(legends, Mesh.Mesh):             # keyv2 legend fills (meshes)
        out.addObject("Mesh::Feature", "Legends").Mesh = legends
        out.addObject("Mesh::Feature", "Legends_half").Mesh = legend_half
    elif legends:
        out.addObject("Part::Feature", "Legends").Shape = Part.makeCompound(legends)
        out.addObject("Part::Feature", "Legends_half").Shape = Part.makeCompound(legend_half or [Part.Shape()])
    half_caps = Mesh.Mesh()
    for cx, m in cap_list:
        if m.BoundBox.XMax < 0.5:          # only caps entirely on the kept side of the section
            half_caps.addMesh(m)
    out.addObject("Mesh::Feature", "Keycaps_half").Mesh = half_caps
    out.addObject("Part::Feature", "LidRest").Shape = lid_rest
    out.getObject("Lid").Visibility = False
    out.recompute()
    out.saveAs(os.path.join(BUILD, "lidblock_assembly.FCStd"))
    with open(os.path.join(BUILD, "lidblock_assembly.json"), "w") as fh:
        json.dump(rep, fh, indent=2)
    print("\nREPORT", json.dumps(rep), flush=True)


main()
