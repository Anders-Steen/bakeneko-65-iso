#!/bin/sh
# Build lidblock (case + lid) from bakekeko65case.FCStd, run the checks, export STEP.
#   ./build.sh           CNC version  -> build/lidblock*
#   ./build.sh assembly  fit check with the keyboard PCB and the uDB C4 -> build/lidblock_assembly*
# Needs FreeCAD 1.1 (freecadcmd).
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
