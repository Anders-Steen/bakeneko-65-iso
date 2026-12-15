"""A4 dimensioned drawing of the uDB C4 M2 holes for the CNC shop.

Reads build/m2_holes.json (written by order_check.py) and writes
build/m2_holes_for_cnc.svg / .pdf / .png.  No CAD or third-party Python packages;
rsvg-convert turns the SVG into PDF and a 300 dpi PNG.

Run:  python3 m2_drawing.py
"""
import json, os, subprocess, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
DATA = os.path.join(BUILD, "m2_holes.json")
SVG = os.path.join(BUILD, "m2_holes_for_cnc.svg")
PDF = os.path.join(BUILD, "m2_holes_for_cnc.pdf")
PNG = os.path.join(BUILD, "m2_holes_for_cnc.png")

d = json.load(open(DATA))
P = d["pocket"]
S = 4.0
# plan frame
PX, PB = 28.0, 116.0
sx = lambda x: PX + (x - P["x0"]) * S
sy = lambda y: PB - (y - P["y0"]) * S
# section frame
TX0, TY0 = 22.0, 150.0
Y_LO, Y_HI, Z_HI = 27.1, 52.1, -12.2
tx = lambda y: TX0 + (y - Y_LO) * S
tz = lambda z: TY0 + (Z_HI - z) * S
zb = lambda y: d["bottom_z"]["y0"] + (y - P["y0"]) * (d["bottom_z"]["y1"] - d["bottom_z"]["y0"]) / (P["y1"] - P["y0"])

out = []
def add(s): out.append(s)
def esc(s): return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
def line(x1, y1, x2, y2, w=0.25, col="#000", dash=None):
    add(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{col}" stroke-width="{w}"'
        + (f' stroke-dasharray="{dash}"' if dash else "") + '/>')
