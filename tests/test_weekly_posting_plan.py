import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "04-Workflows"))
from weekly_posting_plan import compare_requests, posting_plan_evidence
from workflow_state import WorkRecord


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

    def test_intake_plan_reference_reports_coverage_without_approval(self):
        with TemporaryDirectory() as path:
            work = WorkRecord(path)
            self.assertEqual(posting_plan_evidence(work, {}), {"status": "unavailable"})
            plan = compare_requests("2026-12-14", [])
            work.path("posting-plan.json").write_text(json.dumps(plan))
            reference = work.reference("posting-plan.json")
            intake = {"posting_plan_ref": reference}
            self.assertEqual(posting_plan_evidence(work, intake), {"status": "referenced", "reference": reference,
                             "week_start": "2026-12-14", "week_end": "2026-12-20"})
            work.path("posting-plan.json").write_text("{}")
            self.assertEqual(posting_plan_evidence(work, intake)["status"], "unverified")
