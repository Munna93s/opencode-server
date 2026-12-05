#!/usr/bin/env python3
"""Chatterbox worker — alag venv me chalta hai, ek hi baar model load karta hai.

Kyun alag process: `chatterbox-tts` ko numpy<2 / torch 2.6 / transformers 5.2
chahiye, jo open-dubbing ke venv (numpy 2.x, torch 2.7) se takrata hai. Isliye
Chatterbox apne venv (`venvs/chatterbox`) me rehta hai aur app usse sirf
JSON-lines stdin/stdout par baat karti hai.

Protocol (ek line = ek JSON object):

  app -> worker:
    {"id": 1, "text": "Haan, abhi.", "out": "/path/line.mp3",
     "language_id": "hi", "exaggeration": 0.5, "cfg_weight": 0.0,
     "reference_audio": "/path/ref.wav" | null}

  worker -> app:
    {"id": 1, "ok": true,  "out": "/path/line.mp3"}
    {"id": 1, "ok": false, "error": "..."}

Pehli request par model download/load hota hai (~2-3 GB, ek hi baar), baaki
requests usi loaded model par chalti hain.
"""

import json
import os
import sys
import tempfile
import traceback

_MODEL = None
_DEVANAGARI = os.getenv("DUB_CHATTERBOX_DEVANAGARI", "0") == "1"


def _log(message):
    print(f"[chatterbox-worker] {message}", file=sys.stderr, flush=True)


def _load_model():
    global _MODEL
    if _MODEL is not None:
        return _MODEL
    model_name = os.getenv("DUB_CHATTERBOX_MODEL", "ResembleAI/Chatterbox-Multilingual-hi")
    try:
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    except ImportError as exc:  # pragma: no cover - venv dependent
        raise RuntimeError(
            "chatterbox package is venv me nahi hai: "
            "scripts/install_dubbing.sh --with-chatterbox"
        ) from exc

    _log(f"loading {model_name} (CPU, pehli baar download ho sakta hai)")
    try:
        _MODEL = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    except TypeError:
        # Kai builds model name param nahi lete; default model load karo.
        _MODEL = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    _log("model ready")
    return _MODEL


def _devanagari(text):
    """Roman Hinglish -> Devanagari (best effort, optional).

    Default OFF: multilingual model roman text bhi le leta hai, aur machine
    transliteration casual Hinglish ko galat likh sakti hai. Agar user
    `DUB_CHATTERBOX_DEVANAGARI=1` set kare aur `indic-transliteration`
    installed ho to hi convert hota hai.
    """
    if not _DEVANAGARI:
        return text
    try:
        from indic_transliteration import sanscript

        return sanscript.transliterate(text, sanscript.ITRANS, sanscript.DEVANAGARI)
    except Exception:
        return text


def _save(wav, sample_rate, out_path):
    import torchaudio

    fd, raw = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        torchaudio.save(raw, wav, sample_rate)
        import subprocess

        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", raw,
                "-c:a", "libmp3lame", "-b:a", "192k", out_path,
            ],
            check=True,
        )
    finally:
        if os.path.exists(raw):
            os.remove(raw)


def _handle(request):
    model = _load_model()
    text = _devanagari(str(request.get("text", "")).strip())
    if not text:
        raise RuntimeError("empty text")
    out_path = request["out"]
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    wav = model.generate(
        text,
        language_id=request.get("language_id", "hi"),
        audio_prompt_path=request.get("reference_audio") or None,
        exaggeration=float(request.get("exaggeration", 0.5)),
        cfg_weight=float(request.get("cfg_weight", 0.0)),
    )
    _save(wav, model.sr, out_path)
    return out_path


def main():
    _log("started; waiting for requests")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            print(json.dumps({"id": None, "ok": False, "error": "bad json"}), flush=True)
            continue

        request_id = request.get("id")
        try:
            out = _handle(request)
            print(json.dumps({"id": request_id, "ok": True, "out": out}), flush=True)
        except Exception as exc:  # noqa: BLE001
            _log(traceback.format_exc()[-1500:])
            print(
                json.dumps({"id": request_id, "ok": False, "error": str(exc)[:500]}),
                flush=True,
            )


if __name__ == "__main__":
    main()
