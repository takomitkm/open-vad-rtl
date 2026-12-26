#!/usr/bin/env bash
# Phase 10B.11 — R2 SKY130A mapping scenarios.
# Runs the LibreLane flow once per clock period, sequentially, into asic/sky130/r2_vad/runs/.
# Records a period->RUN-dir map and per-run exit/wall time under log/phase-10b.11/ so the PPA
# extraction cannot mis-attribute a run to a period.
# Usage: scripts/asic/run-10b11-r2-scenarios.sh [period_ns ...]   (default: 20 50 100)
set -uo pipefail
WS="${HOME}/workspace/open-vad-rtl"
CFGDIR="$WS/asic/sky130/r2_vad"
LOGD="$WS/log/phase-10b.11"
mkdir -p "$LOGD" "$CFGDIR/runs"
. /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
LL="${HOME}/workspace/_openvad_mig/librelane"
if [ "$#" -gt 0 ]; then periods=("$@"); else periods=(20 50 100); fi
GNUTIME=0
if command -v /usr/bin/time >/dev/null 2>&1; then GNUTIME=1; fi
# append mode: scenario ledgers must survive re-invocations (11R added 125ns without
# losing the 20/50/100 forensics). Old truncated-on-start behavior archived once.
[ -f "$LOGD/scenario-map.txt.archived-init" ] || true
if [ -f "$LOGD/scenario-map.txt" ] && [ ! -f "$LOGD/.append-mode" ]; then
  cp "$LOGD/scenario-map.txt" "$LOGD/scenario-map.txt.archived-init"
  cp "$LOGD/scenario-exits.txt" "$LOGD/scenario-exits.txt.archived-init"
  touch "$LOGD/.append-mode"
fi
echo "git_head=$(git -C "$WS" rev-parse HEAD)" >> "$LOGD/scenario-exits.txt"
for p in "${periods[@]}"; do
  before=$(ls "$CFGDIR/runs" 2>/dev/null | grep -E '^RUN_' | sort || true)
  t0=$(date +%s)
  echo "=== r2 ${p}ns start $(date -u +%FT%TZ)" >> "$LOGD/scenario-exits.txt"
  if [ "$GNUTIME" -eq 1 ]; then
    ( cd "$CFGDIR" && nix-shell "$LL/shell.nix" --run \
      "/usr/bin/time -v librelane --log-level WARNING --condensed config.yaml --override-config CLOCK_PERIOD=${p}" ) \
      > "$LOGD/r2-${p}ns.log" 2>&1
  else
    ( cd "$CFGDIR" && nix-shell "$LL/shell.nix" --run \
      "librelane --log-level WARNING --condensed config.yaml --override-config CLOCK_PERIOD=${p}" ) \
      > "$LOGD/r2-${p}ns.log" 2>&1
  fi
  rc=$?
  t1=$(date +%s)
  after=$(ls "$CFGDIR/runs" 2>/dev/null | grep -E '^RUN_' | sort || true)
  new=$(comm -13 <(printf '%s\n' "$before") <(printf '%s\n' "$after") | tail -1)
  echo "${p}ns rc=${rc} wall_s=$((t1-t0)) run=${new:-UNKNOWN}" >> "$LOGD/scenario-exits.txt"
  if [ -n "${new:-}" ]; then printf '%s %s\n' "$p" "$new" >> "$LOGD/scenario-map.txt"; fi
done
echo "ALL_R2_SCENARIOS_DONE" >> "$LOGD/scenario-exits.txt"
