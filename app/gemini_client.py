"""Gemini API ke chhote REST helpers — sirf stdlib (urllib), koi SDK nahi.

Do kaam:
  1. Translation (text model) — poori script ek hi request me.
  2. TTS (audio model) — ek scene ek request me, 1 ya 2 speakers.

Gemini 3.8 TTS ke teen badlaav yahan sambhale gaye hain:

  * unary request **WAV** (RIFF header ke saath) deta hai, raw PCM nahi —
    isliye header dubara nahi lagta.
  * text sirf "verbatim transcript" hai. "Say this cheerfully" jaise
    directions ab bole jaate hain, isliye speaker/stage directions
    `speech_metadata` me jaate hain, text me nahi.
  * har turn ka `speaker` `speech_metadata` me hona chahiye.

Quota khatm hone par `GeminiQuotaError`, safety block par
`GeminiBlockedError` uthta hai, taaki upar wala code turant fallback par ja
sake. Network / 5xx errors ek-do baar retry hote hain.
"""

import base64
import json
import struct
import time
import urllib.error
import urllib.request

API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"

# Retry hone layak HTTP status (quota 429 nahi — wo turant fallback chahta hai).
_RETRY_STATUS = {500, 502, 503, 504}
_BLOCK_FINISH = {"SAFETY", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII", "RECITATION"}


class GeminiError(RuntimeError):
    """Gemini call fail hua (network, API error, kharab jawab)."""


class GeminiQuotaError(GeminiError):
    """Roz ki / minute ki free limit khatm — fallback ka signal."""


class GeminiBlockedError(GeminiError):
    """Safety filter ne request rok di — usi text ko dobara bhejne se fayda nahi."""


def _post(model: str, payload: dict, api_key: str, timeout: int = 300, retries: int = 2) -> dict:
    url = f"{API_BASE}/{model}:generateContent"
    data = json.dumps(payload).encode("utf-8")
    last_error: Exception | None = None

    for attempt in range(retries + 1):
        request = urllib.request.Request(
            url,
            data=data,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace") if exc.fp else ""
            if exc.code == 429 or "RESOURCE_EXHAUSTED" in body:
                raise GeminiQuotaError(
                    f"Gemini quota khatm (HTTP {exc.code}): {body[:200]}"
                ) from exc
            if exc.code in _RETRY_STATUS and attempt < retries:
                last_error = exc
                time.sleep(2 * (attempt + 1))
                continue
            raise GeminiError(f"Gemini HTTP {exc.code}: {body[:300]}") from exc
        except urllib.error.URLError as exc:
            if attempt < retries:
                last_error = exc
                time.sleep(2 * (attempt + 1))
                continue
            raise GeminiError(f"Gemini network error: {exc}") from exc

    raise GeminiError(f"Gemini network error: {last_error}")


def _block_reason(response: dict) -> str:
    """Safety / policy block ka kaaran, warna khaali string."""
    feedback = response.get("promptFeedback") or {}
    reason = feedback.get("blockReason")
    if reason:
        return f"prompt blocked ({reason})"
    for candidate in response.get("candidates") or []:
        finish = candidate.get("finishReason")
        if finish in _BLOCK_FINISH:
            return f"response blocked ({finish})"
    return ""


def _first_text(response: dict) -> str:
    blocked = _block_reason(response)
    if blocked:
        raise GeminiBlockedError(f"Gemini ne content block kar diya: {blocked}")
    try:
        parts = response["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError) as exc:
        raise GeminiError(f"Gemini jawab samajh nahi aaya: {str(response)[:300]}") from exc
    texts = [part.get("text", "") for part in parts if isinstance(part, dict)]
    text = "".join(texts).strip()
    if not text:
        raise GeminiError(f"Gemini ne khaali jawab diya: {str(response)[:300]}")
    return text


# ---------------------------------------------------------------------------
# Translation
# ---------------------------------------------------------------------------


def translate_lines(
    lines: list[str],
    *,
    api_key: str,
    model: str,
    system_prompt: str,
) -> list[str]:
    """Poori script ek request me translate karo.

    Input/output dono JSON list of strings hain — speaker aur timestamp
    app ke paas pehle se hain, Gemini sirf text badalta hai.
    """
    if not lines:
        return []
    user_text = (
        "Translate these lines. Reply with ONLY a JSON array of strings, "
        "same length, same order:\n" + json.dumps(lines, ensure_ascii=False)
    )
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_text}]}],
        "generationConfig": {"temperature": 0.3},
    }
    response = _post(model, payload, api_key)
    raw = _first_text(response)
    # Kabhi-kabhi model ```json ... ``` me lapet deta hai — saaf karo.
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:]
        raw = raw.strip()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise GeminiError(f"Gemini translation JSON nahi mila: {raw[:200]}") from exc
    if not isinstance(parsed, list) or len(parsed) != len(lines):
        raise GeminiError(
            f"Gemini translation ki length badal gayi: {len(lines)} bheji, "
            f"{len(parsed) if isinstance(parsed, list) else '??'} aayi"
        )
    return [str(item).strip() for item in parsed]


