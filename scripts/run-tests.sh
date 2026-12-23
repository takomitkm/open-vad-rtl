#!/usr/bin/env bash
# Reproducible test entry point: lint, Icarus simulation, cocotb suite, synthesis.
set -uo pipefail
if [ -n "${PROJECT_ROOT:-}" ]; then ROOT="$PROJECT_ROOT"; else
  d="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  while [ "$d" != "/" ] && [ ! -f "$d/README.md" ]; do d="$(dirname "$d")"; done
  ROOT="$d"
fi
WS="${WORKSPACE_ROOT:-$ROOT}"; LOGD="$WS/log"; RUNS="$WS/runs"
mkdir -p "$LOGD" "$RUNS/obj_dir" "$RUNS/synth"
rc=0

echo "== 1/4 Verilator lint"
verilator --lint-only -Wall --top-module pcm_vad "$WS/rtl/pcm_vad.sv" > "$LOGD/lint.log" 2>&1
echo "   lint_exit=$?  warnings/errors=$(grep -cE '%Warning|%Error' "$LOGD/lint.log")"
grep -E '%Warning|%Error' "$LOGD/lint.log" | head -5

echo "== 2/4 Icarus Verilog simulation"
iverilog -g2012 -o "$RUNS/obj_dir/pcm_vad_tb.vvp" "$WS/tb/pcm_vad_tb.sv" "$WS/rtl/pcm_vad.sv" > "$LOGD/iverilog.log" 2>&1
echo "   compile_exit=$?"
vvp "$RUNS/obj_dir/pcm_vad_tb.vvp" >> "$LOGD/iverilog.log" 2>&1
echo "   run_exit=$?  $(grep -h TB_RESULT "$LOGD/iverilog.log")"
grep -q "TB_RESULT=PASS" "$LOGD/iverilog.log" || rc=1

echo "== 3/4 cocotb suite"
"$WS/tools/venv/bin/python" "$WS/tests/run_cocotb.py" > "$LOGD/cocotb.log" 2>&1
code=$?
echo "   cocotb_exit=$code  $(grep -h 'cocotb summary' "$LOGD/cocotb.log")"
[ "$code" -eq 0 ] || rc=1

echo "== 4/4 Yosys synthesis"
yosys -p "read_verilog -sv $WS/rtl/pcm_vad.sv; synth -top pcm_vad; stat" > "$LOGD/synth.log" 2>&1
echo "   synth_exit=$?"
grep -E "Number of cells|Number of wires|Number of memories|\\\$_(DFF|SDFF|AND|XOR|NOT|MUX|ADD)" "$LOGD/synth.log" | tail -12
grep -ci "warning" "$LOGD/synth.log" | sed 's/^/   yosys_warnings=/'

echo "run-tests exit=$rc"
exit $rc
