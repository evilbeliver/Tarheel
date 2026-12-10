"""Small synthetic checks for weekly receipt replay and checkpoint compatibility."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch


WORKFLOWS = Path(__file__).resolve().parents[1] / "04-Workflows"
sys.path.insert(0, str(WORKFLOWS))
import publishing_workflow as publishing
from image_workflow import prior_weekly_request, weekly_request
from weekly_workflow import WeeklyRun, dates_for
from workflow_state import WorkRecord, json_bytes


class WeeklyPublishingTests(unittest.TestCase):
    def setUp(self):
        self.platform = "facebook"
        self.day = "2026-12-09"
        self.payload = {"platform": self.platform, "brand_id": "fixture-brand", "account_id": "fixture-facebook",
                        "format": "feed", "caption": "Synthetic weekly caption", "disclosure": "generated",
                        "media": [{"sha256": "a" * 64}], "scheduled_at": f"{self.day}T09:30:00-05:00"}
        self.operation = publishing.plan_operation(self.payload)
        self.record = {"as_of": "2026-12-09T08:00:00-05:00", "events": [], "mode": "offline_mock",
                       "media": {"still": {"file": "fixture.png", "record": "review.json"}},
                       "submissions": {self.platform: {"assets": ["still"]}}}
        self.run = SimpleNamespace(publishing_records={self.day: self.record}, work=SimpleNamespace(root=Path(".")),
                                   workflow=SimpleNamespace(workflow="weekly"),
                                   records={"media": {f"{self.day}.image": {"path": "fixture.png"},
                                                      f"{self.day}.review": {"path": "review.json"}}})

    def add_event(self, kind, **fields):
        event = {"kind": kind, "id": f"event-{len(self.record['events'])}", "evidence_id": "synthetic-evidence",
                 "operation_id": self.operation["operation_id"], "platform": self.platform, **fields}
        self.record["events"].append(event)
        return event

    def readback(self, **changes):
        return {**self.payload, "status": "scheduled", "planner_id": "fixture-planner",
                "media_sha256": ["a" * 64], **changes}

    def replay(self):
        self.operation.update(stage="ready", attempts=0, receipts=[])
        with patch.object(publishing, "preflight", return_value=({self.platform: self.operation}, {}, {})):
            operations = WeeklyRun.scheduling(self.run, self.day, {"stage": "image_approved"}, protect_readbacks_from=0)
        return operations[self.platform]

    def test_missing_schedule_authorization_holds_preflight(self):
        status = {"subjects": {self.day: {"scope": {}, "items": {self.platform: {}}}}}
        workflow = SimpleNamespace(status=lambda: status, current_research=lambda _: {}, roles={"human": ["fixture-owner"]})
        self.record.update(trusted_targets={"brand_id": "fixture-brand", "schedule_actors": ["fixture-owner"]}, media={},
                           preflight={self.platform: {"operation_digest": self.operation["operation_id"],
                                                      "evidence_id": "fixture-preflight",
                                                      "checked_at": self.record["as_of"], "scheduled_clear": True,
                                                      "published_clear": True, "slot_clear": True, "privacy_clear": True,
                                                      "destination_clear": True}})
        with patch.object(publishing, "submission", return_value=(self.payload, publishing.aware(self.record["as_of"]))):
            self.record["schedule_authorizations"] = {}
            operations, _, _ = publishing.preflight(workflow, self.day, self.record, Path("."))
        self.assertEqual(operations[self.platform]["stage"], "blocked")
        self.assertIn("explicit authorization", operations[self.platform]["reason"])

    def test_conflicting_readback_preserves_verified_planner_id(self):
        self.add_event("mock_submit", outcome="accepted", planner_id="fixture-planner")
        self.add_event("schedule_readback", match_count=1, observed=self.readback())
        self.add_event("schedule_readback", match_count=1, observed=self.readback(planner_id="different-planner"))
        result = self.replay()
        self.assertEqual(result["stage"], "scheduled_verified")
        self.assertEqual(result["planner_id"], "fixture-planner")
        self.assertIn("different planner record", result["readback_conflict"])

    def test_saved_intent_recovers_publication_without_submission_response(self):
        intent = self.add_event("schedule_intent", at="2026-12-09T08:10:00-05:00")
        self.add_event("published_readback", match_count=1, intent_id=intent["id"], at="2026-12-09T09:32:00-05:00",
                       observed=self.readback(status="published", post_id="fixture-publication", published_at="2026-12-09T09:31:00-05:00"))
        result = self.replay()
        self.assertEqual(result["stage"], "published_verified")
        self.assertEqual(result["attempts"], 1)
        self.assertEqual(result["post_id"], "fixture-publication")

    def test_second_intent_requires_reconciliation(self):
        self.add_event("schedule_intent", at="2026-12-09T08:10:00-05:00")
        self.add_event("schedule_intent", at="2026-12-09T08:11:00-05:00")
        with self.assertRaisesRegex(ValueError, "already outstanding"):
            self.replay()

    def test_caption_amendment_reuses_only_artwork_approved_before_it_started(self):
        topic = {"date": self.day, "observance": "Fixture observance"}
        scope = {"work_id": "fixture-week", "subject": self.day, "workflow": "weekly", "scope": topic,
                 "platforms": ["facebook", "instagram"]}
        image_brief = {"image_concept": "A Weimaraner by a window", "image_prompt": "A square photograph"}
        authorizations = {platform: {"draft": {"weekly_copy_package": image_brief}, "digest": platform,
                                     "approval": {"at": "2026-12-09T08:00:00-05:00"}}
                          for platform in scope["platforms"]}
        brief = {"findings": []}
        original = weekly_request(scope, brief, authorizations)
        request = {**scope, "stage": "held", "pending_copy_amendment": True}
        baseline = {"approvals": authorizations, "until": "2026-12-09T08:15:00-05:00"}
        workflow = SimpleNamespace(subjects={self.day: {"weekly_image_baselines": [baseline]}},
                                   current_research=lambda _: brief)
        record = {"candidate": {"request_digest": original["request_digest"]}, "approval": {"at": "2026-12-09T08:10:00-05:00"}}
        self.assertEqual(prior_weekly_request(workflow, request, record), original)
        record["approval"]["at"] = "2026-12-09T08:16:00-05:00"
        self.assertEqual(prior_weekly_request(workflow, request, record), request)


class CheckpointTests(unittest.TestCase):
    def test_older_weekly_checkpoint_replays_without_mutation(self):
        work_id = "fixture-week"
        dates = {"start_date": "2026-12-07", "end_date": "2026-12-13"}
        intake = {**dates, "work_id": work_id, "objective": "Fixture objective", "source_scope": ["fixture-source"],
                  "mode": "offline_mock", "timezone": "America/New_York", "schema_version": "0.1",
                  "platforms": ["facebook", "instagram"], "reservations": []}
        subjects = [{"id": day, "scope": {"date": day}, "platforms": intake["platforms"], "objective": intake["objective"],
                     "research_inputs": {"source_scope": intake["source_scope"], "request": dates}} for day in dates_for(intake)]
        evidence = {"weekly_input": intake, "weekly_plan": {"work_id": work_id, "owner": "fixture-owner", "days": {}, "skips": {}},
                    "holiday_exclusions": {"topics": []},
                    "content": {"work_id": work_id, "workflow": "weekly", "subjects": subjects, "events": [],
                                "roles": {role: [f"fixture-{role}"] for role in ("research", "writing", "critique")}}}
        evidence["content"]["roles"]["human"] = ["fixture-owner"]
        with TemporaryDirectory() as directory:
            work = WorkRecord(directory)
            paths = {key: f"{key}.json" for key in evidence}
            for key, record in evidence.items():
                work.path(paths[key]).write_bytes(json_bytes(record))
            paths.update(media={}, publishing={})
            work.path("paths.json").write_bytes(json_bytes(paths))
            subprocess.run([sys.executable, "-B", str(WORKFLOWS / "work_records.py"), "manifest", directory,
                            "weekly", "paths.json", "--output", "manifest-1.json"], check=True, capture_output=True)
            manifest = work.read(work.reference("manifest-1.json"))
            state, report, _ = WeeklyRun(work, manifest).project(1, "2026-12-06T19:00:00-05:00", schema_version="0.1")
            work.commit(None, state)
            subprocess.run([sys.executable, "-B", str(WORKFLOWS / "weekly_workflow.py"), directory],
                           check=True, capture_output=True)
            self.assertEqual(work.reference("state.json")["sha256"], report["archive_ref"]["sha256"])
