#!/usr/bin/env bash
# Phase 7 advanced PCM VAD regression: lint, synthesis stats, cocotb differential tests.
set -uo pipefail
if [ -n "${PROJECT_ROOT:-}" ]; then ROOT="$PROJECT_ROOT"; else
  d="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  while [ "$d" != "/" ] && [ ! -f "$d/README.md" ]; do d="$(dirname "$d")"; done
  ROOT="$d"
fi
WS="${WORKSPACE_ROOT:-$ROOT}"; LOGD="$WS/log"; RUNS="$WS/runs"
mkdir -p "$LOGD" "$RUNS/obj_dir" "$RUNS/synth"
rc=0

echo "== 1/4 Verilator lint (pcm_vad_adv)"
verilator --lint-only -Wall --top-module pcm_vad_adv "$WS/rtl/pcm_vad_adv.sv" > "$LOGD/adv-lint.log" 2>&1
echo "   lint_exit=$? warnings/errors=$(grep -cE '%Warning|%Error' "$LOGD/adv-lint.log")"
grep -qE '%Warning|%Error' "$LOGD/adv-lint.log" && rc=1

echo "== 2/4 Icarus compile"
iverilog -g2012 -o "$RUNS/obj_dir/pcm_vad_adv.vvp" "$WS/rtl/pcm_vad_adv.sv" > "$LOGD/adv-iverilog-compile.log" 2>&1
code=$?
echo "   compile_exit=$code"
[ "$code" -eq 0 ] || rc=1

echo "== 3/4 Yosys synthesis"
yosys -p "read_verilog -sv $WS/rtl/pcm_vad_adv.sv; synth -top pcm_vad_adv; stat" > "$LOGD/adv-synth.log" 2>&1
echo "   synth_exit=$?"
grep -E "Number of cells|Number of memories" "$LOGD/adv-synth.log" | tail -4
echo "   yosys_warnings=$(grep -ci warning "$LOGD/adv-synth.log")"

echo "== 4/4 cocotb differential (RTL vs model/candidate_vad.py)"
"$WS/tools/venv/bin/python" "$WS/tests/run_adv_cocotb.py" > "$LOGD/adv-cocotb.log" 2>&1
code=$?
echo "   cocotb_exit=$code  $(grep -h 'adv cocotb failures' "$LOGD/adv-cocotb.log")"
[ "$code" -eq 0 ] || rc=1

echo "run-adv-tests exit=$rc"
exit $rc
