"""Offline regression cases based on the December 9 foster update."""

from copy import deepcopy
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "04-Workflows"))
import content_workflow as content
import dog_story_rules as dogs
import image_workflow as images
import publishing_workflow as publishing


BIO = "https://rescue.example/dogs/rambo"
APPLY = "https://rescue.example/adoption"
HEADLINE = "Rambo | Still Waiting for His Forever Family"
LEAD = "This week, Rambo got a game going with Ollie."
CONTEXT = "Sharing space around toys has taken practice."
INVITATION = "See what kind of home would help Rambo keep making progress."
APPLICATION = "If that sounds like your home, apply to adopt Rambo."


def fixture_png(path, tone):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 0, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(bytes([0, tone, tone]) * 2)) + chunk(b"IEND", b""))


class RamboCritiqueTests(unittest.TestCase):
    def setUp(self):
        self.scope = {"story": "adoption", "dog_ids": ["fixture-rambo"]}
        self.brief = {"workflow": "dog_story", "dog": {"channel_prefix": "3", "status": "adoption_ready",
                      "story_focus": "still_waiting", "verified_public_links": [
                          {"dog_id": "fixture-rambo", "purpose": "adoption_bio", "url": BIO}]},
                      "public_facts": [{"id": "play", "story_role": "lead"}, {"id": "toys", "story_role": "context"},
                                       {"id": "week", "verified_public_urls": [APPLY]}]}
        caption = "\n\n".join((HEADLINE, f"{CONTEXT} {LEAD} His foster reported no resource guarding that week.",
                               f"{INVITATION}\n{BIO}", f"{APPLICATION}\n{APPLY}", "#AdoptRambo"))
        self.draft = {"scope": self.scope, "platform": "facebook", "caption": caption,
                      "fact_ids": ["play", "toys", "week"], "cta": {"action": "adopt", "target": BIO}}
        self.findings = {key: {"requirement": key, "scope": {"platform": "facebook", **self.scope},
                              "severity": "MANDATORY" if key in content.MANDATORY else "EDITORIAL",
                              "status": "NOT_APPLICABLE" if key == "P3" else "PASS", "evidence": "Fixture review."}
                         for key in content.MANDATORY | content.EDITORIAL}
        self.findings["S1"]["story_evidence"] = {"lead": {"fact_id": "play", "quote": LEAD},
            "context": {"fact_id": "toys", "quote": CONTEXT}, "connection": "The play invitation shows new initiative around Ollie.",
            "headline": HEADLINE, "bio_invitation": INVITATION, "application_step": APPLICATION}

    def assess(self, decision="PASS"):
        findings = {"decision": decision, "findings": list(self.findings.values())}
        return content.critique_decision(findings, self.scope, "facebook", content.draft_checks(self.draft, self.brief),
                                         self.brief, self.draft)

    def test_verified_context_and_adoption_path_pass(self):
        self.assertEqual(self.assess(), "PASS")

    def test_authorized_preparer_can_record_critique(self):
        self.draft.update(source_revision=1, draft_revision=1)
        revision = {"actor": "operator", "draft": self.draft, "digest": "fixture-digest",
                    "detected": content.draft_checks(self.draft, self.brief)}
        item = {"stage": "critique", "active": 0, "drafts": [revision], "critique_attempts": 0}
        subject = {"scope": self.scope, "items": {"facebook": item}, "briefs": [{"brief": self.brief}]}
        event = {"actor": "operator", "platform": "facebook", "digest": revision["digest"],
                 "report": {"reviewer_id": "operator", "work_id": "fixture-rambo", "source_revision": 1,
                            "draft_revision": 1, "decision": "PASS", "findings": list(self.findings.values())}}
        workflow = SimpleNamespace(work_id="fixture-rambo", workflow="dog_story")
        content.ContentWorkflow.critique(workflow, subject, event)
        self.assertEqual(item["stage"], "copy_approval")
        self.assertEqual(revision["critique"]["actor"], "operator")

    def test_missing_bridge_or_application_evidence_blocks_a_pass(self):
        for field, message in (("context", "verified prior context"), ("connection", "connect"),
                               ("application_step", "application step")):
            with self.subTest(field=field):
                evidence = deepcopy(self.findings["S1"]["story_evidence"])
                self.findings["S1"]["story_evidence"].pop(field)
                with self.assertRaisesRegex(ValueError, message):
                    self.assess()
                self.findings["S1"]["story_evidence"] = evidence

    def test_overstated_claims_stay_mandatory_failures(self):
        self.draft["caption"] += "\nShy Rambo played for the first time and has put guarding behind him."
        self.findings["F2"].update(status="FAIL", evidence="The sources support play initiation and that week's observation.",
                                  remediation="Remove the shyness, first-play and resolved-guarding claims.")
        self.assertEqual(self.assess("REJECTED"), "REJECTED")

    def test_publisher_ready_copy_flags_wrapped_urls(self):
        self.draft["publisher_ready"] = True
        self.assertNotIn("P1", content.draft_checks(self.draft, self.brief))
        caption = self.draft["caption"]
        for link in (f"[Read the bio]({BIO})", f"<{BIO}|Read the bio>"):
            self.draft["caption"] = caption.replace(BIO, link)
            self.assertIn("P1", content.draft_checks(self.draft, self.brief))


