"""tts_batch.plan_batches ke tests — shudh logic, koi I/O nahi."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.tts_batch import (
    count_dubbable_lines,
    count_gemini_requests,
    plan_batches,
)


def U(index, speaker, start, end, text="ek line", dub=True):
    return {
        "id": index,
        "speaker_id": speaker,
        "start": float(start),
        "end": float(end),
        "translated_text": text,
        "for_dubbing": dub,
    }


def covered_indices(plan):
    covered = []
    for item in plan:
        if item["kind"] == "gemini_group":
            covered.extend(item["indices"])
        else:
            covered.append(item["index"])
    return covered


class TestPlanBatches(unittest.TestCase):
    def test_two_speakers_small_gap_one_group(self):
        utterances = []
        t = 0.0
        for i in range(8):
            utterances.append(U(i, "A" if i % 2 == 0 else "B", t, t + 1.0))
            t += 1.5
        plan = plan_batches(utterances)
        groups = [p for p in plan if p["kind"] == "gemini_group"]
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["indices"], list(range(8)))
        self.assertEqual(sorted(covered_indices(plan)), list(range(8)))

    def test_big_gap_splits_groups(self):
        utterances = [
            U(0, "A", 0, 1), U(1, "B", 1.5, 2.5),
            U(2, "A", 3, 4), U(3, "B", 4.5, 5.5),
            U(4, "A", 30, 31), U(5, "B", 31.5, 32.5),
            U(6, "A", 33, 34), U(7, "B", 34.5, 35.5),
        ]
        plan = plan_batches(utterances)
        groups = [p for p in plan if p["kind"] == "gemini_group"]
        self.assertEqual(len(groups), 2)
        self.assertEqual(groups[0]["indices"], [0, 1, 2, 3])
        self.assertEqual(groups[1]["indices"], [4, 5, 6, 7])

    def test_third_speaker_closes_group(self):
        utterances = []
        t = 0.0
        for i in range(8):  # A aur B ki 4-4 lines (dono main speakers)
            utterances.append(U(i, "A" if i % 2 == 0 else "B", t, t + 1.0))
            t += 1.5
        for j in range(4):  # phir C ki 4 lines — teesra speaker
            utterances.append(U(8 + j, "C", t, t + 1.0))
            t += 1.5
        plan = plan_batches(utterances)
        groups = [p for p in plan if p["kind"] == "gemini_group"]
        self.assertEqual(len(groups), 2)
        self.assertEqual(groups[0]["indices"], list(range(8)))
        self.assertEqual(groups[1]["indices"], [8, 9, 10, 11])
        self.assertEqual(groups[1]["speakers"], ["C"])

    def test_minor_speaker_goes_to_line(self):
        utterances = [
            U(0, "A", 0, 1), U(1, "B", 1.5, 2.5),
            U(2, "C", 3, 4),  # C ki sirf 2 lines — minor
            U(3, "A", 4.5, 5.5), U(4, "B", 6, 7),
            U(5, "A", 7.5, 8.5), U(6, "B", 9, 10),
            U(7, "A", 10.5, 11.5), U(8, "B", 12, 13),
            U(9, "C", 13.5, 14.5),
        ]
        plan = plan_batches(utterances, minor_speaker_max_lines=3)
        line_indices = [p["index"] for p in plan if p["kind"] == "line"]
        self.assertEqual(sorted(line_indices), [2, 9])
        self.assertEqual(sorted(covered_indices(plan)), list(range(10)))

    def test_minor_speaker_off_by_default(self):
        utterances = [
            U(0, "A", 0, 1), U(1, "B", 1.5, 2.5), U(2, "C", 3, 4),
        ]
        plan = plan_batches(utterances)
        self.assertEqual(count_gemini_requests(plan), 2)  # A+B, phir C
        self.assertEqual(count_dubbable_lines(plan), 3)

    def test_excluded_speaker_goes_to_line(self):
        utterances = [
            U(0, "A", 0, 1), U(1, "B", 1.5, 2.5),
            U(2, "A", 3, 4), U(3, "B", 4.5, 5.5),
        ]
        plan = plan_batches(utterances, exclude_speakers={"A"})
        line_indices = [p["index"] for p in plan if p["kind"] == "line"]
        self.assertEqual(line_indices, [0, 2])
        self.assertEqual(sorted(covered_indices(plan)), list(range(4)))

    def test_three_minute_reel_is_one_request(self):
        """1-3 min reel, 2 speakers, normal pauses → ek hi Gemini request."""
        utterances = []
        t = 0.0
        for i in range(30):
            utterances.append(
                U(i, "A" if i % 2 == 0 else "B", t, t + 2.0, text="yeh ek lambi line hai " * 3)
            )
            t += 4.0  # 2 s bolne ke baad 2 s ka pause (reel jaisa)
        self.assertLess(t, 180.0)
        plan = plan_batches(utterances)
        self.assertEqual(count_gemini_requests(plan), 1)
        self.assertEqual(count_dubbable_lines(plan), 30)

    def test_no_gemini_all_lines(self):
        utterances = [U(i, "A" if i % 2 == 0 else "B", i * 1.5, i * 1.5 + 1)
                      for i in range(6)]
        plan = plan_batches(utterances, use_gemini=False)
        self.assertTrue(all(p["kind"] == "line" for p in plan))
        self.assertEqual(sorted(covered_indices(plan)), list(range(6)))

    def test_skip_non_dubbing(self):
        utterances = [
            U(0, "A", 0, 1),
            U(1, "A", 1.5, 2.5, dub=False),
            U(2, "A", 3, 4, text="   "),
        ]
        plan = plan_batches(utterances)

        def first_index(item):
            return item["indices"][0] if item["kind"] == "gemini_group" else item["index"]

        kinds = {first_index(p): p["kind"] for p in plan}
        self.assertEqual(kinds[1], "skip")
        self.assertEqual(kinds[2], "skip")
        self.assertEqual(sorted(covered_indices(plan)), [0, 1, 2])


if __name__ == "__main__":
    unittest.main()
