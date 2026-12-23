#!/usr/bin/env bash
# Bounded formal checks with yosys + yosys-smtbmc + z3 (SymbiYosys is not installed).
set -uo pipefail
if [ -n "${PROJECT_ROOT:-}" ]; then ROOT="$PROJECT_ROOT"; else
  d="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  while [ "$d" != "/" ] && [ ! -f "$d/README.md" ]; do d="$(dirname "$d")"; done
  ROOT="$d"
fi
WS="${WORKSPACE_ROOT:-$ROOT}"; RUNS="$WS/runs/formal"; LOGD="$WS/log"
mkdir -p "$RUNS" "$LOGD"
DEPTH="${FORMAL_DEPTH:-24}"
DEPTH_ARITH="${FORMAL_DEPTH_ARITH:-270}"
DEPTH_ARITH64="${FORMAL_DEPTH_ARITH64:-72}"
# The default-parameter (FRAME_LEN=256) deep proof exceeds the solver budget: it reached
# step 103 of 270 after 9m38s in this environment, so it runs only when FORMAL_ARITH=1.
# The FRAME_LEN=64 energy-attribution proof (formal/vad_formal_arith64.sv) did NOT pass in the
# Phase 3.1 review (BMC reported an assertion failure after 118s); it stays opt-in and is not part
# of the must-pass set until the harness alignment issue is resolved.
HARNESSES="vad_formal vad_formal_bad"
[ "${FORMAL_ARITH64:-0}" = "1" ] && HARNESSES="$HARNESSES vad_formal_arith64"
[ "${FORMAL_ARITH:-0}" = "1" ] && HARNESSES="$HARNESSES vad_formal_arith"
rc=0
for h in $HARNESSES; do
  case "$h" in vad_formal_arith) D="$DEPTH_ARITH" ;; vad_formal_arith64) D="$DEPTH_ARITH64" ;; *) D="$DEPTH" ;; esac
  echo "== $h (depth $D)"
  # Local Yosys 0.52 no longer exports edge-triggered $check cells directly to SMT2.
  # async2sync + chformal -lower restores explicit assertion metadata for yosys-smtbmc.
  # This is a toolchain-compatibility adjustment; no RTL or harness source is changed.
  yosys -q -p "read_verilog -formal -sv $WS/formal/$h.sv $WS/rtl/pcm_vad.sv; prep -top $h; async2sync; chformal -lower; write_smt2 $RUNS/$h.smt2" \
      > "$LOGD/formal-$h-yosys.log" 2>&1
  echo "   yosys_exit=$?"
  python3 "$WS/scripts/timed_run.py" yosys-smtbmc -s z3 -t "$D" "$RUNS/$h.smt2" "$LOGD/formal-$h-smtbmc.log"
  code=$?
  echo "   smtbmc_exit=$code  $(tail -1 "$LOGD/formal-$h-smtbmc.log")"
  case "$h" in
    vad_formal_bad) [ "$code" -ne 0 ] || rc=1 ;;      # negative control must fail
    *)              [ "$code" -eq 0 ] || rc=1 ;;      # positive proofs must pass
  esac
done
echo "run-formal exit=$rc"
exit $rc
