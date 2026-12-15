"""lidblock: CNC exterior for the bakeneko65 keyboard case, with a lid that doubles as a wrist rest.

Closed, case and lid form one flat-topped block with a diagonal seam at the typing angle.
Open, the lid is turned 180 deg and set in front of the keyboard as a 3 deg wrist rest, and its
high edge never rises above the keyboard's front edge.

Run (headless):  freecadcmd -c "exec(open('lidblock.py').read())"      (or ./build.sh, which also renders)
Input : bakekeko65case.FCStd next to this file (override with LIDBLOCK_BASE). Its cavity is never changed.
Output: build/lidblock.FCStd (objects Case, Lid, LidRest, Cover), build/lidblock_{case,lid,cover}.step,
        build/lidblock.json (checks + key dimensions). Env LIDBLOCK_OUT overrides the output folder.
        Other tools can load this file as a library without building: set LIDBLOCK_LIB=1 before exec().

Frames
  case frame: the master model. The top rim is the plane z=0, the cavity opens to +z, the front
              (user side) is -y and the back (USB) is +y. STEP files are exported in this frame.
  desk frame: the case frame rotated 6 deg about X so the sloped bottom lies on z=0, with the
              front-bottom edge on y=0. The exterior is designed in this frame.

Cavity protection
  case = (exterior - R) U (original ∩ R), where R covers the cavity and everything above it, the
  sub-floor wells (uDB pocket, cable gate, M2 holes) and the USB-C channel pushed out through the
  back wall. At the port, a funnel milled from the outside leaves only FUNNEL_WALL of the connector window; its axis is
  square to the back wall (FUNNEL_LEVEL off, the cavity axis; the desk-level variant is kept as an option).
  Everything inside R is copied from the master, so the cavity matches it by
  construction. The only deliberate change is an R0.48 fillet in the 4 vertical cavity corners (CNC);
  verify() checks this. Each wall and floor also keeps >= MIN_WALL of the master's material.
"""
import os, json, math
import FreeCAD as App, Part

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
BASE = os.environ.get("LIDBLOCK_BASE", os.path.join(HERE, "bakekeko65case.FCStd"))
OUT = os.environ.get("LIDBLOCK_OUT", os.path.join(HERE, "build"))
NAME = "lidblock"

# --- master geometry (case frame) ----------------------------------------------------------------
INNER_X, INNER_Y = 152.875, 48.1      # half inner width / depth of the cavity
OUTER_X, OUTER_Y = 157.375, 52.6      # half outer width / depth of the master
FLOOR_Z = -12.2                       # cavity floor (inner_height; 5.7 below the PCB top as the reference)
BOTTOM_SHAVE = 2.5                    # bottom raised 2.5 mm (user 2026-09-28; tilt unchanged): the master's was -18.0 / -29.057
FRONT_BOTTOM_Z, BACK_BOTTOM_Z = -18.0 + BOTTOM_SHAVE, -29.057 + BOTTOM_SHAVE
MIN_WALL = 3.0                        # master material kept around the cavity (walls)
MIN_BOTTOM = 2.0                      # material under every sub-floor well (M2 blind holes are the deepest; their 118 deg drill point is modelled)
ALU_DENSITY = 2.70e-3                 # g/mm^3, 6061

# --- design parameters (mm, deg) -----------------------------------------------------------------
WALL = 6.1           # wall thickness at the rim (was 14; user 2026-09-27: 5-6 mm). 6.1, not 6.0: the walls stand vertical
                     # on the desk while the cavity leans 6 deg, so the back wall is ~3.05 mm at the bottom (MIN_WALL 3)
KEY_CLEAR = 16.0     # keycap top above the master rim (assumption: measure)
SKIN = 4.0           # lid material above the keycap pocket
TOP_ANGLE = 9.0      # closed block's top slope (rises to the back); the open rest slopes 9 - 6 = 3 deg toward the user
GAP = 0.0            # keyboard-to-rest gap in the open pose: the rest's back face touches the case front (both 90 deg)
STEP_H = 2.0         # rebate step: the inner rim rises STEP_H above an outer ledge ...
STEP_CHAMFER = 0.3   # 45 deg lead-in on the step's outer top edge (helps a tight lid fit drop on)
LEDGE_W = WALL / 2   # ... that is LEDGE_W wide (= the lid skirt thickness): the step sits mid-wall, 3.05 mm skirt and rim (user 2026-09-28; was 2.0)
STEP_R = 1.5         # corner radius of the step (the lid's inside corners get STEP_R + CLR)
CLR = 0.12           # lid-to-step clearance per side (was 0.15; user 2026-12-07, shift/clearance fix)
VCLR = 0.12          # clearance on top of the step (was 0.20)
POCKET_R = 2.0       # corner radius of the lid's keycap pocket
REST_CHAMFER = 0.0   # 45 deg chamfer on the lid's front top edge = the wrist rest's front edge (0 = hard edge; user 2026-09-28: 4.7 tried, back to 0)
MIN_LID = 2.0        # lid material kept between that chamfer and the keycap pocket
CAVITY_R = 1.5       # vertical cavity inside corners: R1.5 as bakeneko-65-case.step, made for this PCB (user 2026-09-28; was R0.48)
FUNNEL_WALL = 1.0    # USB-C: the connector window (master hole) is only this long; a funnel does the rest
FUNNEL_IN = (13.5, 8.0, 2.5)   # funnel size where it meets the window: width, height, corner radius
FUNNEL_ANGLE = 15.0  # funnel taper per side (deg); milled from the back
FUNNEL_LEVEL = False # the funnel's axis: False = square to the back wall (the cavity axis, 6 deg to the desk), the
                     # master's own direction, restored 2026-12-04 (user). True = parallel to the desk (the 2026-12-03
                     # variant from the printed prototype: the block leans 6 deg, so a funnel square to the back wall
                     # guides the plug 6 deg uphill).
