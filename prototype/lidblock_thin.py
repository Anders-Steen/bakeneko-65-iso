"""lidblock_thin: minimal-material FDM print prototype of lidblock (NOT part of the CNC design in ../case).

The CNC shape rules with thin walls: vertical front, back square to the rim (84 deg), lid top rising TOP_ANGLE,
rest flush against the case front; no wall raise (the step sits on the master rim), the bottom shaved parallel
to the desk down to THIN_FLOOR under the deepest cavity feature, the same rebate step with a looser print fit. Uses ../case/lidblock.py as a library (same master, cavity protection and checks).

Run: ./build.sh   ->  build/lidblock_thin.FCStd, build/lidblock_thin_{case,lid}.stl (print-oriented), build/lidblock_thin.json
"""
import os, json, math
HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
os.environ["LIDBLOCK_LIB"] = "1"
exec(open(os.path.join(HERE, "..", "case", "lidblock.py")).read(), globals())
BASE = os.path.join(HERE, "..", "case", "bakekeko65case.FCStd")
OUT = os.path.join(HERE, "build")
NAME = "lidblock_thin"
CLR, VCLR = 0.25, 0.30         # print fit (CNC: 0.12 / 0.12)

THIN_WALL = 4.0      # = LEDGE_W + a 2 mm inner rim
THIN_FLOOR = 1.2     # material kept under the deepest cavity feature
THIN_LID_TOP = 2.0   # lid top above the keycap clearance (at its tightest point)
THIN_BED = (330.0, 240.0)
# the CNC design's shape rules with thin walls (2026-09-28): vertical front, back square to the rim (84 deg), lid top
# rising TOP_ANGLE, rest set down unturned and flush against the case front; no wall raise (step on the master rim)
WALL, SKIN = THIN_WALL, THIN_LID_TOP


def thin_parts(o, R, doc):
    """Minimal print prototype from the CNC builders (lidblock.py) with WALL = THIN_WALL, no wall raise and the
    bottom shaved parallel to the desk down to THIN_FLOOR under the deepest cavity feature.
    Returns case (case frame), zone, lid (desk frame), tab extension, info."""
    X, Y = INNER_X + THIN_WALL, INNER_Y + THIN_WALL
    air = R.common(box(-X, X, -Y, Y, -80, 60)).cut(o)          # cavity air, incl. wells and drill points
    h = max(0.0, moved(air, TO_DESK).BoundBox.ZMin - THIN_FLOOR)   # new bottom plane (desk frame)
    ext = exterior(0.0).common(box(-2000, 2000, -2000, 2000, h, 2000))
    case, zone = compose(ext.cut(moved(usb_funnel(doc), TO_DESK)), o, R)   # same USB-C funnel as the CNC case
    tab_up = tab_extension(doc, ext)                           # the Fn/arrow nook flush with the top face
    fused = case.fuse(tab_up); refined = fused.removeSplitter()
    case = refined if refined.isValid() else fused
    lid = lid_raw(0.0).cut(keycap_envelope(POCKET_R)).removeSplitter()
    return case, zone, lid, tab_up, {"bottom_shave_mm": round(h, 2), "floor_under_deepest_feature_mm": THIN_FLOOR,
                                     "wall_mm": THIN_WALL, "lid_top_mm": THIN_LID_TOP, "top_angle_deg": TOP_ANGLE}


def print_pose(shape, kind):
    """Case (case frame): desk bottom on the bed. Lid (desk frame): its sloped top face on the bed."""
    if kind == "case":
        s = moved(shape, TO_DESK)
    else:
        s = shape.copy()
        s.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), -TOP_ANGLE)   # level the top ...
        s.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), 180)          # ... and put it face down
    bb = s.BoundBox
    s.translate(App.Vector(-bb.XMin, -bb.YMin, -bb.ZMin))
    return s


def main_thin():
    import MeshPart
    doc = App.openDocument(BASE)
    o_master = doc.Body.Shape
    R = protected_region(doc, o_master)
    o = o_master
    udb_add = udb_cut = None
    if UDB_LEVEL:                      # same table-level uDB mounting as the CNC case (lidblock.py, user 2026-12-03)
        o, udb_add, udb_cut = udb_rework(doc, o_master)
    case, zone, lid, tab_up, info = thin_parts(o, R, doc)
    rep = verify(case, o, R, zone, allowed_cut=usb_funnel(doc), allowed_add=tab_up)
    rep.pop("missing_min_wall_mm3")      # walls and floor are deliberately thinner than the CNC rule here
    rep["ok"] = rep["solids"] == 1 and rep["cavity_diff_mm3"] < 0.01
    rep.update(info)
    if UDB_LEVEL:
        rep["udb_level"] = {"bosses_added_mm3": round(udb_add.Volume, 2),
                            "throat_holes_cut_mm3": round(udb_cut.Volume, 2),
                            "entry_chamfer_mm": UDB_CHAMFER, "entry_clearance_mm": UDB_ENTRY_CLR}
    rest = rest_pose(lid)
    case_d = moved(case, TO_DESK)
    lid_cf = moved(lid, TO_CASE)
    rep.update({"lid_valid": lid.isValid(), "lid_solids": len(lid.Solids),
                "lid_case_overlap_mm3": round(case_d.common(lid).Volume, 4),
                "lid_keycap_overlap_mm3": round(lid.common(keycap_envelope()).Volume, 3),
                "rest_case_overlap_mm3": round(case_d.common(rest).Volume, 4),
                "rest_high_mm": round(rest.BoundBox.ZMax, 2), "keyboard_front_edge_mm": round(kb_front(0.0), 2),
                "case_volume_cm3": round(case.Volume / 1000, 1), "lid_volume_cm3": round(lid.Volume / 1000, 1),
                "clearance_mm": {"per_side": CLR, "top": VCLR}})
    os.makedirs(OUT, exist_ok=True)
    fits = {}
    for k, shp in (("case", case), ("lid", lid)):
        p = print_pose(shp, k)
        bb = p.BoundBox
        size = [round(bb.XLength, 1), round(bb.YLength, 1), round(bb.ZLength, 1)]
        fits[k] = {"print_size_mm": size, "fits_bed": (size[0] <= THIN_BED[0] and size[1] <= THIN_BED[1])
                   or (size[1] <= THIN_BED[0] and size[0] <= THIN_BED[1])}
        MeshPart.meshFromShape(Shape=p, LinearDeflection=0.02, AngularDeflection=0.1, Relative=False).write(
            os.path.join(OUT, f"{NAME}_{k}.stl"))
        p.exportStep(os.path.join(OUT, f"{NAME}_{k}.step"))
    rep["print"] = fits
    rep["ok"] = (rep["ok"] and rep["lid_valid"] and rep["lid_solids"] == 1 and rep["lid_case_overlap_mm3"] < 0.01
                 and rep["lid_keycap_overlap_mm3"] < 0.01 and rep["rest_case_overlap_mm3"] < 0.01
                 and all(f["fits_bed"] for f in fits.values()))
    out = App.newDocument(NAME)
    for k, shp in (("Case", case), ("Lid", lid_cf), ("LidRest", moved(rest, TO_CASE))):
        out.addObject("Part::Feature", k).Shape = shp
    out.recompute()
    out.saveAs(os.path.join(OUT, NAME + ".FCStd"))
    with open(os.path.join(OUT, NAME + ".json"), "w") as fh:
        json.dump(rep, fh, indent=2)
    App.closeDocument(out.Name)
    App.closeDocument(doc.Name)
    print("\nREPORT", json.dumps(rep), flush=True)
    return rep



main_thin()
