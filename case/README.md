# lidblock

CNC-machined aluminium case for the bakeneko65 keyboard. Closed, the case and lid form one solid,
flat-topped block with a diagonal seam at the typing angle. Open, the lid is turned 180° and placed
in front of the keyboard as a 3° wrist rest. Its high edge never rises above the keyboard's front edge.

| Closed | Open |
|---|---|
| ![closed](renders/planned/lidblock_closed.png) | ![open](renders/planned/lidblock_open.png) |

## Files
- `bakekeko65case.FCStd`: the master model (PCB cavity; 6 studs centred on the PCB's edge notches, with
  the PCB top flush with the stud tops for the o-ring mount; a full-height front-wall tab (floor to rim), which the PCB's and plate's front slots pass; the
  uDB C4 pocket with 4 platforms and M2 tapped holes; the cable gate; the USB-C opening). All inside geometry comes from here.
- `lidblock.py`: generates the exterior, the lid and the optional clear cover from the master,
  checks them and exports FCStd/STEP. Design parameters are at the top of the file.
- `assembly.py`: fit check of the full build: keyboard PCB, uDB C4, plate, 68 Cherry MX switches and Cherry profile
  keycaps (ISO layout detected from the plate). It checks overlaps, clearances, stud/notch fit, hole and USB alignment,
  plate/PCB insertion past the tab, and keycap clearance to the walls and under the lid.
  Output: `build/lidblock_assembly.*`, `renders/planned/lidblock_assembly*.png` (full, half section, closed half section).
- `render.py`, `build.sh`: build and render in one step.
- `manufacturing_notes.md`: notes for the CNC quote (edge breaks, threads, inside corners, fit).
- `renders/planned/`: renders of the current design (the build writes its case, lid, closed/open and assembly renders here);
  `renders/experimental/`: earlier iterations and trials (see `renders/INDEX.md`).
- `build/`: generated output (`lidblock.FCStd`, `lidblock_{case,lid,cover}.step`, `lidblock.json`).

## Build
Requires FreeCAD 1.1 (`freecadcmd`); the renders also need `xvfb-run`.

    ./build.sh          # CNC version -> build/lidblock*, renders/planned/lidblock_*.png
    ./build.sh assembly # fit assembly with the keyboard PCB and the uDB C4

The build stops unless every check passes (`"ok": true` in `build/lidblock.json`):
- the cavity matches the master exactly, apart from the R1.5 CNC fillets in its 4 vertical corners;
- every wall keeps at least 3 mm of the master's material, and the bottom keeps at least 2 mm under every pocket
  below the floor (the M2 blind holes are the thinnest spot);
- the case and the lid are single valid solids that do not overlap, and the lid clears the keycaps;
- the open wrist rest's high edge is flush with the keyboard's front edge (no step; the wall height is solved for it).

The renders run FreeCAD's GUI invisibly under Xvfb with a temporary user profile, so they never
attach to a FreeCAD window you have open.

## Key dimensions (from `build/lidblock.json`)
- Closed block: 333.8 × 124.0 × 49.2 mm. Case 1.59 kg and lid 1.03 kg in 6061.
- Walls 14 mm; the rim is raised 4.5 mm, with a 1.5 mm rebate step on a 2 mm ledge.
- Open rest: 21.1 → 14.7 mm (3°); the keyboard's front edge is at 21.4 mm.

## Third-party models in `parts/`
- `SW_Cherry_MX_Plate.stp`: from [kiswitch/keyswitch-kicad-library](https://github.com/kiswitch/keyswitch-kicad-library), CC-BY-SA 4.0.
- `keycaps/cherry_*.stl`: from [ConstantinoSchillebeeckx/cherry-mx-keycaps](https://github.com/ConstantinoSchillebeeckx/cherry-mx-keycaps), MIT (`keycaps/LICENSE`).
  That set has no ISO Enter, so `assembly.py` generates a one-piece L-shaped Enter (flat top, same height and gaps).
- `keyboard-layout_bakenko_ISO.json`: the Norwegian ISO layout (keyboard-layout-editor). `assembly.py` turns its legends into
  thin text solids (DejaVu Sans) lying on each keycap's top surface (object `Legends`).
- `bakenko_65_iso.step`, `plate_iso.step`: the keyboard PCB and plate. `uDB-C4-implementation-example.step`: the uDB C4 reference.

## Assumptions to confirm
- `KEY_CLEAR = 16` mm: keycap height above the master rim. The lid pocket depth and block height follow from it.
- General tolerances: not yet specified.
