#!/usr/bin/env bash
# Open VAD RTL - Phase 2A front-end bootstrap using Ubuntu native apt packages.
# Portable: locates the project root by walking upward to the directory holding README.md.
# Idempotent: re-running skips what is already present. No cloud-specific absolute paths.
set -uo pipefail

if [ -n "${PROJECT_ROOT:-}" ]; then ROOT="$PROJECT_ROOT"; else
  d="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  while [ "$d" != "/" ] && [ ! -f "$d/README.md" ]; do d="$(dirname "$d")"; done
  ROOT="$d"
fi
WS="${WORKSPACE_ROOT:-$ROOT}"
VENV="$WS/tools/venv"
LOGD="$WS/log"
APT_PKGS="${APT_PKGS:-verilator iverilog yosys z3}"
COCOTB_PIN="${COCOTB_PIN:-2.0.1}"
PYTEST_PIN="${PYTEST_PIN:-8.4.2}"
mkdir -p "$LOGD"

echo "[1/5] apt-get update"
apt-get update > "$LOGD/apt-update.log" 2>&1 || { echo "FAIL: apt-get update (see log/apt-update.log)"; exit 10; }

echo "[2/5] apt-get install --no-install-recommends $APT_PKGS"
if apt-get install -y --no-install-recommends $APT_PKGS > "$LOGD/apt-install.log" 2>&1; then
  echo "  install exit 0"
else
  # Observed on this cloud host: the configured mirror answered apt's fetcher with HTTP 403 while
  # curl could read the same .deb. Retrying usually succeeds; a manual pre-fetch also works:
  #   apt-get install -y --print-uris ... then curl each URI into /var/cache/apt/archives/
  echo "  first attempt failed (exit $?); retrying once"
  apt-get install -y --no-install-recommends $APT_PKGS >> "$LOGD/apt-install.log" 2>&1 || {
    echo "FAIL: apt install (see log/apt-install.log)"; exit 11; }
fi
for p in $APT_PKGS; do dpkg-query -W -f='  ${Package} ${Version}\n' "$p" 2>/dev/null || echo "  $p MISSING"; done

echo "[3/5] python venv (reused if present)"
if [ -x "$VENV/bin/python" ]; then echo "  exists: $VENV"; else python3 -m venv "$VENV" || exit 12; fi
"$VENV/bin/pip" install -q "cocotb==$COCOTB_PIN" "pytest==$PYTEST_PIN" || { echo "FAIL: pip install"; exit 13; }

echo "[4/5] versions"
bash "$ROOT/scripts/versions.sh" --out "$LOGD/versions.txt" || true

echo "[5/5] tool check"
bash "$ROOT/scripts/check-tools.sh"
rc=$?
echo "[bootstrap-apt] exit=$rc"
exit $rc
