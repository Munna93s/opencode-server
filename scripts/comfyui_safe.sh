#!/usr/bin/env bash
set -euo pipefail

# Run ComfyUI without taking the GitHub-hosted OpenCode server down with it.
#
# Why this exists:
#   * The OpenCode server, Cloudflare tunnel and GitHub runner share a session on
#     this VM. A heavy CPU/RAM ComfyUI run (or a broad pkill during cleanup) can
#     therefore kill the whole stack, not just ComfyUI.
#   * This wrapper detaches ComfyUI into its own session, caps its CPU threads,
#     runs it at low I/O + CPU priority, refuses to start when RAM is low, and
#     gives it a HIGH oom_score_adj so the kernel kills ComfyUI first instead of
#     the server.
#
# Usage:
#   scripts/comfyui_safe.sh start [--port 8188] [extra main.py flags]
#   scripts/comfyui_safe.sh status
#   scripts/comfyui_safe.sh stop
#
# Logs: /tmp/opencode/comfyui.log   PID: /tmp/opencode/comfyui.pid

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_DIR="${OPENCODE_LOG_DIR:-/tmp/opencode}"
PID_FILE="$LOG_DIR/comfyui.pid"
LOG_FILE="$LOG_DIR/comfyui.log"
PORT="${COMFYUI_PORT:-8188}"
THREADS="${COMFYUI_THREADS:-2}"
MIN_FREE_GIB="${COMFYUI_MIN_FREE_GIB:-6}"
PYTHON="$ROOT_DIR/ComfyUI/venv/bin/python"
APP="$ROOT_DIR/ComfyUI/main.py"

mkdir -p "$LOG_DIR"

set_oom_score() {
  local pid="$1" score="$2"
  if command -v sudo >/dev/null 2>&1; then
    sudo -n sh -c "echo $score > /proc/$pid/oom_score_adj" 2>/dev/null || true
  else
    echo "$score" > "/proc/$pid/oom_score_adj" 2>/dev/null || true
  fi
}

is_comfy_pid() {
  local pid="$1"
  [ -n "$pid" ] || return 1
  tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null | grep -q 'ComfyUI/main.py'
}

start_comfy() {
  if [ -f "$PID_FILE" ] && is_comfy_pid "$(cat "$PID_FILE" 2>/dev/null)"; then
    echo "ComfyUI already running (pid $(cat "$PID_FILE")) at http://127.0.0.1:$PORT"
    exit 0
  fi

  [ -x "$PYTHON" ] || { echo "ERROR: missing $PYTHON (run setup.sh)" >&2; exit 1; }
  [ -f "$APP" ] || { echo "ERROR: missing $APP (run setup.sh)" >&2; exit 1; }

  local avail_gib
  avail_gib="$(awk '/MemAvailable/{printf "%d", $2/1024/1024}' /proc/meminfo)"
  if [ "$avail_gib" -lt "$MIN_FREE_GIB" ]; then
    echo "ERROR: only ${avail_gib} GiB RAM available; need ${MIN_FREE_GIB} GiB." >&2
    echo "Server is left untouched. Retry after memory frees up." >&2
    exit 1
  fi

  # setsid -> own session (runner cleanup / pkill -g cannot touch it)
  # env -u RUNNER_TRACKING_ID -> GitHub runner does not track/kill it at job end
  # nice/ionice -> generation never starves opencode serve or cloudflared
  OMP_NUM_THREADS="$THREADS" MKL_NUM_THREADS="$THREADS" NUMEXPR_NUM_THREADS="$THREADS" \
    setsid nohup nice -n 15 ionice -c 3 \
    env -u RUNNER_TRACKING_ID "$PYTHON" "$APP" \
      --listen 127.0.0.1 --port "$PORT" --cpu "$@" \
      >> "$LOG_FILE" 2>&1 &
  local pid=$!

  # If memory does run out, the kernel must sacrifice ComfyUI, never the server.
  set_oom_score "$pid" 800
  echo "$pid" > "$PID_FILE"

  for _ in $(seq 1 30); do
    curl -fsS --max-time 2 "http://127.0.0.1:$PORT/" >/dev/null 2>&1 && break
    sleep 1
  done

  if kill -0 "$pid" 2>/dev/null; then
    echo "ComfyUI started (pid $pid) at http://127.0.0.1:$PORT"
    echo "log: $LOG_FILE"
    echo "threads=$THREADS (override with COMFYUI_THREADS), min_free=${MIN_FREE_GIB}GiB"
  else
    echo "ERROR: ComfyUI exited; last lines of $LOG_FILE:" >&2
    tail -n 30 "$LOG_FILE" >&2 || true
    exit 1
  fi
}

stop_comfy() {
  local pid="$(cat "$PID_FILE" 2>/dev/null || true)"
  if ! is_comfy_pid "$pid"; then
    echo "No tracked ComfyUI process (pid=${pid:-none}). Nothing killed."
    rm -f "$PID_FILE"
    return 0
  fi
  # Kill only the recorded process group -- never a name-based pkill.
  kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
  for _ in $(seq 1 10); do
    kill -0 "$pid" 2>/dev/null || break
    sleep 1
  done
  if kill -0 "$pid" 2>/dev/null; then
    kill -KILL -- "-$pid" 2>/dev/null || kill -KILL "$pid" 2>/dev/null || true
  fi
  rm -f "$PID_FILE"
  echo "ComfyUI stopped (pid $pid); server/tunnel untouched."
}

status_comfy() {
  local pid="$(cat "$PID_FILE" 2>/dev/null || true)"
  if is_comfy_pid "$pid" && kill -0 "$pid" 2>/dev/null; then
    echo "ComfyUI running: pid=$pid port=$PORT"
    ps -o pid,pgid,sid,stat,%cpu,%mem,etime,cmd -p "$pid"
  else
    echo "ComfyUI not running."
    exit 1
  fi
}

case "${1:-start}" in
  start) shift || true; start_comfy "$@" ;;
  stop) stop_comfy ;;
  status) status_comfy ;;
  *) echo "Usage: $0 {start|stop|status} [extra main.py flags]" >&2; exit 2 ;;
esac
