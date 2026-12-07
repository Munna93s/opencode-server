#!/usr/bin/env bash
# ytdlp.sh — yt-dlp with this server's defaults (PO token server, JS runtime,
# cookies when available). Downloads only; it never logs in for you.
#
#   scripts/ytdlp.sh <url> [yt-dlp args...]
#   scripts/ytdlp.sh --print-title <url>        # any yt-dlp subcommand works
#
# Defaults applied (skipped if you pass the same flag yourself):
#   --js-runtimes node                  YouTube needs a JS runtime
#   --cookies COOKIES                   if the file exists
#   -o  DOWNLOADS/%(uploader_id)s/%(title).120B [%(id)s].%(ext)s
#   -f  bv*+ba/b  --merge-output-format mp4   (falls back automatically)
#
# Cookies matter: this VM is a datacenter IP, so YouTube answers with
# "Sign in to confirm you're not a bot" and a PO token alone does NOT bypass it.
# Export cookies once from your own browser and save them as
#   ~/.config/yt-dlp/cookies.txt
# or point YTDLP_COOKIES at any Netscape-format cookies file.
set -uo pipefail

COOKIES="${YTDLP_COOKIES:-$HOME/.config/yt-dlp/cookies.txt}"
OUTDIR="${YTDLP_OUTDIR:-/tmp/opencode/downloads}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

command -v yt-dlp >/dev/null || { echo "ERROR: yt-dlp not found (pip install -U 'yt-dlp[default]')" >&2; exit 1; }

# PO-token provider in the background (harmless if it fails).
"$SCRIPT_DIR/bgutil-pot.sh" ensure >/dev/null 2>&1 || true

args=()
have_js=0; have_cookies=0; have_out=0; have_fmt=0
for a in "$@"; do
  case "$a" in
    --js-runtimes|--js-runtime) have_js=1 ;;
    --cookies) have_cookies=1 ;;
    -o|--output) have_out=1 ;;
    -f|--format) have_fmt=1 ;;
  esac
done

[ "$have_js" -eq 1 ] || args+=(--js-runtimes node)
if [ "$have_cookies" -eq 0 ] && [ -f "$COOKIES" ]; then args+=(--cookies "$COOKIES"); fi
[ "$have_out" -eq 1 ] || { mkdir -p "$OUTDIR"; args+=(-o "$OUTDIR/%(uploader_id)s/%(title).120B [%(id)s].%(ext)s"); }
if [ "$have_fmt" -eq 0 ]; then args+=(-f "bv*+ba/b" --merge-output-format mp4); fi

set +e
yt-dlp --no-mtime --newline "${args[@]}" "$@"
rc=$?
set -e

if [ "$rc" -ne 0 ]; then
  case "$(yt-dlp --version 2>/dev/null)" in "") : ;; esac
  echo >&2
  echo "yt-dlp failed (exit $rc). Common causes on this VM:" >&2
  echo "  * 'Sign in to confirm you're not a bot'  -> datacenter IP; export cookies to $COOKIES" >&2
  echo "  * 'No supported JavaScript runtime'      -> this wrapper passes --js-runtimes node; check 'node -v'" >&2
  echo "  * PO-token lines missing                 -> scripts/bgutil-pot.sh status" >&2
fi
exit "$rc"