# uDB mounting: False = the master's well as the master models it (pocket, pads and M2 holes follow the cavity axis,
# 6 deg to the desk; restored 2026-12-04 by the user). True = the 2026-12-03 rework that re-cut the mounting square to
# the desk: level floor, level pad tops, M2 taps along the desk vertical and a desk-vertical entry.
UDB_LEVEL = False
UDB_PAD_Z = -18.2            # master's platform-top plane (case frame)
UDB_PAD_FLOOR = -18.70       # master's pocket floor height at the front edge (the level floor passes through it)
UDB_FLOOR_Y = 31.10          # the level pocket floor passes through this y at UDB_PAD_FLOOR (the front edge)
UDB_SEAT_Y = 48.1            # the level seat passes through this y at UDB_PAD_Z: the rear pad edge, so the socket
                             # keeps the height the master gave it (the board tips level instead of rising)
UDB_BOARD = (-9.0, 9.0, 31.35, 47.85)   # uDB PCB footprint (x0, x1, y0, y1), from the assembly
# the master's pocket, measured off its own faces: floor at z -18.70, walls x +-9.25 / y 31.10..48.10, R1 corners.
# The entry work is based on THIS, not on the PCB: basing it on the board bbox shaved the pocket's walls and its
# rounded corners, which is what made the reworked well look warped next to the master.
UDB_POCKET = (-9.25, 9.25, 31.10, 48.10, 1.0)   # x0, x1, y0, y1, corner radius
UDB_ENTRY_CLR = 0.35         # entry clearance per side, measured from the pocket wall (the master's board sits
                             # 0.25 off the walls, which is too tight once the board has to drop in vertically)
UDB_CHAMFER = 1.0            # 45 deg lead-in at the mouth, for dropping the board in
UDB_SCREWS = [(sx * 7.0, y) for sx in (1, -1) for y in (45.85, 33.35)]   # master's M2 pattern
# tipping the board level moves its socket back by ~0.3 mm (the receptacle sits ~2.9 mm above the pad plane), so the
# re-drilled holes move forward with it and the socket keeps the 0.25 mm the master gave it
UDB_SCREW_DY = -0.30
UDB_TAP_R = 0.8              # Ø1.6 tap drill, 3.8 deep (manufacturing note 3)
UDB_TAP_DEPTH = 3.8
COVER_CLEAR = 2.0    # optional clear cover: clearance over the keycaps ...
COVER_TOP = 3.0      # ... and top thickness (its wall = LEDGE_W - CLR, flush with the case)

ANGLE = math.degrees(math.atan((FRONT_BOTTOM_Z - BACK_BOTTOM_Z) / (2 * OUTER_Y)))
SLOPE = math.tan(math.radians(ANGLE))


def _desk_placement():
    rot = App.Rotation(App.Vector(1, 0, 0), ANGLE)
    fb = rot.multVec(App.Vector(0, -OUTER_Y, FRONT_BOTTOM_Z))
    return App.Placement(App.Vector(0, -fb.y, -fb.z), rot)


TO_DESK = _desk_placement()
TO_CASE = TO_DESK.inverse()


def moved(shape, placement):
    s = shape.copy()
    s.transformShape(placement.toMatrix())
    return s


def desk_pt(y, z):
    p = TO_DESK.multVec(App.Vector(0, y, z))
    return p.y, p.z


FRONT_TOP = desk_pt(-OUTER_Y, 0)      # master's front top edge (desk y, z)
INNER_FRONT_Y = desk_pt(-INNER_Y, 0)[0]
INNER_BACK_Y = desk_pt(INNER_Y, 0)[0]


def top_z(y):
    """Desk-frame height of the master's rim plane at desk y."""
    return FRONT_TOP[1] + (y - FRONT_TOP[0]) * SLOPE


def v_off(d):
    """Offset perpendicular to the rim plane -> vertical offset in the desk frame."""
    return d / math.cos(math.radians(ANGLE))


# --- geometry helpers ------------------------------------------------------------------------------
def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, App.Vector(x0, y0, z0))


def rbox(x0, x1, y0, y1, z0, z1, r):
    """Box with its vertical (plan-view) edges rounded to r."""
    b = box(x0, x1, y0, y1, z0, z1)
    if r <= 0:
        return b
    return b.makeFillet(r, [e for e in b.Edges if abs(e.Vertexes[0].Point.z - e.Vertexes[-1].Point.z) > 1e-6])


def side_prism(pts_yz, x0, x1):
    """Closed YZ polygon extruded along X."""
    vs = [App.Vector(x0, y, z) for y, z in pts_yz]
    return Part.Face(Part.makePolygon(vs + [vs[0]])).extrude(App.Vector(x1 - x0, 0, 0))


def back_line():
    """The block's back face (case back wall + lid back face): square to the rim plane, WALL behind the cavity's back
    wall (user 2026-09-28), so it stands at 90 - ANGLE deg on the desk and the lid's back face is vertical in the
    open pose, flush against the vertical case front. Returns (y0, k): desk y = y0 + k * desk z."""
    p0 = TO_DESK.multVec(App.Vector(0, INNER_Y + WALL, 0))
    d = TO_DESK.Rotation.multVec(App.Vector(0, 0, 1))
    k = d.y / d.z
    return p0.y - p0.z * k, k


def back_y(z):
    y0, k = back_line()
    return y0 + k * z


def back_meet(a, b):
    """Desk point where the back face meets the line z = a + b * y."""
    y0, k = back_line()
    y = (y0 + k * a) / (1 - k * b)
    return y, a + b * y


def outline():
    """Outer walls (desk frame): half width, front y, back y (the back face's foot, its rearmost point)."""
    return INNER_X + WALL, INNER_FRONT_Y - WALL, back_y(0.0)


def env(raise_, extra=0.0):
    """Case envelope up to the rim plane raised by raise_ (+extra), both perpendicular to the rim."""
    x, yf, yb = outline()
    o = v_off(raise_ + extra)
    ytop, ztop = back_meet(top_z(0.0) + o, SLOPE)
    return side_prism([(yf, 0), (yb, 0), (ytop, ztop), (yf, top_z(yf) + o)], -x, x)


def step_rect(raise_, w, r):
    """Plan rectangle of the step, inset w from the outer walls on the ledge plane. Built in the case
    frame, so the step faces are square to the cavity axis (no acute inside edges for the CNC)."""
    x, yf, yb = outline()
    ycf = TO_CASE.multVec(App.Vector(0, yf, top_z(yf) + v_off(raise_))).y
    ycb = INNER_Y + WALL                  # the back face is square to the rim: constant in the case frame
    return moved(rbox(-x + w, x - w, ycf + w, ycb - w, -80, 200, r), TO_DESK)