class RamboTemplateTests(unittest.TestCase):
    def test_single_photo_template_binds_original_candidate_and_review(self):
        at = "2026-12-09T10:00:00-05:00"
        with TemporaryDirectory() as directory:
            original, derivative = (Path(directory) / name for name in ("original.png", "candidate.png"))
            fixture_png(original, 20)
            fixture_png(derivative, 80)
            original_digest = images.file_digest(original)
            photo = {"asset_id": "fixture-photo", "source_ids": ["foster-update"], "dog_ids": ["fixture-rambo"],
                     "sha256": original_digest, "accessible": True, "authentic": True, "authorized_use": True}
            brief = {"dog": {"photo_references": [photo], "single_photo_reference": images.SINGLE_PHOTO_REFERENCE},
                     "sources": [{"id": "foster-update"}], "findings": []}
            status = {"scope": {"dog_ids": ["fixture-rambo"]}, "items": {"facebook": {"stage": "approved",
                       "approved_copy": {"digest": "d" * 64, "approval": {"at": at}}}}}
            workflow = SimpleNamespace(work_id="fixture-rambo", workflow="dog_story", current_research=lambda _: brief,
                                       status=lambda: {"subjects": {"story": status}}, roles={"critique": ["fixture-reviewer"]})
            request = images.build_request(workflow, "story")
            self.assertEqual(request["layout_reference"], images.SINGLE_PHOTO_REFERENCE)
            candidate = {"asset_id": "fixture-derivative", "revision": 1, "preparer": "fixture-preparer",
                         "request_digest": request["request_digest"], "origin": "authentic_photo", "layout": "single",
                         "layout_reference": images.SINGLE_PHOTO_REFERENCE, "width": 2, "height": 2,
                         "sha256": images.file_digest(derivative), "photo_uses": [
                             {"original_id": "fixture-photo", "sha256": original_digest, "operations": []}],
                         "branding": {"logo_sha256": request["brand_logo"]["sha256"], "method": "overlay", "placement": "lower_left"},
                         "disclosure": {"origin": "authentic_photo", "platform_preflight": "pending"}}
            record = {"candidate": candidate, "review": {"actor": "fixture-reviewer", "at": at,
                      "candidate_digest": images.content_digest(candidate),
                      "findings": {key: {"status": "PASS", "evidence": "Synthetic review evidence."} for key in images.CHECKS}}}
            with self.assertRaisesRegex(ValueError, "review must identify"):
                images.evaluate(workflow, request, record, derivative, {"fixture-photo": original})
            record["review"]["layout_reference"] = images.SINGLE_PHOTO_REFERENCE
            result = images.evaluate(workflow, request, record, derivative, {"fixture-photo": original})
            self.assertEqual(result["stage"], "image_approval")
            self.assertEqual(images.file_digest(original), original_digest)
            record["review"]["actor"] = candidate["preparer"]
            with self.assertRaisesRegex(ValueError, "authorized reviewer"):
                images.evaluate(workflow, request, record, derivative, {"fixture-photo": original})
            workflow.roles["critique"].append(candidate["preparer"])
            result = images.evaluate(workflow, request, record, derivative, {"fixture-photo": original})
            self.assertEqual(result["stage"], "image_approval")
            self.assertEqual(result["review"]["actor"], candidate["preparer"])


