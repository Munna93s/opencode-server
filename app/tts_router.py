"""TTS Router — user ke plan wali tarteeb me awaaz banata hai.

Order (config.TTS_ORDER, default):
  1. Gemini TTS   — scene batch me, ek request me zyada se zyada 2 speakers.
  2. Chatterbox   — GitHub CPU par local model, per-line, koi quota nahi.
  3. Edge TTS     — purana wala, akhri fallback.

**Engine poore video ke liye ek hi chuna jata hai.** Gemini requests pehle hi
(pre-flight) gina jaate hain: agar quota poora video ke liye kaafi hai to poora
video Gemini se banta hai, warna poora video fallback engine par jata hai.
Aadhi video Gemini + aadhi Chatterbox/Edge kabhi nahi hoti, kyunki beech me
engine badalne se ek hi character ki awaaz badal jati hai — jo robotic Edge se
bhi bura lagta hai.

Gemini ek scene ki awaaz ek saath deta hai, jabki open-dubbing har line ki
alag file maangta hai. Isiliye group ki awaaz ko text length + original
duration ke hisaab se kaat kar har line ki file bana di jati hai, aur katne ki
jagah silence par snap ki jati hai taaki shabd beech se na katein.
"""

import os
import re
import subprocess
import tempfile

from open_dubbing.text_to_speech import TextToSpeech, Voice

from . import config, quota
from .gemini_client import (
    GeminiBlockedError,
    GeminiError,
    GeminiQuotaError,
    synthesize_speech,
)
from .tts_batch import (
    count_dubbable_lines,
    count_gemini_requests,
    plan_batches,
)

GEMINI_MALE = [
    "Puck", "Charon", "Fenrir", "Orus", "Enceladus",
    "Iapetus", "Umbriel", "Alnilam", "Algenib", "Rasalgethi",
]
GEMINI_FEMALE = [
    "Zephyr", "Kore", "Leda", "Aoede", "Callirrhoe",
    "Autonoe", "Despina", "Erinome", "Laomedeia", "Gacrux",
]
GEMINI_VOICES = [(name, "Male") for name in GEMINI_MALE] + [
    (name, "Female") for name in GEMINI_FEMALE
]

# Split point silence se kitni door ho to bhi chalega.
_SPLIT_SNAP_MS = 800


def output_filename_for(utterance, output_directory: str) -> str:
    """open-dubbing ke base class jaisa hi per-line file naam."""
    path = utterance.get("path")
    if path:
        base = os.path.splitext(os.path.basename(path))[0]
        return os.path.join(output_directory, f"dubbed_{base}.mp3")
    return os.path.join(
        output_directory,
        f"dubbed_chunk_{utterance['start']}_{utterance['end']}.mp3",
    )


def split_proportional(total_ms: int, weights: list[int]) -> list[tuple[int, int]]:
    """Total samay ko weights ke hisaab se (start_ms, end_ms) tukdo me baanto."""
    total_weight = sum(max(1, w) for w in weights) or 1
    slices = []
    cursor = 0
    for i, weight in enumerate(weights):
        if i == len(weights) - 1:
            end = total_ms
        else:
            end = cursor + int(total_ms * max(1, weight) / total_weight)
        slices.append((cursor, end))
        cursor = end
    return slices


def _line_weight(utterance, text: str) -> float:
    """Line ko kitna audio milna chahiye — original duration + text length."""
    try:
        duration = float(utterance["end"]) - float(utterance["start"])
    except (KeyError, TypeError, ValueError):
        duration = len(text) / 13.0
    duration = max(0.3, duration)
    char_time = max(0.2, len(text) / 13.0)
    return max(0.5, 0.55 * duration + 0.45 * char_time)


