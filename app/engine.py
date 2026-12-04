"""Dubbing engine: open-dubbing + free Hindi voices.

This module wires the pieces together:

  * pyannote speaker diarization  -> loaded from local copies (no HF token)
  * faster-whisper               -> transcript + source-language detection
                                    (English, Spanish, French, Japanese ...)
  * age/gender classifier        -> male / female / child per speaker
  * NLLB-600M                    -> Hindi translation, with a slang pass so
                                    strong language is not softened
  * Edge TTS + pitch variants    -> a different Hindi voice per character
  * Energy-based rate adjustment -> speech rate adjusted from original audio loudness

Nothing here needs an account, a key or a paid API.
"""

from __future__ import annotations

import os
import threading
import time
from typing import Callable, Dict, List, Optional, Sequence

import torch

from . import lexicon
from .tts_edge import HindiEdgeTTS

# --------------------------------------------------------------------------
# Local pyannote pipeline (the official models are gated on HuggingFace, the
# ModelScope copies are not, so we load them straight from disk).
# --------------------------------------------------------------------------


def load_local_pyannote(segmentation_bin: str, embedding_bin: str):
    from pyannote.audio import Model
    from pyannote.audio.pipelines import SpeakerDiarization

    original_load = torch.load

    def _load(*args, **kwargs):
        # lightning passes weights_only=None, which torch treats as True
        kwargs["weights_only"] = False
        return original_load(*args, **kwargs)

    torch.load = _load
    try:
        segmentation = Model.from_pretrained(segmentation_bin)
        embedding = Model.from_pretrained(embedding_bin)
    finally:
        torch.load = original_load

    pipeline = SpeakerDiarization(segmentation=segmentation, embedding=embedding)
    pipeline.instantiate(
        {
            "clustering": {
                "method": "centroid",
                "min_cluster_size": 12,
                # 0.6 keeps one person in one cluster. The library default
                # (0.7045) over-splits on short, clean dialogue and gives the
                # same character two different Hindi voices.
                "threshold": 0.6,
            },
            "segmentation": {"min_duration_off": 0.0},
        }
    )
    return pipeline


# --------------------------------------------------------------------------
# Speech to text with age detection (needed for child voices)
# --------------------------------------------------------------------------


def build_stt(whisper_model: str, device: str, cpu_threads: int, vad: bool = True):
    from open_dubbing.speech_to_text_faster_whisper import SpeechToTextFasterWhisper

    class AgeAwareSTT(SpeechToTextFasterWhisper):
        """faster-whisper + per-speaker age, so children get a child voice."""

        speaker_ages: Dict[str, float] = {}

        def predict_gender(self, *, file, utterance_metadata):
            from open_dubbing.voice_gender_classifier import VoiceGenderClassifier

            classifier = VoiceGenderClassifier(self.device)
            speakers = self._get_unique_speakers_largest_audio(utterance_metadata)

            genders: Dict[str, str] = {}
            ages: Dict[str, float] = {}
            for speaker, path in speakers:
                try:
                    signal, rate = classifier.load_audio_file(path)
                    age_raw, gender_logits = classifier._predict(signal, rate)
                    age = float(age_raw[0][0].item()) * 100.0
                    ages[speaker] = age
                    genders[speaker] = classifier._interpret_gender(gender_logits)
                except Exception:
                    genders[speaker] = "Female"
                    ages[speaker] = 30.0

            self.speaker_ages = ages
            return [(u["speaker_id"], genders[u["speaker_id"]]) for u in utterance_metadata]

        def add_speaker_info(self, *, utterance_metadata, speaker_info):
            rows = super().add_speaker_info(
                utterance_metadata=utterance_metadata, speaker_info=speaker_info
            )
            for row in rows:
                row["age"] = round(self.speaker_ages.get(row["speaker_id"], 30.0), 1)
            return rows

    return AgeAwareSTT(
        model_name=whisper_model,
        device=device,
        cpu_threads=cpu_threads,
        vad=vad,
    )


# --------------------------------------------------------------------------
# Translation with a profanity pass
# --------------------------------------------------------------------------


# --------------------------------------------------------------------------
# Energy-based rate adjustment helpers
# --------------------------------------------------------------------------

def _calculate_rms_energy(audio_path: str) -> float:
    """Return RMS (root-mean-square) energy of an audio file — louder = higher number."""
    import numpy as np
    import subprocess

    try:
        # decode to raw PCM (mono, 16kHz works fine for energy estimation)
        pcm = subprocess.check_output(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", audio_path,
                "-vn", "-ac", "1", "-ar", "16000", "-acodec", "pcm_s16le",
                "-f", "s16le", "-",
            ],
            stderr=subprocess.DEVNULL,
        )
        samples = np.frombuffer(pcm, dtype=np.int16)
        return float(np.mean(samples ** 2))  # RMS^2
    except Exception:
        return 0.0


