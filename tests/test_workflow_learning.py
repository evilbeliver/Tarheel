"""Regression checks for queue isolation, grouping and owner review gates."""

import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "04-Workflows"))
import workflow_learning as learning
from workflow_state import WorkRecord


class LearningTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.queue = self.root / "queue"

    def checkpoint(self, name, at="2026-12-10T09:00:00-05:00"):
        work = learning.open_store(self.root / name)
        work.path("content.json").write_text("{}")
        state = {"workflow": "dog_story", "work_id": name, "revision": 1, "updated_at": at,
                 "subjects": {"story": {"platforms": {}}}, "records": {"content": work.reference("content.json")}}
        work.commit(None, state)
        run = SimpleNamespace(policy={"owner": "fixture-owner"}, intake={"event_id": "intake"},
                              ledger={"roles": {"human": ["fixture-owner"]}})
        return work, state, run

    def review(self, work, state, run, signals=()):
        with patch.object(learning, "collect", return_value=list(signals)):
            return learning.review_run(work, state, run, {}, self.queue)

    def signal(self, state, pattern="photo_recovery"):
        stage, expected, observed, category = learning.PATTERNS[pattern]
        return {"pattern": pattern, "stage": stage, "category": category, "subject": "story", "scope": "fixture-photo",
                "expected": expected, "observed": observed, "artifact_revision": 1,
                "reference": state["records"]["content"], "event_id": None, "status": "open"}

    def test_grouping_and_recovery_are_idempotent(self):
        work, state, run = self.checkpoint("river-cash")
        signal = self.signal(state)
        initial = self.review(work, state, run, [signal])
        original = initial["incidents"][0]["id"]
        repeated = self.review(work, state, run, [signal])
        self.assertEqual(initial, repeated)
        self.assertEqual(WorkRecord(self.queue).load()["revision"], 1)
        newer = {**state, "revision": 2, "updated_at": "2026-12-10T09:30:00-05:00"}
        work.commit(state, newer)
        recovery = self.review(work, newer, run, [{**signal, "status": "recovered"}])
        self.assertEqual(recovery["incidents"][0]["id"], original)
        self.assertEqual(recovery["incidents"][0]["status"], "recovered")
        other, other_state, other_run = self.checkpoint("rambo")
        self.review(other, other_state, other_run, [self.signal(other_state)])
        data = WorkRecord(self.queue).load()
        self.assertEqual(len(data["proposals"]), 1)
        self.assertEqual(len(next(iter(data["proposals"].values()))["incident_ids"]), 2)
        self.assertEqual(learning.overview(data)["replay"]["repeat_failures"], 1)

    def test_one_off_feedback_stays_local_without_a_proposal(self):
        work, state, run = self.checkpoint("river-cash")
        feedback = {"id": "fixture-correction", "actor": "fixture-owner", "pattern": "image_direction", "subject": "story",
                    "evidence_kind": "replay", "evidence_id": "fixture-owner-note", "expected": "Private before text",
                    "observed": "Private direction for this collage", "disposition": "one_off"}
        work.path("feedback.json").write_text(json.dumps(feedback))
        learning.capture_feedback(work, state, run, "feedback.json", "replay")
        output = self.review(work, state, run)
        self.assertEqual(output["proposals"], [])
        self.assertEqual(output["incidents"][0]["disposition"], "one_off")
        self.assertNotIn("Private direction", (self.queue / "state.json").read_text())
        self.assertEqual(work.load(), state)

    def test_task_needs_owner_approval_for_exact_scope_and_later_evidence(self):
        work, state, run = self.checkpoint("river-cash")
        proposal = self.review(work, state, run, [self.signal(state)])["proposals"][0]
        args = SimpleNamespace(command="decide", proposal=proposal["id"], decision="approve", actor="wrong-owner",
                               evidence="fixture-human-decision", digest=proposal["scope_digest"], at="2026-12-10T10:00:00-05:00")
        store = WorkRecord(self.queue)
        with self.assertRaisesRegex(ValueError, "configured owner"):
            learning.change_proposal(store, args)
        args.actor = "fixture-owner"
        args.digest = "wrong-digest"
        with self.assertRaisesRegex(ValueError, "scope changed"):
            learning.change_proposal(store, args)
        task_args = ["workflow_learning.py", "--queue", str(self.queue), "task", proposal["id"]]
        with patch.object(sys, "argv", task_args), patch.object(sys, "stderr", io.StringIO()):
            self.assertEqual(learning.main(), 1)
        args.digest = proposal["scope_digest"]
        self.assertEqual(learning.change_proposal(store, args)["status"], "approved")
        with patch.object(sys, "argv", task_args), patch.object(sys, "stdout", io.StringIO()) as output:
            self.assertEqual(learning.main(), 0)
            self.assertEqual(json.loads(output.getvalue())["scope_digest"], args.digest)

        args.command, args.change, args.test_evidence = "implemented", "fixture-change", "fixture-tests-pass"
        learning.change_proposal(store, args)
        later, later_state, later_run = self.checkpoint("later-story", "2026-12-10T11:00:00-05:00")
        proof = {"scope_digest": args.digest, "result": "passed", "evidence_kind": "replay",
                 "checkpoint": later.archive_reference(later_state)}
        later.path("proof.json").write_text(json.dumps(proof))
        args.command, args.work, args.proof, args.at = "verify", later.root, "proof.json", "2026-12-10T12:00:00-05:00"
        with patch.object(learning, "run_context", return_value=(later_state, later_run, {})), patch.object(learning, "collect", return_value=[]):
            self.assertEqual(learning.change_proposal(store, args)["status"], "verified")
        self.assertEqual(learning.overview(store.load())["replay"]["fixes_verified_on_later_runs"], 1)
