#!/usr/bin/env bash
# Phase 10B.12.1 — LibreLane synth-only matrix for the C-pipeline candidate (same toolchain /
# library / clock as the 10B.11 baseline: LibreLane 3.0.19 nix-shell, sky130A sky130_fd_sc_hd,
# Yosys 0.62, CLOCK_PERIOD=125). Stops at Yosys.Synthesis (no P&R, no routed claims).
# Outputs: analysis/asic/phase-10b.12.1/synth-<tag>.json (extracted metrics) + per-tag log.
set -uo pipefail
WS="${WORKSPACE_ROOT:-$HOME/workspace/open-vad-rtl}"
C="$WS/asic/sky130/r2_vad_c"
OUT="$WS/analysis/asic/phase-10b.12.1"
LOGD="$WS/log/phase-10b.12.1"
mkdir -p "$OUT" "$LOGD"
. /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
LL="$HOME/workspace/_openvad_mig/librelane"
PAR="${R2C_SYNTH_PAR:-4}"

run_one() {
  local p=$1 sched=$2 form=$3 tag=$4
  cat > "$C/ov_${tag}.yaml" <<EOF
SYNTH_PARAMETERS:
  - P_CUT=${p}
  - SCHED=${sched}
  - FLOOR_FORM=${form}
EOF
  cd "$C" || return 1
  # --run-tag "$tag" => run dir runs/<tag> (unique per config; parallel safe)
  timeout 2400 nix-shell "$LL/shell.nix" --run \
      "librelane --log-level WARNING --condensed --run-tag ${tag} config.yaml ov_${tag}.yaml --to Yosys.Synthesis" \
      > "$LOGD/synth-${tag}.log" 2>&1
  rc=$?
  new="runs/${tag}"
  if [ $rc -ne 0 ] || [ ! -d "$new" ]; then
    echo "$tag FAILED rc=$rc new=$new" >> "$LOGD/synth-matrix-status.txt"
    return 1
  fi
  python3 - "$new" "$OUT/synth-${tag}.json" "$tag" "$p" "$sched" "$form" <<'PY'
import json, sys
run, outp, tag, p, sched, form = sys.argv[1:7]
d = json.load(open(f"{run}/06-yosys-synthesis/reports/stat.json"))
des = d["design"]
mods = d.get("modules", {})
bytype = des.get("num_cells_by_type", {})
seq = sum(v for k, v in bytype.items() if "df" in k.split("__")[-1][:4] or "df" in k)
out = {"tag": tag, "p": int(p), "sched": sched, "floor_form": form,
       "run": run.split("/")[-1],
       "num_cells": des["num_cells"], "area_um2": des["area"],
       "sequential_area_um2": des["sequential_area"],
       "num_cells_by_type": bytype,
       "modules": {k: v.get("num_cells") for k, v in mods.items()} if isinstance(mods, dict) else mods}
json.dump(out, open(outp, "w"), indent=2)
print("OK", tag, des["num_cells"], des["area"])
PY
  echo "$tag OK run=$new" >> "$LOGD/synth-matrix-status.txt"
}

if [ "$#" -gt 0 ]; then
  # args: triples "p sched form tag" (one config per arg group)
  run_one "$1" "$2" "$3" "$4"
  exit $?
fi

rm -f "$LOGD/synth-matrix-status.txt"
jobs=0
for p in 2 3 4 5 6 7; do
  for spec in "0 0 p${p}_A_full" "0 1 p${p}_A_short" "1 0 p${p}_B_full"; do
    set -- $spec
    sched=$1; form=$2; tag=$3
    while [ "$(jobs -rp | wc -l)" -ge "$PAR" ]; do sleep 3; done
    ( run_one "$p" "$sched" "$form" "$tag" ) &
  done
done
wait
echo "synth matrix done"
cat "$LOGD/synth-matrix-status.txt" 2>/dev/null