def rect(x0, y0, x1, y1, fill="none", stroke="#000", w=0.25, dash=None):
    add(f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{x1-x0:.2f}" height="{y1-y0:.2f}" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="{w}"' + (f' stroke-dasharray="{dash}"' if dash else "") + '/>')
def poly(pts, fill="none", stroke="#000", w=0.3, close=True):
    p = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
    tag = "polygon" if close else "polyline"
    add(f'<{tag} points="{p}" fill="{fill}" stroke="{stroke}" stroke-width="{w}" stroke-linejoin="round"/>')
def circle(x, y, r, fill="none", stroke="#000", w=0.3, dash=None):
    add(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{fill}" stroke="{stroke}" stroke-width="{w}"'
        + (f' stroke-dasharray="{dash}"' if dash else "") + '/>')
def text(x, y, s, size=2.6, anchor="start", angle=0, bold=False, bg=False):
    if bg:
        w = len(s) * size * 0.62 + 1.2
        x0 = x - (w if anchor == "end" else w / 2 if anchor == "middle" else 0)
        add(f'<rect x="{x0:.2f}" y="{y-size*0.95:.2f}" width="{w:.2f}" height="{size*1.35:.2f}" fill="white"/>')
    tr = f' transform="rotate({angle} {x:.2f} {y:.2f})"' if angle else ""
    fw = ' font-weight="bold"' if bold else ""
    add(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" text-anchor="{anchor}"{fw}{tr}>{esc(s)}</text>')
def arrow(x, y, dx, dy, size=2.1, half=0.65):
    bx, by = x - dx * size, y - dy * size
    px, py = -dy, dx
    poly([(x, y), (bx + px * half, by + py * half), (bx - px * half, by - py * half)], fill="#000", w=0.1)
def dim_h(x1, x2, y, label, y_from=None, size=2.5):
    if y_from is not None:
        line(x1, y_from, x1, y + 2.2, 0.18)
        line(x2, y_from, x2, y + 2.2, 0.18)
    line(x1, y, x2, y, 0.22)
    arrow(x1, y, -1, 0); arrow(x2, y, 1, 0)
    text((x1 + x2) / 2, y - 1.2, label, size, "middle", bg=True)
def dim_v(y1, y2, x, label, x_from=None, size=2.5):
    if x_from is not None:
        line(x_from, y1, x - 2.2, y1, 0.18)
        line(x_from, y2, x - 2.2, y2, 0.18)
    line(x, y1, x, y2, 0.22)
    arrow(x, y1, 0, -1); arrow(x, y2, 0, 1)
    text(x - 1.2, (y1 + y2) / 2, label, size, "middle", angle=-90, bg=True)
def rrect_path(x0, y0, x1, y1, r):
    return (f"M {x0+r:.2f} {y0:.2f} L {x1-r:.2f} {y0:.2f} A {r:.2f} {r:.2f} 0 0 1 {x1:.2f} {y0+r:.2f} "
            f"L {x1:.2f} {y1-r:.2f} A {r:.2f} {r:.2f} 0 0 1 {x1-r:.2f} {y1:.2f} "
            f"L {x0+r:.2f} {y1:.2f} A {r:.2f} {r:.2f} 0 0 1 {x0:.2f} {y1-r:.2f} "
            f"L {x0:.2f} {y0+r:.2f} A {r:.2f} {r:.2f} 0 0 1 {x0+r:.2f} {y0:.2f} Z")

add('<?xml version="1.0" encoding="UTF-8"?>')
add('<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297">')
add('<defs><pattern id="hatch" width="3.0" height="3.0" patternTransform="rotate(45)" patternUnits="userSpaceOnUse">'
    '<rect width="3.0" height="3.0" fill="#fafafa"/><line x1="0" y1="0" x2="0" y2="3.0" stroke="#666" stroke-width="0.18"/>'
    '</pattern></defs>')
add('<g font-family="DejaVu Sans, sans-serif" fill="#000">')
add('<rect width="210" height="297" fill="#fff"/>')
rect(10, 10, 200, 287, w=0.5)

# ------------------------------------------------------------------ title
text(14, 22, "lidblock case — uDB C4 mounting", 6.4, bold=True)
text(14, 27.5, "4 x M2 tapped holes for CNC  ·  dimensions in mm  ·  scale 4:1", 3.0)
text(14, 32.0, "Cavity-axis frame: step top at z = 0, holes vertical — use build/lidblock_case_cavity.step", 2.4)

# ------------------------------------------------------------------ PLAN
text(28, 40, "PLAN  (cavity-axis view)", 3.2, bold=True)
# pocket outline
add(f'<path d="{rrect_path(sx(P["x0"]), sy(P["y1"]), sx(P["x1"]), sy(P["y0"]), P["corner_r"]*S)}" '
    'fill="none" stroke="#000" stroke-width="0.5"/>')
# pads (rounded triangular corner gussets, actual outlines)
for outline in d["pad_outlines"]:
    poly([(sx(x), sy(y)) for x, y in outline], fill="#e2e2e2", stroke="#666", w=0.22)
# holes
for h in d["holes"]:
    circle(sx(h["x"]), sy(h["y"]), 0.8 * S, fill="#fff", w=0.45)
    line(sx(h["x"]) - 4.5, sy(h["y"]), sx(h["x"]) + 4.5, sy(h["y"]), 0.15, dash="1.6,0.5,0.3,0.5")
    line(sx(h["x"]), sy(h["y"]) - 4.5, sx(h["x"]), sy(h["y"]) + 4.5, 0.15, dash="1.6,0.5,0.3,0.5")
# centre lines
line(sx(0), 42, sx(0), 122, 0.18, dash="4,1.2,0.6,1.2")
line(23, sy((P["y0"] + P["y1"]) / 2), 106, sy((P["y0"] + P["y1"]) / 2), 0.18, dash="4,1.2,0.6,1.2")
# dimensions: chain under the pocket
yc = 126.0
dim_h(sx(P["x0"]), sx(-7.0), yc, "2.25", PB)
dim_h(sx(-7.0), sx(7.0), yc, "14.0", PB)
dim_h(sx(7.0), sx(P["x1"]), yc, "2.25", PB)
dim_h(sx(P["x0"]), sx(P["x1"]), 134.0, "18.5", PB)
# vertical chain on the right
xc = 108.0
dim_v(sy(P["y1"]), sy(45.85), xc, "2.25", sx(P["x1"]))
dim_v(sy(45.85), sy(33.35), xc, "12.5", sx(P["x1"]))
dim_v(sy(33.35), sy(P["y0"]), xc, "2.25", sx(P["x1"]))
dim_v(sy(P["y1"]), sy(P["y0"]), 116.0, "17.0", sx(P["x1"]))
# hole callout
hx, hy = sx(7.0), sy(45.85)
line(hx, hy, 106, 44, 0.2)
circle(hx, hy, 0.45, fill="#000", w=0.1)
text(107, 40.2, f'4x M2×0.4-6H, {d["drill"]["thread_depth"]:.1f} deep', 2.6)
text(107, 43.8, "Ø1.6 drill, 3.8 + 118° point", 2.6)
# section line A-A at x = +7 (the right-hand holes)
line(sx(7.0), 43, sx(7.0), 122, 0.3, dash="5,1.0,0.8,1.0")
arrow(sx(7.0), 43, -1, 0, 2.4); arrow(sx(7.0), 122, -1, 0, 2.4)
text(sx(7.0) + 1.6, 44.5, "A", 3.4, bold=True)
text(sx(7.0) + 1.6, 121.0, "A", 3.4, bold=True)

# ------------------------------------------------------------------ SECTION A-A
text(22, 144, "SECTION A-A  (through x = +7, view along −X)", 3.2, bold=True)
# material polygon (pad spans from the audit's section at x = +7)
f0, f1 = d["pad_section"][0]
r0, r1 = d["pad_section"][1]
top = [(Y_LO, -12.2), (f0, -12.2), (f0, d["pad_z"]),
       (f1, d["pad_z"]), (f1, P["floor_z"]), (r0, P["floor_z"]),
       (r0, d["pad_z"]), (r1, d["pad_z"]), (r1, -12.2), (Y_HI, -12.2)]
pts = [(tx(y), tz(z)) for y, z in top] + [(tx(Y_HI), tz(zb(Y_HI))), (tx(Y_LO), tz(zb(Y_LO)))]
poly(pts, fill="url(#hatch)", w=0.45)
# holes
for h in d["holes"]:
    if h["x"] < 0:
        continue
    y = h["y"]
    p = [(tx(y - 0.8), tz(d["pad_z"])), (tx(y + 0.8), tz(d["pad_z"])),
         (tx(y + 0.8), tz(d["pad_z"] - d["drill"]["full_depth"])),
         (tx(y), tz(d["pad_z"] - d["drill"]["point_depth"])),
         (tx(y - 0.8), tz(d["pad_z"] - d["drill"]["full_depth"]))]
    poly(p, fill="#fff", w=0.45)
    # thread depth
    line(tx(y - 0.8), tz(d["pad_z"] - d["drill"]["thread_depth"]),
         tx(y + 0.8), tz(d["pad_z"] - d["drill"]["thread_depth"]), 0.2, dash="1.2,0.6")
    text(tx(y + 0.95), tz(d["pad_z"] - d["drill"]["thread_depth"]) + 0.8,
         f'{d["drill"]["thread_depth"]:.1f}', 2.1, bg=True)
# drill depth dimensions
for h in d["holes"]:
    if h["x"] < 0:
        continue
    y = h["y"]
    dim_v(tz(d["pad_z"]), tz(d["pad_z"] - d["drill"]["full_depth"]), tx(y + 0.8) + 7, "3.8",
          tx(y + 0.8), 2.3)
# unthreaded length below the thread (JLC 0.5 x D rule), rear hole
y = 45.85
dim_v(tz(d["pad_z"] - d["drill"]["thread_depth"]), tz(d["pad_z"] - d["drill"]["full_depth"]),
      tx(y + 0.8) + 3.6, "1.0", None, 2.0)
# bottom thickness, measured normal to the slanted bottom
by0, by1 = tz(zb(Y_LO)), tz(zb(Y_HI))
for h in d["holes"]:
    if h["x"] < 0:
        continue
    y = h["y"]
    px, py = tx(y), tz(d["pad_z"] - d["drill"]["point_depth"])
    # bottom line in screen coords: (tx(Y_LO), by0) -> (tx(Y_HI), by1)
    ax, ay = tx(Y_LO), by0
    bx, by = tx(Y_HI), by1
    dx, dy = bx - ax, by - ay
    # normal pointing down
    nx, ny = dy, -dx
    ln = (nx * nx + ny * ny) ** 0.5
    nx, ny = nx / ln, ny / ln
    # intersect p + t n with a + u d
    det = nx * (-dy) - ny * (-dx)
    t = ((ax - px) * (-dy) - (ay - py) * (-dx)) / det
    qx, qy = px + t * nx, py + t * ny
    line(px, py, qx, qy, 0.22)
    arrow(px, py, nx, ny, 1.8, 0.55); arrow(qx, qy, -nx, -ny, 1.8, 0.55)
    midx, midy = (px + qx) / 2, (py + qy) / 2
    if h["bottom_under_point_mm"] < 2.3:
        line(midx, midy, midx - 10, midy - 1, 0.18)
        text(midx - 11, midy - 1.6, f'{h["bottom_under_point_mm"]:.2f} min', 2.3, "end")
    else:
        text(midx + 1.4, midy + 0.8, f'{h["bottom_under_point_mm"]:.2f}', 2.3)

# angle reference at the front bottom
line(tx(Y_LO), by0, tx(Y_LO) + 12, by0, 0.2, dash="2,1")
add(f'<path d="M {tx(Y_LO)+9:.2f} {by0:.2f} A 9 9 0 0 1 '
    f'{tx(Y_LO)+9*0.9945:.2f} {by0+9*0.1045:.2f}" fill="none" stroke="#000" stroke-width="0.25"/>')
text(tx(Y_LO) + 10.2, by0 - 1.2, "6°", 2.4)

# labels
text(22, 214, "FRONT (−Y)", 2.6)
text(122, 214, "REAR / USB (+Y)", 2.6, "end")
text(tx((P["y0"] + P["y1"]) / 2), 221, "cavity-axis section: the case bottom is 6° to the desk", 2.4, "middle")
# floor/pad leaders
line(tx(39.6), tz(P["floor_z"]), tx(39.6) - 6, tz(P["floor_z"]) - 10, 0.18)
text(tx(39.6) - 7, tz(P["floor_z"]) - 10.8, "pocket floor", 2.2, "end", bg=True)
line(tx(45.0), tz(d["pad_z"]), tx(45.0) + 7, tz(d["pad_z"]) - 9, 0.18)
text(tx(45.0) + 8, tz(d["pad_z"]) - 9.8, "platform top", 2.2, bg=True)

# ------------------------------------------------------------------ coordinate table
text(128, 150, "HOLE COORDINATES", 3.0, bold=True)
cols = [128, 140, 153, 167, 183]
heads = ["HOLE", "X*", "Y*", "X case", "Y case"]
rows = [("LF", "2.25", "2.25", "−7.00", "33.35"),
        ("RF", "16.25", "2.25", "7.00", "33.35"),
        ("LR", "2.25", "14.75", "−7.00", "45.85"),
        ("RR", "16.25", "14.75", "7.00", "45.85")]
for c, htxt in zip(cols, heads):
    text(c, 155, htxt, 2.25, bold=True)
line(128, 156.2, 198, 156.2, 0.25)
for i, row in enumerate(rows):
    yy = 160.5 + i * 4.6
    for c, val in zip(cols, row):
        text(c, yy, val, 2.35)
    line(128, yy + 1.6, 198, yy + 1.6, 0.12, "#999")
text(128, 181.5, "* from pocket left wall and front wall", 2.1)

# ------------------------------------------------------------------ notes
text(128, 190, "NOTES", 3.0, bold=True)
notes = [
    "1  4x M2×0.4-6H, thread depth 2.8 from",
    "   the platform tops; 1.0 mm (0.5×D)",
    "   unthreaded at the bottom (JLC rule).",
    "2  Tap drill Ø1.6, full-diameter depth",
    "   3.8, 118° point (4.3 max to point).",
    "   Do not drill deeper; min bottom 2.05.",
    "3  Holes normal to the pad tops (cavity",
    "   axis), same setup as the uDB pocket;",
    "   no separate angled setup.",
    "4  Pattern 14.0 × 12.5, 2.25 from each",
    "   pocket wall, centred on the case",
    "   centreline; 4 corner pads, 5.85 mm",
    "   legs, 0.5 above the pocket floor.",
    "5  M2 regular heads only, Ø ≤ 4.0, no",
    "   countersink. Use conductive stainless.",
    "6  Deburr; do not break through.",
]
for i, s in enumerate(notes):
    text(128, 196 + i * 3.55, s, 2.35)

# ------------------------------------------------------------------ title block
rect(10, 257, 200, 287, w=0.5)
line(120, 257, 120, 287, 0.4); line(150, 257, 150, 287, 0.4); line(175, 257, 175, 287, 0.4)
line(120, 274, 200, 274, 0.4)
text(14, 266, "lidblock case — uDB C4 mounting holes", 4.6, bold=True)
text(14, 272, "M2 tapped holes for the CNC service", 3.0)
text(14, 282, "Dimensions in mm.  Do not scale.", 2.4)
text(123, 263, "PART", 2.0); text(123, 268, "lidblock_case_cavity", 2.4)
text(153, 263, "MATERIAL", 2.0); text(153, 268, "Al 6061-T6", 2.7)
text(178, 263, "SCALE", 2.0); text(178, 268, "4:1", 2.7)
text(123, 279, "SHEET", 2.0); text(123, 284.5, "1 / 1", 2.7)
text(153, 279, "DATE", 2.0); text(153, 284.5, datetime.date.today().isoformat(), 2.7)
text(178, 279, "UNITS", 2.0); text(178, 284.5, "mm", 2.7)
text(14, 291, "Source: case/order_check.py  ·  uDB C4 model  ·  USB-IF  ·  JLC CNC threaded-hole guideline", 2.0)
add('</g></svg>')

open(SVG, "w").write("\n".join(out))
subprocess.run(["rsvg-convert", "-f", "pdf", "-o", PDF, SVG], check=True)
subprocess.run(["rsvg-convert", "-f", "png", "-d", "300", "-p", "300", "-o", PNG, SVG], check=True)
print("WROTE", SVG)
print("WROTE", PDF)
print("WROTE", PNG)
