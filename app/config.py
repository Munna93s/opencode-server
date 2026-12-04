"""Paths and settings for the free Hindi dubbing app."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

MODELS_DIR = Path(os.getenv("DUB_MODELS_DIR", ROOT / "models"))
JOBS_DIR = Path(os.getenv("DUB_JOBS_DIR", ROOT / "data" / "jobs"))
JOBS_DIR.mkdir(parents=True, exist_ok=True)

PYANNOTE_DIR = MODELS_DIR / "pyannote"
PYANNOTE_CONFIG = PYANNOTE_DIR / "diarization-3.1" / "config.yaml"
PYANNOTE_SEGMENTATION = PYANNOTE_DIR / "segmentation-3.0" / "pytorch_model.bin"
PYANNOTE_EMBEDDING = PYANNOTE_DIR / "embedding-wespeaker" / "pytorch_model.bin"

WHISPER_MODEL = os.getenv("DUB_WHISPER", "medium")
NLLB_MODEL = os.getenv("DUB_NLLB", "nllb-200-distilled-600M")
CPU_THREADS = int(os.getenv("DUB_CPU_THREADS", "4"))

# "auto" = Whisper se source bhasha detect karo. Koi bhi ISO 639-3 code
# (eng, spa, fra, deu, ara, zho, jpn ...) manually bhi diya ja sakta hai.
SOURCE_LANG = os.getenv("DUB_SOURCE_LANG", "auto")
TARGET_LANG = "hin"

# open-dubbing is used as the engine; it lives in its own virtualenv.
ENGINE_VENV = Path(os.getenv("DUB_VENV", ROOT / "venvs" / "dubbing"))

STAGES = {
    "queued": ("Queue me hai", 0),
    "detect": ("Video ki bhasha pehchan rahe hain", 3),
    "prepare": ("Video/audio alag kar rahe hain", 5),
    "demucs": ("Background music alag kar rahe hain", 12),
    "diarize": ("Kaun bol raha hai, pata kar rahe hain", 22),
    "stt": ("English transcript bana rahe hain", 34),
    "gender": ("Awaaz ka gender pehchan rahe hain", 42),
    "translate": ("Hindi me translate kar rahe hain", 50),
    "voices": ("Har speaker ko awaaz de rahe hain", 62),
    "tts": ("Hindi awaaz bana rahe hain", 66),
    "mix": ("Mix kar rahe hain (music + Hindi)", 92),
    "render": ("Final video bana rahe hain", 96),
    "done": ("Taiyar hai", 100),
}
