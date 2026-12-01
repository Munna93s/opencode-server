#!/usr/bin/env bash
# Idempotent runtime guard for OpenCode server stability.
# Fixes common causes of "run stopped with an error":
# - ~/.config/opencode owned by root -> service.json EACCES
# - missing opencode/rate-limit-fallback config
# - watchdog not running (no auto-restart on crash/hang)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CFG_DIR="$HOME/.config/opencode"
LOG_DIR="/tmp/opencode"
mkdir -p "$CFG_DIR" "$LOG_DIR" "$HOME/.local/share/opencode" 2>/dev/null || true

# Fix ownership/permissions (root-created files break opencode service.json writes).
if [ "$(id -u)" -eq 0 ]; then
  chown -R "${SUDO_USER:-runner}:${SUDO_USER:-runner}" "$CFG_DIR" "$HOME/.local/share/opencode" "$LOG_DIR" 2>/dev/null || true
else
  if command -v sudo >/dev/null 2>&1; then
    sudo -n chown -R "$(id -u):$(id -g)" "$CFG_DIR" "$HOME/.local/share/opencode" "$LOG_DIR" 2>/dev/null || true
  fi
  # If we still can't write, try plain chmod on files we own.
  chmod -R u+rwX "$CFG_DIR" "$LOG_DIR" 2>/dev/null || true
fi

# Install/refresh baseline config. rate-limit-fallback config is refreshed so
# auto-switch rules stay active even on existing servers.
if [ ! -f "$CFG_DIR/opencode.json" ] && [ -f "$ROOT/config/opencode.json" ]; then
  cp "$ROOT/config/opencode.json" "$CFG_DIR/opencode.json"
fi
if [ -f "$ROOT/config/rate-limit-fallback.json" ]; then
  cp "$ROOT/config/rate-limit-fallback.json" "$CFG_DIR/rate-limit-fallback.json"
fi
# Install project-level plugin for auto-switch-on-error if present.
mkdir -p "$ROOT/.opencode/plugins" "$CFG_DIR/plugins" 2>/dev/null || true
if [ -f "$ROOT/.opencode/plugins/auto-switch-on-error.js" ]; then
  cp "$ROOT/.opencode/plugins/auto-switch-on-error.js" "$CFG_DIR/plugins/auto-switch-on-error.js"
fi

# Start watchdog loop if not running.
WATCHDOG="$ROOT/scripts/opencode-watchdog.sh"
if [ -x "$WATCHDOG" ]; then
  if ! pgrep -f "scripts/opencode-watchdog.sh" >/dev/null 2>&1; then
    env -u RUNNER_TRACKING_ID setsid nohup "$WATCHDOG" >> "$LOG_DIR/watchdog.log" 2>&1 &
  fi
  "$WATCHDOG" protect >/dev/null 2>&1 || true
fi
