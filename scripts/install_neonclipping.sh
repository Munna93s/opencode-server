#!/usr/bin/env bash
# NeonClipping clone + isolated venv (CPU-runnable; extracted from setup.sh [8/8]).
#
#   bash scripts/install_neonclipping.sh
#
# NeonClipping pins its own faster-whisper/av/opencv stack in requirements-neonclipping.txt,
# so it stays out of the global toolchain. Local FastAPI app at http://127.0.0.1:8770.
# See skills/neonclipping/SKILL.md for usage. Safe to re-run (skips existing clone/venv).
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NEON_DIR="$SCRIPT_DIR/neonclipping"

echo "==> NeonClipping: isolated clone + venv (CPU)"
if [ ! -d "$NEON_DIR/.git" ]; then
  git clone --depth 1 https://github.com/iamajmeena/neonclipping.git "$NEON_DIR" \
    || { echo "WARNING: NeonClipping clone failed" >&2; exit 1; }
fi
if [ ! -x "$NEON_DIR/.venv/bin/python" ]; then
  python3 -m venv "$NEON_DIR/.venv" || { echo "WARNING: venv creation failed" >&2; exit 1; }
fi
"$NEON_DIR/.venv/bin/python" -m pip install --quiet --upgrade pip wheel setuptools \
  || echo "WARNING: pip upgrade failed" >&2
"$NEON_DIR/.venv/bin/python" -m pip install --quiet -r "$SCRIPT_DIR/requirements-neonclipping.txt" \
  || { echo "WARNING: dependency install failed" >&2; exit 1; }
echo "==> NeonClipping ready: $NEON_DIR (app: $NEON_DIR/.venv/bin/python -m ... see skills/neonclipping)"