def step(raise_, grow=0.0, extra_h=0.0, chamfer=0.0):
    """The raised inner rim (grow > 0 gives the lid's cutter, with clearance)."""
    band = env(raise_, STEP_H + extra_h).cut(env(raise_, -0.01 if grow == 0 else -1.0))
    s = band.common(step_rect(raise_, LEDGE_W - grow, STEP_R + grow))
    if chamfer > 0:
        tops = [f for f in s.Faces if isinstance(f.Surface, Part.Plane)
                and f.normalAt(0, 0).z > 0.9 and f.Area > 1000]
        if tops:
            top = max(tops, key=lambda f: f.Area)
            try:
                c = s.makeChamfer(chamfer, top.OuterWire.Edges)
                if c.isValid() and len(c.Solids) == 1:
                    s = c
            except Exception:
                pass
    return s


def exterior(raise_):
    return env(raise_).fuse(step(raise_, chamfer=STEP_CHAMFER)).removeSplitter()


def block():
    """The closed block: its top clears the keycap pocket by SKIN at the pocket's highest point."""
    x, yf, yb = outline()
    t = math.tan(math.radians(TOP_ANGLE))
    pts = [TO_DESK.multVec(App.Vector(0, y, KEY_CLEAR)) for y in (-INNER_Y, INNER_Y)]
    worst = max(pts, key=lambda p: p.z - p.y * t)
    z_at = lambda y: worst.z + SKIN + (y - worst.y) * t
    ytop, ztop = back_meet(z_at(0.0), t)
    c = REST_CHAMFER
    front = [(yf + c, z_at(yf + c)), (yf, z_at(yf) - c)] if c > 0 else [(yf, z_at(yf))]
    return side_prism([(yf, 0), (yb, 0), (ytop, ztop)] + front, -x, x)


def rest_chamfer_cut():
    """The triangle the front chamfer removes from the block (for the pocket-clearance check)."""
    x, yf, yb = outline()
    t = math.tan(math.radians(TOP_ANGLE))
    pts = [TO_DESK.multVec(App.Vector(0, y, KEY_CLEAR)) for y in (-INNER_Y, INNER_Y)]
    worst = max(pts, key=lambda p: p.z - p.y * t)
    z_at = lambda y: worst.z + SKIN + (y - worst.y) * t
    c = REST_CHAMFER
    return side_prism([(yf, z_at(yf)), (yf, z_at(yf) - c), (yf + c, z_at(yf + c))], -x, x)


def lid_raw(raise_):
    return block().cut(env(raise_).fuse(step(raise_, grow=CLR, extra_h=VCLR)))


def rest_pose(lid):
    """Open pose: the lid set on its underside in front of the keyboard, not turned (user 2026-09-28), so its back face
    (square to the rim) stands vertical against the vertical case front and its top slopes down toward the user."""
    x, yf, yb = outline()
    r = moved(lid, TO_CASE)                 # the lid's underside (rim plane) becomes horizontal
    bb = r.BoundBox
    r.translate(App.Vector(-bb.Center.x, (yf - GAP) - bb.YMax, -bb.ZMin))
    return r


def kb_front(raise_):
    """Height of the keyboard's front edge (the outer ledge) in the desk frame."""
    x, yf, yb = outline()
    return top_z(yf) + v_off(raise_)


def solve_raise():
    """Wall raise for which the open rest's top is flush with the keyboard's front edge (no step; user 2026-09-28).
    Each mm of raise lifts the front edge and thins the lid (lowers the rest), so bisect; the result keeps the rest
    at most 0.005 mm below the edge, never above it."""
    f = lambda r: rest_pose(lid_raw(r)).BoundBox.ZMax - kb_front(r)
    lo, hi = 0.0, 30.0
    if f(hi) > 0:
        raise RuntimeError("no wall raise satisfies the rest-height rule")
    if f(lo) <= 0:
        return lo
    while hi - lo > 0.005:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) > 0 else (lo, mid)
    return round(hi, 3)


def keycap_envelope(r=0.0):
    """Keycap space over the cavity. With r > 0 (the machined pocket) it grows so the rounded corners
    still contain the square keycap envelope."""
    e = r * (1 - 1 / math.sqrt(2)) + 0.05 if r > 0 else 0.0
    b = box(-INNER_X - e, INNER_X + e, -INNER_Y - e, INNER_Y + e, -1, KEY_CLEAR)
    if r > 0:
        b = b.makeFillet(r, [x for x in b.Edges if abs(x.Vertexes[0].Point.z - x.Vertexes[-1].Point.z) > 1e-6])
    return moved(b, TO_DESK)


def cover(raise_):
    """Optional clear cover: an inverted tray over the step, resting on the ledge."""
    x, yf, yb = outline()
    top = KEY_CLEAR + COVER_CLEAR + COVER_TOP - raise_
    outer = env(raise_, top).cut(env(raise_, 0)).common(box(-x, x, yf, yb, -50, 200))
    inner = env(raise_, top - COVER_TOP).common(step_rect(raise_, LEDGE_W - CLR, STEP_R + CLR))
    return outer.cut(inner)


# --- master-derived features ---------------------------------------------------------------------
def _sketch_face(doc, name):
    sk = doc.getObject(name)
    return Part.Face(Part.Wire(Part.__sortEdges__(sk.Shape.Edges)))


def _rrect_xz(cx, cz, w, h, r, y):
    """Rounded rectangle in the XZ plane at y (for the USB funnel)."""
    V = App.Vector
    x0, x1, z0, z1 = cx - w / 2, cx + w / 2, cz - h / 2, cz + h / 2
    arc = lambda ax, az, a0: Part.ArcOfCircle(Part.Circle(V(ax, y, az), V(0, 1, 0), r), a0, a0 + math.pi / 2).toShape()
    # the circle normal is +Y, so angles run from +X towards -Z; build the corners explicitly and join them
    pts = [(x1 - r, z1), (x0 + r, z1), (x0, z1 - r), (x0, z0 + r), (x0 + r, z0), (x1 - r, z0), (x1, z0 + r), (x1, z1 - r)]
    c = [(x0 + r, z1 - r), (x0 + r, z0 + r), (x1 - r, z0 + r), (x1 - r, z1 - r)]
    edges = []
    for i in range(4):
        a, b = pts[2 * i], pts[2 * i + 1]
        edges.append(Part.LineSegment(V(a[0], y, a[1]), V(b[0], y, b[1])).toShape())
        q0, q1 = pts[2 * i + 1], pts[(2 * i + 2) % 8]
        mid_ang = [3 * math.pi / 4, 5 * math.pi / 4, 7 * math.pi / 4, math.pi / 4][i]
        m = V(c[i][0] + r * math.cos(mid_ang), y, c[i][1] + r * math.sin(mid_ang))
        edges.append(Part.Arc(V(q0[0], y, q0[1]), m, V(q1[0], y, q1[1])).toShape())
    return Part.Wire(edges)


