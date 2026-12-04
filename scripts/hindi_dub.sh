#!/usr/bin/env bash
set -euo pipefail

# Start / stop the free Hindi dubbing web app.
#
#   scripts/hindi_dub.sh start [--port 8410] [--tunnel]
#   scripts/hindi_dub.sh status
#   scripts/hindi_dub.sh stop
#   scripts/hindi_dub.sh url
#
# Logs: /tmp/opencode/hindi_dub.log
# PID:  /tmp/opencode/hindi_dub.pid
# Tunnel URL (with --tunnel): /tmp/opencode/hindi_dub_url.txt
#
# The app itself is a single uvicorn process inside venvs/dubbing. Jobs run in a
# background thread, one at a time, so 4 CPU cores are not oversubscribed.

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_DIR="${OPENCODE_LOG_DIR:-/tmp/opencode}"
PID_FILE="$LOG_DIR/hindi_dub.pid"
LOG_FILE="$LOG_DIR/hindi_dub.log"
URL_FILE="$LOG_DIR/hindi_dub_url.txt"
PORT="${DUB_APP_PORT:-8410}"

mkdir -p "$LOG_DIR"

usage() { sed -n '2,18p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

is_running() {
  [[ -f "$PID_FILE" ]] || return 1
  local pid; pid="$(cat "$PID_FILE" 2>/dev/null || true)"
  [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null
}

# `pgrep -f`/`pkill -f` also match the invoking shell, whose command line often
# contains these very strings — killing it takes the caller down with the app.
# Only ever signal processes whose executable really is the expected daemon.
pids_for() {
  local pattern="$1" want="$2" pid comm
  for pid in $(pgrep -f "$pattern" 2>/dev/null || true); do
    [[ "$pid" == "$$" ]] && continue
    comm="$(cat "/proc/$pid/comm" 2>/dev/null || true)"
    case "$comm" in
      "$want"*) printf '%s\n' "$pid" ;;
    esac
  done
}

app_pids() { pids_for "uvicorn app.server:app --host 127.0.0.1 --port $PORT" python; }
tunnel_pids() { pids_for "cloudflared tunnel --url http://127.0.0.1:$PORT" cloudflared; }

wait_health() {
  for _ in $(seq 1 60); do
    if curl -fsS "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  return 1
}

start_tunnel() {
  if ! command -v cloudflared >/dev/null 2>&1; then
    echo "cloudflared not installed; skipping tunnel" >&2
    return 0
  fi
  # Reuse an existing tunnel for this port instead of piling up processes.
  if [[ -f "$URL_FILE" ]] && [[ -n "$(tunnel_pids)" ]]; then
    echo "Tunnel: $(cat "$URL_FILE")"
    return 0
  fi
  for _p in $(tunnel_pids); do kill "$_p" 2>/dev/null || true; done
  # setsid detaches cloudflared from this shell's process group. Without it the
  # tunnel gets SIGTERM as soon as the invoking command/script exits.
  setsid nohup cloudflared tunnel --url "http://127.0.0.1:$PORT" \
    > "$LOG_DIR/hindi_dub_tunnel.log" 2>&1 < /dev/null &
  for _ in $(seq 1 40); do
    url="$(grep -Eo 'https://[a-z0-9-]+\.trycloudflare\.com' "$LOG_DIR/hindi_dub_tunnel.log" | head -1 || true)"
    if [[ -n "$url" ]]; then
      echo "$url" > "$URL_FILE"
      echo "Tunnel: $url"
      return 0
    fi
    sleep 1
  done
  echo "Tunnel URL not found yet; check $LOG_DIR/hindi_dub_tunnel.log" >&2
  return 1
}

start() {
  local tunnel=0
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --port) PORT="$2"; shift 2;;
      --tunnel) tunnel=1; shift;;
      *) echo "Unknown option: $1" >&2; exit 2;;
    esac
  done

  if is_running; then
    echo "Already running (pid $(cat "$PID_FILE")) on port $PORT"
    [[ -f "$URL_FILE" ]] && echo "URL: $(cat "$URL_FILE")"
    # `start --tunnel` on a running app must still create the tunnel.
    [[ "$tunnel" == "1" ]] && start_tunnel
    return 0
  fi

  if [[ ! -x "$ROOT_DIR/venvs/dubbing/bin/python" ]]; then
    echo "venvs/dubbing missing. Run: bash setup.sh --with-dubbing" >&2
    exit 1
  fi

  echo "Starting Hindi Dubber on 127.0.0.1:$PORT ..."
  ( cd "$ROOT_DIR" && exec setsid env HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false \
      OMP_NUM_THREADS="${DUB_CPU_THREADS:-4}" DUB_CPU_THREADS="${DUB_CPU_THREADS:-4}" \
      ./venvs/dubbing/bin/python -m uvicorn app.server:app \
        --host 127.0.0.1 --port "$PORT" --log-level info ) >>"$LOG_FILE" 2>&1 &
  local launched=$!
  # `setsid` may fork, so $! is not always the uvicorn pid. Resolve the real one
  # or `stop`/`status` later act on a dead pid.
  local real_pid=""
  for _ in $(seq 1 40); do
    real_pid="$(app_pids | head -1)"
    [[ -n "$real_pid" ]] && break
    sleep 0.25
  done
  echo "${real_pid:-$launched}" > "$PID_FILE"

  # keep the control plane safe: the app is the first thing the OOM killer takes
  if [[ -w /proc/$$/oom_score_adj ]]; then
    echo 500 > "/proc/$(cat "$PID_FILE")/oom_score_adj" 2>/dev/null || true
  elif command -v sudo >/dev/null 2>&1; then
    sudo -n sh -c "echo 500 > /proc/$(cat "$PID_FILE")/oom_score_adj" 2>/dev/null || true
  fi

  if ! wait_health; then
    echo "App did not become healthy. Last log lines:" >&2
    tail -n 30 "$LOG_FILE" >&2 || true
    exit 1
  fi
  echo "OK: http://127.0.0.1:$PORT"

  if [[ "$tunnel" == "1" ]]; then
    start_tunnel
  fi
}

