"""FastAPI server for the free Hindi dubbing app."""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .jobs import manager
from .voices import BY_ID, VOICE_VARIANTS, catalog

app = FastAPI(title="Hindi Dubber", version="1.0")

STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

UPLOAD_TMP = config.JOBS_DIR / "_uploads"
UPLOAD_TMP.mkdir(parents=True, exist_ok=True)
SAMPLES_DIR = config.JOBS_DIR.parent / "voice_samples"
SAMPLES_DIR.mkdir(parents=True, exist_ok=True)


@app.on_event("startup")
def _startup():
    manager.start()


@app.get("/", response_class=HTMLResponse)
def index():
    return (STATIC_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/api/health")
def health():
    return {"ok": True, "jobs": len(manager.jobs), "voices": len(VOICE_VARIANTS)}


@app.get("/api/voices")
def voices():
    return {"voices": catalog()}


# ISO 639-3 source codes that both Whisper and NLLB understand. "auto" asks
# Whisper to detect the spoken language itself.
# Source codes as NLLB spells them (FLORES-200). Whisper's ISO-639-3 output
# is mapped to these in app/engine.py::NLLB_ALIASES (ara->arb, fas->pes, ...).
# Hindi is not offered as a source: Hindi -> Hindi is a no-op.
LANGUAGES = [
    {"code": "auto", "label": "Auto-detect (koi bhi bhasha)"},
    {"code": "eng", "label": "English"},
    {"code": "spa", "label": "Spanish"},
    {"code": "fra", "label": "French"},
    {"code": "deu", "label": "German"},
    {"code": "por", "label": "Portuguese"},
    {"code": "ita", "label": "Italian"},
    {"code": "rus", "label": "Russian"},
    {"code": "ukr", "label": "Ukrainian"},
    {"code": "arb", "label": "Arabic"},
    {"code": "pes", "label": "Persian"},
    {"code": "tur", "label": "Turkish"},
    {"code": "heb", "label": "Hebrew"},
    {"code": "zho", "label": "Chinese"},
    {"code": "jpn", "label": "Japanese"},
    {"code": "kor", "label": "Korean"},
    {"code": "ind", "label": "Indonesian"},
    {"code": "zsm", "label": "Malay"},
    {"code": "tha", "label": "Thai"},
    {"code": "vie", "label": "Vietnamese"},
    {"code": "tgl", "label": "Filipino"},
    {"code": "nld", "label": "Dutch"},
    {"code": "pol", "label": "Polish"},
    {"code": "ron", "label": "Romanian"},
    {"code": "ces", "label": "Czech"},
    {"code": "swe", "label": "Swedish"},
    {"code": "dan", "label": "Danish"},
    {"code": "fin", "label": "Finnish"},
    {"code": "ell", "label": "Greek"},
    {"code": "ben", "label": "Bengali"},
    {"code": "tam", "label": "Tamil"},
    {"code": "tel", "label": "Telugu"},
    {"code": "mal", "label": "Malayalam"},
    {"code": "kan", "label": "Kannada"},
    {"code": "mar", "label": "Marathi"},
    {"code": "guj", "label": "Gujarati"},
    {"code": "pan", "label": "Punjabi"},
    {"code": "urd", "label": "Urdu"},
    {"code": "npi", "label": "Nepali"},
    {"code": "sin", "label": "Sinhala"},
    {"code": "swh", "label": "Swahili"},
]


@app.get("/api/languages")
def languages():
    return {"languages": LANGUAGES}


@app.get("/api/jobs")
def list_jobs():
    return {"jobs": manager.list()}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    try:
        return manager.require(job_id).to_dict()
    except KeyError:
        raise HTTPException(404, "Job nahi mila")


@app.post("/api/jobs")
async def create_job(request: Request):
    form = await request.form()
    url = (form.get("url") or "").strip()
    title = (form.get("title") or "").strip()
    language = (form.get("language") or "auto").strip().lower() or "auto"
    if language != "auto" and not re.fullmatch(r"[a-z]{2,3}", language):
        raise HTTPException(400, "Source language ka code galat hai")
    upload = form.get("file")

    has_file = upload is not None and getattr(upload, "filename", "")

    if not has_file and not url:
        raise HTTPException(400, "File ya link, dono me se ek do")

    if has_file:
        suffix = Path(upload.filename).suffix.lower() or ".mp4"
        if suffix not in (".mp4", ".mkv", ".webm", ".mov", ".m4v", ".avi", ".mp3", ".wav", ".m4a"):
            raise HTTPException(400, f"Ye format support nahi: {suffix}")
        tmp_name = f"{uuid.uuid4().hex}{suffix}"
        dest = UPLOAD_TMP / tmp_name
        size = 0
        with dest.open("wb") as handle:
            while True:
                chunk = await upload.read(1024 * 1024 * 4)
                if not chunk:
                    break
                size += len(chunk)
                if size > 4 * 1024 * 1024 * 1024:
                    dest.unlink(missing_ok=True)
                    raise HTTPException(413, "File 4 GB se badi hai")
                handle.write(chunk)
        # The worker moves this file into data/jobs/<id>/input.<ext>. Do not
        # point input_path at the _uploads temp file: a re-render after a
        # restart would lose it.
        job = manager.create(
            title=title or Path(upload.filename).stem,
            source=str(dest),
            source_type="file",
            source_language=language,
        )
        return job.to_dict()

    job = manager.create(
        title=title or url,
        source=url,
        source_type="url",
        source_language=language,
    )
    return job.to_dict()


@app.post("/api/jobs/{job_id}/cancel")
def cancel_job(job_id: str):
    try:
        return manager.cancel(job_id).to_dict()
    except KeyError:
        raise HTTPException(404, "Job nahi mila")


@app.delete("/api/jobs/{job_id}")
def delete_job(job_id: str):
    try:
        manager.delete(job_id)
        return {"deleted": True}
    except KeyError:
        raise HTTPException(404, "Job nahi mila")


@app.get("/api/jobs/{job_id}/utterances")
def get_utterances(job_id: str):
    try:
        job = manager.require(job_id)
    except KeyError:
        raise HTTPException(404, "Job nahi mila")

    path = manager._utterance_path(job)
    if not path:
        return {"utterances": [], "ready": False}

    from .lexicon import needs_review

    data = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = []
    for row in data.get("utterances", []):
        rows.append(
            {
                "id": row.get("id"),
                "start": row.get("start"),
                "end": row.get("end"),
                "speaker_id": row.get("speaker_id"),
                "gender": row.get("gender"),
                "age": row.get("age"),
                "text": row.get("text"),
                "translated_text": row.get("translated_text", ""),
                "assigned_voice": row.get("assigned_voice"),
                "for_dubbing": row.get("for_dubbing", True),
                "review": needs_review(row.get("text", ""), row.get("translated_text", "")),
            }
        )
    return {"utterances": rows, "ready": True}


@app.put("/api/jobs/{job_id}/utterances")
async def put_utterances(job_id: str, request: Request):
    try:
        job = manager.require(job_id)
    except KeyError:
        raise HTTPException(404, "Job nahi mila")

    if job.status == "running":
        raise HTTPException(409, "Job chal raha hai, pehle rukne do")

    path = manager._utterance_path(job)
    if not path:
        raise HTTPException(409, "Abhi koi line nahi hai")

    body = await request.json()
    edits = {item["id"]: item for item in body.get("items", [])}

    data = json.loads(Path(path).read_text(encoding="utf-8"))
    changed = 0
    for row in data["utterances"]:
        edit = edits.get(row.get("id"))
        if not edit:
            continue
        if "translated_text" in edit and edit["translated_text"] != row.get("translated_text"):
            row["translated_text"] = edit["translated_text"]
            changed += 1
        if "assigned_voice" in edit and edit["assigned_voice"] != row.get("assigned_voice"):
            if edit["assigned_voice"] in BY_ID:
                row["assigned_voice"] = edit["assigned_voice"]
                changed += 1

    Path(path).write_text(
        json.dumps(data, ensure_ascii=False, indent=4), encoding="utf-8"
    )
    return {"changed": changed}


@app.post("/api/jobs/{job_id}/render")
def render_job(job_id: str):
    try:
        return manager.rerender(job_id).to_dict()
    except KeyError:
        raise HTTPException(404, "Job nahi mila")
    except RuntimeError as exc:
        raise HTTPException(409, str(exc))


def _job_file(job_id: str, kind: str) -> str:
    job = manager.require(job_id)
    if kind == "video":
        path = job.output_video
    elif kind == "audio":
        path = job.output_audio
    elif kind == "srt":
        found = sorted(job.out_dir.glob("*.srt"))
        path = str(found[0]) if found else None
    else:
        path = None
    if not path or not os.path.exists(path):
        raise HTTPException(404, "File abhi taiyar nahi")
    return path


@app.get("/api/jobs/{job_id}/media/{kind}")
def media(job_id: str, kind: str, download: int = 0):
    try:
        path = _job_file(job_id, kind)
    except KeyError:
        raise HTTPException(404, "Job nahi mila")
    filename = os.path.basename(path)
    return FileResponse(
        path,
        filename=filename if download else None,
        media_type={"video": "video/mp4", "audio": "audio/mpeg", "srt": "text/plain"}.get(kind),
    )


@app.get("/api/jobs/{job_id}/speaker/{speaker_id}")
def speaker_sample(job_id: str, speaker_id: str):
    try:
        job = manager.require(job_id)
    except KeyError:
        raise HTTPException(404, "Job nahi mila")

    for speaker in job.speakers:
        if speaker["id"] == speaker_id and speaker.get("sample"):
            path = speaker["sample"]
            if os.path.exists(path):
                return FileResponse(path, media_type="audio/mpeg")
    raise HTTPException(404, "Speaker sample nahi mila")


SAMPLE_TEXT = {
    "Male": "नमस्ते, मैं इस कहानी का एक किरदार हूँ। आज मौसम बहुत अच्छा है।",
    "Female": "नमस्ते, मैं इस कहानी की एक किरदार हूँ। आज मौसम बहुत अच्छा है।",
    "child": "नमस्ते! मैं भी इस कहानी में हूँ। चलो खेलने चलते हैं!",
}


@app.get("/api/voice-sample/{voice_id}")
def voice_sample(voice_id: str):
    variant = BY_ID.get(voice_id)
    if not variant:
        raise HTTPException(404, "Voice nahi mila")

    cache = SAMPLES_DIR / f"{voice_id}.mp3"
    if cache.exists() and cache.stat().st_size > 0:
        return FileResponse(cache, media_type="audio/mpeg")

    from .tts_edge import HindiEdgeTTS, shift_voice

    text = SAMPLE_TEXT["child"] if variant.kind == "child" else SAMPLE_TEXT[variant.gender]
    tts = HindiEdgeTTS()
    import asyncio as _asyncio

    if variant.is_shifted:
        raw = SAMPLES_DIR / f".{voice_id}.raw.mp3"
        _asyncio.run(tts._save(text, 1.0, variant.base, str(raw)))
        shift_voice(str(raw), str(cache), variant.semitones, variant.tempo)
        raw.unlink(missing_ok=True)
    else:
        _asyncio.run(tts._save(text, 1.0, variant.base, str(cache)))

    return FileResponse(cache, media_type="audio/mpeg")


@app.get("/api/stats")
def stats():
    jobs = manager.list()
    return {
        "total": len(jobs),
        "done": sum(1 for j in jobs if j["status"] == "done"),
        "running": sum(1 for j in jobs if j["status"] == "running"),
        "minutes": round(sum(j["duration"] for j in jobs) / 60, 1),
    }
