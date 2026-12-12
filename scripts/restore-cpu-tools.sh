#!/usr/bin/env bash
# Restore every CPU-only dependency the vendored skills need, so a fresh session
# does not have to install anything by hand.
#
#   bash scripts/restore-cpu-tools.sh            # fast core (~1–2 min, idempotent)
#   bash scripts/restore-cpu-tools.sh --verify   # only print the status table
#   bash scripts/restore-cpu-tools.sh --with-remotion   # + remotion-starter node_modules
#   bash scripts/restore-cpu-tools.sh --with-ollama     # + ollama binary and the 4 fallback models
#   bash scripts/restore-cpu-tools.sh --all             # everything above
#
# What it covers (skills → tool):
#   cinematic-film            skia-python, numpy, pillow, scipy, espeak-ng, libEGL/libGL
#   ocr, car-reel-style       tesseract CLI + pytesseract
#   watch-video, creator-seo  yt-dlp, youtube-transcript-api, instaloader, gallery-dl
#   beyondgtaclips, ortha-*   opencv-python-headless, yt-dlp
#   creator-seo               jq
#   ltx-2                     repo clone only (the 22B model needs a GPU; see skills/ltx-2)
#
# Heavy, GPU-flavoured stacks (ComfyUI, FaceFusion, OpenCut, Open-Sora, OpenMontage,
# Lemo-Opuscar) are NOT restored here: each has its own installer and multi-GB clones,
# and setup.sh's [6/8]–[8/8] sections hold them. See docs/cpu-toolchain.md.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REQ="$SCRIPT_DIR/requirements-cpu.txt"
VERIFY_ONLY=0
WITH_REMOTION=0
WITH_OLLAMA=0

for arg in "$@"; do
  case "$arg" in
    --verify) VERIFY_ONLY=1 ;;
    --with-remotion) WITH_REMOTION=1 ;;
    --with-ollama) WITH_OLLAMA=1 ;;
    --all) WITH_REMOTION=1; WITH_OLLAMA=1 ;;
    -h|--help) awk 'NR>1 && /^#/ {sub(/^# ?/, ""); print; next} NR>1 {exit}' "$0"; exit 0 ;;
    *) echo "unknown flag: $arg" >&2; exit 2 ;;
  esac
done

[ -f "$REQ" ] || { echo "missing $REQ" >&2; exit 1; }
command -v python3 >/dev/null || { echo "python3 not found" >&2; exit 1; }
if [ "$(id -u)" -eq 0 ]; then SUDO=""; else SUDO="sudo"; fi

PY_MISSING=()
for mod in skia numpy PIL scipy yt_dlp cv2 pytesseract youtube_transcript_api instaloader gallery_dl defusedxml requests; do
  python3 -c "import $mod" >/dev/null 2>&1 || PY_MISSING+=("$mod")
done

APT_WANT=(libegl1 libgl1 libglvnd0 espeak-ng tesseract-ocr tesseract-ocr-eng tesseract-ocr-hin imagemagick jq)
APT_MISSING=()
for pkg in "${APT_WANT[@]}"; do
  dpkg -s "$pkg" >/dev/null 2>&1 || APT_MISSING+=("$pkg")
done

status() { printf '  %-9s %s\n' "$1" "$2"; }

if [ "$VERIFY_ONLY" = "1" ]; then
  echo "CPU toolchain status (python3 $(python3 -V 2>&1 | awk '{print $2}')):"
  for mod in skia numpy PIL scipy yt_dlp cv2 pytesseract youtube_transcript_api instaloader gallery_dl defusedxml requests; do
    if python3 -c "import $mod" >/dev/null 2>&1; then status ok "$mod"; else status MISSING "$mod"; fi
  done
  for bin in ffmpeg ffprobe espeak-ng tesseract convert jq; do
    if command -v "$bin" >/dev/null 2>&1; then status ok "$bin"; else status MISSING "$bin"; fi
  done
  [ -d "$HOME/LTX-2" ] && status ok "~/LTX-2 (code only)" || status "--  ~/LTX-2 not cloned"
  exit 0
fi