# Energy → speech rate mapping. Calibrated for typical dialogue volume on this VM.
_ENERGY_RATE_TABLE = [
    (0.0, 0.5, 0.85),     # very quiet → slow
    (0.5, 2.0, 1.0),      # moderate → normal
    (2.0, float("inf"), 1.15),  # loud → slightly fast
]


def _energy_to_rate(rms_energy: float) -> float:
    """Map RMS energy to a TTS speech rate factor."""
    for lo, hi, rate in _ENERGY_RATE_TABLE:
        if lo <= rms_energy <= hi:
            return rate
    return 1.0  # fallback


def build_translator(model_name: str, device: str):
    from open_dubbing.translation_nllb import TranslationNLLB

    from . import lexicon

    class HindiTranslator(TranslationNLLB):
        """NLLB, but strong language survives the trip.

        Every strong English term is swapped for a neutral token before the
        model sees it, then the matching Hindi term is put back afterwards.
        Batch translation keeps it fast on CPU.
        """

        def _ensure_pipeline(self, source_language: str, target_language: str):
            from transformers import pipeline as hf_pipeline

            languages = f"{source_language}{target_language}"
            if not self.translator or self.translator_languages != languages:
                model = self._get_model_nllb()
                self.translator = hf_pipeline(
                    "translation",
                    model=model,
                    tokenizer=self.tokenizer,
                    src_lang=self._get_nllb_language(source_language),
                    tgt_lang=self._get_nllb_language(target_language),
                    max_length=1024,
                )
                self.translator_languages = languages
            return self.translator

        def _translate_script(self, *, script, source_language, target_language):
            from open_dubbing.translation import _BREAK_MARKER

            parts = script.split(_BREAK_MARKER)
            todo = [i for i, part in enumerate(parts) if part.strip()]
            if not todo:
                return script

            translator = self._ensure_pipeline(source_language, target_language)
            texts = [parts[i] for i in todo]

            translated: List[str] = []
            batch = 8
            for start in range(0, len(texts), batch):
                out = translator(texts[start : start + batch], max_length=1024)
                translated.extend(item["translation_text"] for item in out)

            for index, text in zip(todo, translated):
                parts[index] = text
            return _BREAK_MARKER.join(parts)

        def translate_utterances(
            self, *, utterance_metadata, source_language, target_language
        ):
            protected: List[dict] = []
            mappings: List[Dict[str, str]] = []
            directs: List[Optional[str]] = []
            originals: List[str] = []
            for item in utterance_metadata:
                masked, mapping, direct = lexicon.protect(item.get("text", ""))
                protected.append({**item, "text": masked})
                mappings.append(mapping)
                directs.append(direct)
                originals.append(item.get("text", ""))

            rows = super().translate_utterances(
                utterance_metadata=protected,
                source_language=source_language,
                target_language=target_language,
            )

            result = []
            for row, mapping, direct, original in zip(rows, mappings, directs, originals):
                hindi = direct or lexicon.restore(
                    row.get("translated_text", ""), mapping
                )
                # keep the readable English transcript, not the masked one
                result.append({**row, "text": original, "translated_text": hindi})
            return result

    translator = HindiTranslator(device)
    translator.load_model(model_name)
    return translator


# --------------------------------------------------------------------------
# Hindi TTS: one distinct voice per character
# --------------------------------------------------------------------------


def build_tts(speaker_voices: Dict[str, str] | None = None):
    from .tts_edge import HindiEdgeTTS

    tts = HindiEdgeTTS(device="cpu")
    tts.speaker_voices = speaker_voices or {}
    return tts


# --------------------------------------------------------------------------
# Dubber with progress + all of the above
# --------------------------------------------------------------------------


STAGE_PERCENT = {
    "detect": 4,
    "prepare": 6,
    "diarize": 16,
    "stt": 34,
    "gender": 42,
    "translate": 50,
    "voices": 60,
    "tts": 64,
    "mix": 90,
    "render": 95,
    "done": 100,
}


