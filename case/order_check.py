"""Pre-order audit of the lidblock case against the Unified Daughterboard C-series case-design rules.

Run after `./build.sh assembly` (needs build/lidblock.FCStd and build/lidblock_case.step):
    freecadcmd -c "exec(open('order_check.py').read())"

Measures the built case, not the constants: the four M2 taps, the platform tops, the pocket, the
USB-C window and funnel, and the uDB C4 itself from parts/uDB-C4-implementation-example.step.
Writes build/order_check.json and build/m2_holes.json (for m2_drawing.py), and a render-only
build/lidblock_exploded.FCStd for the split render.

Reference: https://unified-daughterboard.github.io/#/info-designer-case
  - C series: 18 x 16.5 mm board, screw holes 14 x 12.5 mm apart, M2, corner radius 2 mm.
  - >= 0.25 mm clearance between board design size and surrounding walls; >= 0.5 mm air gap
    recommended (PCB must not contact the case except at screw points).
  - C series uses four M2 screws, regular heads, head diameter < 4 mm recommended.
  - USB-C receptacle opening 8.34 x 2.56 mm, 6.20 mm deep (USB-IF); plug shell >= 6.55 mm.
"""
import os, json, math
import FreeCAD as App, Part, Import

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
BUILD = os.path.join(HERE, "build")
OUT = os.path.join(BUILD, "order_check.json")
DRAW = os.path.join(BUILD, "m2_holes.json")

ANGLE = 6.0                 # case tilt to the desk (from lidblock.py / the master)
PLATFORM_TOP_Z = -18.2      # uDB platform tops (case frame)
POCKET_FLOOR_Z = -18.70     # uDB pocket floor
FRONT_BOTTOM_Z, BACK_BOTTOM_Z = -15.5, -26.557     # case bottom plane at y = -52.6 / +52.6
OUTER_Y = 52.6
TAP_R, TAP_DEPTH = 0.8, 3.8
TAP_DIA = 1.6
THREAD_DEPTH = 2.8          # effective thread depth: 3.8 drill - 1.0 unthreaded = 0.5 x D (JLC CNC rule)
JLC_TAP_MIN, JLC_TAP_MAX = 1.567, 1.679    # JLC table: M2x0.4 bottom hole 1.60 (range)
SCREWS = [(sx * 7.0, y) for sx in (1, -1) for y in (45.85, 33.35)]

# uDB C-series published minimums
UDB_WALL_MIN = 0.25
UDB_AIR_REC = 0.50
UDB_OUTLINE_TOL = 0.25
UDB_HEAD_MAX = 4.0
# USB-IF
USB_OPEN_W, USB_OPEN_H, USB_OPEN_DEPTH = 8.34, 2.56, 6.20
USB_PLUG_SHELL_MIN = 6.55
USB_OVERMOLD_W, USB_OVERMOLD_H = 12.35, 6.2      # one vendor drawing, directional (keyboardcnc)


def import_step(path):
    d = App.newDocument("imp")
    Import.insert(path, d.Name)
    return d


def solids_of(o):
    return Part.makeCompound([s.copy() for s in o.Shape.Solids])


def rounded_prism(w, h, r, y0, y1, cx=0.0, cz=0.0):
    """Rounded rectangle (w x h, radius r) in XZ, extruded along +Y from y0 to y1."""
    L = y1 - y0
    parts = [Part.makeBox(w - 2 * r, L, h, App.Vector(cx - (w / 2 - r), y0, cz - h / 2)),
             Part.makeBox(w, L, h - 2 * r, App.Vector(cx - w / 2, y0, cz - (h / 2 - r)))]
    for sx in (-1, 1):
        for sz in (-1, 1):
            parts.append(Part.makeCylinder(r, L, App.Vector(cx + sx * (w / 2 - r), y0, cz + sz * (h / 2 - r)),
                                           App.Vector(0, 1, 0)))
    s = parts[0]
    for p in parts[1:]:
        s = s.fuse(p)
    return s


