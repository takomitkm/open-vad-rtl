#!/usr/bin/env bash
# Phase 8 PDM frontend regression: lint, compile, synthesis, cocotb differential.
set -uo pipefail
if [ -n "${PROJECT_ROOT:-}" ]; then ROOT="$PROJECT_ROOT"; else
  d="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  while [ "$d" != "/" ] && [ ! -f "$d/README.md" ]; do d="$(dirname "$d")"; done
  ROOT="$d"
fi
WS="${WORKSPACE_ROOT:-$ROOT}"; LOGD="$WS/log"; RUNS="$WS/runs"
mkdir -p "$LOGD" "$RUNS/obj_dir"
rc=0
echo "== 1/4 Verilator lint (pdm_frontend)"
verilator --lint-only -Wall --top-module pdm_frontend "$WS/rtl/pdm_frontend.sv" > "$LOGD/pdm-lint.log" 2>&1
echo "   lint_exit=$? warnings/errors=$(grep -cE '%Warning|%Error' "$LOGD/pdm-lint.log")"
grep -qE '%Warning|%Error' "$LOGD/pdm-lint.log" && rc=1
echo "== 2/4 Icarus compile"
iverilog -g2012 -o "$RUNS/obj_dir/pdm_frontend.vvp" "$WS/rtl/pdm_frontend.sv" > "$LOGD/pdm-iverilog-compile.log" 2>&1
code=$?; echo "   compile_exit=$code"; [ "$code" -eq 0 ] || rc=1
echo "== 3/4 Yosys synthesis"
yosys -p "read_verilog -sv $WS/rtl/pdm_frontend.sv; synth -top pdm_frontend; stat" > "$LOGD/pdm-synth.log" 2>&1
echo "   synth_exit=$?"
grep -E "Number of cells|Number of memories" "$LOGD/pdm-synth.log" | tail -4
echo "   yosys_warnings=$(grep -ci warning "$LOGD/pdm-synth.log")"
echo "== 4/4 cocotb differential (RTL vs model/pdm_cic_model.py)"
"$WS/tools/venv/bin/python" "$WS/tests/run_pdm_cocotb.py" > "$LOGD/pdm-cocotb.log" 2>&1
code=$?; echo "   cocotb_exit=$code  $(grep -h 'pdm cocotb failures' "$LOGD/pdm-cocotb.log")"; [ "$code" -eq 0 ] || rc=1
echo "run-pdm-tests exit=$rc"
exit $rc
