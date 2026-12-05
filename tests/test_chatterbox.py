"""Chatterbox helper tests — model/worker load nahi hota, sirf logic."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, tts_chatterbox


class TestReferenceClips(unittest.TestCase):
    def setUp(self):
        self._old = config.VOICE_REFERENCE_DIR
        self.tmp = Path(tempfile.mkdtemp())
        config.VOICE_REFERENCE_DIR = self.tmp

    def tearDown(self):
        config.VOICE_REFERENCE_DIR = self._old

    def test_finds_wav(self):
        path = self.tmp / "A.wav"
        path.write_bytes(b"RIFF")
        self.assertEqual(tts_chatterbox.reference_for_speaker("A"), str(path))

    def test_missing_returns_none(self):
        self.assertIsNone(tts_chatterbox.reference_for_speaker("nobody"))
        self.assertIsNone(tts_chatterbox.reference_for_speaker(None))

    def test_empty_file_ignored(self):
        (self.tmp / "B.wav").write_bytes(b"")
        self.assertIsNone(tts_chatterbox.reference_for_speaker("B"))

    def test_available_is_bool(self):
        self.assertIsInstance(tts_chatterbox.available(), bool)


class TestSynthesisGuards(unittest.TestCase):
    def test_empty_text_raises(self):
        with self.assertRaises(tts_chatterbox.ChatterboxUnavailable):
            tts_chatterbox.synth_line("   ", "/tmp/x.mp3")


if __name__ == "__main__":
    unittest.main()