def edge(lo, hi, mat):
    """Binary-search a boundary between lo and hi, where mat() is True on one side and False on the other."""
    m0 = mat(lo)
    assert m0 != mat(hi), "edge bracket is not a boundary"
    for _ in range(45):
        mid = (lo + hi) / 2
        if mat(mid) == m0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def wire_points(w):
    """Ordered polyline along a wire (edges are discretized; the pad outlines are rounded)."""
    edges = list(w.Edges)
    if not edges:
        return []
    pts = [(v.x, v.y) for v in edges.pop(0).discretize(Deflection=0.05)]
    while edges:
        last = pts[-1]
        best = min(edges, key=lambda ed: min((ed.valueAt(ed.FirstParameter) - App.Vector(last[0], last[1], 0)).Length,
                                             (ed.valueAt(ed.LastParameter) - App.Vector(last[0], last[1], 0)).Length))
        edges.remove(best)
        q = [(v.x, v.y) for v in best.discretize(Deflection=0.05)]
        if (q[0][0] - last[0]) ** 2 + (q[0][1] - last[1]) ** 2 > (q[-1][0] - last[0]) ** 2 + (q[-1][1] - last[1]) ** 2:
            q = q[::-1]
        pts += q
    return pts


def main():
    case_doc = App.openDocument(os.path.join(BUILD, "lidblock.FCStd"))
    case = case_doc.getObject("Case").Shape
    lid = case_doc.getObject("Lid").Shape
    rep = {}

    # ---------------------------------------------------------------- case solid / export
    rep["case_solids"] = len(case.Solids)
    rep["case_volume_mm3"] = round(case.Volume, 1)
    rep["lid_solids"] = len(lid.Solids)
    step_case = Part.read(os.path.join(BUILD, "lidblock_case.step"))
    step_lid = Part.read(os.path.join(BUILD, "lidblock_lid.step"))
    rep["step"] = {
        "case_solids": len(step_case.Solids),
        "case_volume_mm3": round(step_case.Volume, 1),
        "case_bbox_mm": [round(v, 2) for v in (step_case.BoundBox.XLength, step_case.BoundBox.YLength,
                                                step_case.BoundBox.ZLength)],
        "case_z_min_mm": round(step_case.BoundBox.ZMin, 3),      # flat on the desk
        "lid_z_min_mm": round(step_lid.BoundBox.ZMin, 3),        # flat underside on z=0
        "volume_delta_mm3": round(abs(step_case.Volume - case.Volume), 3),
    }

    # ---------------------------------------------------------------- M2 taps (from the built case)
    taps = {}
    for f in case.Faces:
        if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - TAP_R) < 1e-3:
            ax, c = f.Surface.Axis, f.Surface.Center
            if abs(abs(ax.z) - 1.0) < 1e-6 and abs(c.x) < 10 and 30 < c.y < 49 and -23 < c.z < -17:
                taps[(round(c.x, 3), round(c.y, 3))] = (abs(ax.z), f.BoundBox.ZMin, f.BoundBox.ZMax)
    taps = sorted(taps)
    rep["m2_taps"] = [{"x": x, "y": y} for x, y in taps]

    xs = sorted({x for x, _ in taps})
    ys = sorted({y for _, y in taps})
    rep["m2_pattern_mm"] = [round(xs[-1] - xs[0], 3), round(ys[-1] - ys[0], 3)]
    rep["m2_pattern_centre_mm"] = [round(sum(xs) / len(xs), 3), round(sum(ys) / len(ys), 3)]

    # pad tops: four rounded triangular corner gussets, 0.5 above the pocket floor
    pad_faces = [f for f in case.Faces
                 if isinstance(f.Surface, Part.Plane) and f.normalAt(0, 0).z > 0.99
                 and abs(f.BoundBox.ZMin - PLATFORM_TOP_Z) < 0.01 and f.Area > 10
                 and abs(f.BoundBox.XMin) < 10 and 30 < f.BoundBox.YMin < 49]
    pad_faces.sort(key=lambda f: (f.BoundBox.XMin, f.BoundBox.YMin))
    pads = sorted((f.BoundBox.XMin, f.BoundBox.XMax, f.BoundBox.YMin, f.BoundBox.YMax) for f in pad_faces)
    pad_z = [f.BoundBox.ZMin for f in pad_faces]
    rep["pad_tops_z_mm"] = [round(v, 3) for v in sorted(set(round(z, 3) for z in pad_z))]
    rep["pad_top_spread_mm"] = round(max(pad_z) - min(pad_z), 3) if pad_z else None
    rep["pads_mm"] = [[round(v, 2) for v in p] for p in pads]
    rep["pad_outlines_mm"] = [[[round(x, 2), round(y, 2)] for x, y in wire_points(f.OuterWire)] for f in pad_faces]
    pad_min = min(min(x1 - x0, y1 - y0) for x0, x1, y0, y1 in pads) if pads else None
    rep["pad_min_dimension_mm"] = round(pad_min, 2) if pad_min else None
    # the section at x = +7 crosses the two right-hand pads; report their true y spans
    pad_span = []
    for f in pad_faces:
        b = f.BoundBox
        if b.XMin - 1e-6 <= 7.0 <= b.XMax + 1e-6:
            ys = [b.YMin + i * 0.01 for i in range(int((b.YMax - b.YMin) / 0.01) + 1)]
            hit = [y for y in ys if case.isInside(App.Vector(7.0, y, PLATFORM_TOP_Z - 0.05), 1e-6, True)]
            if hit:
                pad_span.append((min(hit), max(hit)))
    pad_span.sort()
    rep["pad_section_x7_mm"] = [[round(a, 2), round(b, 2)] for a, b in pad_span]
    # width of the pad ring left around each tap (the gusset's inner edge is scalloped around the hole)
    pad_ring = []
    for f in pad_faces:
        b = f.BoundBox
        hx, hy = next((x, y) for x, y in taps if b.XMin - 1e-6 <= x <= b.XMax + 1e-6
                      and b.YMin - 1e-6 <= y <= b.YMax + 1e-6)
        pts = wire_points(f.OuterWire)
        pad_ring.append(min(math.hypot(px - hx, py - hy) for px, py in pts) - TAP_R)
    rep["pad_ring_min_mm"] = round(min(pad_ring), 2)

    # bottom plane from the built case (largest down-facing planar face)
    bottom = max((f for f in case.Faces if isinstance(f.Surface, Part.Plane) and f.normalAt(0, 0).z < -0.9),
                 key=lambda f: f.Area)
    bn = App.Vector(bottom.Surface.Axis)
    bn.normalize()
    bp = bottom.CenterOfMass

    # hole depth / bottom thickness / head margin
    hole_rows = []
    for (x, y) in taps:
        pin = Part.makeCylinder(0.02, 8.0, App.Vector(x, y, PLATFORM_TOP_Z), App.Vector(0, 0, -1))
        col = case.common(pin)
        # the pin is in the hole's void first: the first material it meets from the pad top is the drill point
        point_z = col.BoundBox.ZMax if col.Volume > 0 else None
        wall = case.common(Part.makeCylinder(0.75, 8.0, App.Vector(x, y, PLATFORM_TOP_Z), App.Vector(0, 0, -1)))
        wall_z = wall.BoundBox.ZMax if wall.Volume > 0 else None
        tip = App.Vector(x, y, point_z if point_z is not None else PLATFORM_TOP_Z - TAP_DEPTH)
        bottom_mm = abs((tip - bp).dot(bn))
        pad = next(p for p in pads if p[0] - 0.01 <= x <= p[1] + 0.01 and p[2] - 0.01 <= y <= p[3] + 0.01)
        head_margin = min(x - pad[0], pad[1] - x, y - pad[2], pad[3] - y) - UDB_HEAD_MAX / 2
        hole_rows.append({
            "x": x, "y": y,
            "drill_diameter_mm": round(2 * TAP_R, 2),
            "drill_full_depth_mm": round(PLATFORM_TOP_Z - wall_z, 2) if wall_z is not None else None,
            "drill_point_depth_mm": round(PLATFORM_TOP_Z - point_z, 2) if point_z is not None else None,
            "bottom_under_point_mm": round(bottom_mm, 2),
            "head_4mm_margin_mm": round(head_margin, 2),
            "wall_to_pocket_mm": {
                "x0": round(x - (-9.25), 2), "x1": round(9.25 - x, 2),
                "y0": round(y - 31.10, 2), "y1": round(48.10 - y, 2)},
        })
    rep["m2_holes"] = hole_rows
    rep["thread_depth_design_mm"] = THREAD_DEPTH
    rep["jlc_blind_hole"] = {
        "tap_drill_mm": TAP_DIA, "jlc_range_mm": [JLC_TAP_MIN, JLC_TAP_MAX],
        "drill_depth_mm": TAP_DEPTH, "thread_depth_mm": THREAD_DEPTH,
        "unthreaded_mm": round(TAP_DEPTH - THREAD_DEPTH, 2),
        "required_unthreaded_0_5d_mm": 1.0,
        "thread_max_3d_mm": 6.0,
    }
    rep["min_bottom_under_point_mm"] = round(min(h["bottom_under_point_mm"] for h in hole_rows), 2)
    rep["min_head_4mm_margin_mm"] = round(min(h["head_4mm_margin_mm"] for h in hole_rows), 2)

    # pocket floor / walls from the floor face
    floor = max((f for f in case.Faces if isinstance(f.Surface, Part.Plane) and f.normalAt(0, 0).z > 0.99
                 and abs(f.BoundBox.ZMin - POCKET_FLOOR_Z) < 0.01 and f.Area > 100), key=lambda f: f.Area)
    pb = floor.BoundBox
    rep["pocket_mm"] = {"x0": round(pb.XMin, 2), "x1": round(pb.XMax, 2), "y0": round(pb.YMin, 2),
                        "y1": round(pb.YMax, 2), "floor_z": round(pb.ZMin, 2),
                        "size": [round(pb.XLength, 2), round(pb.YLength, 2)]}

    # ---------------------------------------------------------------- uDB C4 (published model)
    udb_doc = import_step(os.path.join(HERE, "parts", "uDB-C4-implementation-example.step"))
    udb_obj = udb_doc.getObject("UDB_C4_v4")
    udb = solids_of(udb_obj)
    board = max(udb.Solids, key=lambda s: s.Volume)
    holes0 = sorted({(round(f.Surface.Center.x, 4), round(f.Surface.Center.z, 4)) for f in board.Faces
                     if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - 1.1) < 0.01})
    # example frame (up +Y, USB edge -Z) -> case frame, then align pattern centre and sit on the pads
    udb.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), 90)
    board = max(udb.Solids, key=lambda s: s.Volume)
    hc = App.Vector(sum(h[0] for h in holes0) / len(holes0), -sum(h[1] for h in holes0) / len(holes0), 0)
    target = App.Vector(0, sum(y for _, y in SCREWS) / 4, 0)
    udb.translate(App.Vector(target.x - hc.x, target.y - hc.y, PLATFORM_TOP_Z - board.BoundBox.ZMin))
    board = max(udb.Solids, key=lambda s: s.Volume)
    bb = board.BoundBox
    rep["udb_board_mm"] = {"size": [round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)],
                           "bbox": [round(v, 2) for v in (bb.XMin, bb.XMax, bb.YMin, bb.YMax,
                                                          bb.ZMin, bb.ZMax)]}
    uh = sorted({(round(f.Surface.Center.x, 3), round(f.Surface.Center.y, 3)) for f in board.Faces
                 if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - 1.1) < 0.01})
    rep["udb_holes_mm"] = [{"x": x, "y": y, "diameter": 2.2} for x, y in uh]
    rep["udb_hole_pattern_mm"] = [round(max(x for x, _ in uh) - min(x for x, _ in uh), 3),
                                  round(max(y for _, y in uh) - min(y for _, y in uh), 3)]
    rep["udb_hole_offset_mm"] = round(max(min(((x - sx) ** 2 + (y - sy) ** 2) ** 0.5 for sx, sy in taps)
                                            for x, y in uh), 3)
    wall_gap = min(bb.XMin - pb.XMin, pb.XMax - bb.XMax, bb.YMin - pb.YMin, pb.YMax - bb.YMax)
    rep["udb_wall_clearance_mm"] = round(wall_gap, 3)
    rep["udb_floor_gap_mm"] = round(bb.ZMin - pb.ZMin, 3)
    others = [s for s in udb.Solids if not s.isSame(board)]
    rep["udb_parts_to_case_mm"] = round(min(case.distToShape(s)[0] for s in others), 3)
    rep["udb_spec"] = {
        "wall_min_mm": UDB_WALL_MIN, "air_gap_recommended_mm": UDB_AIR_REC,
        "outline_tolerance_mm": UDB_OUTLINE_TOL, "head_max_mm": UDB_HEAD_MAX,
        "meets_wall_min": wall_gap >= UDB_WALL_MIN - 1e-3,
        "meets_air_gap_recommended": wall_gap >= UDB_AIR_REC - 1e-3,
        "worst_case_outline_clearance_mm": round(wall_gap - UDB_OUTLINE_TOL, 3),
        "head_4mm_fits": rep["min_head_4mm_margin_mm"] >= 0,
    }

    # ---------------------------------------------------------------- USB-C window and funnel
    # window top/bottom faces (planar, inside the 1 mm lip, 48.1 < y < 49.1)
    zlev = []
    for f in case.Faces:
        if isinstance(f.Surface, Part.Plane) and abs(f.normalAt(0, 0).z) > 0.99 \
                and f.BoundBox.YMin > 48.05 and f.BoundBox.YMax < 49.15 and f.Area > 2:
            zlev.append(round(f.BoundBox.ZMin, 3))
    zlev = sorted(set(zlev))
    zc = (zlev[0] + zlev[-1]) / 2
    side = lambda x, y, z: case.isInside(App.Vector(x, y, z), 1e-6, True)

    xw = edge(0.0, 8.0, lambda x: side(x, 48.50, zc))
    zl = edge(-25.0, zc, lambda z: side(0.0, 48.50, z))
    zh = edge(-5.0, zc, lambda z: side(0.0, 48.50, z))
    window = {"width": round(2 * xw, 2), "height": round(zh - zl, 2),
              "centre_x": 0.0, "centre_z": round((zl + zh) / 2, 3)}
    # funnel mouth at the outer back face (y = 52.55)
    xf = edge(0.0, 10.0, lambda x: side(x, 52.55, zc))
    zfl = edge(-26.0, zc, lambda z: side(0.0, 52.55, z))
    zfh = edge(-5.0, zc, lambda z: side(0.0, 52.55, z))
    funnel = {"mouth_mm": [round(2 * xf, 2), round(zfh - zfl, 2)],
              "centre_z": round((zfl + zfh) / 2, 3),
              "window_lip_mm": None}
    lip = []
    for (px, pz) in ((5.2, zc), (-5.2, zc), (0.0, zc + 2.2), (0.0, zc - 2.2)):
        y = 48.12
        while y < 53 and side(px, y, pz):
            y += 0.01
        lip.append(round(y - 48.10, 2))
    funnel["window_lip_mm"] = lip
    funnel["window_lip_min_mm"] = min(lip)
    rep["usb_window_mm"] = window
    rep["usb_funnel"] = funnel

    # connector mating face and its opening (front face of the solid at max +Y)
    conn = max(others, key=lambda s: s.BoundBox.YMax)
    ym = conn.BoundBox.YMax
    wires = {}
    for f in conn.Faces:
        if isinstance(f.Surface, Part.Plane) and f.normalAt(0, 0).y > 0.99 and abs(f.BoundBox.YMax - ym) < 0.05:
            for w in f.Wires:
                b = w.BoundBox
                key = (round(b.XMin, 3), round(b.XMax, 3), round(b.ZMin, 3), round(b.ZMax, 3))
                wires[key] = b
    wb = sorted(wires.values(), key=lambda b: b.XLength * b.ZLength)
    face = wb[-1]
    opening = wb[0] if len(wb) > 1 else None
    rep["usb_receptacle"] = {
        "face_mm": [round(face.XLength, 2), round(face.ZLength, 2)],
        "face_centre_z": round((face.ZMin + face.ZMax) / 2, 3),
        "opening_mm": [round(opening.XLength, 2), round(opening.ZLength, 2)] if opening else None,
        "opening_centre_z": round((opening.ZMin + opening.ZMax) / 2, 3) if opening else None,
        "to_back_wall_mm": round(48.10 - ym, 3),
        "bbox_z_mm": [round(conn.BoundBox.ZMin, 2), round(conn.BoundBox.ZMax, 2)],
    }
    rep["usb_window_vs_face_offset_mm"] = [round(window["centre_x"] - (face.XMin + face.XMax) / 2, 3),
                                           round(window["centre_z"] - (face.ZMin + face.ZMax) / 2, 3)]
    rep["usb_window_over_opening_mm"] = [
        round(window["width"] - USB_OPEN_W, 2), round(window["height"] - USB_OPEN_H, 2)]

    # plug envelopes: metal shell through the window, overmold in the funnel
    shell = rounded_prism(USB_OPEN_W, USB_OPEN_H, 0.8, 47.70, 60.0, 0.0, zc)
    over = rounded_prism(USB_OVERMOLD_W, USB_OVERMOLD_H, 2.0, 49.10, 60.0, 0.0, zc)
    rep["usb_plug"] = {
        "shell_overlap_mm3": round(case.common(shell).Volume, 4),
        "overmold_overlap_mm3": round(case.common(over).Volume, 4),
        "overmold_standoff_mm": round(49.10 - ym, 2),
        "shell_len_for_full_seat_mm": round(49.10 - ym + USB_OPEN_DEPTH, 2),
        "min_shell_full_seat_margin_mm": round(USB_PLUG_SHELL_MIN - (49.10 - ym + USB_OPEN_DEPTH), 2),
    }

    # ---------------------------------------------------------------- upstream gates + result
    def load(name):
        with open(os.path.join(BUILD, name)) as fh:
            return json.load(fh)
    b, a = load("lidblock.json"), load("lidblock_assembly.json")
    rep["upstream"] = {
        "build_ok": b.get("ok"), "assembly_ok": a.get("ok"),
        "cavity_diff_mm3": b.get("cavity_diff_mm3"), "missing_min_wall_mm3": b.get("missing_min_wall_mm3"),
        "min_bottom_under_wells_mm": b.get("min_bottom_under_wells_mm"),
        "lid_case_overlap_mm3": b.get("lid_case_overlap_mm3"),
        "lid_keycap_overlap_mm3": b.get("lid_keycap_overlap_mm3"),
        "rest_high_mm": b.get("rest_high_mm"), "keyboard_front_edge_mm": b.get("keyboard_front_edge_mm"),
        "overlaps": {k: v for k, v in a.items() if k.startswith("overlap")},
    }

    checks = {
        "case_one_solid": rep["case_solids"] == 1,
        "lid_one_solid": rep["lid_solids"] == 1,
        "step_flat_on_bottom": abs(rep["step"]["case_z_min_mm"]) < 0.01 and abs(rep["step"]["lid_z_min_mm"]) < 0.01,
        "step_volume_matches": rep["step"]["volume_delta_mm3"] < 0.1,
        "four_taps": len(taps) == 4,
        "pattern_14_12_5": abs(rep["m2_pattern_mm"][0] - 14.0) < 0.02 and abs(rep["m2_pattern_mm"][1] - 12.5) < 0.02,
        "pattern_centred": abs(rep["m2_pattern_centre_mm"][0]) < 0.02
                           and abs(rep["m2_pattern_centre_mm"][1] - (31.10 + 48.10) / 2) < 0.02,
        "pads_coplanar": rep["pad_top_spread_mm"] is not None and rep["pad_top_spread_mm"] < 0.01,
        "tap_drill_1_6": all(abs(h["drill_diameter_mm"] - TAP_DIA) < 0.01 for h in hole_rows),
        "tap_drill_in_jlc_range": JLC_TAP_MIN - 1e-6 <= TAP_DIA <= JLC_TAP_MAX + 1e-6,
        "blind_hole_0_5d_unthreaded": (TAP_DEPTH - THREAD_DEPTH) >= 1.0 - 1e-6,
        "thread_depth_at_most_3d": THREAD_DEPTH <= 3 * 2.0,
        "drill_depth_3_8": all(abs(h["drill_full_depth_mm"] - TAP_DEPTH) < 0.05 for h in hole_rows),
        "bottom_min_2mm": rep["min_bottom_under_point_mm"] >= 2.0 - 1e-6,
        "udb_board_18x16_5": abs(rep["udb_board_mm"]["size"][0] - 18.0) < 0.02
                             and abs(rep["udb_board_mm"]["size"][1] - 16.5) < 0.02,
        "udb_pattern_14_12_5": abs(rep["udb_hole_pattern_mm"][0] - 14.0) < 0.02
                               and abs(rep["udb_hole_pattern_mm"][1] - 12.5) < 0.02,
        "holes_match_udb": rep["udb_hole_offset_mm"] < 0.05,
        "udb_wall_min_0_25": wall_gap >= UDB_WALL_MIN - 1e-3,
        "usb_window_8_94x3_21": abs(window["width"] - 8.94) < 0.05 and abs(window["height"] - 3.21) < 0.05,
        "usb_window_centred_on_face": max(abs(v) for v in rep["usb_window_vs_face_offset_mm"]) < 0.05,
        "usb_window_lip_1mm": funnel["window_lip_min_mm"] >= 0.9,
        "usb_plug_clear": rep["usb_plug"]["shell_overlap_mm3"] < 0.01
                          and rep["usb_plug"]["overmold_overlap_mm3"] < 0.01,
        "upstream_ok": bool(rep["upstream"]["build_ok"] and rep["upstream"]["assembly_ok"]),
    }
    # tap axes are all +z in the collected faces; verify explicitly
    axes = []
    for f in case.Faces:
        if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - TAP_R) < 1e-3:
            c = f.Surface.Center
            if abs(c.x) < 10 and 30 < c.y < 49 and -23 < c.z < -17:
                axes.append(abs(f.Surface.Axis.z))
    checks["taps_normal_to_pads"] = bool(axes) and all(abs(a - 1.0) < 1e-6 for a in axes)
    rep["checks"] = checks
    rep["warnings"] = []
    if not rep["udb_spec"]["meets_air_gap_recommended"]:
        rep["warnings"].append(
            "uDB board sits %.2f mm from the pocket walls: meets the 0.25 mm minimum but not the 0.5 mm "
            "recommended air gap; a +0.25 mm PCB outline tolerance would close it to %.2f mm."
            % (wall_gap, wall_gap - UDB_OUTLINE_TOL))
    if rep["usb_plug"]["min_shell_full_seat_margin_mm"] < 0:
        rep["warnings"].append(
            "USB-C overmold seats %.2f mm in front of the receptacle face; a plug at the USB-IF minimum "
            "6.55 mm shell would be %.2f mm short of full seating (needs %.2f mm). Test the actual cable."
            % (rep["usb_plug"]["overmold_standoff_mm"],
               -rep["usb_plug"]["min_shell_full_seat_margin_mm"],
               rep["usb_plug"]["shell_len_for_full_seat_mm"]))
    if rep["min_head_4mm_margin_mm"] < 0.3:
        rep["warnings"].append(
            "A 4 mm screw head leaves only %.2f mm to the pocket wall; use M2 heads <= 3.8 mm." %
            rep["min_head_4mm_margin_mm"])
    if rep["min_bottom_under_point_mm"] < 2.1:
        rep["warnings"].append(
            "Bottom under the front M2 drill points is %.2f mm (minimum 2.0); the shop must not drill deeper."
            % rep["min_bottom_under_point_mm"])
    rep["ok"] = all(checks.values())

    # ---------------------------------------------------------------- drawing data + exploded render file
    bottom_at = lambda y: FRONT_BOTTOM_Z + (y + OUTER_Y) * (BACK_BOTTOM_Z - FRONT_BOTTOM_Z) / (2 * OUTER_Y)
    draw = {
        "pocket": {"x0": round(pb.XMin, 2), "x1": round(pb.XMax, 2), "y0": round(pb.YMin, 2),
                   "y1": round(pb.YMax, 2), "floor_z": round(pb.ZMin, 2), "corner_r": 1.0},
        "pads": [[round(v, 2) for v in p] for p in pads],
        "pad_outlines": rep["pad_outlines_mm"],
        "pad_section": rep["pad_section_x7_mm"],
        "holes": hole_rows,
        "pad_z": round(PLATFORM_TOP_Z, 2),
        "pattern": rep["m2_pattern_mm"],
        "bottom_z": {"y0": round(bottom_at(pb.YMin), 3), "y1": round(bottom_at(pb.YMax), 3)},
        "case_angle_deg": ANGLE,
        "drill": {"tap_dia": TAP_DIA, "full_depth": TAP_DEPTH, "thread_depth": THREAD_DEPTH,
                  "point_depth": round(TAP_DEPTH + TAP_R / math.tan(math.radians(59.0)), 2),
                  "point_angle": 118},
        "usb": {"window_mm": [window["width"], window["height"]], "lip_mm": funnel["window_lip_min_mm"],
                "connector_face_mm": rep["usb_receptacle"]["face_mm"],
                "standoff_mm": rep["usb_plug"]["overmold_standoff_mm"]},
        "mass_case_g": b.get("mass_6061_g"), "mass_lid_g": b.get("lid_mass_6061_g"),
    }
    with open(DRAW, "w") as fh:
        json.dump(draw, fh, indent=2)

    # exploded view: lid inverted (pocket up) and floated 70 mm above the case, so the render shows the
    # cavity and the lid's keycap pocket together (render-only file; the build outputs are untouched)
    ex = App.newDocument("exploded")
    ex.addObject("Part::Feature", "Case").Shape = case
    lid2 = lid.copy()
    c = lid2.BoundBox.Center
    lid2.rotate(App.Vector(c.x, c.y, c.z), App.Vector(1, 0, 0), 180)
    lid2.translate(App.Vector(0, 0, 70.0))
    ex.addObject("Part::Feature", "Lid").Shape = lid2
    ex.recompute()
    ex.saveAs(os.path.join(BUILD, "lidblock_exploded.FCStd"))

    with open(OUT, "w") as fh:
        json.dump(rep, fh, indent=2)
    print("\nREPORT", json.dumps(rep), flush=True)
    return rep


if __name__ == "__main__":
    main()