class RamboRecoveryTests(unittest.TestCase):
    def test_signed_in_fallback_keeps_the_earlier_message_attachment_and_hash(self):
        photo = {"asset_id": "rambo-photo", "source_ids": ["foster-update"], "sha256": "a" * 64,
                 "retrieval": {"message_source_id": "foster-update", "slack_file_id": "FFIXTURE",
                               "stage": "located"}}
        prior = {"dog": {"photo_references": [photo]}, "slack_evidence": {
                 "parent_source_id": "request", "history_source_ids": ["foster-update"], "photo_source_ids": ["foster-update"]}}
        current = deepcopy(prior)
        recovered = current["dog"]["photo_references"][0]
        recovered["retrieval"].update(stage="visually_verified", route="signed_in_slack", evidence_id="fixture-saw-photo")
        with self.assertRaisesRegex(ValueError, "connector failure evidence"):
            dogs.check_photo_recovery(current, prior)
        recovered["retrieval"]["connector_failure"] = {"evidence_id": "fixture-download", "reason": "Transfer failed"}
        dogs.check_photo_recovery(current, prior)
        recovered["retrieval"]["slack_file_id"] = "FOTHER"
        with self.assertRaisesRegex(ValueError, "original file ID and source message"):
            dogs.check_photo_recovery(current, prior)
        recovered["retrieval"]["slack_file_id"] = "FFIXTURE"
        recovered["sha256"] = "b" * 64
        with self.assertRaisesRegex(ValueError, "preserve the verified original hash"):
            dogs.check_photo_recovery(current, prior)

    def test_saved_photo_fallback_requires_previously_verified_bytes_and_permission(self):
        photo = {"asset_id": "rambo-photo", "source_ids": ["foster-update"], "sha256": "a" * 64, "authorized_use": True,
                 "retrieval": {"message_source_id": "foster-update", "slack_file_id": "FFIXTURE",
                               "stage": "visually_verified", "evidence_id": "fixture-original-review"}}
        prior = {"dog": {"photo_references": [photo]}, "slack_evidence": {
                 "parent_source_id": "request", "history_source_ids": ["foster-update"], "photo_source_ids": ["foster-update"]}}
        current = deepcopy(prior)
        recovered = current["dog"]["photo_references"][0]
        recovered["retrieval"]["route"] = "verified_local"
        dogs.check_photo_recovery(current, prior)
        photo["retrieval"]["stage"] = "located"
        with self.assertRaisesRegex(ValueError, "prior verified bytes"):
            dogs.check_photo_recovery(current, prior)
        photo["retrieval"]["stage"] = "visually_verified"
        recovered["authorized_use"] = False
        with self.assertRaisesRegex(ValueError, "permission"):
            dogs.check_photo_recovery(current, prior)


class RamboSchedulingTests(unittest.TestCase):
    def test_latest_exact_owner_slot_holds_a_free_planner_slot_with_a_pending_claim(self):
        original, revised = "2026-12-11T18:30:00-05:00", "2026-12-09T19:30:00-05:00"
        intake = {"work_id": "fixture-rambo", "event_id": "request", "platforms": ["facebook"],
                  "authorization": {"at": "2026-12-06T16:39:51-05:00"}}
        scope = {"work_id": "fixture-rambo", "intake_event_id": "request", "platform": "facebook"}
        first = {"actor": "owner", "decision": "approved", "evidence_id": "first-window",
                 "at": "2026-12-06T17:00:00-05:00", "scope": {**scope, "scheduled_at": original}}
        second = {**first, "evidence_id": "revised-window", "at": "2026-12-09T09:45:00-05:00",
                  "scope": {**scope, "scheduled_at": revised}, "slot_exception_reason": "Owner revised the window."}
        decision = dogs.latest_schedule_decisions([first, second], intake, "owner", publishing.aware("2026-12-09T10:00:00-05:00"))["facebook"]
        slot = {"planner_checked": True, "clear": True, "evidence_id": "planner-check", "checked_at": "2026-12-09T09:55:00-05:00",
                "pending_claims": [{"work_id": "other-story", "evidence_id": "other-claim"}]}
        brief = {"as_of": "2026-12-09T08:00:00-05:00", "dog": {"channel_prefix": "3"}}
        policy = {"owner": "owner"}
        wanted = {"owner_schedule_evidence_id": "revised-window", "slot_exception": {"at": revised, "evidence_id": "revised-window"}}
        self.assertIn("latest owner", dogs.slot_hold(slot, original, "facebook", intake, policy, brief, wanted, decision=decision))
        self.assertIn("pending claim", dogs.slot_hold(slot, revised, "facebook", intake, policy, brief, wanted, decision=decision))
        slot["pending_claims"] = []
        self.assertIsNone(dogs.slot_hold(slot, revised, "facebook", intake, policy, brief, wanted, decision=decision))

    def test_planner_readback_requires_matching_auto_publish(self):
        when = "2026-12-09T19:30:00-05:00"
        payload = {"platform": "facebook", "brand_id": "fixture", "account_id": "fixture-fb", "format": "feed",
                   "caption": f"{HEADLINE}\n{BIO}", "disclosure": "authentic", "scheduled_at": when,
                   "media": [{"sha256": "a" * 64}], "auto_publish": True}
        operation = publishing.plan_operation(payload)
        operation.update(stage="submitted_unverified", attempts=1)
        observed = {**payload, "status": "scheduled", "planner_id": "fixture-planner", "media_sha256": ["a" * 64]}
        event = {"kind": "schedule_readback", "operation_id": operation["operation_id"], "evidence_id": "fixture-readback",
                 "match_count": 1, "observed": observed}
        for invalid in (False, None):
            observed["auto_publish"] = invalid
            publishing.apply_platform(operation, event)
            self.assertEqual(operation["stage"], "submitted_unverified")
            self.assertIn("auto-publish", operation["verification_issue"])
        observed["auto_publish"] = True
        publishing.apply_platform(operation, event)
        self.assertEqual(operation["stage"], "scheduled_verified")
        self.assertTrue(operation["verified_auto_publish"])
