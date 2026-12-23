#!/usr/bin/env bash
# Phase 10A validation: official LibreLane SKY130A smoke test + persistent spm example.
set -euo pipefail
WORKDIR="${HOME}/workspace/_openvad_mig"
LOGDIR="${HOME}/workspace/open-vad-rtl/log/phase-10a"
mkdir -p "$LOGDIR" "$WORKDIR/sky130-smoke"
. /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
cd "$WORKDIR/librelane"
echo "== official smoke test =="
nix-shell --run "librelane --log-level INFO --condensed --show-progress-bar --smoke-test" \
  > "$LOGDIR/sky130-smoke.log" 2>&1
echo "smoke_exit=$?"
echo "== persistent spm example =="
rm -rf "$WORKDIR/sky130-smoke/spm"
cp -r librelane/examples/spm "$WORKDIR/sky130-smoke/spm"
nix-shell --run "cd $WORKDIR/sky130-smoke/spm && librelane --log-level INFO --condensed --show-progress-bar config.yaml" \
  > "$LOGDIR/spm-run.log" 2>&1
echo "spm_exit=$?"
