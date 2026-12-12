#!/usr/bin/env bash
# Restore every CPU-runnable dependency the vendored skills need, so a fresh
# session does not have to install anything by hand. GPU stacks (ComfyUI,
# FaceFusion, Open-Sora) stay out on purpose — they live in setup.sh's old
# [6/8]-[8/8] sections behind the exit, see docs/cpu-toolchain.md.
#
#   bash scripts/restore-cpu-tools.sh              # everything CPU (default)
#   bash scripts/restore-cpu-tools.sh --core-only  # apt+pip+LTX clone+remotion+ollama (fast)
#   bash scripts/restore-cpu-tools.sh --verify     # status table only, installs nothing
#   bash scripts/restore-cpu-tools.sh --with-ollama  # also pull qwen2.5-coder:7b + llama3.1:8b
#   SKIP_HEAVY_STACKS=1 bash scripts/restore-cpu-tools.sh   # skip the 4 editor stacks
#
# Default tier contents:
#   apt/pip core ........ skia, numpy, pillow, scipy, yt-dlp, opencv, pytesseract,
#                          youtube-transcript-api, instaloader, gallery-dl, defusedxml,
#                          requests + libEGL/libGL, espeak-ng, tesseract(+hin),
#                          imagemagick, jq  (requirements-cpu.txt)
#   remotion-starter .... node_modules (CPU render)
#   ollama .............. binary + qwen2.5:7b (rate-limit fallback) + qwen2.5vl:3b
#                          (image-vision fallback). The other two models in
#                          config/opencode.json are --with-ollama extras.
#   stacks .............. OpenMontage, Lemo-Opuscar, NeonClipping, OpenCut
#                          (each has its own installer; see scripts/install_*.sh)
#   LTX-2 ............... repo clone to ~/LTX-2 (code only — 22B needs a GPU)
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REQ="$SCRIPT_DIR/requirements-cpu.txt"
VERIFY_ONLY=0
CORE_ONLY=0
EXTRA_OLLAMA=0

for arg in "$@"; do
  case "$arg" in
    --verify) VERIFY_ONLY=1 ;;
    --core-only) CORE_ONLY=1 ;;
    --with-ollama) EXTRA_OLLAMA=1 ;;
    --with-remotion) : ;;            # accepted for compatibility; remotion is default now
    --all) EXTRA_OLLAMA=1 ;;         # default tier + the two extra ollama models
    -h|--help) awk 'NR>1 && /^#/ {sub(/^# ?/, ""); print; next} NR>1 {exit}' "$0"; exit 0 ;;
    *) echo "unknown flag: $arg" >&2; exit 2 ;;
  esac
done

[ -f "$REQ" ] || { echo "missing $REQ" >&2; exit 1; }
command -v python3 >/dev/null || { echo "python3 not found" >&2; exit 1; }
if [ "$(id -u)" -eq 0 ]; then SUDO=""; else SUDO="sudo"; fi

core_modules=(skia numpy PIL scipy yt_dlp cv2 pytesseract youtube_transcript_api instaloader gallery_dl defusedxml requests)
core_bins=(ffmpeg ffprobe espeak-ng tesseract convert jq)
ollama_models_default=(qwen2.5:7b qwen2.5vl:3b)
ollama_models_extra=(qwen2.5-coder:7b llama3.1:8b)

status() { printf '  %-9s %s\n' "$1" "${2:-}"; }

ollama_has() {  # $1 = model name
  command -v ollama >/dev/null 2>&1 || return 1
  ollama list 2>/dev/null | awk 'NR>1{print $1}' | grep -qx "$1"
}

