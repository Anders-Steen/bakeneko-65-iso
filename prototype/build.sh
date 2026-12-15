#!/bin/sh
# Build the thin FDM print prototype (uses ../case/lidblock.py).
cd "$(dirname "$0")" || exit 1
rm -f build/lidblock_thin.json                # a crashed run must not pass on an old report
freecadcmd -c "exec(open('lidblock_thin.py').read())" 2>&1 | grep -E 'REPORT|Error|Traceback|File "' | sed 's/.*REPORT/REPORT/' || exit 1
grep -q '"ok": true' build/lidblock_thin.json || { echo "CHECKS FAILED - see build/lidblock_thin.json"; exit 1; }