# ---------------------------------------------------------------------------
# Text to speech
# ---------------------------------------------------------------------------


def _pcm_to_wav(pcm: bytes, sample_rate: int = 24000) -> bytes:
    """Headerless 16-bit mono PCM par WAV header lagao."""
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + len(pcm),
        b"WAVE",
        b"fmt ",
        16,
        1,  # PCM
        1,  # mono
        sample_rate,
        sample_rate * 2,
        2,
        16,
        b"data",
        len(pcm),
    )
    return header + pcm


def _ensure_wav(audio: bytes, mime_type: str = "") -> bytes:
    """3.8 TTS unary request par poora WAV deta hai — usse dubara wrap mat karo.

    Purane preview models raw PCM dete the, isliye dono cases sambhale hain.
    `mime_type` sirf debugging/log ke liye rakha hai.
    """
    if audio[:4] == b"RIFF" and audio[8:12] == b"WAVE":
        return audio
    return _pcm_to_wav(audio)


def _tts_parts(transcript) -> list[dict]:
    """Transcript ko `generateContent` parts me badlo.

    `transcript` ya plain string ho sakta hai, ya turns ki list:
        {"text": "...", "speaker": "Speaker 1", "style": "..."}
    3.8 model me speaker/style `speech_metadata` me jaate hain, text me nahi.
    """
    if isinstance(transcript, str):
        return [{"text": transcript}]

    parts: list[dict] = []
    for turn in transcript:
        if isinstance(turn, str):
            parts.append({"text": turn})
            continue
        text = str(turn.get("text", "")).strip()
        if not text:
            continue
        part: dict = {"text": text}
        meta = {}
        if turn.get("speaker"):
            meta["speaker"] = str(turn["speaker"])
        if turn.get("style"):
            meta["style"] = str(turn["style"])
        if meta:
            part["speech_metadata"] = meta
        parts.append(part)
    return parts


def _speech_config(speakers: list[tuple[str, str]]) -> dict:
    if len(speakers) == 1:
        return {
            "voiceConfig": {
                "prebuiltVoiceConfig": {"voiceName": speakers[0][1]}
            }
        }
    if len(speakers) == 2:
        return {
            "multiSpeakerVoiceConfig": {
                "speakerVoiceConfigs": [
                    {
                        "speaker": label,
                        "voiceConfig": {
                            "prebuiltVoiceConfig": {"voiceName": voice}
                        },
                    }
                    for label, voice in speakers
                ]
            }
        }
    raise GeminiError("Gemini TTS ek request me zyada se zyada 2 speakers")


def _extract_audio(response: dict) -> bytes:
    blocked = _block_reason(response)
    if blocked:
        raise GeminiBlockedError(f"Gemini TTS ne content block kar diya: {blocked}")
    try:
        parts = response["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError) as exc:
        raise GeminiError(f"Gemini TTS jawab me audio nahi mila: {str(response)[:300]}") from exc

    for part in parts:
        if not isinstance(part, dict):
            continue
        inline = part.get("inlineData") or part.get("inline_data")
        if inline and inline.get("data"):
            data = base64.b64decode(inline["data"])
            mime = inline.get("mimeType") or inline.get("mime_type") or ""
            return _ensure_wav(data, mime)
    raise GeminiError(f"Gemini TTS jawab me audio nahi mila: {str(response)[:300]}")


def synthesize_speech(
    transcript,
    speakers: list[tuple[str, str]],
    *,
    api_key: str,
    model: str,
) -> bytes:
    """Ek scene ki awaaz banao aur WAV bytes wapas do.

    `speakers` = [(label, voice_name), ...] — 1 ya 2 entries.
    `transcript` = string, ya `{"text", "speaker", "style"}` turns ki list.
    """
    if not speakers:
        raise GeminiError("synthesize_speech: koi speaker nahi diya")

    parts = _tts_parts(transcript)
    if not parts:
        raise GeminiError("synthesize_speech: khaali transcript")

    payload = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": _speech_config(speakers),
        },
    }
    response = _post(model, payload, api_key)
    return _extract_audio(response)
