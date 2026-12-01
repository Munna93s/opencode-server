#!/usr/bin/env bash
# Permanent recovery for "Cannot read image (this model does not support image input)".
# Pulls image attachments from OpenCode session history, then describes the newest
# image via the image-vision skill. Works even when the active chat model is text-only.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INBOX="${IMAGE_INBOX:-$HOME/image-inbox}"
mkdir -p "$INBOX" /tmp/opencode/inbox

echo "== image-recover: extracting session attachments ==" >&2
python3 "$ROOT/scripts/extract-session-images.py" --all >&2 || true

# Prefer auto-vision description if present.
if [ -s "$INBOX/LAST_SEEN.md" ]; then
  echo "== image-recover: LAST_SEEN.md tail ==" >&2
  tail -n 120 "$INBOX/LAST_SEEN.md"
  exit 0
fi

IMG="${1:-}"
if [ -z "$IMG" ]; then
  IMG="$(ls -t "$INBOX"/attachment_* /tmp/opencode/inbox/* "$HOME"/Downloads/* "$HOME"/Pictures/* 2>/dev/null | head -n 1 || true)"
fi
if [ -z "$IMG" ] || [ ! -f "$IMG" ]; then
  cat >&2 <<'EOF'
No image file found on disk.
- If you sent an image in chat, make sure opencode server is running so session extraction works.
- Or open the local upload page: http://localhost:8388/  (image-upload)
- After upload, rerun: image-recover
EOF
  exit 1
fi

QUESTION="${*:2}"
if [ -z "$QUESTION" ]; then QUESTION="Describe this image in detail. List visible text verbatim."; fi
exec bash "$ROOT/skills/image-vision/vision.sh" "$IMG" "$QUESTION"