if [ "$VERIFY_ONLY" = "1" ]; then
  echo "CPU toolchain status (python3 $(python3 -V 2>&1 | awk '{print $2}')):"
  miss=0
  for mod in "${core_modules[@]}"; do
    if python3 -c "import $mod" >/dev/null 2>&1; then status ok "$mod"; else status MISSING "$mod"; miss=1; fi
  done
  for bin in "${core_bins[@]}"; do
    if command -v "$bin" >/dev/null 2>&1; then status ok "$bin"; else status MISSING "$bin"; miss=1; fi
  done
  if [ -d "$SCRIPT_DIR/remotion-starter/node_modules" ]; then status ok "remotion node_modules"; else status "--  remotion node_modules missing"; fi
  command -v ollama >/dev/null 2>&1 && status ok "ollama binary" || status "--  ollama binary missing"
  for m in "${ollama_models_default[@]}" "${ollama_models_extra[@]}"; do
    ollama_has "$m" && status ok "ollama $m" || status "--  ollama $m not pulled"
  done
  for d in "$HOME/OpenMontage" "$HOME/lemo-opuscar" "$SCRIPT_DIR/neonclipping" "$SCRIPT_DIR/OpenCut" "$SCRIPT_DIR/OpenCut-classic"; do
    [ -d "$d" ] && status ok "$d" || status "--  $d missing"
  done
  [ -d "$HOME/LTX-2" ] && status ok "~/LTX-2 (code only)" || status "--  ~/LTX-2 not cloned"
  exit $miss
fi

# --- apt: Skia's GL libs, espeak-ng, tesseract(+hin), imagemagick, jq ---
APT_WANT=(libegl1 libgl1 libglvnd0 espeak-ng tesseract-ocr tesseract-ocr-eng tesseract-ocr-hin imagemagick jq)
APT_MISSING=()
for pkg in "${APT_WANT[@]}"; do
  dpkg -s "$pkg" >/dev/null 2>&1 || APT_MISSING+=("$pkg")
