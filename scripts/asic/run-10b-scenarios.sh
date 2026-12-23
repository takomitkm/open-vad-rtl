#!/usr/bin/env bash
# Phase 10B: sequential timing-scenario runs for baseline + advanced VAD (SKY130A/LibreLane).
set -uo pipefail
WS="${HOME}/workspace/open-vad-rtl"
LOGD="$WS/log/phase-10b"
mkdir -p "$LOGD"
. /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
LL="$HOME/workspace/_openvad_mig/librelane"

run_case() {
  local dir="$1" period="$2" label="$3"
  echo "=== $label period=$period ===" >> "$LOGD/scenario-exits.txt"
  ( cd "$dir" && nix-shell "$LL/shell.nix" --run \
    "librelane --log-level WARNING --condensed config.yaml --override-config CLOCK_PERIOD=$period" ) \
    > "$LOGD/${label}-${period}ns.log" 2>&1
  echo "${label}-${period}ns exit=$?" >> "$LOGD/scenario-exits.txt"
}

for p in 20 50 100 500 488; do
  run_case "$WS/asic/sky130/pcm_vad_ts" "$p" "baseline"
done
for p in 20 50 100 500 488; do
  run_case "$WS/asic/sky130/pcm_vad_adv" "$p" "advanced"
done
echo "ALL_SCENARIOS_DONE" >> "$LOGD/scenario-exits.txt"
