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

# ---------------------------------------------------------------------------
# Gemini (sirf EK key) + Chatterbox backup — user ka 2026-12-05 wala plan.
#
# Key kahan se milegi: Google AI Studio (aistudio.google.com) -> "Get API
# key". Ek hi free key kaafi hai (10 requests/din); koi paid API nahi.
# Key app ko do tareekon se mil sakti hai:
#   1. GitHub repo secret / env var:  GEMINI_API_KEY
#   2. Local file: repo ke root me `.gemini_key` (ek line me sirf key)
# Key na ho to app purane tareeke se chalega (NLLB + Edge TTS).
# ---------------------------------------------------------------------------


def _load_gemini_key() -> str:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if key:
        return key
    key_file = ROOT / ".gemini_key"
    try:
        return key_file.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


GEMINI_API_KEY = _load_gemini_key()
GEMINI_TRANSLATE_MODEL = os.getenv(
    "DUB_GEMINI_TRANSLATE_MODEL", "gemini-3.5-flash-lite"
)
# Gemini TTS models, in order of preference. The 2.5/3.1 preview TTS models
# shut down on 18 Dec 2026; 3.8 Flash-Lite is the free-tier workhorse and
# 3.8 Flash is the higher-fidelity fallback (both GA since 22 Sep 2026).
# Each model has its OWN free daily request quota, so the router can move to
# the next model when one is exhausted instead of dropping straight to
# Chatterbox.
GEMINI_TTS_MODELS = [
    name.strip()
    for name in os.getenv(
        "DUB_GEMINI_TTS_MODELS",
        "gemini-3.8-flash-lite-tts,gemini-3.8-flash-tts",
    ).split(",")
    if name.strip()
]
GEMINI_TTS_MODEL = os.getenv(
    "DUB_GEMINI_TTS_MODEL",
    GEMINI_TTS_MODELS[0] if GEMINI_TTS_MODELS else "gemini-3.8-flash-lite-tts",
)

# Free-tier requests/day per TTS model. Used only to warn the user before a
# job starts; Google does not guarantee these numbers.
GEMINI_TTS_FREE_RPD = int(os.getenv("DUB_GEMINI_TTS_FREE_RPD", "10"))
# Never spend the last request of the day: keep one in reserve for a retry.
GEMINI_TTS_RESERVE = int(os.getenv("DUB_GEMINI_TTS_RESERVE", "1"))

# Hard limits of one Gemini TTS request (documented by Google):
# 2 speakers per request, 8192 input tokens, 16384 audio tokens (~10.9 min).
GEMINI_TTS_MAX_SPEAKERS = 2
GEMINI_TTS_MAX_SECONDS = 640.0

# Awaaz ka order: pehle Gemini, quota khatm ho to Chatterbox (GitHub CPU),
# woh bhi na chale to purana Edge TTS. Env se badal sakte ho, e.g.
# DUB_TTS_ORDER=chatterbox,gemini,edge
TTS_ORDER = [
    name.strip()
    for name in os.getenv("DUB_TTS_ORDER", "gemini,chatterbox,edge").split(",")
    if name.strip()
]

# Gemini TTS scene batching (ek request me max 2 speakers hote hain).
# 8 s se chhota gap scene break nahi mana jata — warna reel ke normal pauses
# har 2 second par nayi request bana dete hain.
TTS_GROUP_GAP_SECONDS = float(os.getenv("DUB_TTS_GROUP_GAP", "8.0"))
# 3500 chars / 480 s se ek 1-3 minute ka reel EK hi request me chala jata hai.
# (Pehle 1500/180 tha, jisse 2-3 min ka reel bewajah 2 requests me toot jata tha.)
TTS_GROUP_MAX_CHARS = int(os.getenv("DUB_TTS_GROUP_MAX_CHARS", "3500"))
TTS_GROUP_MAX_SECONDS = float(os.getenv("DUB_TTS_GROUP_MAX_SECONDS", "480"))
# Itni ya kam lines wale side characters seedha fallback par jayenge, taaki
# Gemini ka quota main characters ke liye bache. 0 = band (default), kyunki
# jab Chatterbox install nahi hai to side characters Edge par chale jate hain
# aur ek hi scene me do bilkul alag awaazein aa jati hain.
TTS_MINOR_SPEAKER_MAX_LINES = int(os.getenv("DUB_TTS_MINOR_MAX_LINES", "0"))

# Chatterbox (GitHub CPU wala backup) — iske liye KOI key nahi lagti;
# model Hugging Face se free download hokar runner par hi chalta hai.
# Dedicated Hindi finetune (MIT) general 23-language model se behtar Hindi
# deta hai. Roman Hinglish nahi, Devanagari text chahiye.
CHATTERBOX_MODEL = os.getenv(
    "DUB_CHATTERBOX_MODEL", "ResembleAI/Chatterbox-Multilingual-hi"
)
CHATTERBOX_EXAGGERATION = float(os.getenv("DUB_CHATTERBOX_EXAGGERATION", "0.5"))
# 0.0 = reference clip ki bhasha ka accent transfer nahi hota.
CHATTERBOX_CFG_WEIGHT = float(os.getenv("DUB_CHATTERBOX_CFG", "0.0"))
# Alag venv: chatterbox-tts ko numpy<2 / torch 2.6 / transformers 5.2 chahiye,
# jo open-dubbing ke venv (numpy 2.x, torch 2.7) ko tod dete hain.
CHATTERBOX_VENV = Path(os.getenv("DUB_CHATTERBOX_VENV", ROOT / "venvs" / "chatterbox"))
CHATTERBOX_WORKER = ROOT / "scripts" / "chatterbox_worker.py"
# Har speaker ka 10-second reference clip yahan banta hai (local only).
VOICE_REFERENCE_DIR = Path(
    os.getenv("DUB_VOICE_REFERENCES", ROOT / "data" / "voice_references")
)
VOICE_REFERENCE_DIR.mkdir(parents=True, exist_ok=True)
# Itne second se chhota reference clip clone ke liye kaafi nahi hota.
VOICE_REFERENCE_MIN_SECONDS = float(os.getenv("DUB_VOICE_REF_MIN", "6"))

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
