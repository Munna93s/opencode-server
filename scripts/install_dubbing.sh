#!/usr/bin/env bash
set -euo pipefail

# Install (or repair) the free Hindi dubbing stack.
#
#   scripts/install_dubbing.sh                    # venv + python deps + speaker models
#   scripts/install_dubbing.sh --with-models      # + whisper / NLLB / age-gender (~5 GB)
#   scripts/install_dubbing.sh --with-chatterbox  # + Chatterbox TTS in its own venv (~3 GB)
#   scripts/install_dubbing.sh --with-models --with-chatterbox
#
# Everything installed here is free:
#   open-dubbing   Apache-2.0  (dubbing pipeline)
#   edge-tts       GPL-3.0     (free Microsoft Hindi voices, no key)
#   pyannote        MIT        (speaker diarization, models via ModelScope mirror)
#   faster-whisper  MIT        (speech to text)
#   NLLB-600M       CC-BY-NC   (translation)
#   demucs          MIT        (music/vocal split)
#   Chatterbox      MIT        (optional natural Hindi voice, no API key)
#
# Gemini TTS (best natural voice) needs one free key but no install step —
# set GEMINI_API_KEY or put it in .gemini_key. Without it the app uses
# Chatterbox (if installed) or Edge TTS.
#
# Idempotent: safe to re-run.

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$ROOT_DIR/venvs/dubbing"
PY="$VENV/bin/python"
MODELS="$ROOT_DIR/models/pyannote"
CB_VENV="$ROOT_DIR/venvs/chatterbox"
CB_PY="$CB_VENV/bin/python"

WITH_MODELS=0
WITH_CHATTERBOX=0
for arg in "$@"; do
  [[ "$arg" == "--with-models" ]] && WITH_MODELS=1
  [[ "$arg" == "--with-chatterbox" ]] && WITH_CHATTERBOX=1
done

echo "==> Hindi dubbing stack"
echo "    root: $ROOT_DIR"

# --- uv -------------------------------------------------------------------
if ! command -v uv >/dev/null 2>&1; then
  if [ -x "$HOME/.local/bin/uv" ]; then
    export PATH="$HOME/.local/bin:$PATH"
  else
    echo "==> installing uv"
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
  fi
fi

# --- venv -----------------------------------------------------------------
if [ ! -x "$PY" ]; then
  echo "==> creating python 3.11 venv (open-dubbing needs 3.11/3.12)"
  uv venv --python 3.11 "$VENV"
fi

echo "==> python packages"
uv pip install --python "$PY" \
  open-dubbing yt-dlp fastapi uvicorn python-multipart matplotlib

# open-dubbing pins edge-tts==6.1.12, which Microsoft's endpoint now rejects
# with HTTP 403 (it needs the newer Sec-MS-GEC token). 7.x is API compatible.
echo "==> edge-tts 7.x (6.1.12 is blocked by Microsoft, HTTP 403)"
uv pip install --python "$PY" "edge-tts>=7.4.2"

# CPU-only torch: the default wheel pulls a CUDA build that fails on this VM.
if ! "$PY" -c "import torch, torchaudio; assert hasattr(torchaudio, 'AudioMetaData')" >/dev/null 2>&1; then
  echo "==> installing CPU torch 2.7.0"
  uv pip install --python "$PY" \
    --index-url https://download.pytorch.org/whl/cpu \
    "torch==2.7.0+cpu" "torchaudio==2.7.0+cpu"
fi

# --- pyannote models (gated on HF, free on ModelScope) --------------------
if [ ! -f "$MODELS/segmentation-3.0/pytorch_model.bin" ]; then
  echo "==> downloading pyannote models from the ModelScope mirror"
  "$PY" - "$MODELS" <<'PY'
import os
import sys
import urllib.request

base = "https://www.modelscope.cn/api/v1/models/{model}/repo?Revision=master&FilePath={path}"
root = sys.argv[1]

