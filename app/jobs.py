"""Background job manager for the dubber.

One job runs at a time (the CPU only has 4 cores).  A job is a folder:

    data/jobs/<id>/
        job.json          - state shown in the UI
        input.mp4         - uploaded file / downloaded link
        out/              - open-dubbing output (video, audio, srt, json)
"""

from __future__ import annotations

import json
import os
import queue
import shutil
import subprocess
import threading
import time
import traceback
import uuid
from pathlib import Path
from typing import Dict, List, Optional

from . import config
from .voices import BY_ID


STAGE_LABELS = {
    "queued": "Queue me hai",
    "download": "Link se video la rahe hain",
    "detect": "Video ki bhasha pehchan rahe hain",
    "prepare": "Audio/video aur music alag kar rahe hain",
    "stt": "English transcript + speakers",
    "translate": "Hindi translate",
    "voices": "Awaaz assign",
    "tts": "Hindi awaaz ban rahi hai",
    "mix": "Music + awaaz mix",
    "render": "Final video",
    "done": "Taiyar hai",
    "failed": "Fail ho gaya",
    "cancelled": "Cancel ho gaya",
}

# A 10 min clip takes ~40 min on this 4-core CPU box (3–4× realtime), so the
# default cap has to be above that. Raise DUB_MAX_MINUTES for longer videos.
MAX_DURATION_MIN = float(os.getenv("DUB_MAX_MINUTES", "60"))


def _now() -> float:
    return time.time()


def _probe_duration(path: str) -> float:
    try:
        out = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "csv=p=0", path,
            ],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        return float(out)
    except Exception:
        return 0.0


class Job:
    def __init__(
        self,
        job_id: str,
        title: str,
        source: str,
        source_type: str,
        source_language: str = "auto",
    ):
        self.id = job_id
        self.title = title
        self.source = source
        self.source_type = source_type  # "file" | "url"
        # "auto" = detect; warna ISO 639-3 code. Run ke baad asli code yahan
        # save hota hai taaki re-render me dobara detect na karna pade.
        self.source_language = source_language or "auto"
        self.status = "queued"
        self.stage = "queued"
        self.progress = 0
        self.message = STAGE_LABELS["queued"]
        self.error: Optional[str] = None
        self.created = _now()
        self.updated = _now()
        self.started: Optional[float] = None
        self.finished: Optional[float] = None
        self.duration = 0.0
        self.input_path: Optional[str] = None
        self.output_video: Optional[str] = None
        self.output_audio: Optional[str] = None
        self.utterance_file: Optional[str] = None
        self.speakers: List[dict] = []
        self.lines = 0
        self.review_lines = 0
        self.engine: Optional[str] = None
        self.log: List[str] = []

    @property
    def dir(self) -> Path:
        return config.JOBS_DIR / self.id

    @property
    def out_dir(self) -> Path:
        return self.dir / "out"

    def set_stage(self, stage: str, progress: int, message: str | None = None):
        self.stage = stage
        self.progress = max(self.progress, min(99, progress))
        self.message = message or STAGE_LABELS.get(stage, stage)
        self.touch()

    def touch(self):
        self.updated = _now()
        self.save()

    def save(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        data = {
            key: value
            for key, value in self.to_dict().items()
            if key not in ("log",)
        }
        # Internal paths are needed after a restart to re-render a finished
        # job, but they are not part of the public job payload.
        data["input_path"] = self.input_path
        data["output_video"] = self.output_video
        data["output_audio"] = self.output_audio
        data["utterance_file"] = self.utterance_file
        data["log"] = self.log[-200:]
        # Unique temp name: the API thread and the worker thread can save the
        # same job at the same moment; a shared "job.json.tmp" made one of them
        # crash with FileNotFoundError.
        tmp = self.dir / f"job.json.{uuid.uuid4().hex[:8]}.tmp"
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.dir / "job.json")

    def to_dict(self) -> dict:
        elapsed = None
        if self.started:
            end = self.finished or _now()
            elapsed = round(end - self.started, 1)
        return {
            "id": self.id,
            "title": self.title,
            "status": self.status,
            "stage": self.stage,
            "stage_label": STAGE_LABELS.get(self.stage, self.stage),
            "progress": self.progress,
            "message": self.message,
            "error": self.error,
            "created": self.created,
            "updated": self.updated,
            "elapsed": elapsed,
            "duration": round(self.duration, 1),
            "source_language": self.source_language,
            "speakers": self.speakers,
            "lines": self.lines,
            "review_lines": self.review_lines,
            "engine": self.engine,
            "has_video": bool(self.output_video),
            "has_audio": bool(self.output_audio),
            "source_type": self.source_type,
            "log": self.log[-40:],
        }


