#!/usr/bin/env bash
set -euo pipefail

# Watches OpenCode server + Cloudflare quick tunnel and restarts them if unhealthy/down.
# - Keeps local server on http://127.0.0.1:4096
# - Restarts cloudflared quick tunnel on failure (URL may change on restart)
# - Writes latest tunnel URL to /tmp/opencode/tunnel_url.txt
# Logs: /tmp/opencode/watchdog.log, /tmp/opencode.log, /tmp/cf.log

PORT="${OPENCODE_PORT:-4096}"
HOST="${OPENCODE_HOST:-0.0.0.0}"
CHECK_INTERVAL="${WATCHDOG_INTERVAL:-15}"
LOG_DIR="/tmp/opencode"
WATCHDOG_LOG="$LOG_DIR/watchdog.log"
OPENCODE_LOG="/tmp/opencode.log"
CF_LOG="/tmp/cf.log"
URL_FILE="$LOG_DIR/tunnel_url.txt"
LOCK_DIR="$LOG_DIR/opencode-watchdog.lock"

# Preserve fallback API keys when the watchdog restarts `opencode serve`.
ENV_FILE="$HOME/.config/opencode/.env.local"
if [ -f "$ENV_FILE" ]; then
  set -a
  # shellcheck disable=SC1090
  . "$ENV_FILE"
  set +a
fi

mkdir -p "$LOG_DIR"

log() {
  printf '[%s] %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$*" >> "$WATCHDOG_LOG"
}

# Prevent duplicate watchdogs. The one-shot `protect` mode must bypass this
# lock so setup.sh / CI can call it while the watchdog is already running.
if [ "${1:-watch}" != "protect" ]; then
  if ! mkdir "$LOCK_DIR" 2>/dev/null; then
    if [ -f "$LOCK_DIR/pid" ] && kill -0 "$(cat "$LOCK_DIR/pid" 2>/dev/null)" 2>/dev/null; then
      echo "watchdog already running (pid $(cat "$LOCK_DIR/pid"))"
      exit 0
    fi
    rm -rf "$LOCK_DIR"
    mkdir "$LOCK_DIR"
  fi
  echo $$ > "$LOCK_DIR/pid"
  cleanup() { rm -rf "$LOCK_DIR"; }
  trap cleanup EXIT
  # TERM must actually stop the loop (old versions only removed the lock).
  trap 'exit 0' INT TERM
fi

server_healthy() {
  curl -fsS --max-time 5 "http://127.0.0.1:${PORT}/" >/dev/null 2>&1
}

cloudflared_running() {
  pgrep -f "cloudflared tunnel --url http://localhost:${PORT}" >/dev/null 2>&1 \
    || pgrep -f "cloudflared tunnel --url http://127.0.0.1:${PORT}" >/dev/null 2>&1
}

# Keep the control plane alive even if a heavy job (ComfyUI, FaceFusion, ...)
# eats all RAM: the kernel must kill that job, not the server/tunnel/runner.
protect_pid() {
  local pid="$1"
  [ -n "$pid" ] || return 0
  if command -v sudo >/dev/null 2>&1; then
    sudo -n sh -c "echo -1000 > /proc/$pid/oom_score_adj" 2>/dev/null || true
  else
    echo -1000 > "/proc/$pid/oom_score_adj" 2>/dev/null || true
  fi
}

protect_critical() {
  local pids pid comm
  pids="$(pgrep -f "opencode serve --port ${PORT}" 2>/dev/null || true)"
  pids="$pids $(pgrep -f "cloudflared tunnel --url http" 2>/dev/null || true)"
  pids="$pids $(pgrep -f "opencode-pty daemon" 2>/dev/null || true)"
  pids="$pids $(pgrep -f "Runner.Listener run" 2>/dev/null || true)"
  pids="$pids $(pgrep -f "Runner.Worker" 2>/dev/null || true)"
  pids="$pids $(pgrep -f "scripts/opencode-watchdog.sh" 2>/dev/null || true)"
  for pid in $pids; do
    # pgrep -f also matches the tool shell whose command line mentions these
    # strings. Never touch shells or the caller itself.
    [ "$pid" = "$$" ] && continue
    comm="$(cat "/proc/$pid/comm" 2>/dev/null || true)"
    case "$comm" in
      bash|sh|dash|grep|pgrep|sudo|cat|awk|tr) continue ;;
      '') continue ;;
    esac
    protect_pid "$pid"
  done
}

