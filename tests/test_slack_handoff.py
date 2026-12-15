"""Offline dog-story handoff acceptance fixtures."""

from copy import deepcopy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "04-Workflows"))
import alumni_handoff
import dog_story_workflow
import publishing_workflow as publishing


THREAD = {"channel_id": "CFIXTURE", "parent_ts": "1796745600.000100"}
REPLY_TS = "1796745900.000200"
PERMALINK = "https://fixture.slack.com/archives/CFIXTURE/p1796745900000200"
FOLDERS = {"dog_records": "fixture-story-folder"}
SCHEDULE = "2026-12-09T15:30:00-05:00"
STORY_LINK = "https://drive.google.com/file/d/fixture-record/view"
MEDIA_LINK = "https://drive.google.com/file/d/fixture-media/view"
MESSAGE = (f"[Approved Facebook and Instagram captions]({STORY_LINK})\n"
           f"[Approved image, collage, or clip]({MEDIA_LINK})")


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.workflow = SimpleNamespace(workflow="dog", work_id="fixture-work", roles={"human": ["owner"]},
                                        current_research=lambda _: {}, status=lambda: {"subjects": {"story": {"scope": {}}}})
        self.requirements = {"thread": THREAD, "folders": FOLDERS, "slack_host": "fixture.slack.com",
                             "story": {"type": "foster_update", "dogs": ["Fixture Dog"]}}
        self.media = {"collage": {"kind": "image", "sha256": "a" * 64}}
        self.operations = {
            platform: {"stage": "scheduled_verified", "operation_id": f"operation-{platform}",
                       "planner_id": f"planner-{platform}", "planner_url": f"https://app.metricool.com/planner/{platform}",
                       "payload": {"caption": f"Synthetic approved {platform} caption.\n\n#Fixture",
                                   "media": [self.media["collage"]], "scheduled_at": SCHEDULE}}
            for platform in ("facebook", "instagram")
        }
        files = {f"caption:{platform}": {"name": f"{platform}.txt",
                 "sha256": publishing.sha256(op["payload"]["caption"].encode()).hexdigest()}
                 for platform, op in self.operations.items()}
        files["media:collage"] = {"name": "collage.png", "sha256": self.media["collage"]["sha256"]}
        self.record = {
            "as_of": "2026-12-08T10:00:00-05:00", "events": [],
            "submissions": {platform: {"assets": ["collage"]} for platform in self.operations},
            "trusted_handoff": {"thread": deepcopy(THREAD), "folders": FOLDERS, "actors": ["owner"]},
            "handoff": {"thread": deepcopy(THREAD), "folders": FOLDERS, "files": files, "record_name": "story-record",
                        "review_format": publishing.VOLUNTEER_REVIEW_LINKS},
        }

    def replay(self):
        with patch.object(publishing, "preflight", return_value=(self.operations, self.media, {})):
            return publishing.replay_mock(self.workflow, "story", self.record, Path("."),
                                          handoff_requirements=self.requirements)["handoff"]

    def event(self, kind, **fields):
        event = {"id": f"fixture-{len(self.record['events'])}", "kind": kind, "evidence_id": "synthetic", **fields}
        self.record["events"].append(event)
        return event

    def intent(self, target, digest):
        at = f"2026-12-08T10:{'10' if target == 'drive' else '20'}:00-05:00"
        return self.event(f"{target}_intent", operation_id=digest, at=at, authorization={
            "actor": "owner", "decision": "approved", "operation_digest": digest, "at": at, "evidence_id": "synthetic-approval",
        })

    def verify_drive(self):
        ready = self.replay()
        intent = self.intent("drive", ready["operation_id"])
        links = {"record": STORY_LINK, "media:collage": MEDIA_LINK}
        files = [{"folder_id": FOLDERS["dog_records"], "name": file["name"], "sha256": file["sha256"],
                  "file_id": f"file-{index}", "link": links.get(key, f"https://drive.google.com/open?id=file-{index}"),
                  "recipient_access_verified": True}
                 for index, (key, file) in enumerate(ready["plan"]["files"].items())]
        return self.event("drive_readback", operation_id=ready["operation_id"], authorization=intent["authorization"],
                          verified_at="2026-12-08T10:15:00-05:00", files=files)

    def test_two_link_send_and_drive_story_record(self):
        self.assertNotIn("slack_preview", self.replay())
        self.verify_drive()
        handoff = self.replay()
        preview = handoff["slack_preview"]
        self.assertEqual(preview["text"], MESSAGE)
        self.assertEqual(preview["send_args"], {"channel_id": THREAD["channel_id"], "thread_ts": THREAD["parent_ts"],
                                                "reply_broadcast": False, "unfurl_app_links": False, "message": MESSAGE})
        story_record = handoff["plan"]["record_content"]
        self.assertEqual(handoff["plan"]["files"]["record"]["sha256"], publishing.content_digest(story_record))
        for platform, operation in self.operations.items():
            details = story_record["platforms"][platform]
            self.assertEqual(details["caption"], operation["payload"]["caption"])
            self.assertEqual(details["planner_url"], operation["planner_url"])
            self.assertEqual(details["scheduled_at"], SCHEDULE)
            self.assertNotIn(details["caption"], preview["text"])
        self.assertNotIn("metricool", preview["text"].lower())
        self.assertNotIn(SCHEDULE, preview["text"])

    def test_alumni_use_one_package_and_two_independently_verified_slack_messages(self):
        self.requirements["story"]["type"] = "alumni"
        channel = alumni_handoff.CHANNEL
        self.assertIsNone(publishing.website_destination("alumni"))
        self.assertEqual(publishing.website_destination("alumni", historical=True), "website_alum")
        policy = {"drive_folders": {"website_alum": "historical-folder"}, "owner": "owner", "slack_host": "fixture.slack.com"}
        drive = self.verify_drive()
        primary = self.replay()
        outcome = {"handoff": primary, "previous_handoffs": []}
        waiting = alumni_handoff.replay(self.record, outcome, policy)
        self.assertEqual(set(waiting), {"slack"})
        self.assertEqual(waiting["slack"]["status"], "pending")
        config = {"channel_id": channel, "channel_evidence_id": "verified-channel", "events": [],
                  "drive_operation_id": primary["operation_id"], "access": {"verified": True,
                    "drive_operation_id": primary["operation_id"], "file_ids": [
                        item["file_id"] for item in drive["files"] if item["link"] in {STORY_LINK, MEDIA_LINK}],
                    "at": "2026-12-08T10:16:00-05:00", "evidence_id": "website-access"}}
        self.record["alumni_website"] = config
        ready = alumni_handoff.replay(self.record, outcome, policy)["slack"]
        self.assertEqual(ready["plan"]["send_args"],
                         {"channel_id": channel, "message": primary["slack_preview"]["text"], "unfurl_app_links": False})
        source = self.intent("slack", publishing.content_digest(primary["slack_preview"]))
        self.event("slack_readback", message_digest=source["operation_id"], authorization=source["authorization"],
                   verified_at="2026-12-08T10:23:00-05:00", thread=THREAD, reply_id=REPLY_TS, reply_permalink=PERMALINK,
                   match_count=1, observed_text=MESSAGE, reply_broadcast=False)
        self.assertEqual(self.replay()["slack_receipt"]["reply_permalink"], PERMALINK)
        self.assertNotEqual(source["operation_id"], ready["operation_id"])
        at = "2026-12-08T10:25:00-05:00"
        operation = ready["operation_id"]
        auth = {"actor": "owner", "decision": "approved", "operation_digest": operation, "at": at,
                "evidence_id": "synthetic-website-approval"}
        intent = {"id": "website-intent", "kind": "intent", "target": "slack", "operation_id": operation, "at": at,
                  "evidence_id": "synthetic-website-intent", "authorization": auth}
        config["events"].append(intent)
        self.assertEqual(alumni_handoff.replay(self.record, outcome, policy)["slack"]["attempt"]["status"],
                         "reconcile_required")
        permalink = f"https://fixture.slack.com/archives/{channel}/p1796746000000200"
        config["events"].append({**intent, "id": "website-readback", "kind": "readback", "channel_id": channel,
                                 "reply_id": "1796746000.000200", "reply_permalink": permalink, "match_count": 1,
                                 "observed_text": MESSAGE, "verified_at": "2026-12-08T10:26:00-05:00"})
        done = alumni_handoff.replay(self.record, outcome, policy)
        self.assertEqual(set(done), {"slack"})
        self.assertEqual(done["slack"]["attempt"]["readback"]["reply_permalink"], permalink)
        self.assertEqual(done, alumni_handoff.replay(deepcopy(self.record), outcome, policy))
        config["events"].append({**intent, "id": "duplicate"})
        with self.assertRaisesRegex(ValueError, "already recorded or exhausted"):
            alumni_handoff.replay(self.record, outcome, policy)

    def test_new_alumni_website_drive_attempts_are_rejected(self):
        run = dog_story_workflow.DogStoryRun.__new__(dog_story_workflow.DogStoryRun)
        run.intake = {"story": "alumni"}
        run.publishing = {"events": [], "alumni_website": {"events": [{"kind": "intent", "target": "drive"}]}}
        with self.assertRaisesRegex(ValueError, "shared Drive links"):
            run.check_alumni_route(None)
        run.publishing = {"events": [{"kind": "drive_intent"}], "handoff": {"folders": {
            **FOLDERS, "website_alum": "historical-folder"}}}
        with self.assertRaisesRegex(ValueError, "only the shared dog-story folder"):
            run.check_alumni_route(None)

    def test_proposed_and_trusted_thread_cannot_override_intake(self):
        for field in ("handoff", "trusted_handoff"):
            self.record[field]["thread"]["parent_ts"] = REPLY_TS
        self.assertIn("verified intake parent", self.replay()["reason"])

    def test_both_drive_links_must_be_present_accessible_and_distinct(self):
        receipt = self.verify_drive()
        for url in (STORY_LINK, MEDIA_LINK):
            item = next(item for item in receipt["files"] if item["link"] == url)
            for changes in ({"link": ""}, {"recipient_access_verified": False}, {"link": "https://example.invalid/file"},
                            {"link": MEDIA_LINK if url == STORY_LINK else STORY_LINK}):
                with self.subTest(url=url, changes=changes):
                    original = item.copy()
                    item.update(changes)
                    with self.assertRaisesRegex(ValueError, "Drive file, link|verified Google Drive"):
                        self.replay()
                    item.update(original)
        self.assertEqual(self.replay()["slack_preview"]["text"], MESSAGE)

    def test_drive_text_proof_is_required_for_declared_verification(self):
        receipt = self.verify_drive()
        document = next(item for item in receipt["files"] if item["link"] == STORY_LINK)
        document["revision"] = "saved-revision"
        verification = {"verified": True, "file_id": document["file_id"], "revision": document["revision"],
                        "expected_sha256": document["sha256"], "observed_sha256": "a" * 64}
        receipt["document_verification"] = verification
        self.assertEqual(self.replay()["slack_preview"]["text"], MESSAGE)
        for change in ({"verified": False}, {"file_id": "another-id"}, {"revision": "stale"},
                       {"expected_sha256": "b" * 64}):
            receipt["document_verification"] = {**verification, **change}
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "exact saved file revision"):
                self.replay()

    def test_story_record_waits_for_verified_planner_links(self):
        self.operations["instagram"].pop("planner_url")
        handoff = self.replay()
        self.assertEqual(handoff["slack"], "blocked")
        self.assertIn("planner link", handoff["reason"])

    def test_review_media_defaults_to_first_approved_scheduled_asset(self):
        clip = {"kind": "video", "sha256": "b" * 64}
        self.media["clip"] = clip
        self.operations["facebook"]["payload"]["media"].append(clip)
        self.record["submissions"]["facebook"]["assets"].append("clip")
        self.record["handoff"]["files"]["media:clip"] = {"name": "clip.mp4", "sha256": clip["sha256"]}
        self.assertEqual(self.replay()["plan"]["review_media"], "media:collage")
        self.record["handoff"]["review_media"] = "media:clip"
        self.assertEqual(self.replay()["plan"]["review_media"], "media:clip")
        self.record["handoff"]["review_media"] = "media:other"
        self.assertIn("approved scheduled asset", self.replay()["reason"])

    def test_timeout_recovers_accepted_reply_and_blocks_another_send(self):
        self.verify_drive()
        preview = self.replay()["slack_preview"]
        digest = publishing.content_digest(preview)
        intent = self.intent("slack", digest)
        self.assertEqual(self.replay()["attempts"]["slack"]["status"], "reconcile_required")
        self.intent("slack", digest)
        with self.assertRaisesRegex(ValueError, "must be reconciled"):
            self.replay()
        self.record["events"].pop()
        # The send timed out locally, but a complete thread read finds the accepted reply.
        reconcile = self.event("slack_reconcile", operation_id=digest, at="2026-12-08T10:23:00-05:00",
                               thread=THREAD, outcome="missing", destination_checked=True, match_count=1)
        with self.assertRaisesRegex(ValueError, "retry requires no matching reply"):
            self.replay()
        self.record["events"].remove(reconcile)
        receipt = self.event("slack_readback", message_digest=digest, thread=THREAD, reply_id=REPLY_TS,
                             reply_permalink=PERMALINK, verified_at="2026-12-08T10:25:00-05:00",
                             authorization=intent["authorization"], observed_text=MESSAGE,
                             match_count=2, reply_broadcast=False)
        with self.assertRaisesRegex(ValueError, "one exact volunteer review reply"):
            self.replay()
        receipt.update(match_count=1, observed_text=STORY_LINK)
        with self.assertRaisesRegex(ValueError, "one exact volunteer review reply"):
            self.replay()
        receipt.update(observed_text=MESSAGE, reply_broadcast=True)
        with self.assertRaisesRegex(ValueError, "broadcast to the channel"):
            self.replay()
        receipt.update(reply_broadcast=False, thread={**THREAD, "parent_ts": REPLY_TS})
        with self.assertRaisesRegex(ValueError, "originating parent"):
            self.replay()
        receipt["thread"] = THREAD
        verified = self.replay()
        self.assertEqual(verified["slack"], "verified")
        self.assertEqual(verified["slack_receipt"]["reply_permalink"], PERMALINK)
        self.assertEqual(verified["attempts"]["slack"]["attempts"], 1)
        self.intent("slack", digest)
        with self.assertRaisesRegex(ValueError, "requires current verified Drive evidence"):
            self.replay()

    def test_historical_approvals_replay_with_original_digests(self):
        # These digests come from the pre-v2 implementation for the same synthetic records.
        historical = (
            (None, "ff03a9cbbb953d8963421106b8d256950da9a0ae1afe226c9cd2a57158fa7ca8",
             "1460c0ebe89a2766ef18d48a764ba06ec70ab758284915df7889ffea52a1e592"),
            (publishing.VOLUNTEER_REVIEW, "400084a05f84aec3beef0924643af94a1a93eb5caa7c201ac0dbdbd939271523",
             "a95edcfb4dd86cf83730206a6eadc183448c1edee44216bd91189e7c706ea5f5"),
        )
        for version, drive_digest, slack_digest in historical:
            with self.subTest(version=version):
                self.record["events"].clear()
                if version is None:
                    self.record["handoff"].pop("review_format")
                else:
                    self.record["handoff"]["review_format"] = version
                self.assertEqual(self.replay()["operation_id"], drive_digest)
                self.verify_drive()
                preview = self.replay()["slack_preview"]
                self.assertEqual(publishing.content_digest(preview), slack_digest)
                intent = self.intent("slack", slack_digest)
                self.event("slack_readback", message_digest=slack_digest, thread=THREAD, reply_id=REPLY_TS,
                           reply_permalink=PERMALINK, verified_at="2026-12-08T10:25:00-05:00",
                           authorization=intent["authorization"], match_count=1, observed_text=preview.get("text"))
                self.assertEqual(self.replay()["slack"], "verified")


if __name__ == "__main__":
    unittest.main(verbosity=2)