class HindiDubber:
    """Runs the open-dubbing pipeline with our free Hindi pieces."""

    def __init__(
        self,
        *,
        job_dir: str,
        input_file: str,
        output_directory: str,
        whisper_model: str,
        nllb_model: str,
        cpu_threads: int,
        source_language: str | None = None,
        speaker_voices: Dict[str, str] | None = None,
        report: Callable[[str, int, str], None] | None = None,
        cancel: threading.Event | None = None,
    ):
        self.job_dir = job_dir
        self.input_file = input_file
        self.output_directory = output_directory
        self.whisper_model = whisper_model
        self.nllb_model = nllb_model
        self.cpu_threads = cpu_threads
        # None / "auto" -> Whisper se detect; warna ISO 639-3 code.
        self.source_language = source_language
        self.resolved_source: Optional[str] = None
        self.speaker_voices = speaker_voices or {}
        self.report = report or (lambda stage, pct, msg: None)
        self.cancel = cancel or threading.Event()

        os.makedirs(self.output_directory, exist_ok=True)

        torch.set_num_threads(max(1, cpu_threads))

        self.tts = build_tts(self.speaker_voices)
        # --- energy-based rate adjustment: calculate per-speaker rate from original audio ---
        try:
            rms_total = _calculate_rms_energy(self.input_file)
            speaker_rate = _energy_to_rate(rms_total)
            self.tts.speaker_rate = speaker_rate
        except Exception:
            # if energy calc fails, keep default 1.0
            pass
        # ----------------------------------------------------------------
        self._stt = None
        self._translation = None

    @property
    def stt(self):
        if self._stt is None:
            self._stt = build_stt(self.whisper_model, "cpu", self.cpu_threads)
            self._stt.load_model()
        return self._stt

    @property
    def translation(self):
        if self._translation is None:
            self._translation = build_translator(self.nllb_model, "cpu")
        return self._translation

    # -- source language --------------------------------------------------
    def _resolve_source_language(self) -> str:
        """Manual code, ya Whisper se auto-detect + NLLB support check."""
        requested = (self.source_language or "auto").strip().lower()
        if requested in ("", "auto", "detect"):
            self._stage("detect", "Video ki bhasha pehchan rahe hain")
            source = self.stt.detect_language(self.input_file)
        else:
            source = requested

        pairs = self.translation.get_language_pairs()
        if (source, "hin") not in pairs:
            raise RuntimeError(
                f"Is video ki bhasha ({source}) se Hindi dubbing support nahi hai. "
                "Naya job banate waqt source language manually chuno."
            )
        self.resolved_source = source
        return source

    # -- progress ---------------------------------------------------------
    def _stage(self, stage: str, message: str):
        if self.cancel.is_set():
            raise RuntimeError("cancelled")
        self.report(stage, STAGE_PERCENT.get(stage, 0), message)

    def _make_dubber(self):
        from open_dubbing.dubbing import Dubber

        outer = self

        class ProgressDubber(Dubber):
            @property
            def pyannote_pipeline(self):
                return outer._pyannote

            def run_preprocessing(self):
                outer._stage("prepare", "Audio/video aur background music alag kar rahe hain")
                super().run_preprocessing()

            def run_speech_to_text(self):
                outer._stage("stt", "English transcript aur speakers pehchan rahe hain")
                super().run_speech_to_text()

            def run_translation(self):
                outer._stage("translate", "Hindi me translate kar rahe hain")
                super().run_translation()
                # surface what the strong-language pass produced
                for row in self.utterance_metadata:
                    src = row.get("text", "")
                    if outer._needs_review(src, row.get("translated_text", "")):
                        row["_review"] = True

            def run_configure_text_to_speech(self):
                super().run_configure_text_to_speech()
                outer._stage("voices", "Har character ko awaaz de rahe hain")

            def run_text_to_speech(self):
                outer._stage("tts", "Hindi awaaz bana rahe hain")
                super().run_text_to_speech()

            def run_postprocessing(self):
                outer._stage("mix", "Music + Hindi awaaz mix kar rahe hain")
                super().run_postprocessing()

        dubber = ProgressDubber(
            input_file=self.input_file,
            output_directory=self.output_directory,
            source_language=self.resolved_source or self._resolve_source_language(),
            target_language="hin",
            target_language_region="hi-IN",
            hugging_face_token=None,
            tts=self.tts,
            translation=self.translation,
            stt=self.stt,
            device="cpu",
            device_pyannote="cpu",
            cpu_threads=self.cpu_threads,
            clean_intermediate_files=False,
            original_subtitles=False,
            dubbed_subtitles=False,
        )
        dubber.__dict__["pyannote_pipeline"] = self._pyannote
        return dubber

    @staticmethod
    def _needs_review(source_text: str, hindi_text: str) -> bool:
        from . import lexicon

        return lexicon.needs_review(source_text, hindi_text)

    # -- entry points -----------------------------------------------------
    def run(self):
        from . import config

        self._resolve_source_language()
        self._stage("prepare", "Speaker model load kar rahe hain")
        self._pyannote = load_local_pyannote(
            str(config.PYANNOTE_SEGMENTATION), str(config.PYANNOTE_EMBEDDING)
        )

        dubber = self._make_dubber()
        started = time.time()
        dubber.dub()
        self._last_dubber = dubber
        self._elapsed = time.time() - started
        self._stage("done", "Taiyar hai")
        return dubber

    def update(self):
        """Re-render after the user edited lines or voices."""
        from . import config

        if not self.resolved_source:
            self._resolve_source_language()
        self._stage("prepare", "Badle hue lines dobara bana rahe hain")
        self._pyannote = load_local_pyannote(
            str(config.PYANNOTE_SEGMENTATION), str(config.PYANNOTE_EMBEDDING)
        )
        dubber = self._make_dubber()
        dubber.update()
        self._last_dubber = dubber
        self._stage("done", "Taiyar hai")
        return dubber