def usb_funnel(doc):
    """Tapered funnel from the outside of the back wall to FUNNEL_WALL from the inside, centred on the
    master's USB-C hole (case frame). Guides the plug body straight to the port: with FUNNEL_LEVEL the axis
    is horizontal in the desk frame (parallel to the table), otherwise square to the back wall (the 6 deg
    keys plane). The swing is about the port's axis through the window ring, then the whole funnel moves out
    by half the ring height, so the window lip keeps FUNNEL_WALL at its thinnest (a 1.0..1.8 mm wedge)."""
    hb = _sketch_face(doc, "Sketch003").BoundBox
    cx, cz = hb.Center.x, hb.Center.z
    w, h, r = FUNNEL_IN
    y0, y1 = INNER_Y + FUNNEL_WALL, INNER_Y + 40.0
    g = 2 * (y1 - y0) * math.tan(math.radians(FUNNEL_ANGLE))
    f = Part.makeLoft([_rrect_xz(cx, cz, w, h, r, y0), _rrect_xz(cx, cz, w + g, h + g, r + g / 2, y1)], True, True)
    if FUNNEL_LEVEL:
        f.rotate(App.Vector(cx, y0, cz), App.Vector(1, 0, 0), -ANGLE)
        f.translate(App.Vector(0, h / 2 * math.sin(math.radians(ANGLE)), 0))
    return f


def udb_seat_z(y):
    """Case-frame z of the uDB seat at y: the seat is horizontal in the desk frame (through UDB_SEAT_Y / UDB_PAD_Z)."""
    return UDB_PAD_Z + (UDB_SEAT_Y - y) * math.tan(math.radians(ANGLE))


def _udb_pads(o):
    """The master's four platform-top faces (planes at UDB_PAD_Z inside the pocket): (x0, x1, y0, y1)."""
    return [(f.BoundBox.XMin, f.BoundBox.XMax, f.BoundBox.YMin, f.BoundBox.YMax) for f in _udb_pad_faces(o)]


def _udb_pad_faces(o):
    """The master's four raised pad tops as FACES, so the rework can keep their real outline (5.85 square,
    R1.8 corners) instead of a bbox that turns them into blocks."""
    out = []
    for f in o.Faces:
        b = f.BoundBox
        if (isinstance(f.Surface, Part.Plane) and abs(f.Surface.Axis.z - 1.0) < 1e-6
                and abs(b.ZMin - UDB_PAD_Z) < 1e-3 and abs(b.ZMax - UDB_PAD_Z) < 1e-3 and f.Area > 8.0
                and -14.0 < b.XMin and b.XMax < 14.0 and 28.0 < b.YMin and b.YMax < 49.0):
            out.append(f)
    return out


def _seat_below():
    """Everything below the level seat (case frame), for trimming the pad bosses."""
    zs = lambda y: UDB_PAD_Z + (UDB_SEAT_Y - y) * math.tan(math.radians(ANGLE))
    return side_prism([(-200.0, zs(-200.0)), (200.0, zs(200.0)), (200.0, -200.0), (-200.0, -200.0)], -80.0, 80.0)


def _desk_frame(shape):
    """Local frame -> case frame: +z becomes the desk vertical, the origin lands on the seat's rear edge."""
    s = shape.copy()
    s.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), -ANGLE)
    s.translate(App.Vector(0.0, UDB_SEAT_Y, UDB_PAD_Z))
    return s


def _pad_prism(pf, px0, px1, py0, py1, zlo, zhi):
    """A pad as a prism on the master's exact footprint: R1.8 at the three corners the master rounds, R1 at the
    corner that coincides with a pocket corner. Built by filleting a sharp box, so the rounds are tangent to the pad's
    real edges (a bbox grown and then clipped puts the arcs in the wrong place and leaves slivers)."""
    b = pf.BoundBox
    s = box(b.XMin, b.XMax, b.YMin, b.YMax, zlo, zhi)

    def vedge(shape, x, y):
        for e in shape.Edges:
            p0, p1 = e.Vertexes[0].Point, e.Vertexes[-1].Point
            if (abs(p0.x - p1.x) < 1e-6 and abs(p0.y - p1.y) < 1e-6
                    and abs(p0.x - x) < 1e-6 and abs(p0.y - y) < 1e-6):
                return e
        return None

    corners = [(b.XMin, b.YMin), (b.XMin, b.YMax), (b.XMax, b.YMin), (b.XMax, b.YMax)]
    wall_x = max(abs(px0), abs(px1))
    pocket_corner = [c for c in corners
                     if abs(abs(c[0]) - wall_x) < 1e-6 and (abs(c[1] - py0) < 1e-6 or abs(c[1] - py1) < 1e-6)]
    r18 = [c for c in corners if c not in pocket_corner]
    try:
        s = s.makeFillet(1.8, [e for e in (vedge(s, *c) for c in r18) if e is not None])
        if pocket_corner:
            e = vedge(s, *pocket_corner[0])
            if e is not None:
                s = s.makeFillet(1.0, [e])
    except Exception as exc:                                  # keep going: a sharp corner is better than no pad
        print("WARN pad fillet failed:", exc, flush=True)
    return s


def _rrect_face(x0, x1, y0, y1, r, z):
    """Rounded-rectangle face in the XY plane at z (local frame of the entry tool)."""
    b = rbox(x0, x1, y0, y1, z, z + 0.02, r)
    flat = [f for f in b.Faces if abs(f.BoundBox.ZMin - z) < 1e-6 and abs(f.BoundBox.ZMax - z) < 1e-6]
    return flat[0] if flat else b.Faces[0]


