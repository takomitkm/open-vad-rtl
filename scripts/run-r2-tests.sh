#!/usr/bin/env bash
# Phase 10B.10 R2 regression: lint, Icarus compile, r2_thrs unit vectors,
# cocotb frame-level differential (synthetic+sample), top-level throughput stream,
# xprop, formal (positive passes / negative control fails), synthesis stats.
# Full-919 sweeps (R2_REAL=full / R2_TOP=full) and recheck_r2_metrics.py run out-of-band (nightly).
set -uo pipefail
if [ -n "${PROJECT_ROOT:-}" ]; then ROOT="$PROJECT_ROOT"; else
  d="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  while [ "$d" != "/" ] && [ ! -f "$d/README.md" ]; do d="$(dirname "$d")"; done
  ROOT="$d"
fi
WS="${WORKSPACE_ROOT:-$ROOT}"; LOGD="$WS/log/phase-10b.10"; RUNS="$WS/runs"
mkdir -p "$LOGD" "$RUNS/sim_build"
rc=0

echo "== 1/8 Verilator lint (r2_vad)"
verilator --lint-only -Wall --top-module r2_vad "$WS/rtl/r2_vad.sv" > "$LOGD/r2-lint.log" 2>&1
echo "   lint_exit=$? warnings/errors=$(grep -cE '%Warning|%Error' "$LOGD/r2-lint.log")"
grep -qE '%Warning|%Error' "$LOGD/r2-lint.log" && rc=1

echo "== 2/8 Icarus compile"
iverilog -g2012 -s r2_vad -o "$RUNS/r2_vad.vvp" "$WS/rtl/r2_vad.sv" > "$LOGD/r2-iverilog.log" 2>&1
code=$?; echo "   compile_exit=$code"; [ $code -ne 0 ] && rc=1

echo "== 3/8 r2_thrs unit vectors (clamp/boundary table + dense sweep)"
"$WS/tools/venv/bin/python" "$WS/tests/run_r2_thrs_unit.py" > "$LOGD/r2-thrs-unit.log" 2>&1
code=$?; echo "   thrs_exit=$code  $(grep -h 'thrs-unit failures' "$LOGD/r2-thrs-unit.log")"
[ $code -ne 0 ] && rc=1

echo "== 4/8 cocotb frame-level differential (synthetic + sample recordings)"
R2_BUILD_TAG="${R2_BUILD_TAG:-regress}" \
  "$WS/tools/venv/bin/python" "$WS/tests/run_r2_cocotb.py" > "$LOGD/r2-cocotb.log" 2>&1
code=$?; echo "   cocotb_exit=$code  $(grep -h 'cocotb failures' "$LOGD/r2-cocotb.log")"
[ $code -ne 0 ] && rc=1

echo "== 5/8 cocotb TOP-LEVEL continuous stream (throughput + real sample)"
R2_TOP="${R2_TOP:-sample}" R2_MAXF="${R2_MAXF:-300}" R2_BUILD_TAG="${R2_BUILD_TAG:-regress}" \
  "$WS/tools/venv/bin/python" "$WS/tests/run_r2_top.py" > "$LOGD/r2-top.log" 2>&1
code=$?; echo "   top_exit=$code  $(grep -h 'top cocotb failures' "$LOGD/r2-top.log")"
[ $code -ne 0 ] && rc=1
grep -h "peak max_busy" "$LOGD/r2-top.log" | tail -1

echo "== 6/8 xprop checks (reset-X, invalid-X gaps, warm-up recovery, illegal-state)"
"$WS/tools/venv/bin/python" "$WS/scripts/check-r2-xprop.py" > "$LOGD/r2-xprop.log" 2>&1
code=$?; echo "   xprop_exit=$code  $(grep -h 'R2XPROP_RESULT' "$LOGD/r2-xprop.log")"
[ $code -ne 0 ] && rc=1

echo "== 7/8 bounded formal (P1-P8 + throughput; negative control must fail)"
bash "$WS/scripts/run-r2-formal.sh" > "$LOGD/r2-formal.log" 2>&1
code=$?; echo "   formal_exit=$code  $(grep -h 'run-r2-formal exit' "$LOGD/r2-formal.log")"
[ $code -ne 0 ] && rc=1

echo "== 8/8 Yosys synthesis stats"
yosys -p "read_verilog -sv $WS/rtl/r2_vad.sv; hierarchy -top r2_vad; synth -top r2_vad; stat; ltp -noff" \
      > "$LOGD/r2-synth.log" 2>&1
echo "   synth_exit=$?"
grep -E "Number of cells:" "$LOGD/r2-synth.log" | tail -1
grep -E "Longest topological path in .*(r2_tracker|r2_energy|r2_fsm|r2_vad)" "$LOGD/r2-synth.log"
echo "   yosys_warnings=$(grep -ci warning "$LOGD/r2-synth.log")"

echo "run-r2-tests exit=$rc"
exit $rc
