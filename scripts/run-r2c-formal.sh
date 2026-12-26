#!/usr/bin/env bash
# Phase 10B.12.1: bounded formal for the C-pipeline CANDIDATE (yosys + yosys-smtbmc + z3).
# Positive harness r2c_formal must PASS; negative control r2c_formal_bad must FAIL.
# Mirrors scripts/run-r2-formal.sh.
set -uo pipefail
if [ -n "${PROJECT_ROOT:-}" ]; then ROOT="$PROJECT_ROOT"; else
  d="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  while [ "$d" != "/" ] && [ ! -f "$d/README.md" ]; do d="$(dirname "$d")"; done
  ROOT="$d"
fi
WS="${WORKSPACE_ROOT:-$ROOT}"; RUNS="$WS/runs/formal"; LOGD="$WS/log/phase-10b.12.1"
mkdir -p "$RUNS" "$LOGD"
DEPTH="${R2C_FORMAL_DEPTH:-20}"
rc=0
for h in r2c_formal r2c_formal_bad; do
  echo "== $h (depth $DEPTH)"
  yosys -q -p "read_verilog -formal -sv $WS/formal/$h.sv $WS/rtl/r2_vad_c_pipeline.sv; prep -top $h; async2sync; chformal -lower; write_smt2 $RUNS/$h.smt2" \
      > "$LOGD/formal-$h-yosys.log" 2>&1
  ycode=$?
  echo "   yosys_exit=$ycode"
  [ "$ycode" -ne 0 ] && { tail -8 "$LOGD/formal-$h-yosys.log"; rc=1; continue; }
  python3 "$WS/scripts/timed_run.py" yosys-smtbmc -s z3 -t "$DEPTH" "$RUNS/$h.smt2" "$LOGD/formal-$h-smtbmc.log"
  code=$?
  echo "   smtbmc_exit=$code  $(tr '\r' '\n' < "$LOGD/formal-$h-smtbmc.log" | tail -1)"
  case "$h" in
    r2c_formal_bad) [ "$code" -ne 0 ] || { echo "   NEGATIVE CONTROL PASSED (proof flow blind!)"; rc=1; } ;;
    *)             [ "$code" -eq 0 ] || { echo "   CANDIDATE FORMAL FAILED"; rc=1; } ;;
  esac
done
echo "run-r2c-formal exit=$rc"
exit $rc
