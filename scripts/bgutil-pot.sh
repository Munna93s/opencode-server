#!/usr/bin/env bash
# bgutil-pot.sh — run the BgUtils PO-token provider that a yt-dlp plugin talks to.
#
#   scripts/bgutil-pot.sh start|stop|restart|status|ensure
#
# The provider is a small Node HTTP server on 127.0.0.1:4416 that mints YouTube
# PO tokens (proof-of-origin) for yt-dlp. It only ever binds to loopback.
#
# Honest limit: a PO token makes requests look legitimate, but it does NOT
# bypass an IP-level "Sign in to confirm you're not a bot". On datacenter IPs
# (this VM is one) you still need cookies; see templates/youtube-download-stack.md.
set -uo pipefail

DIR="${BGU_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/tools/bgutil-pot}"
LOG="${BGU_LOG:-/tmp/opencode/bgutil-pot.log}"
PIDFILE="${BGU_PID:-/tmp/opencode/bgutil-pot.pid}"
PORT="${BGU_PORT:-4416}"

port_open() { curl -s -m 2 -o /dev/null "http://127.0.0.1:$PORT/ping"; }

listen_pid() {
  ss -ltnp 2>/dev/null | awk -v p=":$PORT" '$4 ~ p { if (match($0, /pid=[0-9]+/)) { print substr($0, RSTART+4, RLENGTH-4); exit } }'
}

prepare() {
  [ -f "$DIR/package.json" ] || { echo "ERROR: $DIR/package.json missing" >&2; return 1; }
  command -v node >/dev/null || { echo "ERROR: node not found" >&2; return 1; }
  if [ ! -d "$DIR/node_modules" ]; then
    echo "    installing server deps (npm ci)"
    ( cd "$DIR" && npm ci --no-audit --no-fund >/dev/null 2>&1 ) || return 1
  fi
  if [ ! -f "$DIR/build/main.js" ]; then
    echo "    compiling (npx tsc)"
    ( cd "$DIR" && npx tsc >/dev/null 2>&1 ) || return 1
  fi
}

start() {
  if port_open; then echo "bgutil-pot: already running on 127.0.0.1:$PORT"; return 0; fi
  prepare || { echo "ERROR: bgutil-pot preparation failed" >&2; return 1; }
  mkdir -p "$(dirname "$LOG")"
  mkdir -p "$(dirname "$LOG")" "$(dirname "$PIDFILE")"
  # setsid + fully redirected fds: detach so a caller's captured stdout pipe is
  # never held open by the server.
  ( cd "$DIR" && setsid nohup node build/main.js --port "$PORT" </dev/null >>"$LOG" 2>&1 & )
  for _ in $(seq 1 60); do
    if port_open; then
      local real; real="$(listen_pid)"
      [ -n "$real" ] && echo "$real" >"$PIDFILE"
      echo "bgutil-pot: started on 127.0.0.1:$PORT (pid ${real:-unknown})"
      return 0
    fi
    sleep 0.25
  done
  echo "ERROR: bgutil-pot did not open port $PORT; see $LOG" >&2
  tail -5 "$LOG" >&2 2>/dev/null
  return 1
}

stop() {
  local pid; pid="$(cat "$PIDFILE" 2>/dev/null || true)"
  [ -n "$pid" ] || pid="$(listen_pid)"
  if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
    kill "$pid" 2>/dev/null; echo "bgutil-pot: stopped (pid $pid)"
  else
    echo "bgutil-pot: not running (no tracked pid)"
  fi
  rm -f "$PIDFILE"
}

status() {
  if port_open; then
    echo "bgutil-pot: running on 127.0.0.1:$PORT"
    command -v yt-dlp >/dev/null && yt-dlp -v --simulate --no-warnings "https://www.youtube.com/watch?v=aqz-KE-bpKQ" 2>&1 \
      | grep -m1 "PO Token Providers" || true
  else
    echo "bgutil-pot: not running"
  fi
}

case "${1:-status}" in
  start) start ;;
  stop) stop ;;
  restart) stop; start ;;
  status) status ;;
  ensure) port_open && exit 0 || start ;;
  *) echo "usage: $0 {start|stop|restart|status|ensure}" >&2; exit 2 ;;
esac
