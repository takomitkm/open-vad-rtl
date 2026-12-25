#!/usr/bin/env bash
# Phase 10B.4R §4 — run the GT/integrity audit on the four rebuilt v3 corpora.
set -uo pipefail
cd "$(dirname "$0")/../.."
export LD_LIBRARY_PATH=/home/takomi/workspace/_openvad_mig/python312/lib
DS="$HOME/workspace/_openvad_mig/datasets"
OUT=analysis/benchmark/results-10b4r
mkdir -p "$OUT"
LOG="$OUT/audits.log"
: > "$LOG"
rc=0
for c in prepared-v3 prepared-v3-dev prepared-v3-heldout-v1 prepared-v3-heldout-v2; do
  echo "==== $c" >> "$LOG"
  tools/venv/bin/python analysis/datasets/audit_v3_corpora.py "$DS/$c" --out "$OUT/audit-$c.json" >> "$LOG" 2>&1 || rc=1
done
echo "AUDITS_DONE rc=$rc" >> "$LOG"
echo "AUDITS_DONE rc=$rc"
exit $rc