stop() {
  if is_running; then
    local pid; pid="$(cat "$PID_FILE")"
    kill -- "-$pid" 2>/dev/null || kill "$pid" 2>/dev/null || true
    for _ in $(seq 1 20); do kill -0 "$pid" 2>/dev/null || break; sleep 0.5; done
    kill -9 "$pid" 2>/dev/null || true
    echo "Stopped (pid $pid)"
  else
    echo "Not running"
  fi
  # A stale pid file must not leave an orphan bound to the port.
  local orphans
  orphans="$(app_pids)"; orphans="$orphans $(tunnel_pids)"
  for _pid in $orphans; do kill "$_pid" 2>/dev/null || true; done
  rm -f "$PID_FILE"
  rm -f "$URL_FILE"
}

status() {
  if is_running; then
    echo "running (pid $(cat "$PID_FILE"))"
    curl -s "http://127.0.0.1:$PORT/api/health" && echo
    [[ -f "$URL_FILE" ]] && echo "URL: $(cat "$URL_FILE")"
    local jobs
    jobs="$(curl -s "http://127.0.0.1:$PORT/api/stats" 2>/dev/null || true)"
    [[ -n "$jobs" ]] && echo "Stats: $jobs"
  else
    echo "stopped"
    return 1
  fi
}

case "${1:-}" in
  start) shift; start "$@";;
  stop) stop;;
  restart)
    # Keep the tunnel if one was already published; a plain `restart` used to
    # silently take the public link down.
    had_tunnel=0
    [[ -f "$URL_FILE" ]] && had_tunnel=1
    shift || true
    for arg in "$@"; do [[ "$arg" == "--tunnel" ]] && had_tunnel=1; done
    stop
    if [[ "$had_tunnel" == "1" ]]; then start "$@" --tunnel; else start "$@"; fi
    ;;
  status) status;;
  url) [[ -f "$URL_FILE" ]] && cat "$URL_FILE" || echo "No tunnel URL";;
  *) usage; exit 1;;
esac
