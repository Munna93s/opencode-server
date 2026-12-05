"""Gemini TTS ke roz ke requests ka local hisaab.

Free tier har model ke liye alag 10 requests/din deta hai, par Google ke paas
"kitni bachi hain" poochhne ka koi API nahi hai. Isliye app khud ginti rakhti
hai: har safal Gemini request yahan likhi jati hai, aur naya job shuru hone se
pehle poochha jata hai ki us video ke liye kaafi quota bacha hai ya nahi.

Isse do faayde hain:

  * **Engine pehle chuna jata hai, beech me nahi badalta.** Agar 3 requests
    chahiye aur sirf 2 bachi hain, to poori video fallback engine par jayegi —
    aadhi Gemini, aadhi Chatterbox/Edge jaisa mix kabhi nahi hoga.
  * Ek hi machine par baar-baar jobs chalane se quota apply ho jata hai.

GitHub Actions runner har job par naya hota hai, isliye wahan ye file reset
ho sakti hai; ye best-effort guard hai, guarantee nahi.
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import threading
from pathlib import Path

from . import config

_LOCK = threading.Lock()


def _usage_path() -> Path:
    return Path(config.ROOT) / "data" / "gemini_tts_usage.json"


def _today() -> str:
    return _dt.date.today().isoformat()


def _load() -> dict:
    try:
        data = json.loads(_usage_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def used_today(model: str | None = None) -> int:
    """Aaj kitni requests ho chuki hain (ek model, ya sab milakar)."""
    day = _load().get(_today()) or {}
    if not isinstance(day, dict):
        return 0
    if model is None:
        return sum(int(v) for v in day.values() if str(v).isdigit())
    try:
        return int(day.get(model, 0) or 0)
    except (TypeError, ValueError):
        return 0


def remaining(model: str) -> int:
    """Is model ke liye aaj kitni requests safely bachi hain."""
    return max(
        0,
        config.GEMINI_TTS_FREE_RPD
        - config.GEMINI_TTS_RESERVE
        - used_today(model),
    )


def pick_model(needed: int = 1) -> str | None:
    """Pehla aisa model do jisme `needed` requests ke liye jagah ho.

    Ek hi video poore ek model par banegi (voice consistency), isliye
    aadha quota wala model skip kar diya jata hai.
    """
    need = max(1, int(needed))
    for model in config.GEMINI_TTS_MODELS:
        if remaining(model) >= need:
            return model
    return None


def record(model: str, count: int = 1) -> None:
    """Ek (ya zyada) request kharach hui — likh lo. Fail ho to chup rehna."""
    with _LOCK:
        day = _today()
        models = _load().get(day)
        if not isinstance(models, dict):
            models = {}
        try:
            models[model] = int(models.get(model, 0) or 0) + int(count)
        except (TypeError, ValueError):
            models[model] = int(count)
        # Sirf aaj ka hisaab rakho — purane din bekaar hain.
        data = {day: models}
        path = _usage_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            os.replace(tmp, path)
        except OSError:
            pass


def summary() -> dict:
    return {
        "models": {
            model: {"used": used_today(model), "left": remaining(model)}
            for model in config.GEMINI_TTS_MODELS
        }
    }
