#!/usr/bin/env bash
# Emit a machine-readable toolchain manifest. Usage: scripts/versions.sh [--out FILE]
#   EDA_BACKEND=apt (default) or oss-cad-suite
set -uo pipefail
if [ -n "${PROJECT_ROOT:-}" ]; then ROOT="$PROJECT_ROOT"; else
  d="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  while [ "$d" != "/" ] && [ ! -f "$d/README.md" ]; do d="$(dirname "$d")"; done
  ROOT="$d"
fi
WS="${WORKSPACE_ROOT:-$ROOT}"; SUITE="$WS/tools/oss-cad-suite"; VENV="$WS/tools/venv"
BACKEND="${EDA_BACKEND:-apt}"
OUT=""; [ "${1:-}" = "--out" ] && OUT="${2:?--out needs a path}"
emit(){ printf '%s\n' "$1"; [ -n "$OUT" ] && printf '%s\n' "$1" >> "$OUT"; }
verflag(){ case "$1" in iverilog) echo "-V";; *) echo "--version";; esac; }
emit "backend=$BACKEND"
emit "host_os=$(. /etc/os-release 2>/dev/null; echo "${PRETTY_NAME:-unknown}") $(uname -m)"
if [ "$BACKEND" = "apt" ]; then
  for p in verilator iverilog yosys yosys-abc z3; do
    emit "$p=$(dpkg-query -W -f='${Version}' "$p" 2>/dev/null || echo MISSING)"
  done
  for t in verilator iverilog yosys z3; do
    p="$(command -v "$t" 2>/dev/null || echo MISSING)"
    if [ "$p" = "MISSING" ]; then emit "${t}_version=MISSING"; else emit "${t}_version=$("$t" "$(verflag "$t")" 2>&1 | head -1)"; fi
  done
  emit "formal_engine=$(command -v yosys-smtbmc 2>/dev/null || echo MISSING)"
  emit "sby=$(command -v sby 2>/dev/null || echo NOT_INSTALLED)"
elif [ -f "$SUITE/environment" ]; then
  # shellcheck disable=SC1091
  source "$SUITE/environment"
  for t in verilator iverilog yosys sby z3; do
    p="$(command -v "$t" 2>/dev/null || echo MISSING)"
    if [ "$p" = "MISSING" ]; then emit "$t=MISSING"; else emit "$t=$("$t" "$(verflag "$t")" 2>&1 | head -1)"; fi
  done
else emit "suite_environment=MISSING"; fi
if [ -x "$VENV/bin/python" ]; then
  emit "python=$("$VENV/bin/python" -c 'import sys;print(sys.version.split()[0])')"
  emit "cocotb=$("$VENV/bin/python" -c 'import cocotb;print(cocotb.__version__)' 2>/dev/null || echo MISSING)"
  emit "pytest=$("$VENV/bin/python" -c 'import pytest;print(pytest.__version__)' 2>/dev/null || echo MISSING)"
fi
exit 0
