"""Chatterbox Multilingual — GitHub CPU par chalne wala backup TTS.

Iske liye KOI API key nahi lagti: ye open-source model (MIT) hai jo
Hugging Face se free download hokar usi machine par chalta hai. Gemini ka
daily quota khatm ho jaye to dubbing ruke nahi — bas dheema chalega.

Do tareeke se chalta hai:

  1. **Worker process (default).** `chatterbox-tts` ko numpy<2 / torch 2.6 /
     transformers 5.2 chahiye, jo dubbing venv se takrata hai. Isliye model
     alag venv (`venvs/chatterbox`) me `scripts/chatterbox_worker.py` ke
     through chalta hai — ek hi baar load, phir JSON-lines par requests.
  2. **In-process.** Agar `chatterbox` isi venv me import ho jaye (custom
     install), seedha yahin chala lete hain.

Reference clip: `<voice_references>/<speaker_id>.wav` milta hai to zero-shot
voice cloning hoti hai (10-15 s clip kaafi hai). Nahi mila to model ki
default awaaz.
"""

import importlib.util
import json
import os
import select
import subprocess
import tempfile
import threading

from . import config

_MODEL = None
_MODEL_LOCK = threading.Lock()

_WORKER = None
_WORKER_LOCK = threading.Lock()
_WORKER_TIMEOUT = int(os.getenv("DUB_CHATTERBOX_TIMEOUT", "1800"))
_REQUEST_ID = 0


class ChatterboxUnavailable(RuntimeError):
    """Chatterbox install/load nahi ho paya — agle fallback par jao."""


def local_available() -> bool:
    """Kya chatterbox isi venv me import ho sakta hai?"""
    try:
        return importlib.util.find_spec("chatterbox") is not None
    except Exception:
        return False


def worker_available() -> bool:
    """Kya alag venv + worker script maujood hain?"""
    python = config.CHATTERBOX_VENV / "bin" / "python"
    return python.exists() and config.CHATTERBOX_WORKER.exists()


def available() -> bool:
    return local_available() or worker_available()


def reference_for_speaker(speaker_id: str | None) -> str | None:
    """Speaker ka reference clip dhundo (wav/mp3/m4a)."""
    if not speaker_id:
        return None
    base = config.VOICE_REFERENCE_DIR
    for ext in (".wav", ".mp3", ".m4a", ".flac"):
        path = base / f"{speaker_id}{ext}"
        if path.exists() and path.stat().st_size > 0:
            return str(path)
    return None


# ---------------------------------------------------------------------------
# In-process path
# ---------------------------------------------------------------------------

def _load_local_model():
    global _MODEL
    if _MODEL is not None:
        return _MODEL
    with _MODEL_LOCK:
        if _MODEL is not None:
            return _MODEL
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS

        _MODEL = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
        return _MODEL


def _synth_local(text, out_path, language_id, exaggeration, cfg_weight, reference_audio):
    model = _load_local_model()
    import torchaudio

    wav = model.generate(
        text,
        language_id=language_id,
        audio_prompt_path=reference_audio,
        exaggeration=exaggeration,
        cfg_weight=cfg_weight,
    )
    fd, raw = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        torchaudio.save(raw, wav, model.sr)
        _to_mp3(raw, out_path)
    finally:
        if os.path.exists(raw):
            os.remove(raw)
    return out_path


# ---------------------------------------------------------------------------
# Worker path
# ---------------------------------------------------------------------------

def _worker_python() -> str:
    return str(config.CHATTERBOX_VENV / "bin" / "python")


def _start_worker():
    global _WORKER
    if _WORKER is not None and _WORKER.poll() is None:
        return _WORKER
    if not worker_available():
        raise ChatterboxUnavailable(
            "chatterbox venv nahi hai — `scripts/install_dubbing.sh --with-chatterbox`"
        )
    env = dict(os.environ)
    # Model cache GitHub runner par /models jaisi jagah rakho (space bachao).
    env.setdefault("HF_HOME", str(config.ROOT / "models" / "hf"))
    _WORKER = subprocess.Popen(
        [_worker_python(), str(config.CHATTERBOX_WORKER)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=None,  # worker ke logs app ke log me aayein
        text=True,
        bufsize=1,
        env=env,
    )
    return _WORKER


def _stop_worker():
    global _WORKER
    if _WORKER is None:
        return
    try:
        _WORKER.kill()
    except Exception:
        pass
    _WORKER = None


def _readline_with_timeout(stream, timeout):
    ready, _, _ = select.select([stream], [], [], timeout)
    if not ready:
        raise ChatterboxUnavailable(f"chatterbox worker {timeout}s me jawab nahi diya")
    line = stream.readline()
    if not line:
        raise ChatterboxUnavailable("chatterbox worker band ho gaya")
    return line


def _synth_worker(text, out_path, language_id, exaggeration, cfg_weight, reference_audio):
    global _REQUEST_ID
    with _WORKER_LOCK:
        worker = _start_worker()
        _REQUEST_ID += 1
        request_id = _REQUEST_ID
        payload = {
            "id": request_id,
            "text": text,
            "out": out_path,
            "language_id": language_id,
            "exaggeration": exaggeration,
            "cfg_weight": cfg_weight,
            "reference_audio": reference_audio,
        }
        try:
            worker.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
            worker.stdin.flush()
            line = _readline_with_timeout(worker.stdout, _WORKER_TIMEOUT)
        except (BrokenPipeError, OSError, ValueError) as exc:
            _stop_worker()
            raise ChatterboxUnavailable(f"chatterbox worker likha nahi ja saka: {exc}") from exc

        try:
            response = json.loads(line)
        except json.JSONDecodeError as exc:
            _stop_worker()
            raise ChatterboxUnavailable(f"chatterbox worker ka jawab kharab: {line[:200]}") from exc

        if not response.get("ok"):
            # Generation error (bad text, OOM) — worker zinda hai, dobara try kar sakte hain.
            raise ChatterboxUnavailable(str(response.get("error") or "chatterbox fail"))
        if not os.path.exists(out_path) or os.path.getsize(out_path) == 0:
            raise ChatterboxUnavailable("chatterbox ne khaali file banayi")
        return out_path


# ---------------------------------------------------------------------------

def _to_mp3(wav_path, out_path):
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", wav_path,
            "-c:a", "libmp3lame", "-b:a", "192k", out_path,
        ],
        check=True,
    )
    return out_path


def synth_line(
    text: str,
    output_filename: str,
    *,
    language_id: str = "hi",
    exaggeration: float = 0.5,
    cfg_weight: float = 0.0,
    reference_audio: str | None = None,
    speaker_id: str | None = None,
) -> str:
    """Ek line ki awaaz banakar `output_filename` (mp3) me likho."""
    text = (text or "").strip()
    if not text:
        raise ChatterboxUnavailable("khaali text")
    reference_audio = reference_audio or reference_for_speaker(speaker_id)

    if local_available():
        try:
            return _synth_local(
                text, output_filename, language_id, exaggeration, cfg_weight, reference_audio
            )
        except Exception as exc:
            raise ChatterboxUnavailable(f"chatterbox (in-process) fail: {exc}") from exc

    if worker_available():
        return _synth_worker(
            text, output_filename, language_id, exaggeration, cfg_weight, reference_audio
        )

    raise ChatterboxUnavailable(
        "chatterbox install nahi hai — `scripts/install_dubbing.sh --with-chatterbox`"
    )