class RouterTTS(TextToSpeech):
    """Gemini -> Chatterbox -> Edge, poore video ke liye ek engine."""

    speaker_rate: float = 1.0

    def __init__(
        self,
        speaker_voices=None,
        *,
        gemini_synth=None,
        chatterbox_synth=None,
        edge_tts=None,
        api_key: str | None = None,
        order=None,
        quota_picker=None,
        usage_recorder=None,
        on_plan=None,
    ):
        super().__init__()
        self.speaker_voices = speaker_voices or {}
        self._gemini_synth = gemini_synth or synthesize_speech
        self._chatterbox_synth = chatterbox_synth  # None -> asal wala (lazy)
        self._edge = edge_tts  # None -> HindiEdgeTTS (lazy)
        self.api_key = config.GEMINI_API_KEY if api_key is None else api_key
        self.order = list(order) if order else list(config.TTS_ORDER)
        self._quota_picker = quota_picker or quota.pick_model
        self._usage_recorder = usage_recorder or quota.record
        self._on_plan = on_plan
        self._assignment: dict[str, str] = {}
        self._speaker_engine: dict[str, str] = {}
        self._edge_speakers: set[str] = set()
        self._edge_assignment: dict[str, str] = {}
        self._gemini_exhausted = False
        self._gemini_disabled_reason = ""
        self._gemini_model = config.GEMINI_TTS_MODEL
        self._prebuilt: dict[str, str] = {}
        self._line_engine: dict[str, str] = {}
        self._speaker_of_file: dict[str, str] = {}
        self._engine_counts: dict[str, int] = {}
        self.last_plan_summary: dict = {}

    # ------------------------------------------------------------------
    # Voices
    # ------------------------------------------------------------------

    def get_available_voices(self, language_code: str):
        return [
            Voice(name=name, gender=gender, region="hi-IN")
            for name, gender in GEMINI_VOICES
        ]

    def get_languages(self):
        return []

    @property
    def edge(self):
        if self._edge is None:
            from .tts_edge import HindiEdgeTTS

            self._edge = HindiEdgeTTS(device="cpu")
            self._edge.speaker_voices = self.speaker_voices
            self._edge.speaker_rate = self.speaker_rate
        return self._edge

    def assign_voices(
        self,
        *,
        utterance_metadata,
        target_language: str,
        target_language_region: str,
    ):
        from .voices import BY_ID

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

        # Edge ka apna assignment fallback ke liye pehle se bana lo.
        try:
            self._edge_assignment = self.edge.assign_voices(
                utterance_metadata=utterance_metadata,
                target_language=target_language,
                target_language_region=target_language_region,
            )
        except Exception:
            self._edge_assignment = {}

        used = {"Male": 0, "Female": 0}
        assignment = {}
        edge_speakers: set[str] = set()
        for speaker in speakers:
            speaker_id = speaker["speaker_id"]
            override = self.speaker_voices.get(speaker_id)
            if override in BY_ID:
                # UI se Edge wali awaaz chuni gayi — ye speaker Edge par.
                self._speaker_engine[speaker_id] = "edge"
                assignment[speaker_id] = override
                edge_speakers.add(speaker_id)
                continue
            if override in GEMINI_MALE or override in GEMINI_FEMALE:
                self._speaker_engine[speaker_id] = "gemini"
                assignment[speaker_id] = override
                continue
            gender = "Male" if str(speaker["gender"]).lower().startswith("m") else "Female"
            pool = GEMINI_MALE if gender == "Male" else GEMINI_FEMALE
            voice = pool[used[gender] % len(pool)]
            used[gender] += 1
            self._speaker_engine[speaker_id] = "gemini"
            assignment[speaker_id] = voice

        self._assignment = assignment
        self._edge_speakers = edge_speakers
        return assignment

    # ------------------------------------------------------------------
    # Planning + Gemini group synthesis (dub_utterances se pehle)
    # ------------------------------------------------------------------

    def _chatterbox_available(self) -> bool:
        if self._chatterbox_synth is not None:
            return True
        try:
            from . import tts_chatterbox

            return tts_chatterbox.available()
        except Exception:
            return False

    def _line_fallback_engine(self) -> str:
        for engine in self.order:
            if engine == "chatterbox" and self._chatterbox_available():
                return "chatterbox"
            if engine == "edge":
                return "edge"
        return "edge"

    def _build_plan(self, utterances, use_gemini: bool):
        return plan_batches(
            utterances,
            gap_seconds=config.TTS_GROUP_GAP_SECONDS,
            max_chars=config.TTS_GROUP_MAX_CHARS,
            max_seconds=config.TTS_GROUP_MAX_SECONDS,
            minor_speaker_max_lines=config.TTS_MINOR_SPEAKER_MAX_LINES,
            exclude_speakers=self._edge_speakers,
            use_gemini=use_gemini,
        )

    def _discard_prebuilt(self):
        for path in self._prebuilt.values():
            try:
                if os.path.exists(path):
                    os.remove(path)
            except OSError:
                pass
        self._prebuilt = {}

    def _record_usage(self):
        try:
            self._usage_recorder(self._gemini_model)
        except Exception:
            pass

    def _plan(self, utterance_metadata, output_directory, modified_metadata):
        self._prebuilt = {}
        self._line_engine = {}
        self._speaker_of_file = {}
        self._engine_counts = {}

        if modified_metadata is not None:
            allowed = {u["id"] for u in modified_metadata}
            utterances = [
                u if u.get("id") in allowed else {**u, "for_dubbing": False}
                for u in utterance_metadata
            ]
        else:
            utterances = list(utterance_metadata)

        use_gemini = (
            "gemini" in self.order
            and bool(self.api_key)
            and not self._gemini_exhausted
        )
        if "gemini" not in self.order:
            self._gemini_disabled_reason = "off"
        elif not self.api_key:
            self._gemini_disabled_reason = "no_key"
        elif self._gemini_exhausted:
            self._gemini_disabled_reason = self._gemini_disabled_reason or "quota"

        plan = self._build_plan(utterances, use_gemini)
        groups = count_gemini_requests(plan)

        # --- pre-flight: poore video ke liye quota hai ya nahi ------------
        if use_gemini and groups:
            model = self._quota_picker(groups)
            if not model:
                use_gemini = False
                self._gemini_disabled_reason = "quota"
                plan = self._build_plan(utterances, False)
                groups = 0
            else:
                self._gemini_model = model

        # --- Gemini groups pehle bana lo (all-or-nothing) ----------------
        gemini_ok = False
        if use_gemini and groups:
            gemini_ok = True
            for item in [p for p in plan if p.get("kind") == "gemini_group"]:
                if not self._synth_group(
                    utterances, item["indices"], output_directory
                ):
                    gemini_ok = False
                    break
            if not gemini_ok:
                # Beech me engine badalna sabse bura hai — jo bana hai hatao
                # aur poori video ek hi fallback engine par banao.
                self._discard_prebuilt()
                plan = self._build_plan(utterances, False)
                groups = 0

        fallback_engine = self._line_fallback_engine()

        for item in plan:
            if item["kind"] == "line":
                index = item["index"]
                filename = output_filename_for(utterances[index], output_directory)
                speaker_id = utterances[index]["speaker_id"]
                self._speaker_of_file[filename] = speaker_id
                if self._speaker_engine.get(speaker_id) == "edge":
                    self._line_engine[filename] = "edge"
                else:
                    self._line_engine[filename] = fallback_engine
            elif item["kind"] == "gemini_group":
                for index in item["indices"]:
                    filename = output_filename_for(utterances[index], output_directory)
                    self._speaker_of_file[filename] = utterances[index]["speaker_id"]

        engine = "gemini" if gemini_ok else fallback_engine
        self.last_plan_summary = {
            "engine": engine,
            "model": self._gemini_model if gemini_ok else None,
            "gemini_requests": groups if gemini_ok else 0,
            "fallback_reason": "" if gemini_ok else self._gemini_disabled_reason,
            "speakers": len(self._assignment),
            "lines": count_dubbable_lines(plan),
        }
        if self._on_plan:
            try:
                self._on_plan(self.last_plan_summary)
            except Exception:
                pass

    def engine_message(self) -> str:
        """UI ke liye chhota badge text."""
        info = self.last_plan_summary or {}
        engine = info.get("engine") or "?"
        if engine == "gemini":
            model = info.get("model") or config.GEMINI_TTS_MODEL
            requests = info.get("gemini_requests", 0)
            left = quota.remaining(model)
            return f"Gemini ({model}) · {requests} request · {left} quota bachi"
        if engine == "chatterbox":
            return f"Chatterbox (Hindi) · {info.get('lines', 0)} lines · Gemini quota nahi"
        reason = info.get("fallback_reason")
        suffix = f" · {reason}" if reason else ""
        return f"Edge TTS{suffix}"

    def _note_engine(self, engine: str) -> None:
        self._engine_counts[engine] = self._engine_counts.get(engine, 0) + 1

    def actual_engine(self) -> str:
        """Run ke baad asal me kaunsa engine chala (line count ke hisaab se)."""
        counts = {name: n for name, n in self._engine_counts.items() if n}
        if not counts:
            return ""
        preference = {"gemini": 0, "chatterbox": 1, "edge": 2}
        return max(counts, key=lambda name: (counts[name], -preference.get(name, 9)))

    def _synth_group(self, utterances, indices, output_directory) -> bool:
        """Ek group ki Gemini awaaz banao aur lines me kaat kar rakh do."""
        speakers_in_order = []
        for index in indices:
            speaker_id = utterances[index]["speaker_id"]
            if speaker_id not in speakers_in_order:
                speakers_in_order.append(speaker_id)

        # Guard: Edge-wale speaker ki awaaz Gemini request me kabhi na jaye.
        for speaker_id in speakers_in_order:
            if self._speaker_engine.get(speaker_id) == "edge":
                return False
            if speaker_id not in self._assignment:
                return False

        labels = {
            speaker_id: f"Speaker {n + 1}"
            for n, speaker_id in enumerate(speakers_in_order)
        }
        speaker_configs = [
            (labels[sid], self._assignment[sid]) for sid in speakers_in_order
        ]

        turns = []
        for index in indices:
            utterance = utterances[index]
            text = (
                utterance.get("translated_text") or utterance.get("text") or ""
            ).strip()
            if not text:
                continue
            turn = {"text": text}
            if len(speakers_in_order) > 1:
                turn["speaker"] = labels[utterance["speaker_id"]]
            turns.append(turn)
        if not turns:
            return True

        try:
            wav_bytes = self._gemini_synth(
                turns,
                speaker_configs,
                api_key=self.api_key,
                model=self._gemini_model,
            )
        except GeminiQuotaError:
            self._gemini_exhausted = True
            self._gemini_disabled_reason = "quota"
            return False
        except GeminiBlockedError:
            self._gemini_exhausted = True
            self._gemini_disabled_reason = "safety"
            return False
        except GeminiError:
            self._gemini_disabled_reason = "error"
            return False

        self._record_usage()

        fd, wav_path = tempfile.mkstemp(suffix=".wav", dir=output_directory)
        mp3_path = wav_path + ".mp3"
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(wav_bytes)
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error", "-i", wav_path,
                    "-c:a", "libmp3lame", "-b:a", "192k", mp3_path,
                ],
                check=True,
            )
            self._split_group(mp3_path, utterances, indices, output_directory)
        except Exception:
            return False
        finally:
            for path in (wav_path, mp3_path):
                if os.path.exists(path):
                    os.remove(path)
        return True

    # ------------------------------------------------------------------
    # Group ko lines me kaatna (silence par snap)
    # ------------------------------------------------------------------

    def _silence_midpoints_ms(self, path: str, total_ms: int) -> list[float]:
        try:
            proc = subprocess.run(
                [
                    "ffmpeg", "-hide_banner", "-nostats", "-i", path,
                    "-af", "silencedetect=noise=-32dB:d=0.18",
                    "-f", "null", "-",
                ],
                capture_output=True,
                text=True,
                timeout=90,
            )
        except Exception:
            return []
        text = proc.stderr or ""
        starts = [float(x) for x in re.findall(r"silence_start:\s*([0-9.]+)", text)]
        ends = [float(x) for x in re.findall(r"silence_end:\s*([0-9.]+)", text)]
        midpoints = []
        for start, end in zip(starts, ends):
            mid = (start + end) * 500.0  # seconds -> ms, /2
            if 0.0 < mid < total_ms:
                midpoints.append(mid)
        return midpoints

    def _split_points(self, total_ms: int, weights: list[float], midpoints: list[float]):
        """Cumulative boundaries (ms) — proportional, phir silence par snap."""
        total_weight = sum(weights) or 1.0
        points: list[int] = []
        previous = 0
        accumulator = 0.0
        count = len(weights) - 1
        for n in range(count):
            accumulator += weights[n]
            target = total_ms * accumulator / total_weight
            remaining = count - n
            low = previous + 200
            high = total_ms - 200 * remaining
            if high <= low:
                high = low + 1
            target = min(max(target, low), high)

            candidates = [
                m for m in midpoints if low <= m <= high and abs(m - target) <= _SPLIT_SNAP_MS
            ]
            if candidates:
                target = min(candidates, key=lambda m: abs(m - target))

            point = int(target)
            points.append(point)
            previous = point
        return points

    def _split_group(self, group_mp3, utterances, indices, output_directory):
        from open_dubbing.pydub_audio_segment import AudioSegment

        audio = AudioSegment.from_file(group_mp3)
        total_ms = len(audio)
        weights = []
        for index in indices:
            utterance = utterances[index]
            text = (
                utterance.get("translated_text") or utterance.get("text") or ""
            ).strip()
            weights.append(_line_weight(utterance, text))

        midpoints = self._silence_midpoints_ms(group_mp3, total_ms)
        points = self._split_points(total_ms, weights, midpoints)
        boundaries = [0] + points + [total_ms]

        for index, start_ms, end_ms in zip(indices, boundaries, boundaries[1:]):
            filename = output_filename_for(utterances[index], output_directory)
            audio[start_ms:end_ms].export(filename, format="mp3")
            self._prebuilt[filename] = filename

    # ------------------------------------------------------------------
    # open-dubbing hooks
    # ------------------------------------------------------------------

    def dub_utterances(
        self,
        *,
        utterance_metadata,
        output_directory,
        target_language,
        audio_file,
        modified_metadata=None,
    ):
        self._plan(utterance_metadata, output_directory, modified_metadata)
        return super().dub_utterances(
            utterance_metadata=utterance_metadata,
            output_directory=output_directory,
            target_language=target_language,
            audio_file=audio_file,
            modified_metadata=modified_metadata,
        )

    def _convert_text_to_speech(
        self,
        *,
        assigned_voice: str,
        target_language: str,
        output_filename: str,
        text: str,
        speed: float,
    ) -> str:
        prebuilt = self._prebuilt.get(output_filename)
        if prebuilt and os.path.exists(prebuilt) and os.path.getsize(prebuilt) > 0:
            self._note_engine("gemini")
            return output_filename

        engine = self._line_engine.get(output_filename) or self._line_fallback_engine()
        speaker_id = self._speaker_of_file.get(output_filename)

        if engine == "chatterbox":
            try:
                result = self._synth_chatterbox(text, output_filename, speaker_id)
                self._note_engine("chatterbox")
                return result
            except Exception:
                engine = "edge"  # Chatterbox fail — Edge sambhal lega

        edge_voice = self._edge_assignment.get(speaker_id or "", assigned_voice)
        from .voices import BY_ID

        if edge_voice not in BY_ID:
            edge_voice = "female_1"
        result = self.edge._convert_text_to_speech(
            assigned_voice=edge_voice,
            target_language=target_language,
            output_filename=output_filename,
            text=text,
            speed=speed,
        )
        self._note_engine("edge")
        return result

    def _synth_chatterbox(self, text: str, output_filename: str, speaker_id: str | None = None) -> str:
        if self._chatterbox_synth is not None:
            return self._chatterbox_synth(text, output_filename)
        from .tts_chatterbox import synth_line

        return synth_line(
            text,
            output_filename,
            language_id="hi",
            exaggeration=config.CHATTERBOX_EXAGGERATION,
            cfg_weight=config.CHATTERBOX_CFG_WEIGHT,
            speaker_id=speaker_id,
        )
