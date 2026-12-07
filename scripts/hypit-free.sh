#!/usr/bin/env bash
# hypit-free.sh — set up a Hypit video project that runs with NO paid API.
#
# Usage:
#   scripts/hypit-free.sh [project-dir]     # default: current directory
#
# What "free" means here:
#   * html.local        — renders code-authored visuals (HTML/CSS/SVG) with the
#                         system Chrome via headless screenshots. No API.
#   * media.local       — ffmpeg/ffprobe encode, probe, cut, mux. No API.
#   * image.opencv.local— local OpenCV for resize/crop/composite. No API.
#   * NO hypihub.* endpoint is added, so no paid model call can be selected.
#
# Anything that needs generated images/video/voice is intentionally absent:
# add a provider + credential later only if the user asks for it.
#
# Safe to re-run. Downloads only free resources (uv venv for OpenCV; Chrome is
# taken from the system when available). Never removes an existing profile.
set -euo pipefail

PROJECT_DIR="${1:-$PWD}"
mkdir -p "$PROJECT_DIR"
cd "$PROJECT_DIR"

if ! command -v hypit >/dev/null 2>&1; then
  echo "ERROR: hypit CLI not found. Run: npm install -g --allow-scripts=koffi,esbuild @hypit/hypit" >&2
  exit 1
fi

# 1) Make sure this directory is a Hypit project.
if [ ! -f package.json ]; then
  printf '{\n  "name": "%s",\n  "private": true,\n  "hypit": { "project": true }\n}\n' \
    "$(basename "$PROJECT_DIR" | tr '[:upper:]' '[:lower:]' | tr -cd 'a-z0-9-')" > package.json
  echo "created package.json (hypit.project = true)"
else
  node -e '
    const fs=require("fs");const p=JSON.parse(fs.readFileSync("package.json","utf8"));
    p.hypit=p.hypit||{};p.hypit.project=true;
    fs.writeFileSync("package.json",JSON.stringify(p,null,2)+"\n");
  '
  echo "package.json: hypit.project = true"
fi

# 2) Pick a Chrome for the renderer. System Chrome avoids a ~150 MB download.
CHROME=""
for c in /usr/bin/google-chrome-stable /usr/bin/google-chrome /usr/bin/chromium /usr/bin/chromium-browser; do
  [ -x "$c" ] && CHROME="$c" && break
done

# 3) Write the free profile if it does not exist yet.
if [ ! -f free ]; then
  python3 - "$CHROME" <<'PY'
import json, sys
chrome = sys.argv[1] if len(sys.argv) > 1 else ""
profile = {
  "format": "hypit.runtime-local@1",
  "dataRoot": ".hypit/runtimes/free",
  "credentials": {"local": {"use": "@hypit/credential-store-local"}},
  "endpoints": {
    "media.local": {"use": "@hypit/media-local"},
    "html.local": {"use": "@hypit/provider-html-local"},
    "image.opencv.local": {"use": "@hypit/provider-image-opencv-local"},
  },
}
if chrome:
    profile["endpoints"]["html.local"]["config"] = {"chromePath": chrome}
json.dump(profile, open("free", "w"), indent=2)
print("created profile: free" + (f" (chrome: {chrome})" if chrome else ""))
PY
else
  echo "profile 'free' already exists — left untouched"
fi

# 4) Select it for this project.
hypit runtime use free >/dev/null && echo "runtime selected: free"

# 5) Prepare the local OpenCV program (uv venv; no paid service contacted).
hypit programs prepare --endpoint image.opencv.local >/dev/null 2>&1 \
  && echo "opencv program ready" \
  || echo "WARNING: opencv prepare failed (image composites may be unavailable)" >&2

# 6) Report.
echo
hypit doctor 2>&1 | sed -n '1,25p'
