"""RouterTTS ke fallback tests — open_dubbing stub, saare synth fake.

Asal Gemini / Chatterbox / Edge call bilkul nahi hota: teeno engine
fake hain, sirf router ki planning aur fallback logic test hoti hai.
"""

import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# --- open_dubbing stubs (is machine par package install nahi hai) ----------
_od = types.ModuleType("open_dubbing")
_od_tts = types.ModuleType("open_dubbing.text_to_speech")
_od_pydub = types.ModuleType("open_dubbing.pydub_audio_segment")


class Voice(NamedTuple):
    name: str
    gender: str
    region: str = ""


class TextToSpeech:
    """Asal base class ka wohi bartav: har line par _convert bulao."""

    def __init__(self):
        pass

    def dub_utterances(
        self,
        *,
        utterance_metadata,
        output_directory,
        target_language,
        audio_file,
        modified_metadata=None,
    ):
        from app.tts_router import output_filename_for

        out = []
        for utterance in utterance_metadata:
            copy = dict(utterance)
            if copy.get("for_dubbing", True):
                filename = output_filename_for(copy, output_directory)
                self._convert_text_to_speech(
                    assigned_voice=copy.get("assigned_voice", ""),
                    target_language=target_language,
                    output_filename=filename,
                    text=copy.get("translated_text", ""),
                    speed=1.0,
                )
                copy["dubbed_path"] = filename
            out.append(copy)
        return out


class FakeAudioSegment:
    def __init__(self, ms=9000):
        self._ms = ms

    @classmethod
    def from_file(cls, path):
        return cls(9000)

    def __len__(self):
        return self._ms

    def __getitem__(self, sl):
        return FakeAudioSegment(sl.stop - sl.start)

    def export(self, path, format=None):
        with open(path, "wb") as handle:
            handle.write(b"fake-mp3")
        return path


_od_tts.TextToSpeech = TextToSpeech
_od_tts.Voice = Voice
_od_pydub.AudioSegment = FakeAudioSegment
sys.modules["open_dubbing"] = _od
sys.modules["open_dubbing.text_to_speech"] = _od_tts
sys.modules["open_dubbing.pydub_audio_segment"] = _od_pydub

# --- ab router import karo ---------------------------------------------------
from app.gemini_client import (  # noqa: E402
    GeminiQuotaError,
    _ensure_wav,
    _pcm_to_wav,
)
from app.tts_router import RouterTTS  # noqa: E402


class FakeEdge:
    def __init__(self):
        self.calls = []

    def assign_voices(self, *, utterance_metadata, target_language,
                      target_language_region):
        return {}

    def _convert_text_to_speech(self, *, assigned_voice, target_language,
                                output_filename, text, speed):
        self.calls.append(text)
        with open(output_filename, "wb") as handle:
            handle.write(b"edge")
        return output_filename


def make_gemini(fail_after=1):
    state = {"calls": 0, "turns": []}

    def synth(transcript, speakers, *, api_key, model):
        state["calls"] += 1
        state["turns"].append(transcript)
        if state["calls"] > fail_after:
            raise GeminiQuotaError("quota khatm (fake)")
        return _pcm_to_wav(b"\x00\x00" * 2400)

    return synth, state


def make_chatterbox(fail=False):
    state = {"attempts": 0, "calls": []}

    def synth(text, output_filename):
        state["attempts"] += 1
        if fail:
            raise RuntimeError("chatterbox fail (fake)")
        state["calls"].append(text)
        with open(output_filename, "wb") as handle:
            handle.write(b"cb")
        return output_filename

    return synth, state


def make_utterances():
    rows = [
        ("A", 0.0, 1.0, "Male"), ("B", 1.5, 2.5, "Female"),
        ("A", 3.0, 4.0, "Male"), ("B", 4.5, 5.5, "Female"),
        ("C", 6.0, 7.0, "Male"),
        ("A", 20.0, 21.0, "Male"), ("B", 21.5, 22.5, "Female"),
        ("A", 23.0, 24.0, "Male"), ("B", 24.5, 25.5, "Female"),
        ("C", 26.0, 27.0, "Male"),
    ]
    return [
        {
            "id": i,
            "speaker_id": speaker,
            "start": start,
            "end": end,
            "gender": gender,
            "age": 30,
            "text": f"english {i}",
            "translated_text": f"line{i}",
            "for_dubbing": True,
        }
        for i, (speaker, start, end, gender) in enumerate(rows)
    ]


