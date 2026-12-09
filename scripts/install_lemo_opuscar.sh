#!/usr/bin/env bash
set -euo pipefail

# Lemo-Opuscar install (free, code-rendered film styles for coding agents).
# Usage: scripts/install_lemo_opuscar.sh [target_dir]
# Default target: $HOME/lemo-opuscar

TARGET="${1:-$HOME/lemo-opuscar}"
REPO="https://github.com/lemomo-ai/lemo-opuscar.git"
export LEMO_OPUSCAR_HOME="$TARGET"

if [ -d "$TARGET/.git" ] && [ -f "$TARGET/AGENTS.md" ] && [ -d "$TARGET/core/render" ]; then
  echo "==> Updating Lemo-Opuscar at $TARGET"
  (cd "$TARGET" && sh plugin/skills/lemo-opuscar/scripts/setup.sh)
else
  echo "==> Bootstrapping Lemo-Opuscar to $TARGET"
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  git clone --depth 1 --filter=blob:none --sparse "$REPO" "$TMP/lemo-opuscar"
  # Upstream keeps the installer in plugin/. A sparse clone only checks out the
  # repo root, so add plugin/ before running it (it clones the library itself).
  git -C "$TMP/lemo-opuscar" sparse-checkout set plugin
  LEMO_OPUSCAR_HOME="$TARGET" sh "$TMP/lemo-opuscar/plugin/skills/lemo-opuscar/scripts/setup.sh"
fi

echo "==> Installing core deps (Node + Playwright Chromium + Python venv)"
(cd "$TARGET" && sh plugin/skills/lemo-opuscar/scripts/setup.sh deps)

echo "==> Lemo-Opuscar ready: $TARGET"
echo "==> Styles: $TARGET/styles/README.md"
