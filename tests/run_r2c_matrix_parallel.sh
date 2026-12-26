#!/usr/bin/env bash
# Phase 10B.12.1: run the 18-config candidate differential matrix in parallel.
# Each config gets its own Verilator build dir and per-config JSON; R2C_PAR sets parallelism.
set -uo pipefail
WS="${WORKSPACE_ROOT:-$HOME/workspace/open-vad-rtl}"
LOGD="$WS/log/phase-10b.12.1"
mkdir -p "$LOGD"
export LD_LIBRARY_PATH="$HOME/workspace/_openvad_mig/python312/lib"
export PYTHONUNBUFFERED=1
PAR="${R2C_PAR:-8}"
cd "$WS"
pids=()
i=0
for p in 2 3 4 5 6 7; do
  for tag in "p${p}_A_full" "p${p}_A_short" "p${p}_B_full"; do
    while [ "$(jobs -rp | wc -l)" -ge "$PAR" ]; do sleep 2; done
    ( R2C_ONLY="$tag" tools/venv/bin/python tests/run_r2c_top.py > "$LOGD/matrix-$tag.log" 2>&1 ) &
    i=$((i+1))
  done
done
wait
echo "matrix done: launched $i configs"
grep -h "failures=" "$LOGD"/matrix-*.log | sort
