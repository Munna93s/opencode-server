"""Hindi text-to-speech using free Microsoft Edge voices + pitch variants."""

import asyncio
import os
import subprocess
import tempfile

from open_dubbing.text_to_speech import Voice
from open_dubbing.text_to_speech_edge import TextToSpeechEdge

from .voices import BY_ID, VOICE_VARIANTS, default_assignment


def _sample_rate(path: str) -> int:
    try:
        out = subprocess.run(
            [
                "ffprobe", "-v", "error", "-select_streams", "a:0",
                "-show_entries", "stream=sample_rate", "-of", "csv=p=0", path,
            ],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        return int(out or 24000)
    except Exception:
        return 24000


def shift_voice(src: str, dst: str, semitones: float, tempo: float = 1.0) -> None:
    """Change pitch without changing duration (asetrate + atempo trick)."""
    ratio = 2.0 ** (semitones / 12.0)
    sr = _sample_rate(src)
    filters = [f"asetrate={sr}*{ratio:.6f}", f"aresample={sr}"]
    atempo = tempo / ratio
    if abs(atempo - 1.0) > 1e-3:
        atempo = min(2.0, max(0.5, atempo))
        filters.append(f"atempo={atempo:.6f}")
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", src,
            "-filter:a", ",".join(filters),
            "-c:a", "libmp3lame", "-b:a", "192k", dst,
        ],
        check=True,
    )


class HindiEdgeTTS(TextToSpeechEdge):
    """Edge TTS with 8 Hindi voices built from the 2 official ones."""

    #: per-speaker speech rate adjustment (set by the dubbing engine).
    #: default 1.0 means normal speed; values >1.0 = faster, <1.0 = slower.
    speaker_rate: float = 1.0

    def get_available_voices(self, language_code: str):
        return [
            Voice(name=v.id, gender=v.gender, region="hi-IN") for v in VOICE_VARIANTS
        ]

    def assign_voices(
        self,
        *,
        utterance_metadata,
        target_language: str,
        target_language_region: str,
    ):
        """Give every speaker its own voice, matching gender and age.

        `self.speaker_voices` (speaker_id -> voice id) wins, so the user can
        override anything from the UI and press re-render.
        """
        overrides = getattr(self, "speaker_voices", {}) or {}

        speakers = []
        seen = set()
        for chunk in utterance_metadata:
            speaker_id = chunk["speaker_id"]
            if speaker_id in seen:
                continue
            seen.add(speaker_id)
            speakers.append(
                {
                    "speaker_id": speaker_id,
                    "gender": chunk.get("gender", "Female"),
                    "age": chunk.get("age", 30),
                }
            )

        assignment = default_assignment(speakers)
        for speaker_id, voice_id in overrides.items():
            if voice_id in BY_ID:
                assignment[speaker_id] = voice_id
        return assignment

    def _convert_text_to_speech(
        self,
        *,
        assigned_voice: str,
        target_language: str,
        output_filename: str,
        text: str,
        speed: float,
    ) -> str:
        variant = BY_ID.get(assigned_voice) or BY_ID["female_1"]

        # apply energy-based rate adjustment if set
        effective_speed = speed * self.speaker_rate

        if not variant.is_shifted:
            asyncio.run(self._save(text, effective_speed, variant.base, output_filename))
            return output_filename

        fd, raw = tempfile.mkstemp(suffix=".mp3")
        os.close(fd)
        try:
            asyncio.run(self._save(text, effective_speed, variant.base, raw))
            shift_voice(raw, output_filename, variant.semitones, variant.tempo)
        finally:
            if os.path.exists(raw):
                os.remove(raw)
        return output_filename
