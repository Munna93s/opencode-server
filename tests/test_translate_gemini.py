"""GeminiFirstTranslator interface tests — koi network call nahi."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.translate_gemini import GeminiFirstTranslator


class TestTranslatorInterface(unittest.TestCase):
    def test_language_pair_guard_allows_any_to_hindi(self):
        translator = GeminiFirstTranslator(lambda: None)
        pairs = translator.get_language_pairs()
        self.assertIn(("eng", "hin"), pairs)
        self.assertIn(("spa", "hin"), pairs)
        self.assertNotIn(("hin", "hin"), pairs)
        self.assertNotIn(("eng", "spa"), pairs)

    def test_load_model_does_not_load_nllb(self):
        called = []

        def factory():
            called.append(True)
            raise AssertionError("NLLB load nahi hona chahiye")

        translator = GeminiFirstTranslator(factory)
        translator.load_model("nllb-200-distilled-600M")
        self.assertEqual(translator.model_name, "nllb-200-distilled-600M")
        self.assertEqual(called, [])


if __name__ == "__main__":
    unittest.main()