class TestRouterFallback(unittest.TestCase):
    def _router(self, speaker_voices=None, **kwargs):
        kwargs.setdefault("quota_picker", lambda needed: "fake-model")
        kwargs.setdefault("usage_recorder", lambda model: None)
        return RouterTTS(speaker_voices or {}, **kwargs)

    def _run(self, router, utterances):
        router.assign_voices(
            utterance_metadata=utterances,
            target_language="hin",
            target_language_region="",
        )
        tmpdir = tempfile.mkdtemp()
        result = router.dub_utterances(
            utterance_metadata=utterances,
            output_directory=tmpdir,
            target_language="hin",
            audio_file="bg.mp3",
        )
        return result

    def test_quota_falls_back_for_whole_video(self):
        gemini, gstate = make_gemini(fail_after=1)
        chatterbox, cstate = make_chatterbox()
        edge = FakeEdge()
        router = self._router(
            gemini_synth=gemini,
            chatterbox_synth=chatterbox,
            edge_tts=edge,
            api_key="test-key",
            order=["gemini", "chatterbox", "edge"],
        )
        result = self._run(router, make_utterances())

        # Pehla group Gemini se bana, dusre par quota khatm.
        self.assertEqual(gstate["calls"], 2)
        # Beech me engine nahi badalta: jo Gemini audio bana tha wo hata kar
        # poori video ek hi fallback engine (Chatterbox) par banti hai.
        self.assertEqual(len(cstate["calls"]), 10)
        self.assertEqual(edge.calls, [])
        self.assertEqual(router.last_plan_summary["engine"], "chatterbox")
        for row in result:
            self.assertTrue(os.path.exists(row["dubbed_path"]), row)

    def test_all_fail_down_to_edge(self):
        gemini, _ = make_gemini(fail_after=0)
        chatterbox, cstate = make_chatterbox(fail=True)
        edge = FakeEdge()
        router = self._router(
            gemini_synth=gemini,
            chatterbox_synth=chatterbox,
            edge_tts=edge,
            api_key="test-key",
            order=["gemini", "chatterbox", "edge"],
        )
        result = self._run(router, make_utterances())

        self.assertGreater(cstate["attempts"], 0)
        self.assertEqual(len(edge.calls), 10)
        self.assertEqual(router.actual_engine(), "edge")
        for row in result:
            self.assertTrue(os.path.exists(row["dubbed_path"]), row)

    def test_preflight_quota_low_skips_gemini(self):
        gemini, gstate = make_gemini(fail_after=99)
        chatterbox, cstate = make_chatterbox()
        edge = FakeEdge()
        router = self._router(
            gemini_synth=gemini,
            chatterbox_synth=chatterbox,
            edge_tts=edge,
            api_key="test-key",
            order=["gemini", "chatterbox", "edge"],
            quota_picker=lambda needed: None,
        )
        result = self._run(router, make_utterances())

        self.assertEqual(gstate["calls"], 0)
        self.assertEqual(len(cstate["calls"]), 10)
        self.assertEqual(router.last_plan_summary["engine"], "chatterbox")
        self.assertEqual(router.last_plan_summary["fallback_reason"], "quota")
        for row in result:
            self.assertTrue(os.path.exists(row["dubbed_path"]), row)

    def test_edge_voice_override_never_sent_to_gemini(self):
        gemini, gstate = make_gemini(fail_after=99)
        chatterbox, _ = make_chatterbox()
        edge = FakeEdge()
        router = self._router(
            {"A": "male_1"},  # UI se Edge awaaz
            gemini_synth=gemini,
            chatterbox_synth=chatterbox,
            edge_tts=edge,
            api_key="test-key",
            order=["gemini", "chatterbox", "edge"],
        )
        self._run(router, make_utterances())

        # A ki lines Gemini turns me kabhi nahi honi chahiye.
        spoken = []
        for turns in gstate["turns"]:
            for turn in turns:
                spoken.append(turn["text"] if isinstance(turn, dict) else turn)
        for text in ("line0", "line2", "line5", "line7"):
            self.assertNotIn(text, spoken)
            self.assertIn(text, edge.calls)


class TestGeminiAudioHandling(unittest.TestCase):
    def test_wav_is_not_wrapped_twice(self):
        wav = _pcm_to_wav(b"\x00\x00" * 100)
        self.assertIs(_ensure_wav(wav, "audio/wav"), wav)
        self.assertTrue(_ensure_wav(wav).startswith(b"RIFF"))

    def test_raw_pcm_gets_header(self):
        raw = b"\x00\x00" * 100
        self.assertTrue(_ensure_wav(raw, "audio/l16").startswith(b"RIFF"))


if __name__ == "__main__":
    unittest.main()
