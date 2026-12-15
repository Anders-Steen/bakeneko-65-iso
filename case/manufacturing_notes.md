# lidblock: manufacturing notes (for CNC quotes)

Parts: `build/lidblock_case.step` (case) and `build/lidblock_lid.step` (lid / wrist rest).
Dimensioned M2 tapping drawing: `build/m2_holes_for_cnc.pdf` (A4; plan, section, coordinates).
Optional, not for this order: `build/lidblock_cover.step` (clear cover, polycarbonate or acrylic).
Material: aluminium 6061 (assumed; the masses in `build/lidblock.json` use 2.70 g/cm³).

## Orientation of the STEP files
- `lidblock_case.step`: the case lies flat on its bottom face (z = 0). The keyboard cavity, the step and the back
  face are square to the cavity axis, which is tilted 6° about X (the cavity is the primary machining direction);
  the front and side walls are vertical.
- `lidblock_case_cavity.step`: the same case in the cavity-axis frame: the step top face is flat on z = 0, the
  cavity axis is +Z and the inner cavity/uDB walls run straight down. Use this STEP for the cavity, the uDB
  pocket and the M2 taps (the tapping drawing is in this frame); the outer walls and the bottom are tilted 6°.
- `lidblock_lid.step`: the lid lies on its flat underside (the seam plane, z = 0); its top slopes 3° to that plane.

## General
1. Unless otherwise specified, all sharp edges not indicated with a chamfer or radius shall be
   deburred to a maximum of C0.2 / R0.2 as a default requirement.
2. External edges are intentionally sharp. Do not add radii or chamfers beyond note 1.

## Threads
3. 4x M2x0.4-6H tapped holes in the uDB platforms: effective thread depth 2.8 mm, tap drill Ø1.6 x 3.8 mm
   full-diameter depth, 118° point (about 4.3 mm to the point). Depths are measured from the platform tops.
   This leaves 1.0 mm (0.5 x D) unthreaded at the bottom, per the JLC CNC threaded-hole guideline
   (M2x0.4 bottom hole 1.60 mm; effective thread <= 3 x D). The bottom is thin under these blind holes:
   about 2.0 mm under the two front holes and 3.4 mm under the two rear ones (measured from the modelled drill
   point to the bottom face). Please do not drill deeper than 3.8 mm full diameter / 4.3 mm to the point, so
   no mark shows on the bottom face.
   The pattern is 14.0 x 12.5 mm, centred on the case centreline.
   The four platform tops follow the cavity axis (square to it, i.e. tilted 6° to the table with the whole
   cavity), and they stand 0.5 mm above the pocket floor; the holes are drilled square to the cavity axis in the
   same setup as the pocket (no separate angled setup, no relief at the pocket mouth). The pocket floor is the
   master's: 25.7 mm below the top of the step, square to the cavity axis.

## Inside corners
4. Keyboard cavity, vertical inside corners (4x, cavity 305.75 × 96.2 mm): modelled **R1.5**, as the reference
   case the PCB was designed for. Do not increase it, and do not add reliefs or dogbones.
   Depth: about 19.2 mm from the top of the step to the cavity floor.
5. uDB pocket and cable gate: corners are modelled R1.0. The uDB pocket floor is about 25.7 mm below the top of the step.
6. Lid-to-case fit (rebate step): the step faces are square to the cavity axis (the cavity is the
   primary machining direction); the outer walls are vertical relative to the desk and lean 6° to that axis.
   The step is 2.0 mm high. The fit is modelled with R1.5 on the case step's outer corners and R1.62 on the
   lid skirt's inside corners, with 0.12 mm clearance per side. The step's outer top edge has a 0.3 x 45°
   lead-in. Keep these radii and the lead-in; they are part of the fit. Hold the step/skirt fit to ±0.03 mm.
7. Lid keycap pocket: inside corners modelled R2.0.
8. Front-wall tab (x 86.2–94.8, 19.05 mm from the inner front wall): full height, from the cavity floor up to the top face (flush with it),
   tip corners R1.5 and R1.5 fillets to the wall. It is machined from the top with the cavity (no undercut).
9. USB-C: a tapered funnel milled from the back face (15° per side, 13.5 × 8.0 mm with R2.5 corners where it meets the
   port window, growing towards the outside), centred on the 8.94 × 3.21 mm R1.5 port window. The window itself is only
   1.0 mm long (the wall that remains between the funnel and the cavity). The funnel's axis is **square to the back
   wall** (the cavity axis, so the plug goes in 6° above the table with the keyboard; restored 2026-12-04), which means
   it is machined in the same setup as the cavity and the window lip is 1.0 mm all round.

## Fit check
10. The lid must seat on the case's outer ledge by its own weight, with no binding. The fit is
    0.12 mm per side and 0.12 mm at the top of the step. The case ledge and the lid's underside are
    seat faces: hold them flat within 0.05 mm.

## Open points (to confirm before ordering)
- The keycap height above the master rim is assumed to be 16 mm (`KEY_CLEAR` in `lidblock.py`); the lid depends on it.
- General tolerances are not yet specified (ISO 2768-m is only a proposal).
- USB-C: with the 1.0 mm window, a plug's body stops about 1.25 mm in front of the receptacle face. Check with the
  cables you use (`FUNNEL_WALL` in `lidblock.py` sets the window length).