jobs = [
    ("pyannote/speaker-diarization-3.1", "config.yaml", "diarization-3.1/config.yaml"),
    ("pyannote/segmentation-3.0", "config.yaml", "segmentation-3.0/config.yaml"),
    ("pyannote/segmentation-3.0", "pytorch_model.bin", "segmentation-3.0/pytorch_model.bin"),
    ("pyannote/wespeaker-voxceleb-resnet34-LM", "config.yaml", "embedding-wespeaker/config.yaml"),
    ("pyannote/wespeaker-voxceleb-resnet34-LM", "pytorch_model.bin", "embedding-wespeaker/pytorch_model.bin"),
]
for model, path, rel in jobs:
    dest = os.path.join(root, rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    urllib.request.urlretrieve(base.format(model=model, path=path), dest)
    print(f"    {rel}  {os.path.getsize(dest)/1e6:.1f} MB")

cfg_path = os.path.join(root, "diarization-3.1/config.yaml")
text = open(cfg_path).read()
text = text.replace("embedding: pyannote/wespeaker-voxceleb-resnet34-LM", f"embedding: {root}/embedding-wespeaker")
text = text.replace("segmentation: pyannote/segmentation-3.0", f"segmentation: {root}/segmentation-3.0")
open(cfg_path, "w").write(text)
print("    config.yaml patched to local paths")
PY
fi

# --- optional model warm-up ----------------------------------------------
if [ "$WITH_MODELS" == "1" ]; then
  echo "==> downloading whisper-medium, NLLB-600M and the age/gender model (~5 GB)"
  "$PY" - <<'PY'
from huggingface_hub import snapshot_download

snapshot_download("Systran/faster-whisper-medium", allow_patterns=["*.bin", "*.json", "*.txt"])
# NLLB ships pytorch_model.bin (not safetensors); without *.bin the model folder
# looks complete but has no weights and translation dies with a NoneType error.
snapshot_download(
    "facebook/nllb-200-distilled-600M",
    allow_patterns=["*.bin", "*.safetensors", "*.json", "*.model", "*.txt", "*.md"],
)
snapshot_download("audeering/wav2vec2-large-robust-24-ft-age-gender")
print("models ready")
PY
fi

# --- optional Chatterbox TTS (separate venv) ------------------------------
if [ "$WITH_CHATTERBOX" == "1" ]; then
  echo "==> Chatterbox TTS (separate venv: numpy<2 / torch 2.6 / transformers 5.2)"
  if [ ! -x "$CB_PY" ]; then
    uv venv --python 3.11 "$CB_VENV"
  fi
  if ! "$CB_PY" -c "import chatterbox" >/dev/null 2>&1; then
    echo "==> CPU torch 2.6.0 for Chatterbox"
    uv pip install --python "$CB_PY" \
      --index-url https://download.pytorch.org/whl/cpu \
      "torch==2.6.0+cpu" "torchaudio==2.6.0+cpu"
    echo "==> chatterbox-tts"
    uv pip install --python "$CB_PY" \
      "numpy<2" "chatterbox-tts==0.1.7" "transformers==5.2.0" \
      || echo "WARNING: chatterbox-tts install failed (Gemini/Edge still work)" >&2
  fi
  # Optional roman -> Devanagari (default off; see DUB_CHATTERBOX_DEVANAGARI).
  "$CB_PY" -c "import indic_transliteration" >/dev/null 2>&1 \
    || uv pip install --python "$CB_PY" indic-transliteration >/dev/null 2>&1 || true
  "$CB_PY" - <<'PY' || echo "WARNING: Chatterbox import failed" >&2
import chatterbox, torch, torchaudio  # noqa
print("    chatterbox ok; torch", torch.__version__)
PY
fi

# --- convenience command --------------------------------------------------
chmod +x "$ROOT_DIR/scripts/hindi_dub.sh" "$ROOT_DIR/scripts/chatterbox_worker.py" 2>/dev/null || true
mkdir -p "$HOME/.local/bin"
ln -sf "$ROOT_DIR/scripts/hindi_dub.sh" "$HOME/.local/bin/hindi-dub"
echo "    command ready: hindi-dub start|stop|status|url"

echo "==> verify"
"$PY" - <<'PY'
import open_dubbing, edge_tts, fastapi, torch, torchaudio, faster_whisper, demucs  # noqa
print("    imports ok; torch", torch.__version__)
PY
if [ -x "$CB_PY" ]; then
  echo "    chatterbox venv: $CB_VENV (worker: scripts/chatterbox_worker.py)"
fi
echo "==> Start the app: scripts/hindi_dub.sh start --tunnel"