ensure_image_watchers() {
  # Permanent "Cannot read image" recovery path: keep the session-image
  # extractor and auto-vision watcher alive. They are lightweight stdlib
  # loops; restart is cheap and idempotent.
  local root attach_watch vision_watch upload
  root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
  attach_watch="$root/scripts/image-attachment-watch.sh"
  vision_watch="$root/skills/image-vision/auto-vision-watch.sh"
  upload="$root/skills/image-vision/upload_server.py"
  mkdir -p "$HOME/image-inbox" /tmp/opencode/inbox "$LOG_DIR" 2>/dev/null || true

  if [ -x "$attach_watch" ] && ! pgrep -f "image-attachment-watch.sh" >/dev/null 2>&1; then
    log "starting image-attachment-watch"
    setsid nohup env -u RUNNER_TRACKING_ID "$attach_watch" >> "$LOG_DIR/image-attachment-watch.log" 2>&1 &
  fi
  if [ -x "$vision_watch" ] && ! pgrep -f "auto-vision-watch.sh" >/dev/null 2>&1; then
    log "starting auto-vision-watch"
    setsid nohup env -u RUNNER_TRACKING_ID "$vision_watch" >> "$LOG_DIR/image-vision-watch.log" 2>&1 &
  fi
  if [ -f "$upload" ] && ! pgrep -f "image-vision/upload_server.py|skills/image-vision/upload_server.py" >/dev/null 2>&1; then
    log "starting image upload server on 8388"
    setsid nohup env -u RUNNER_TRACKING_ID VISION_UPLOAD_DIR=/tmp/opencode/inbox \
      python3 "$upload" >> "$LOG_DIR/image-upload.log" 2>&1 &
  fi
}

ensure_dubbing_app() {
  # The Hindi dubber is optional: only bring it back when it was installed.
  # A healthy app is never touched, so a running dub job is not interrupted.
  local root dub_port
  root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
  dub_port="${DUB_APP_PORT:-8410}"
  [ -x "$root/venvs/dubbing/bin/python" ] || return 0
  if curl -fsS --max-time 5 "http://127.0.0.1:$dub_port/api/health" >/dev/null 2>&1; then
    return 0
  fi
  log "hindi dubber is down; restarting it on port $dub_port"
  setsid nohup env -u RUNNER_TRACKING_ID \
    bash "$root/scripts/hindi_dub.sh" start --port "$dub_port" --tunnel \
    >> "$LOG_DIR/hindi_dub-restart.log" 2>&1 &
}

start_server() {
  log "starting opencode serve on ${HOST}:${PORT}"
  # Own session + no runner tracking ID: GitHub step cleanup cannot kill it.
  setsid nohup env -u RUNNER_TRACKING_ID \
    opencode serve --port "$PORT" --hostname "$HOST" >> "$OPENCODE_LOG" 2>&1 &
  sleep 3
  protect_critical
}

capture_tunnel_url() {
  local i url=""
  for i in $(seq 1 45); do
    url="$(grep -o 'https://[a-zA-Z0-9-]*\.trycloudflare\.com' "$CF_LOG" 2>/dev/null | tail -n 1 || true)"
    if [ -n "$url" ]; then
      printf '%s\n' "$url" > "$URL_FILE"
      log "tunnel url: $url"
      echo "TUNNEL_URL=$url"
      return 0
    fi
    sleep 2
  done
  log "warning: tunnel URL not detected yet after restart"
  return 1
}

start_tunnel() {
  log "starting cloudflared quick tunnel -> http://localhost:${PORT}"
  printf '\n[%s] --- restarting cloudflared tunnel ---\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" >> "$CF_LOG"
  setsid nohup env -u RUNNER_TRACKING_ID \
    cloudflared tunnel --url "http://localhost:${PORT}" --protocol http2 --retries 10 \
    >> "$CF_LOG" 2>&1 &
  capture_tunnel_url || true
  protect_critical
}

# `bash scripts/opencode-watchdog.sh protect` is safe to call from setup.sh or
# the GitHub workflow right after the services start.
if [ "${1:-watch}" = "protect" ]; then
  protect_critical
  ensure_image_watchers
  ensure_dubbing_app
  exit 0
fi

log "watchdog started (pid $$, interval ${CHECK_INTERVAL}s)"

while true; do
  # Re-apply after every restart (new PIDs), harmless when already protected.
  protect_critical
  ensure_image_watchers
  ensure_dubbing_app

  if ! server_healthy; then
    log "opencode health check failed; restarting server"
    # Exact PIDs only: a name-based pkill can match ComfyUI/other tool shells.
    pids="$(pgrep -f "opencode serve --port ${PORT}" 2>/dev/null || true)"
    for pid in $pids; do kill -TERM "$pid" 2>/dev/null || true; done
    sleep 1
    start_server
  fi

  if ! cloudflared_running; then
    log "cloudflared tunnel not running; restarting tunnel"
    start_tunnel
  fi

  sleep "$CHECK_INTERVAL"
done
