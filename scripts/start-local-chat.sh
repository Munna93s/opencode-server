#!/bin/bash
# Start the bundled FastChat web UI against the already-running local Ollama.
# Bound to 127.0.0.1 only (no auth in the UI — never expose it publicly).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP="$ROOT/tools/local-uncensored-chat/chat_server.py"
PIDFILE="/tmp/opencode/local-chat.pid"
LOGFILE="/tmp/opencode/local-chat.log"
URL="http://127.0.0.1:3333"

mkdir -p /tmp/opencode

running() {
  [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null && curl -sf "$URL/" >/dev/null 2>&1
}

case "${1:-start}" in
  start)
    if running; then
      echo "Local chat UI already running: $URL"
      exit 0
    fi
    rm -f "$PIDFILE"
    setsid python3 "$APP" --no-browser >"$LOGFILE" 2>&1 </dev/null &
    echo $! >"$PIDFILE"
    for _ in $(seq 1 20); do
      if curl -sf "$URL/" >/dev/null 2>&1; then
        echo "Local chat UI ready: $URL (log: $LOGFILE)"
        exit 0
      fi
      sleep 0.5
    done
    echo "ERROR: UI did not start. Check $LOGFILE" >&2
    exit 1
    ;;
  stop)
    if [ -f "$PIDFILE" ]; then
      kill "$(cat "$PIDFILE")" 2>/dev/null || true
      rm -f "$PIDFILE"
      echo "Local chat UI stopped."
    else
      echo "No PID file; nothing to stop."
    fi
    ;;
  status)
    if running; then echo "running: $URL"; else echo "stopped"; fi
    ;;
  *)
    echo "Usage: $0 {start|stop|status}" >&2
    exit 2
    ;;
esac
