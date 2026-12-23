#!/usr/bin/env bash
# Verify the front-end toolchain for the selected backend.
#   EDA_BACKEND=apt (default)  -> Ubuntu native packages, no environment script needed
#   EDA_BACKEND=oss-cad-suite  -> pinned suite under tools/oss-cad-suite (optional future backend)
set -uo pipefail
if [ -n "${PROJECT_ROOT:-}" ]; then ROOT="$PROJECT_ROOT"; else
  d="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  while [ "$d" != "/" ] && [ ! -f "$d/README.md" ]; do d="$(dirname "$d")"; done
  ROOT="$d"
fi
WS="${WORKSPACE_ROOT:-$ROOT}"
SUITE="$WS/tools/oss-cad-suite"; VENV="$WS/tools/venv"
BACKEND="${EDA_BACKEND:-apt}"
rc=0

case "$BACKEND" in
  apt)
    echo "backend=apt (Ubuntu packages; no environment script required)"
    req="verilator iverilog vvp yosys yosys-abc yosys-smtbmc z3"
    for t in $req; do
      p="$(command -v "$t" 2>/dev/null || true)"
      if [ -z "$p" ]; then echo "FAIL $t MISSING"; rc=1
      elif case "$p" in "$SUITE"/*) false;; *) true;; esac; then echo "OK   $t $p"
      else echo "FAIL $t resolves inside the OSS CAD Suite: $p (backends mixed)"; rc=1; fi
    done
    ;;
  oss-cad-suite)
    if [ ! -f "$SUITE/environment" ]; then echo "FAIL: OSS CAD Suite backend selected but $SUITE/environment is absent"; exit 2; fi
    # shellcheck disable=SC1091
    source "$SUITE/environment"
    for t in verilator iverilog yosys sby z3; do
      p="$(command -v "$t" 2>/dev/null || true)"
      if [ -z "$p" ]; then echo "FAIL $t MISSING"; rc=1
      elif case "$p" in "$SUITE"/*) true;; *) false;; esac; then echo "OK   $t $p"
      else echo "FAIL $t resolved outside the suite: $p"; rc=1; fi
    done
    ;;
  *) echo "FAIL: unknown EDA_BACKEND=$BACKEND (use apt or oss-cad-suite)"; exit 2;;
esac

if [ -x "$VENV/bin/python" ]; then
  "$VENV/bin/python" -c "import cocotb,sys; print('OK   cocotb',cocotb.__version__,'python',sys.version.split()[0])" || { echo "FAIL cocotb import"; rc=1; }
else echo "FAIL venv missing at $VENV"; rc=1; fi
echo "backend=$BACKEND exit=$rc"; exit $rc