done
if [ ${#APT_MISSING[@]} -gt 0 ]; then
  echo "==> apt: ${APT_MISSING[*]}"
  $SUDO apt-get update -qq >/dev/null 2>&1 || true
  DEBIAN_FRONTEND=noninteractive $SUDO apt-get install -y -qq "${APT_MISSING[@]}" >/dev/null 2>&1 \
    || echo "WARNING: apt install failed for: ${APT_MISSING[*]}" >&2
fi

# --- pip: the CPU skill stack, into the user site so plain `python3` works ---
PY_MISSING=()
for mod in "${core_modules[@]}"; do
  python3 -c "import $mod" >/dev/null 2>&1 || PY_MISSING+=("$mod")
done
if [ ${#PY_MISSING[@]} -gt 0 ]; then
  echo "==> pip: ${PY_MISSING[*]}"
  if ! python3 -m pip install --user --quiet --disable-pip-version-check -r "$REQ" 2>/tmp/cpu-pip.err; then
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

# --- Remotion (CPU render): node_modules on demand ---
if [ ! -d "$SCRIPT_DIR/remotion-starter/node_modules" ] && [ -f "$SCRIPT_DIR/remotion-starter/package.json" ]; then
  echo "==> remotion-starter: npm install"
  ( cd "$SCRIPT_DIR/remotion-starter" && npm install --no-audit --no-fund >/dev/null 2>&1 ) \
    || echo "WARNING: remotion npm install failed" >&2
fi

# --- Ollama: binary + the models the fallback chain actually uses ---
# rate-limit-fallback.json ends at ollama qwen2.5:7b; image-vision's vision.sh
# falls back to ollama REST qwen2.5vl:3b. The coder/llama models are manual picks only.
if ! command -v ollama >/dev/null 2>&1; then
  echo "==> installing ollama"
  curl -fsSL https://ollama.com/install.sh | sh >/dev/null 2>&1 \
    || echo "WARNING: ollama install failed" >&2
fi
if command -v ollama >/dev/null 2>&1; then
  # Keep the models in $HOME/.ollama/models so actions/cache can restore them
  # (the systemd unit stores under /usr/share/ollama, which the cache cannot
  # write back). Run our own server with that dir; drop the system copy.
  export OLLAMA_MODELS="${OLLAMA_MODELS:-$HOME/.ollama/models}"
  mkdir -p "$OLLAMA_MODELS" /tmp/opencode
  if systemctl is-active --quiet ollama 2>/dev/null; then
    echo "==> switching ollama to cacheable models dir ($OLLAMA_MODELS)"
    $SUDO systemctl stop ollama >/dev/null 2>&1 || true
    sleep 1
  fi
  if ! curl -fsS --max-time 3 http://127.0.0.1:11434/api/version >/dev/null 2>&1; then
    echo "==> starting ollama serve (OLLAMA_MODELS=$OLLAMA_MODELS)"
    setsid nohup ollama serve >>/tmp/opencode/ollama.log 2>&1 &
    for _ in $(seq 1 15); do
      curl -fsS --max-time 2 http://127.0.0.1:11434/api/version >/dev/null 2>&1 && break
      sleep 1
    done
  fi
  # Reclaim the system-path copy the installer made (now unused).
  if [ -d /usr/share/ollama/.ollama/models ] && [ "$OLLAMA_MODELS" != "/usr/share/ollama/.ollama/models" ]; then
    $SUDO rm -rf /usr/share/ollama/.ollama/models/* >/dev/null 2>&1 || true
  fi
  pull_models=("${ollama_models_default[@]}")
  [ "$EXTRA_OLLAMA" = "1" ] && pull_models+=("${ollama_models_extra[@]}")
  for m in "${pull_models[@]}"; do
    if ollama_has "$m"; then
      echo "    ollama $m already present"
    else
      echo "==> ollama pull $m"
      ollama pull "$m" >/dev/null 2>&1 || echo "WARNING: pull $m failed" >&2
    fi
  done
fi

# --- Heavy CPU stacks (each has its own installer; all warn-only) ---
run_stack() {  # $1 = label, $2 = script, $3 = skip-if-dir
  if [ -n "${3:-}" ] && [ -d "$3" ]; then
    echo "    $1 already installed ($3) — skipping"
    return 0
  fi
  echo "==> $1"
  local log="/tmp/opencode/$(echo "$1" | tr ' /' '__').log"
  mkdir -p /tmp/opencode
  if bash "$2" >>"$log" 2>&1; then
    echo "    $1 ok (log: $log)"
  else
    echo "WARNING: $1 failed — see $log" >&2
  fi
}

if [ "$CORE_ONLY" != "1" ] && [ "${SKIP_HEAVY_STACKS:-0}" != "1" ]; then
  run_stack "OpenMontage"  "$SCRIPT_DIR/scripts/install_openmontage.sh"   "$HOME/OpenMontage/.venv"
  run_stack "Lemo-Opuscar" "$SCRIPT_DIR/scripts/install_lemo_opuscar.sh" "$HOME/lemo-opuscar/core"
  run_stack "NeonClipping" "$SCRIPT_DIR/scripts/install_neonclipping.sh" "$SCRIPT_DIR/neonclipping/.venv"
  run_stack "OpenCut"      "$SCRIPT_DIR/scripts/install_opencut.sh"      "$SCRIPT_DIR/OpenCut-classic/node_modules" 
fi

# --- report ---
missing=0
echo "==> CPU toolchain:"
for mod in "${core_modules[@]}"; do
  if python3 -c "import $mod" >/dev/null 2>&1; then status ok "$mod"; else status MISSING "$mod"; missing=1; fi
done
for bin in "${core_bins[@]}"; do
  if command -v "$bin" >/dev/null 2>&1; then status ok "$bin"; else status MISSING "$bin"; missing=1; fi
done
[ -d "$SCRIPT_DIR/remotion-starter/node_modules" ] && status ok "remotion node_modules" || status "--  remotion node_modules missing"
command -v ollama >/dev/null 2>&1 && status ok "ollama binary" || status "--  ollama binary missing"
for m in "${ollama_models_default[@]}"; do
  ollama_has "$m" && status ok "ollama $m" || status "--  ollama $m not pulled"
done
[ "$CORE_ONLY" != "1" ] && {
  for d in "$HOME/OpenMontage" "$HOME/lemo-opuscar" "$SCRIPT_DIR/neonclipping" "$SCRIPT_DIR/OpenCut"; do
    [ -d "$d" ] && status ok "$d" || status "--  $d missing"
  done
}
[ -d "$HOME/LTX-2" ] && status ok "~/LTX-2 (code only)" || status "--  ~/LTX-2 not cloned (WITH_LTX2=0)"

if [ "$missing" = "0" ]; then
  echo "==> CPU toolchain ready (nothing else to install)"
  echo "    film smoke test: python3 $HOME/.config/opencode/skill/cinematic-film/scripts/check_setup.py"
  exit 0
fi
echo "==> CPU toolchain INCOMPLETE — fix the MISSING lines above before promising a render" >&2
exit 1
