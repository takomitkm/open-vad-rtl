#!/usr/bin/env bash
# Open VAD RTL - front-end EDA bootstrap (portable; no cloud-specific paths).
# Installs the pinned OSS CAD Suite and a pinned Cocotb venv inside the project workspace.
# Idempotent: re-running skips steps that are already complete.
set -euo pipefail

# --- locate the project root: explicit override, else upward search for a marker ---
if [ -n "${PROJECT_ROOT:-}" ]; then ROOT="$PROJECT_ROOT"; else
  d="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  while [ "$d" != "/" ] && [ ! -f "$d/README.md" ]; do d="$(dirname "$d")"; done
  ROOT="$d"
fi
WS="${WORKSPACE_ROOT:-$ROOT}"          # configurable workspace root
TOOLS="$WS/tools"
VENV="$TOOLS/venv"
SUITE="$TOOLS/oss-cad-suite"
TAG="${OSS_CAD_SUITE_TAG:-2026-12-20}"
STAMP="${TAG//-/}"
ASSET="oss-cad-suite-linux-x64-${STAMP}.tgz"
URL="${OSS_CAD_SUITE_URL:-https://github.com/YosysHQ/oss-cad-suite-build/releases/download/${TAG}/${ASSET}}"
COCOTB_PIN="${COCOTB_PIN:-2.0.1}"
PYTEST_PIN="${PYTEST_PIN:-8.4.2}"

mkdir -p "$TOOLS" "$WS/log"
echo "project_root=$ROOT workspace=$WS suite_tag=$TAG"

if [ -x "$SUITE/bin/yosys" ]; then
  echo "[suite] already extracted: $SUITE"
else
  # An archive left behind by an interrupted download can look plausible but not be a complete gzip stream.
  # Verify it before extracting, and never resume a corrupt partial with -C -.
  if [ -s "$TOOLS/$ASSET" ] && ! gzip -t "$TOOLS/$ASSET" >/dev/null 2>&1; then
    echo "[download] $TOOLS/$ASSET fails 'gzip -t' (truncated/corrupt) - discarding it"
    rm -f "$TOOLS/$ASSET"
  fi
  if [ -s "$TOOLS/$ASSET" ]; then echo "[download] verified present: $TOOLS/$ASSET"; else
    echo "[download] $URL"; curl -fSL --retry 3 -o "$TOOLS/$ASSET" "$URL"
  fi
  if ! gzip -t "$TOOLS/$ASSET" >/dev/null 2>&1; then
    echo "[fail] archive did not pass 'gzip -t' after download; re-run when the network is stable"; exit 3
  fi
  rm -rf "$SUITE"
  echo "[extract] tar -xzf $TOOLS/$ASSET -C $TOOLS"
  tar -xzf "$TOOLS/$ASSET" -C "$TOOLS"
  [ -x "$SUITE/bin/yosys" ] || { echo "[fail] extraction produced no $SUITE/bin/yosys"; exit 4; }
fi

if [ -x "$VENV/bin/python" ]; then echo "[venv] exists: $VENV"; else
  echo "[venv] python3 -m venv $VENV"; python3 -m venv "$VENV"
fi
"$VENV/bin/pip" install -q --upgrade pip
"$VENV/bin/pip" install -q "cocotb==${COCOTB_PIN}" "pytest==${PYTEST_PIN}"
echo "[ok] bootstrap complete; next: scripts/check-tools.sh"
