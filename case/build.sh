#!/bin/sh
# Build lidblock (case + lid) from bakekeko65case.FCStd, run the checks, export STEP, render PNGs.
#   ./build.sh           CNC version  -> build/lidblock*
#   ./build.sh assembly  fit check with the keyboard PCB and the uDB C4 -> build/lidblock_assembly*
# Needs FreeCAD 1.1 (freecadcmd) and, for the renders, xvfb-run.
cd "$(dirname "$0")" || exit 1
if [ "$1" = "assembly" ]; then          # fit assembly with the keyboard PCB and the uDB (needs build/lidblock.FCStd)
  [ -f build/lidblock.FCStd ] || ./build.sh || exit 1
  rm -f build/lidblock_assembly.json      # a crashed run must not pass on an old report
  freecadcmd -c "exec(open('assembly.py').read())" 2>&1 | grep -E 'REPORT|Error|Traceback|File "' | sed 's/.*REPORT/REPORT/'
  grep -q '"ok": true' build/lidblock_assembly.json || { echo "ASSEMBLY CHECKS FAILED - see build/lidblock_assembly.json"; exit 1; }
  NAME=lidblock_assembly; ASSEMBLY=1
else
NAME=lidblock
rm -f "build/$NAME.json"                  # a crashed run must not pass on an old report
freecadcmd -c "exec(open('lidblock.py').read())" 2>&1 | grep -E 'REPORT|Error|Traceback|File "' | sed 's/.*REPORT/REPORT/' || exit 1
grep -q '"ok": true' "build/$NAME.json" || { echo "CHECKS FAILED - see build/$NAME.json"; exit 1; }
fi
command -v xvfb-run >/dev/null || { echo "xvfb-run not found: skipping renders"; exit 0; }
# Render in an isolated FreeCAD (own user home, no Wayland) so it never attaches to an open FreeCAD session.
FCHOME=$(mktemp -d)
render() {
  env -u WAYLAND_DISPLAY QT_QPA_PLATFORM=xcb FREECAD_USER_HOME="$FCHOME" FC_ISOLATED=1 \
    RENDER_IN="build/$NAME.FCStd" RENDER_OBJ="$1" RENDER_OUT="renders/planned/$2" RENDER_TITLE="$3" \
    timeout 300 xvfb-run -a -s "-screen 0 1920x1080x24" freecad render.py 2>&1 | grep -E 'RENDERED|Error|Traceback'
}
mkdir -p renders/planned
if [ -n "$ASSEMBLY" ]; then
  render Case,KeyboardPCB,uDB,Plate,Switches,Keycaps "${NAME}.png" "lidblock assembly: PCB, uDB, plate, switches, keycaps (see assembly.py KEYCAPS)"
  render Case_half,KeyboardPCB_half,uDB_half,Plate_half,Switches_half,Keycaps_half "${NAME}_section.png" "half section at x = 0 (through the USB-C)"
  render Case_half,Lid_half,KeyboardPCB_half,uDB_half,Plate_half,Switches_half,Keycaps_half "${NAME}_closed_section.png" "closed, half section at x = 0 (keycap clearance under the lid)"
  rm -rf "$FCHOME"; exit 0
fi
render Case         "${NAME}_case.png"   "$NAME - case"
render Case,Lid     "${NAME}_closed.png" "$NAME - closed"
render Case,LidRest "${NAME}_open.png"   "$NAME - open (lid as wrist rest)"
render Lid          "${NAME}_lid.png"    "$NAME - lid"
rm -rf "$FCHOME"