def udb_rework(doc, o):
    """Re-cut the uDB mounting square to the desk (user 2026-12-03): one level floor, level pad tops, M2 taps along the
    desk vertical, and a desk-vertical entry with a 45 deg lead-in. Returns (o2, add, cut) in the case frame; the
    master itself is never written.

    Every new surface is a clean analytic face clipped to the pocket's own outline — no boss may cross a wall, because
    a rounded pad corner poking 0.2 mm into a R1 pocket corner is what produced the jagged corner the user saw."""
    add, cut = [], []
    below = _seat_below()                     # below the level seat
    t = math.tan(math.radians(ANGLE))
    n = App.Vector(0.0, math.sin(math.radians(ANGLE)), math.cos(math.radians(ANGLE)))   # desk up, case frame
    px0, px1, py0, py1, pr = UDB_POCKET
    c, f = UDB_ENTRY_CLR, UDB_CHAMFER
    seat = lambda y: UDB_PAD_Z + (UDB_SEAT_Y - y) * t
    # level floor (user 2026-12-03): one desk-parallel plane, passing through the pocket's FRONT floor edge. Levelling
    # by lowering (not filling) keeps the master's 1 mm front shelf at -17.70 a real step above the floor, which a
    # fill would bury; the rear simply gets deeper (to -20.5 at the back wall).
    lfloor = lambda y: UDB_PAD_FLOOR + (py0 - y) * t
    above_lfloor = side_prism([(-200.0, lfloor(-200.0)), (200.0, lfloor(200.0)), (200.0, 200.0), (-200.0, 200.0)], -80.0, 80.0)
    below_lfloor = side_prism([(-200.0, lfloor(-200.0)), (200.0, lfloor(200.0)), (200.0, -200.0), (-200.0, -200.0)], -80.0, 80.0)
    above_seat = side_prism([(-200.0, seat(-200.0)), (200.0, seat(200.0)), (200.0, 200.0), (-200.0, 200.0)], -80.0, 80.0)
    pocket = _rrect_face(px0, px1, py0, py1, pr, -40.0).extrude(App.Vector(0.0, 0.0, FLOOR_Z + 40.0))
    # entry relief: desk-vertical, on the pocket outline grown by the clearance. Its rear edge stays exactly on the
    # back wall (py1) and its rear corners keep R1, so nothing is taken off the back wall (that would thin the 1 mm
    # USB window lip) and the relief still offsets the side walls by c all the way.
    rel = _rrect_face(px0 - c, px1 + c, py0 - c, py1, pr, -40.0).extrude(App.Vector(0.0, 0.0, FLOOR_Z + 40.0))
    # 1. level the floor: the wedge between the master's floor (-18.70) and the level plane, inside the pocket only.
    #    At the front edge the two planes meet, so nothing is cut there; going rearward it deepens to -20.5.
    #    Kept separate from the other cuts: it must be removed BEFORE the pads are fused, or it shaves their bottom
    #    (which left the pads floating 1.8 mm above the floor).
    floor_cut = (box(px0 - 1.0, px1 + 1.0, py0 - 1.0, py1 + 1.0, -30.0, UDB_PAD_FLOOR)
                 .common(above_lfloor).common(pocket))
    # 2. entry clearance, from the seat up to the cavity floor
    cut.append(rel.common(above_seat).common(box(-200.0, 200.0, -200.0, 200.0, -200.0, FLOOR_Z)))
    # 3. pads: the master's own top face (the L-shaped platform with its concave corner fillets and the narrow ledge)
    #    extruded along the case z — the direction its walls already run. Both ways: up to the level seat, and DOWN to
    #    the levelled floor (which sits below the old pad base at the front, so an upward-only boss floats above the
    #    floor with an air gap under it — the "weird supporting islands").
    for pf in _udb_pad_faces(o):
        face = Part.Face(pf.OuterWire)
        prism = face.extrude(App.Vector(0.0, 0.0, 6.0)).fuse(face.extrude(App.Vector(0.0, 0.0, -6.0)))
        add.append(prism.common(above_lfloor).common(below))
    # 4. M2 taps: the master's holes are filled and re-drilled along the desk vertical (118 deg point, as the master)
    for (x, y0) in UDB_SCREWS:
        y = y0 + UDB_SCREW_DY
        z = seat(y)
        add.append(Part.makeCylinder(UDB_TAP_R + 0.01, UDB_TAP_DEPTH + 0.6, App.Vector(x, y0, UDB_PAD_Z),
                                     App.Vector(0, 0, -1)))                      # fill the master's hole (at its own y)
        cut.append(Part.makeCylinder(UDB_TAP_R, UDB_TAP_DEPTH, App.Vector(x, y, z), -n))
        cut.append(Part.makeCone(UDB_TAP_R, 0.0, UDB_TAP_R / math.tan(math.radians(59.0)),
                                 App.Vector(x, y, z) - n * UDB_TAP_DEPTH, -n))
    # 5. 45 deg lead-in at the mouth, in the cavity-floor plane, on the same outline (rear edge on the back wall)
    x0, x1, y0, y1 = px0 - c, px1 + c, py0 - c, py1
    cham = Part.makeLoft([_rrect_face(x0 - f, x1 + f, y0 - f, y1, pr, 0.0),
                          _rrect_face(x0, x1, y0, y1, pr, f)], True, True)
    cham.translate(App.Vector(0.0, 0.0, FLOOR_Z - f))
    cut.append(cham.common(box(-200.0, 200.0, -200.0, UDB_SEAT_Y, -200.0, FLOOR_Z)))
    # union one shape at a time: a compound of a tilted loft and cylinders silently lost the loft (Volume reported only
    # the holes), which left the throat un-cut
    add_u = add[0]
    for s in add[1:]:
        add_u = add_u.fuse(s)
    cut_u = cut[0]
    for s in cut[1:]:
        cut_u = cut_u.fuse(s)
    o2 = o.cut(floor_cut).fuse(add_u).cut(cut_u)
    # the master itself is not a valid shape (open seam edges near the stud fillets, see CLAUDE.md), so only require
    # that the rework keeps it one solid and actually changed it
    if len(o2.Solids) != 1:
        raise RuntimeError("uDB rework split the master into %d solids" % len(o2.Solids))
    print("\nREPORT udb_rework pads %d  pads %.2f mm3  floor %.2f  relief+holes %.2f mm3  master volume %.2f -> %.2f"
          % (len(_udb_pad_faces(o)), add_u.Volume, floor_cut.Volume, cut_u.Volume, o.Volume, o2.Volume), flush=True)
    return o2, add_u, floor_cut.fuse(cut_u)


