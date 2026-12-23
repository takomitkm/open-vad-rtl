#!/usr/bin/env bash
set -uo pipefail
WS="${HOME}/workspace/open-vad-rtl"
LOGD="$WS/log/phase-10b"
. /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
LL="$HOME/workspace/_openvad_mig/librelane"
for p in 20 50 100 500 488; do
  echo "=== advanced period=$p ===" >> "$LOGD/scenario-exits-adv.txt"
  ( cd "$WS/asic/sky130/pcm_vad_adv" && nix-shell "$LL/shell.nix" --run \
    "librelane --log-level WARNING --condensed config.yaml --override-config CLOCK_PERIOD=$p" ) \
    > "$LOGD/advanced-${p}ns.log" 2>&1
  echo "advanced-${p}ns exit=$?" >> "$LOGD/scenario-exits-adv.txt"
done
echo "ADVANCED_DONE" >> "$LOGD/scenario-exits-adv.txt"