class JobManager:
    def __init__(self):
        self.jobs: Dict[str, Job] = {}
        self.queue: "queue.Queue[tuple[str, str]]" = queue.Queue()
        self.cancel_events: Dict[str, threading.Event] = {}
        self._lock = threading.Lock()
        self._worker: Optional[threading.Thread] = None
        self._current: Optional[str] = None

    # -- lifecycle --------------------------------------------------------
    def start(self):
        if self._worker and self._worker.is_alive():
            return
        self._load_existing()
        self._worker = threading.Thread(target=self._loop, daemon=True, name="dub-worker")
        self._worker.start()

    def _load_existing(self):
        for job_json in sorted(config.JOBS_DIR.glob("*/job.json")):
            try:
                data = json.loads(job_json.read_text(encoding="utf-8"))
                job = Job(
                    data["id"],
                    data.get("title", "Untitled"),
                    data.get("source", ""),
                    data.get("source_type", "file"),
                    data.get("source_language", "auto"),
                )
                for key, value in data.items():
                    if hasattr(job, key) and key not in ("id", "source", "source_type"):
                        setattr(job, key, value)
                if job.status in ("queued", "running"):
                    job.status = "failed"
                    job.error = "Server restart ho gaya, dobara try karo"
                    job.save()
                self.jobs[job.id] = job
            except Exception:
                continue

    # -- public API -------------------------------------------------------
    def create(
        self,
        *,
        title: str,
        source: str,
        source_type: str,
        source_language: str = "auto",
    ) -> Job:
        job_id = uuid.uuid4().hex[:12]
        job = Job(job_id, title or "Dubbing", source, source_type, source_language)
        job.dir.mkdir(parents=True, exist_ok=True)
        job.out_dir.mkdir(parents=True, exist_ok=True)
        self.jobs[job_id] = job
        self.cancel_events[job_id] = threading.Event()
        job.save()
        self.queue.put((job_id, "dub"))
        return job

    def rerender(self, job_id: str) -> Job:
        job = self.require(job_id)
        if job.status == "running":
            raise RuntimeError("Job abhi chal raha hai")
        job.status = "queued"
        job.stage = "queued"
        job.progress = 55
        job.error = None
        job.message = "Badle hue lines dobara ban rahe hain"
        job.touch()
        self.cancel_events[job_id] = threading.Event()
        self.queue.put((job_id, "update"))
        return job

    def cancel(self, job_id: str) -> Job:
        job = self.require(job_id)
        event = self.cancel_events.get(job_id)
        if event:
            event.set()
        if job.status in ("queued", "running"):
            job.message = "Cancel request bheja (current step ke baad rukega)"
            job.touch()
        return job

    def delete(self, job_id: str):
        job = self.require(job_id)
        event = self.cancel_events.get(job_id)
        if event:
            event.set()
        with self._lock:
            self.jobs.pop(job_id, None)
        shutil.rmtree(job.dir, ignore_errors=True)

    def require(self, job_id: str) -> Job:
        job = self.jobs.get(job_id)
        if not job:
            raise KeyError(job_id)
        return job

    def list(self) -> List[dict]:
        return [
            job.to_dict()
            for job in sorted(self.jobs.values(), key=lambda j: j.created, reverse=True)
        ]

    # -- worker -----------------------------------------------------------
    def _loop(self):
        while True:
            job_id, action = self.queue.get()
            job = self.jobs.get(job_id)
            if not job:
                continue
            if job.status == "cancelled":
                continue
            try:
                self._current = job_id
                self._run(job, action)
            except Exception as exc:  # noqa: BLE001
                job.status = "failed"
                job.stage = "failed"
                job.error = str(exc)[:2000]
                job.progress = 100
                job.finished = _now()
                job.log.append(traceback.format_exc()[-4000:])
                job.save()
            finally:
                self._current = None
                self.queue.task_done()

    def _run(self, job: Job, action: str):
        from .engine import HindiDubber

        cancel = self.cancel_events.setdefault(job.id, threading.Event())

        job.status = "running"
        job.started = job.started or _now()
        job.finished = None
        job.error = None
        job.touch()

        if action == "dub":
            if job.source_type == "url":
                job.set_stage("download", 3)
                job.input_path = self._download(job)
            else:
                job.input_path = self._adopt_input(job)
            if not job.input_path or not os.path.exists(job.input_path):
                raise RuntimeError("Input file nahi mili")

            job.duration = _probe_duration(job.input_path)
            if MAX_DURATION_MIN and job.duration > MAX_DURATION_MIN * 60:
                raise RuntimeError(
                    f"Ye clip {job.duration/60:.0f} min lambi hai. "
                    f"Limit {MAX_DURATION_MIN:.0f} min hai (DUB_MAX_MINUTES se badhao)."
                )
            job.progress = 5
            job.touch()

            speaker_voices = self._saved_speaker_voices(job)
            engine = HindiDubber(
                job_dir=str(job.dir),
                input_file=job.input_path,
                output_directory=str(job.out_dir),
                whisper_model=config.WHISPER_MODEL,
                nllb_model=config.NLLB_MODEL,
                cpu_threads=config.CPU_THREADS,
                source_language=job.source_language,
                speaker_voices=speaker_voices,
                report=self._reporter(job),
                cancel=cancel,
            )
            engine.run()
            if engine.resolved_source:
                job.source_language = engine.resolved_source
            job.engine = engine.engine_label() or None
            self._collect(job)

        elif action == "update":
            if not job.input_path or not os.path.exists(job.input_path):
                # Job folder always keeps a copy named input.<ext>.
                found = sorted(job.dir.glob("input.*"))
                job.input_path = str(found[0]) if found else None
            if not job.input_path or not os.path.exists(job.input_path):
                raise RuntimeError("Purani input file nahi mili")
            job.progress = 60
            job.touch()
            speaker_voices = self._saved_speaker_voices(job)
            engine = HindiDubber(
                job_dir=str(job.dir),
                input_file=job.input_path,
                output_directory=str(job.out_dir),
                whisper_model=config.WHISPER_MODEL,
                nllb_model=config.NLLB_MODEL,
                cpu_threads=config.CPU_THREADS,
                source_language=job.source_language,
                speaker_voices=speaker_voices,
                report=self._reporter(job),
                cancel=cancel,
            )
            engine.update()
            if engine.resolved_source:
                job.source_language = engine.resolved_source
            job.engine = engine.engine_label() or None
            self._collect(job)

        if cancel.is_set():
            job.status = "cancelled"
            job.stage = "cancelled"
            job.progress = 100
            job.finished = _now()
            job.save()
            return

        job.status = "done"
        job.stage = "done"
        job.progress = 100
        job.message = STAGE_LABELS["done"]
        job.finished = _now()
        job.save()

    def _reporter(self, job: Job):
        def report(stage: str, progress: int, message: str):
            job.set_stage(stage, progress, message)

        return report

    def _adopt_input(self, job: Job) -> str:
        """Move an uploaded file into the job folder under a safe name."""
        if job.input_path and os.path.exists(job.input_path):
            return job.input_path

        source = job.source
        if not source or not os.path.exists(source):
            raise RuntimeError("Uploaded file nahi mili")

        ext = os.path.splitext(source)[1].lower() or ".mp4"
        dest = job.dir / f"input{ext}"
        if ext in (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"):
            # open-dubbing needs a video; give audio-only files a black canvas
            video_dest = job.dir / "input.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-f", "lavfi", "-i", "color=c=0x000000:s=1280x720:r=24",
                    "-i", source, "-shortest",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    str(video_dest),
                ],
                check=True,
            )
            if os.path.exists(source):
                os.remove(source)
            return str(video_dest)

        if dest.exists():
            dest.unlink()
        try:
            shutil.move(source, dest)
        except Exception:
            shutil.copy2(source, dest)
        return str(dest)

    def _download(self, job: Job) -> str:
        import yt_dlp

        target = job.dir / "input.mp4"
        if target.exists() and target.stat().st_size > 0:
            return str(target)

        opts = {
            "format": "bv*[ext=mp4][height<=1080]+ba[ext=m4a]/b[ext=mp4][height<=1080]/b",
            "outtmpl": str(job.dir / "input.%(ext)s"),
            "merge_output_format": "mp4",
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "retries": 3,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(job.source, download=True)

        job.title = info.get("title") or job.title
        if target.exists():
            return str(target)
        for path in job.dir.glob("input.*"):
            if path.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov"):
                return str(path)
        raise RuntimeError("Video download nahi hui")

    def _saved_speaker_voices(self, job: Job) -> Dict[str, str]:
        rows = self._read_utterances(job)
        mapping = {}
        for row in rows:
            speaker = row.get("speaker_id")
            voice = row.get("assigned_voice")
            if speaker and voice and speaker not in mapping:
                mapping[speaker] = voice
        return mapping

    def _utterance_path(self, job: Job) -> Optional[str]:
        if job.utterance_file and os.path.exists(job.utterance_file):
            return job.utterance_file
        preferred = job.out_dir / f"utterance_metadata_{config.TARGET_LANG}.json"
        if preferred.exists():
            return str(preferred)
        found = sorted(job.out_dir.glob("utterance_metadata_*.json"))
        return str(found[0]) if found else None

    def _read_utterances(self, job: Job) -> List[dict]:
        path = self._utterance_path(job)
        if not path:
            return []
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            return data.get("utterances", [])
        except Exception:
            return []

    def _collect(self, job: Job):
        job.utterance_file = self._utterance_path(job)
        rows = self._read_utterances(job)

        videos = sorted(job.out_dir.glob("dubbed*.mp4"))
        audios = sorted(job.out_dir.glob("dubbed*.mp3"))
        job.output_video = str(videos[0]) if videos else None
        job.output_audio = str(audios[0]) if audios else None
        job.lines = sum(1 for r in rows if r.get("for_dubbing", True))
        from .lexicon import needs_review

        job.review_lines = sum(
            1
            for r in rows
            if needs_review(r.get("text", ""), r.get("translated_text", ""))
        )

        speakers: Dict[str, dict] = {}
        order: List[str] = []
        voice_counts: Dict[str, Dict[str, int]] = {}
        for row in rows:
            speaker = row.get("speaker_id")
            if not speaker:
                continue
            if speaker not in speakers:
                order.append(speaker)
                speakers[speaker] = {
                    "id": speaker,
                    "gender": row.get("gender", ""),
                    "age": row.get("age"),
                    "voice": row.get("assigned_voice"),
                    "lines": 0,
                    "sample": row.get("path"),
                }
                voice_counts[speaker] = {}
            speakers[speaker]["lines"] += 1
            if row.get("assigned_voice"):
                counts = voice_counts[speaker]
                counts[row["assigned_voice"]] = counts.get(row["assigned_voice"], 0) + 1
            if not speakers[speaker].get("sample") and row.get("path"):
                speakers[speaker]["sample"] = row.get("path")

        # a speaker whose lines use different voices: show the dominant one
        for speaker, counts in voice_counts.items():
            if counts:
                speakers[speaker]["voice"] = max(counts, key=counts.get)
                speakers[speaker]["mixed_voices"] = len(counts) > 1

        job.speakers = [speakers[s] for s in order]

        # keep the long-running log file inside the job folder
        clutter = Path("open_dubbing.log")
        if clutter.exists():
            try:
                shutil.copy(clutter, job.dir / "open_dubbing.log")
                clutter.unlink()
            except Exception:
                pass
        job.save()


manager = JobManager()
