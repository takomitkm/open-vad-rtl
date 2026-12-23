#!/usr/bin/env bash
# Phase 10A reproducible setup: Nix + LibreLane 3.0.19 + SKY130A (WSL2).
# Run as root for the Nix installation step (system-wide /nix), then as the normal user.
set -euo pipefail

LIBRELANE_REPO="https://github.com/librelane/librelane.git"
LIBRELANE_COMMIT="2ff4595bd57f4135ae3065e9e1618f717a1894b5"
LIBRELANE_VERSION="3.0.19"
WORKDIR="${HOME}/workspace/_openvad_mig"
NIX_INSTALLER="https://artifacts.nixos.org/nix-installer"

if [ ! -x /nix/var/nix/profiles/default/bin/nix ]; then
  echo "Installing Nix via official nix-installer..."
  curl --proto '=https' --tlsv1.2 -fsSL "$NIX_INSTALLER" | sh -s -- install --no-confirm --extra-conf "extra-substituters = https://nix-cache.fossi-foundation.org
extra-trusted-public-keys = nix-cache.fossi-foundation.org:3+K59iFwXqKsL7BNu6Guy0v+uTlwsxYQxjspXzqLYQs=
extra-experimental-features = nix-command flakes"
fi

. /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
mkdir -p "$WORKDIR"
if [ ! -d "$WORKDIR/librelane/.git" ]; then
  git clone "$LIBRELANE_REPO" "$WORKDIR/librelane"
fi
cd "$WORKDIR/librelane"
git fetch --depth 1 origin "$LIBRELANE_COMMIT" || true
git checkout "$LIBRELANE_COMMIT"
echo "LibreLane commit: $(git rev-parse HEAD)"
echo "Entering nix-shell to verify:"
nix-shell --run "librelane --version"
echo "SKY130 PDK is managed by LibreLane/ciel under ~/.ciel (revision from librelane/pdk_hashes.yaml)."
