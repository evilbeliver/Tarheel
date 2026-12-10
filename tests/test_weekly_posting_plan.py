import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "04-Workflows"))
from weekly_posting_plan import compare_requests


class WeeklyPostingPlanTests(unittest.TestCase):
    def test_overlap_duplicate_followup_and_week_boundaries(self):
        foster = {"id": "C1:1", "story": "Foster update", "source": "foster",
                  "date": "2026-12-14", "time": "18:30"}
        alumni = {**foster, "id": "C2:2", "story": "Alumni update", "source": "alumni"}
        results = compare_requests("2026-12-14", [
            alumni, foster, foster, {**foster, "date": "2026-12-20"},
            {**foster, "date": "2026-12-21"}, {**foster, "date": "2026-12-13"},
            {**alumni, "time": "18:31"},
        ])
        first, next_minute, last = results["slots"]
        self.assertEqual(["C1:1", "C2:2"], [row["id"] for row in first["requests"]])
        self.assertIn("question", first)
        self.assertNotIn("question", next_minute)
        self.assertEqual("2026-12-20", last["date"])
        self.assertEqual(results, compare_requests("2026-12-14", [
            {**alumni, "time": "18:31"}, {**foster, "date": "2026-12-20"}, foster, alumni,
        ]))

    def test_unresolved_time_stays_a_question(self):
        plan = compare_requests("2026-12-14", [
            {"id": "C1:1", "story": "Foster update", "source": "foster",
             "question": "What time on Saturday?"},
        ])
        self.assertEqual([], plan["slots"])
        self.assertEqual("What time on Saturday?", plan["questions"][0]["question"])