# --- apt: Skia's GL libs, espeak-ng, tesseract(+hin), imagemagick, jq ---
if [ ${#APT_MISSING[@]} -gt 0 ]; then
  echo "==> apt: ${APT_MISSING[*]}"
  $SUDO apt-get update -qq >/dev/null 2>&1 || true
  DEBIAN_FRONTEND=noninteractive $SUDO apt-get install -y -qq "${APT_MISSING[@]}" >/dev/null 2>&1 \
    || echo "WARNING: apt install failed for: ${APT_MISSING[*]}" >&2
fi

# --- pip: the CPU skill stack, into the user site so plain `python3` works ---
if [ ${#PY_MISSING[@]} -gt 0 ]; then
  echo "==> pip: ${PY_MISSING[*]}"
  if ! python3 -m pip install --user --quiet --disable-pip-version-check -r "$REQ" 2>/tmp/cpu-pip.err; then
    # Some images mark the system Python externally managed (PEP 668).
    if grep -qi "externally-managed" /tmp/cpu-pip.err; then
      echo "    system python is externally managed; retrying with --break-system-packages"
      python3 -m pip install --user --break-system-packages --quiet --disable-pip-version-check -r "$REQ" \
        || echo "WARNING: pip install failed; see /tmp/cpu-pip.err" >&2
    else
      echo "WARNING: pip install failed; see /tmp/cpu-pip.err" >&2
    fi
  fi
fi

# --- LTX-2: code only. The model itself needs a GPU, see skills/ltx-2 ---
if [ "${WITH_LTX2:-1}" = "1" ] && [ ! -d "$HOME/LTX-2" ]; then
  echo "==> cloning Lightricks/LTX-2 (code + docs only, no weights)"
  git clone --depth 1 --quiet https://github.com/Lightricks/LTX-2.git "$HOME/LTX-2" \
    || echo "WARNING: LTX-2 clone failed; skills/ltx-2 still documents the commands" >&2
fi

# --- Remotion (optional): react-rendered video ---
if [ "$WITH_REMOTION" = "1" ] && [ -f "$SCRIPT_DIR/remotion-starter/package.json" ]; then
  if [ ! -d "$SCRIPT_DIR/remotion-starter/node_modules" ]; then
    echo "==> remotion-starter: npm install"
    ( cd "$SCRIPT_DIR/remotion-starter" && npm install --no-audit --no-fund >/dev/null 2>&1 ) \
      || echo "WARNING: remotion npm install failed" >&2
  fi
fi

# --- Ollama (optional): the local fallback models in config/opencode.json ---
if [ "$WITH_OLLAMA" = "1" ]; then
  if ! command -v ollama >/dev/null 2>&1; then
    echo "==> installing ollama"
    curl -fsSL https://ollama.com/install.sh | sh >/dev/null 2>&1 \
      || echo "WARNING: ollama install failed" >&2
  fi
  if command -v ollama >/dev/null 2>&1; then
    for m in qwen2.5vl:3b qwen2.5:7b qwen2.5-coder:7b llama3.1:8b; do
      ollama list 2>/dev/null | awk '{print $1}' | grep -qx "$m" || {
        echo "==> ollama pull $m"; ollama pull "$m" >/dev/null 2>&1 || echo "WARNING: pull $m failed" >&2; }
    done
  fi
fi

# --- report ---
missing=0
echo "==> CPU toolchain:"
for mod in skia numpy PIL scipy yt_dlp cv2 pytesseract youtube_transcript_api instaloader gallery_dl defusedxml requests; do
  if python3 -c "import $mod" >/dev/null 2>&1; then status ok "$mod"; else status MISSING "$mod"; missing=1; fi
done
for bin in ffmpeg ffprobe espeak-ng tesseract convert jq; do
  if command -v "$bin" >/dev/null 2>&1; then status ok "$bin"; else status MISSING "$bin"; missing=1; fi
done
[ -d "$HOME/LTX-2" ] && status ok "~/LTX-2 (code only)" || status "--  ~/LTX-2 not cloned (WITH_LTX2=0)"

if [ "$missing" = "0" ]; then
  echo "==> CPU toolchain ready (nothing else to install)"
  echo "    film smoke test: python3 $HOME/.config/opencode/skill/cinematic-film/scripts/check_setup.py"
  exit 0
fi
echo "==> CPU toolchain INCOMPLETE — fix the MISSING lines above before promising a render" >&2
exit 1