def protected_region(doc, o):
    parts = [box(-INNER_X, INNER_X, -INNER_Y, INNER_Y, FLOOR_Z - 0.3, 60)]
    for f in o.Faces:     # sub-floor wells and holes: bbox of every cavity face below the floor
        b = f.BoundBox
        if (b.XMin > -INNER_X - 1e-3 and b.XMax < INNER_X + 1e-3 and b.YMin > -INNER_Y - 1e-3
                and b.YMax < INNER_Y + 1e-3 and b.ZMin < FLOOR_Z - 1e-3):
            parts.append(Part.makeBox(max(b.XLength, 0.01), max(b.YLength, 0.01), FLOOR_Z - b.ZMin + 0.3,
                                      App.Vector(b.XMin, b.YMin, b.ZMin - 0.3)))
    parts.append(_sketch_face(doc, "Sketch003").extrude(App.Vector(0, 200, 0)))   # USB-C channel
    if UDB_LEVEL:
        # the reworked well: a level floor deeper than the master's at the rear, and pad bosses that reach the entry
        # relief outline. Both lie outside the boxes derived from the master's faces, and anything outside the
        # protected region is refilled by the exterior in compose(). Kept short of the back wall (y <= py1) so the
        # USB window lip is not thinned.
        px0, px1, py0, py1, _pr = UDB_POCKET
        parts.append(box(px0 - UDB_ENTRY_CLR - 1.0, px1 + UDB_ENTRY_CLR + 1.0, py0 - UDB_ENTRY_CLR - 1.0, py1,
                         -22.0, FLOOR_Z + 1.0))
    return parts[0].fuse(parts[1:]).removeSplitter()


def tab_extension(doc, ext_desk):
    """The front-wall tab (master feature Rib) continued from the master rim up to the case's own top face, so the
    nook between Fn and the arrows is flush with the surround (user, 2026-09-27). The master stops at its rim (z = 0);
    above it the tab's outline is extruded and trimmed by the exterior, i.e. it ends exactly at the top face."""
    prism = _sketch_face(doc, "SketchRib").extrude(App.Vector(0, 0, 120))
    above = box(-INNER_X, INNER_X, -INNER_Y, INNER_Y, 0.0, 100.0)
    return prism.common(above).common(moved(ext_desk, TO_CASE))


def fillet_cavity_corners(v, r):
    """R fillet on the 4 vertical cavity corners (full height). Returns (shape, zone where material may be added)."""
    edges = [e for e in v.Edges if isinstance(e.Curve, Part.Line)
             and abs(e.Vertexes[0].Point.x - e.Vertexes[-1].Point.x) < 1e-5
             and abs(e.Vertexes[0].Point.y - e.Vertexes[-1].Point.y) < 1e-5
             and abs(abs(e.Vertexes[0].Point.x) - INNER_X) < 1e-3 and abs(abs(e.Vertexes[0].Point.y) - INNER_Y) < 1e-3]
    if not edges:
        raise RuntimeError("no cavity corner edges found")
    zone = Part.makeCompound([Part.makeCylinder(max(3 * r, 1.0), 80, App.Vector(sx * INNER_X, sy * INNER_Y, FLOOR_Z - 1))
                              for sx in (1, -1) for sy in (1, -1)])
    return v.makeFillet(r, edges), zone


def compose(ext_desk, o, R):
    v = moved(ext_desk, TO_CASE).cut(R).fuse(o.common(R))
    refined = v.removeSplitter()
    v = refined if refined.isValid() else v      # refine can fail on the master's open seam; keep the valid shape
    return fillet_cavity_corners(v, CAVITY_R) if CAVITY_R > 0 else (v, None)


def verify(v, o, R, zone, allowed_cut=None, allowed_add=None):
    rep = {"valid": v.isValid(), "solids": len(v.Solids)}
    a, b = v.common(R), o.common(R)
    added, removed = a.cut(b), b.cut(a)
    if zone is not None:
        rep["cavity_corner_fill_mm3"] = round(added.common(zone).Volume, 3)
        added = added.cut(zone)
    added_vol = added.Volume
    if allowed_add is not None:          # the tab continued above the master rim (tab_extension)
        # by volume: added.cut(allowed_add) fails ("Null shape") because both share faces exactly
        ext_vol = added.common(allowed_add).Volume
        rep["tab_extension_mm3"] = round(ext_vol, 3)
        rep["tab_extension_expected_mm3"] = round(allowed_add.Volume, 3)
        added_vol -= ext_vol
    rep["cavity_diff_mm3"] = round(added_vol + removed.Volume, 4)
    k = box(-INNER_X - MIN_WALL, INNER_X + MIN_WALL, -INNER_Y - MIN_WALL, INNER_Y + MIN_WALL, -100, 100)
    miss = o.common(k).cut(v)
    if allowed_cut is not None:          # e.g. the USB funnel, which deliberately thins the back wall at the port
        miss = miss.cut(allowed_cut)
    # the master's material below the (shaved) bottom plane is removed on purpose; MIN_BOTTOM covers the floor instead
    miss = miss.cut(moved(box(-500, 500, -500, 500, -100, 0), TO_CASE))
    rep["missing_min_wall_mm3"] = round(miss.Volume, 4)
    # MIN_BOTTOM: material between every sub-floor well face and the bottom plane, perpendicular to the bottom
    bz = lambda y: FRONT_BOTTOM_Z + (y + OUTER_Y) * (BACK_BOTTOM_Z - FRONT_BOTTOM_Z) / (2 * OUTER_Y)
    cos_a = math.cos(math.radians(ANGLE))
    under = [(p.z - bz(p.y)) * cos_a for f in v.Faces
             if f.BoundBox.ZMin < FLOOR_Z - 0.05 and f.BoundBox.XMin > -INNER_X - 0.5 and f.BoundBox.XMax < INNER_X + 0.5
             and f.BoundBox.YMin > -INNER_Y - 0.5 and f.BoundBox.YMax < INNER_Y + 0.5      # faces inside the cavity footprint
             for p in [x.Point for x in f.Vertexes] + [f.CenterOfMass]]
    rep["min_bottom_under_wells_mm"] = round(min(under), 3) if under else None
    rep["floor_thickness_front_back_mm"] = [round((FLOOR_Z - bz(y)) * cos_a, 2) for y in (-INNER_Y, INNER_Y)]
    bb = moved(v, TO_DESK).BoundBox
    rep["desk_bbox_mm"] = [round(bb.XLength, 1), round(bb.YLength, 1), round(bb.ZLength, 1)]
    rep["mass_6061_g"] = round(v.Volume * ALU_DENSITY)
    rep["ok"] = (rep["solids"] == 1 and rep["cavity_diff_mm3"] < 0.01 and rep["missing_min_wall_mm3"] < 0.01
                 and rep["min_bottom_under_wells_mm"] is not None and rep["min_bottom_under_wells_mm"] >= MIN_BOTTOM - 1e-6)
    return rep


