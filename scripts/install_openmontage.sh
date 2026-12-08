#!/usr/bin/env bash
set -euo pipefail

# Free OpenMontage install (no paid API keys required).
# Usage: scripts/install_openmontage.sh [target_dir]
# Default target: $HOME/OpenMontage

TARGET="${1:-$HOME/OpenMontage}"
REPO="https://github.com/OpenMontageInc/OpenMontage.git"

echo "==> OpenMontage target: $TARGET"
if [ ! -d "$TARGET/.git" ]; then
  rm -rf "$TARGET"
  git clone --depth 1 "$REPO" "$TARGET"
else
  echo "==> repo exists, pulling latest"
  git -C "$TARGET" pull --ff-only || true
fi

cd "$TARGET"

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
. .venv/bin/activate
python -m pip install --upgrade 'pip>=26.2.2'
python -m pip install -r requirements.txt
python -m pip install piper-tts

if [ -d remotion-composer ] && command -v npm >/dev/null 2>&1; then
  (cd remotion-composer && npm install)
fi

[ -f .env ] || cp .env.example .env

echo "==> OpenMontage free setup ready: $TARGET"
echo "==> Activate with: source $TARGET/.venv/bin/activate"
