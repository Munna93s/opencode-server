#!/usr/bin/env bash
# Permanently bridge chat image attachments to disk.
#
# OpenCode keeps image attachments as inline base64 in session message history
# even when the active model is text-only and rejects them. This watcher scans
# sessions and saves any new image to ~/image-inbox, where the existing
# skills/image-vision/auto-vision-watch.sh describes it into LAST_SEEN.md.
#
# Started by setup.sh; safe to run manually.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EXTRACTOR="$ROOT/scripts/extract-session-images.py"
LOG="${IMAGE_ATTACH_LOG:-/tmp/opencode/image-attachment-watch.log}"
INTERVAL="${IMAGE_ATTACH_INTERVAL:-15}"

mkdir -p "$(dirname "$LOG")" "$HOME/image-inbox"
echo "[image-attachment-watch] started $(date -Is)" >> "$LOG"

while true; do
  if ! pgrep -f "auto-vision-watch.sh" >/dev/null 2>&1; then
    VISION_WATCH="$ROOT/skills/image-vision/auto-vision-watch.sh"
    if [ -x "$VISION_WATCH" ]; then
      nohup "$VISION_WATCH" >> /tmp/opencode/image-vision-watch.log 2>&1 &
      echo "[image-attachment-watch] restarted auto-vision watcher $(date -Is)" >> "$LOG"
    fi
  fi
  if python3 "$EXTRACTOR" --all >> "$LOG" 2>&1; then
    :
  else
    echo "[image-attachment-watch] extractor failed $(date -Is)" >> "$LOG"
  fi
  sleep "$INTERVAL"
done