def main():
    doc = App.openDocument(BASE)
    o_master = doc.Body.Shape
    R = protected_region(doc, o_master)
    o = o_master
    udb_add = udb_cut = None
    if UDB_LEVEL:                    # uDB mounting square to the desk (user 2026-12-03); the master itself stays as is
        o, udb_add, udb_cut = udb_rework(doc, o_master)

    raise_ = solve_raise()
    funnel = usb_funnel(doc)
    ext = exterior(raise_)
    case, zone = compose(ext.cut(moved(funnel, TO_DESK)), o, R)
    tab_up = tab_extension(doc, ext)
    fused = case.fuse(tab_up)
    refined = fused.removeSplitter()
    case = refined if refined.isValid() else fused
    rep = verify(case, o, R, zone, allowed_cut=funnel, allowed_add=tab_up)
    rep["tab_top_above_rim_mm"] = round(tab_up.BoundBox.ZMax, 3)
    rep["usb_window_length_mm"] = FUNNEL_WALL
    rep["step_height_mm"] = STEP_H
    rep["step_chamfer_mm"] = STEP_CHAMFER
    # the plug axis and the window lip that is left between the funnel and the cavity (probed just outside the
    # master's hole outline, where the funnel's end face meets the back wall)
    rep["usb_funnel"] = {"axis_deg_above_desk": 0.0 if FUNNEL_LEVEL else round(ANGLE, 3),
                         "reference": "desk (level)" if FUNNEL_LEVEL else "back wall (keys plane)",
                         "mouth_mm": [round(FUNNEL_IN[0] + 2 * (OUTER_Y - INNER_Y - FUNNEL_WALL) * math.tan(math.radians(FUNNEL_ANGLE)), 2),
                                      round(FUNNEL_IN[1] + 2 * (OUTER_Y - INNER_Y - FUNNEL_WALL) * math.tan(math.radians(FUNNEL_ANGLE)), 2)]}
    hb = _sketch_face(doc, "Sketch003").BoundBox
    lip = []
    for px, pz in ((hb.Center.x - 5.2, hb.Center.z), (hb.Center.x + 5.2, hb.Center.z),
                   (hb.Center.x, hb.Center.z - 2.6), (hb.Center.x, hb.Center.z + 2.6)):
        y = INNER_Y + 0.05
        while y < INNER_Y + 20 and case.isInside(App.Vector(px, y, pz), 1e-6, True):
            y += 0.01
        lip.append(round(y - INNER_Y, 2))
    rep["usb_window_lip_mm"] = {"probes": lip, "min": min(lip)}
    if UDB_LEVEL:
        # the uDB seat: for each pad, walk up the desk vertical beside a screw and take the first surface crossed; all
        # eight probes must sit in one desk-level plane. Then probe the re-drilled M2 holes (air at 1 and 3 mm below
        # the seat, metal past the 118 deg point).
        n = App.Vector(0.0, math.sin(math.radians(ANGLE)), math.cos(math.radians(ANGLE)))
        seat = []
        for (x, y0) in UDB_SCREWS:
            y = y0 + UDB_SCREW_DY
            for dx, dy in ((0.0, -1.25), (-1.4, 0.0)):
                px, py = x + dx, y + dy
                z, prev, hit = FLOOR_Z - 11.0, True, None
                while z < FLOOR_Z:
                    s = case.isInside(App.Vector(px, py, z), 1e-6, True)
                    if prev and not s:
                        hit = z
                        break
                    prev, z = s, z + 0.05
                seat.append(round((TO_DESK.multVec(App.Vector(px, py, hit if hit is not None else z))).z, 2))
        floor = []
        for (fx, fy) in ((0.0, 40.0), (0.0, 35.0), (2.5, 40.0), (-2.5, 35.0), (0.0, 43.0), (0.0, 33.0)):
            z, prev, hit = FLOOR_Z - 11.0, True, None
            while z < FLOOR_Z:
                s = case.isInside(App.Vector(fx, fy, z), 1e-6, True)
                if prev and not s:
                    hit = z
                    break
                prev, z = s, z + 0.05
            floor.append(round((TO_DESK.multVec(App.Vector(fx, fy, hit if hit is not None else z))).z, 2))
        holes = []
        for (x, y0) in UDB_SCREWS:
            y = y0 + UDB_SCREW_DY
            p = App.Vector(x, y, udb_seat_z(y))
            holes.append(all(not case.isInside(p - n * d, 1e-6, True) for d in (1.0, 3.0))
                         and case.isInside(p - n * 4.6, 1e-6, True))
        rep["udb_level"] = {"seat_desk_z_mm": seat, "seat_plane_spread_mm": round(max(seat) - min(seat), 2),
                            "seat_desk_z_design_mm": round((TO_DESK.multVec(App.Vector(0, UDB_SEAT_Y, UDB_PAD_Z))).z, 2),
                            "bosses_added_mm3": round(udb_add.Volume, 2),
                            "throat_holes_cut_mm3": round(udb_cut.Volume, 2),
                            "screw_axis_deg_to_desk": 0.0, "entry_chamfer_mm": UDB_CHAMFER,
                            "entry_clearance_mm": UDB_ENTRY_CLR, "holes_desk_vertical": holes,
                            "floor_desk_z_mm": floor, "floor_plane_spread_mm": round(max(floor) - min(floor), 2)}

    lid = lid_raw(raise_).cut(keycap_envelope(POCKET_R)).removeSplitter()
    if REST_CHAMFER > 0:
        rep["rest_chamfer_mm"] = REST_CHAMFER
        rep["rest_chamfer_to_pocket_mm"] = round(rest_chamfer_cut().distToShape(keycap_envelope(POCKET_R))[0], 3)
    rest = rest_pose(lid)
    cov = cover(raise_)
    case_d, keys = moved(case, TO_DESK), keycap_envelope()
    bb = rest.BoundBox
    rep.update({
        "wall_raise_mm": raise_,
        "keyboard_front_edge_mm": round(kb_front(raise_), 2),
        "rest_high_mm": round(bb.ZMax, 2),
        "rest_low_mm": round(max(p.Point.z for p in rest.Vertexes if p.Point.y < bb.YMin + 8), 2),   # top at the user edge
        "lid_valid": lid.isValid(), "lid_solids": len(lid.Solids),
        "lid_case_overlap_mm3": round(case_d.common(lid).Volume, 4),
        "lid_keycap_overlap_mm3": round(lid.common(keys).Volume, 3),
        "cover_case_overlap_mm3": round(cov.common(case_d).Volume, 3),
        "cover_keycap_overlap_mm3": round(cov.common(keys).Volume, 3),
        "lid_mass_6061_g": round(lid.Volume * ALU_DENSITY),
        "closed_bbox_mm": [round(d, 1) for d in (lambda b: (b.XLength, b.YLength, b.ZLength))(case_d.fuse(lid).BoundBox)],
        "clearance_mm": {"per_side": CLR, "top": VCLR},
    })
    # open pose: the rest's back face and the case front must both be vertical, GAP apart (user 2026-09-28)
    def big_face_tilt(shape, sign):
        f = max((f for f in shape.Faces if isinstance(f.Surface, Part.Plane) and f.normalAt(0, 0).y * sign > 0.9),
                key=lambda f: f.Area)
        n = f.normalAt(0, 0)
        return round(math.degrees(math.atan2(n.z, abs(n.y))), 3), f.BoundBox
    rest_tilt, rb = big_face_tilt(rest, +1)
    front_tilt, fb = big_face_tilt(case_d, -1)
    back_tilt, _ = big_face_tilt(case_d, +1)
    rep["rest_back_face_tilt_deg"], rep["case_front_tilt_deg"], rep["case_back_tilt_deg"] = rest_tilt, front_tilt, back_tilt
    rep["rest_to_case_gap_mm"] = round(fb.YMin - rb.YMax, 3)
    rep["top_angle_deg"] = TOP_ANGLE
    rep["ok"] = (rep["ok"] and rep["lid_valid"] and rep["lid_solids"] == 1
                 and rep["lid_case_overlap_mm3"] < 0.01 and rep["lid_keycap_overlap_mm3"] < 0.01
                 and rep["usb_window_lip_mm"]["min"] >= FUNNEL_WALL - 0.05
                 and (not UDB_LEVEL or (rep["udb_level"]["seat_plane_spread_mm"] < 0.1
                                        and rep["udb_level"]["floor_plane_spread_mm"] < 0.1
                                        and all(rep["udb_level"]["holes_desk_vertical"])))
                 and rep["rest_high_mm"] <= rep["keyboard_front_edge_mm"]
                 and abs(rep["rest_back_face_tilt_deg"]) < 0.01 and abs(rep["case_front_tilt_deg"]) < 0.01
                 and abs(rep["rest_to_case_gap_mm"] - GAP) < 0.01
                 and (REST_CHAMFER <= 0 or rep["rest_chamfer_to_pocket_mm"] >= MIN_LID - 1e-6))

    os.makedirs(OUT, exist_ok=True)
    out = App.newDocument(NAME)
    parts = {"Case": case, "Lid": moved(lid, TO_CASE), "LidRest": moved(rest, TO_CASE), "Cover": moved(cov, TO_CASE)}
    for k, s in parts.items():
        out.addObject("Part::Feature", k).Shape = s
    out.recompute()
    out.saveAs(os.path.join(OUT, NAME + ".FCStd"))
    # STEP for CNC quoting (user 2026-09-28): the case lies flat on its bottom face (desk frame, bottom on z = 0) instead
    # of in the case frame, where the bottom is tilted 6 deg; the lid lies on its flat underside (the seam plane).
    lid_flat = parts["Lid"].copy(); lid_flat.translate(App.Vector(0, 0, -lid_flat.BoundBox.ZMin))
    step_parts = {"Case": case_d, "Lid": lid_flat, "Cover": parts["Cover"]}
    for k, shp in step_parts.items():
        shp.exportStep(os.path.join(OUT, f"{NAME}_{k.lower()}.step"))
    # Cavity-axis orientation for the cavity/uDB/M2 taps: the step top face flat on z=0, the cavity axis +Z and
    # the inner walls straight down (the desk-frame case STEP has them tilted 6 deg, which reads as inward walls
    # to a CAM/quote tool). The outer walls and bottom are tilted 6 deg in this frame.
    case_cavity = parts["Case"].copy()
    case_cavity.translate(App.Vector(0, 0, -case_cavity.BoundBox.ZMax))
    case_cavity.exportStep(os.path.join(OUT, f"{NAME}_case_cavity.step"))
    rep["case_cavity_bbox_mm"] = [round(v, 2) for v in (case_cavity.BoundBox.XLength, case_cavity.BoundBox.YLength,
                                                         case_cavity.BoundBox.ZLength)]
    rep["step_orientation"] = {"case": "flat bottom on z=0 (desk frame; cavity axis tilted 6 deg about X)",
                               "case_cavity": "top face (step top) on z=0, cavity axis +Z, inner walls straight "
                                              "down; outer walls/bottom tilted 6 deg",
                               "lid": "flat underside (seam plane) on z=0", "cover": "case frame"}
    with open(os.path.join(OUT, NAME + ".json"), "w") as fh:
        json.dump(rep, fh, indent=2)
    App.closeDocument(out.Name)
    App.closeDocument(doc.Name)
    print("\nREPORT", json.dumps(rep), flush=True)
    return rep


if os.environ.get("LIDBLOCK_LIB") != "1":
    main()
