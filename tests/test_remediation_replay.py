"""Offline remediation cases using synthetic evidence and provider readbacks."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "04-Workflows"))
import alumni_handoff
import content_workflow as content
import dog_story_rules as dogs
import dog_story_workflow as dog_story
import image_workflow as image
import publishing_workflow as publishing
from recorded_evidence import inspect
from workflow_learning import review_inventory
from workflow_state import WorkRecord, approval, json_bytes


OWNER = "David Cristinzio"
DATE = "2026-12-15"
TIME = f"{DATE}T15:30:00-05:00"
READ_TIME = f"{DATE}T12:00:00-05:00"


class RecordedReplay(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.record = self.root / "dog-sample"
        self.record.mkdir()
        self.work = WorkRecord(self.record)
        self.media = b"synthetic approved media"
        (self.record / "image.jpg").write_bytes(self.media)
        authorization = {"actor": OWNER, "decision": "approved", "date": DATE}
        captions = {name: f"Synthetic caption for {name}." for name in content.PLATFORMS}
        digests = {name: sha256(text.encode()).hexdigest() for name, text in captions.items()}
        media_digest = sha256(self.media).hexdigest()
        operations, readbacks, inventory_ops = [], [], []
        for number, name in enumerate(content.PLATFORMS, 1):
            payload = {"providers": [{"network": name}], "text": captions[name],
                       "publicationDate": {"dateTime": TIME[:-6], "timezone": "America/New_York"},
                       "instagramData": {"isAiGenerated": False}}
            operations.append({"platform": name, "date": TIME, "brand": "fixture-brand", "account": f"fixture-{name}",
                               "payload": payload, "media_path": "image.jpg", "media_sha256": media_digest,
                               "copy_sha256": digests[name]})
            readbacks.append({"platform": name, "provider": [{"network": name, "status": "PENDING"}], "id": number,
                              "verified": True, "matchCount": 1, "captionMatches": True, "mediaMatches": True,
                              "media": [f"fixture-{name}"], "autoPublish": True, "draft": False,
                              "dateMatches": True, "igAi": False})
            inventory_ops.append({"date": TIME, "platform": name})
        self.entry = {"work_id": self.record.name, "operations": inventory_ops, "evidence_sha256": {}}
        self.inventory = {"kind": "recorded evidence inventory; not a coordinator checkpoint or approval", "works": [self.entry]}
        self.write("draft-review.json", {"work_id": self.record.name, "captions": captions,
                                        "copy_approval": {**authorization, "sha256": digests},
                                        "image_approval": {**authorization, "sha256": media_digest}})
        self.write("schedule-intent.json", {**authorization, "work_id": self.record.name, "operations": operations})
        self.write("schedule-receipt.json", {"work_id": self.record.name, "readbacks": readbacks})
        self.write("image-review.json", {"recovery": {"failure": "Connector DNS resolution failure",
                                                    "resolution": "Retrieved authorized original"}})

    def write(self, name, data):
        raw = json.dumps(data).encode()
        (self.record / name).write_bytes(raw)
        self.entry["evidence_sha256"][f"07-Workspace/{self.record.name}/{name}"] = sha256(raw).hexdigest()

    def test_reingest_is_read_only_and_idempotent_and_task_stays_gated(self):
        queue = self.root / "queue"
        before = {path.name: path.read_bytes() for path in self.record.iterdir()}
        first = review_inventory(self.work, self.inventory, queue)
        for _ in range(3):
            self.assertEqual(first, review_inventory(WorkRecord(self.record), self.inventory, queue))
        self.assertEqual(before, {path.name: path.read_bytes() for path in self.record.iterdir()})
        self.assertEqual(WorkRecord(queue).load()["revision"], 1)
        self.assertEqual(len(first["incidents"]), 1)
        command = Path(publishing.__file__).with_name("workflow_learning.py")
        task = subprocess.run([sys.executable, "-B", str(command), "--queue", str(queue), "task",
                               first["proposals"][0]["id"]], capture_output=True, text=True)
        self.assertEqual(task.returncode, 1)
        self.assertIn("owner-approved proposal", task.stderr)

    def test_tampered_and_unrelated_evidence_rejected(self):
        intent = self.record / "schedule-intent.json"
        original = intent.read_bytes()
        intent.write_bytes(original + b" ")
        with self.assertRaisesRegex(ValueError, "digest differs"):
            inspect(self.work, self.inventory)
        self.write("schedule-intent.json", {**json.loads(original), "work_id": "different-dog"})
        with self.assertRaisesRegex(ValueError, "unrelated work ID"):
            inspect(self.work, self.inventory)

    def test_projection_retains_approval_with_partial_or_missing_receipt(self):
        projection, _ = inspect(self.work, self.inventory)
        for row in projection["schedule"]:
            self.assertEqual((row["status"], row["publication"], row["provider_media"]),
                             ("scheduled_verified", "unverified", "reference_matched"))
            self.assertIsNone(row["recorded_operation_digest"])
        self.assertEqual(projection["schedule"][0]["disclosure"], {"route": "native_flag_unavailable"})
        path = self.record / "schedule-receipt.json"
        initial = json.loads(path.read_bytes())
        self.write(path.name, {**initial, "readbacks": initial["readbacks"][:1]})
        partial, _ = inspect(self.work, self.inventory)
        self.assertEqual(partial["schedule"][0], projection["schedule"][0])
        self.assertEqual(partial["schedule"][1]["status"], "authorized")
        self.assertEqual(partial["schedule"][1]["copy_approval"], "recorded")
        draft = json.loads((self.record / "draft-review.json").read_bytes())
        del draft["image_approval"]
        self.write("draft-review.json", draft)
        unknown, _ = inspect(self.work, self.inventory)
        self.assertEqual([row["status"] for row in unknown["schedule"]], ["reconcile_required", "unknown"])

    def test_wrong_bytes_or_receipt_identity_holds(self):
        (self.record / "image.jpg").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "media bytes differ"):
            inspect(self.work, self.inventory)
        (self.record / "image.jpg").write_bytes(self.media)
        receipt = json.loads((self.record / "schedule-receipt.json").read_bytes())
        receipt["readbacks"][1]["id"] = receipt["readbacks"][0]["id"]
        self.write("schedule-receipt.json", receipt)
        with self.assertRaisesRegex(ValueError, "distinct provider IDs"):
            inspect(self.work, self.inventory)


class RecoveryReplay(unittest.TestCase):
    def test_approved_media_recovery_checks_the_exact_saved_file(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            story, downloads = root / "story", root / "Downloads"
            story.mkdir()
            downloads.mkdir()
            work = WorkRecord(story)
            thread = {"channel_id": "CTEST", "parent_ts": "123.000001"}
            permalink = "https://fixture.slack.com/archives/CTEST/p123000001"
            scope = {"story": "foster_update", "dog_ids": ["fixture-dog"]}
            intake = {**scope, "mode": "offline_mock", "work_id": "fixture-story", "workspace_id": "TTEST",
                      "event_id": "fixture-event", "thread": thread, "permalink": permalink,
                      "platforms": list(content.PLATFORMS), "authorization": {
                          "actor": OWNER, "kind": "owner_request", "event_id": "fixture-event", "at": READ_TIME,
                          "evidence_id": "fixture-intake", "purpose": "prepare_story"}}
            ledger = {"workflow": "dog_story", "work_id": intake["work_id"], "roles": {"human": [OWNER]},
                      "subjects": [{"id": "post", "scope": scope, "platforms": intake["platforms"],
                                    "research_inputs": {"request": {"source_ref": permalink,
                                                                    "intake_authorization": "fixture-intake"}}}]}
            media_bytes = b"synthetic approved media"
            work.path("final.jpg").write_bytes(media_bytes)
            file_ref = work.reference("final.jpg")
            candidate = {"sha256": file_ref["sha256"]}
            receipt = {"actor": OWNER, "at": READ_TIME, "candidate_digest": content.content_digest(candidate)}
            evidence = {"dog_intake": intake, "dog_policy": {"owner": OWNER, "workspace_id": "TTEST",
                         "slack_host": "fixture.slack.com", "source_channels": ["CTEST"]}, "content": ledger,
                        "review": {"candidate": candidate, "approval": receipt}}
            refs = {}
            for key, value in evidence.items():
                name = f"{key}.json"
                work.path(name).write_bytes(json_bytes(value))
                refs[key] = work.reference(name)
            review_ref = refs.pop("review")
            refs["media"] = {"still.file": file_ref, "still.review": review_ref}
            state = {"work_id": intake["work_id"], "revision": 1, "records": refs,
                     "subjects": {"post": {"research": {"status": "completed"}, "media": {"still": {
                         "approval": approval(receipt, review_ref, receipt["candidate_digest"])}}}}}
            work.commit(None, state)

            recover = dog_story.recover_approved_media
            self.assertEqual(recover(work, state, "still", downloads)["route"], "work_record")
            work.retain(file_ref)
            work.path("final.jpg").unlink()
            self.assertEqual(recover(work, state, "still", downloads)["route"], "retained_approval")
            work.retained_path(file_ref).unlink()

            with self.assertRaisesRegex(ValueError, "no current media approval"):
                recover(work, state, "other", downloads)
            with self.assertRaisesRegex(ValueError, "check authorized Downloads"):
                recover(work, state, "still")
            download = downloads / "final.jpg"
            for contents in (b"unrelated same-name file", b"same subject in another encoding"):
                download.write_bytes(contents)
                with self.assertRaisesRegex(ValueError, "digest differs"):
                    recover(work, state, "still", downloads)
                self.assertFalse(work.retained_path(file_ref).exists())
            download.write_bytes(media_bytes)
            result = recover(work, state, "still", downloads)
            self.assertEqual((result["route"], result["thread"]), ("verified_download", thread))
            self.assertEqual(work.bytes(result["file_ref"]), media_bytes)
            self.assertEqual(work.load(), state)
            self.assertEqual(download.read_bytes(), media_bytes)

    def test_render_reopens_one_exact_output_without_preparation_or_overwrite(self):
        with TemporaryDirectory() as directory:
            work = WorkRecord(directory)
            # Small synthetic headers exercise the local dimension and digest gate.
            original = b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", 720, 960)
            (work.root / "original.png").write_bytes(original)
            (work.root / "render.swift").write_text("// synthetic renderer receipt")
            request = {"stage": "prepare_image", "origin": "authentic_photo", "request_digest": "request",
                       "layout_reference": "chosen-layout", "brand_logo": {"sha256": "logo"},
                       "eligible_photos": [{"asset_id": "file1", "sha256": work.reference("original.png")["sha256"]}]}
            intent = {"request_digest": "request", "layout_reference": "chosen-layout", "logo_sha256": "logo",
                      "originals": [{"asset_id": "file1", "file": work.reference("original.png")}],
                      "renderer": work.reference("render.swift"), "toolchain": "fixture-swift+sdk"}
            blocked_cache = work.root / "blocked"
            blocked_cache.write_bytes(b"not a directory")
            with self.assertRaises(OSError):
                image.render_recovery(request, work, intent, blocked_cache)
            pending = image.render_recovery(request, work, intent, work.root)
            self.assertEqual(pending["status"], "inspect_attempt_before_render")
            self.assertEqual(pending, image.render_recovery(request, WorkRecord(directory), intent, work.root))
            output = Path(pending["output"])
            output.parent.mkdir(parents=True)
            output.write_bytes(b"\xff\xd8\xff\xc0\x00\x07\x08" + struct.pack(">HH", 1080, 1080) + b"\xff\xd9")
            recovered = image.render_recovery(request, WorkRecord(directory), intent, work.root)
            self.assertEqual(recovered["status"], "review_existing")
            self.assertEqual(recovered, image.render_recovery(request, WorkRecord(directory), intent, work.root))
            self.assertEqual((work.root / "original.png").read_bytes(), original)
            output.write_bytes(b"truncated")
            with self.assertRaises(ValueError):
                image.render_recovery(request, work, intent, work.root)
            (work.root / "original.png").write_bytes(b"wrong identity")
            with self.assertRaisesRegex(ValueError, "digest differs"):
                image.render_recovery(request, work, intent, work.root)

    def test_weekly_delivery_requires_branding_date_digest_and_approval(self):
        request = {"origin": "generated", "scope": {"date": DATE}}
        candidate = {"sha256": "b" * 64, "base_sha256": "a" * 64}
        delivery = {"id": "delivery-1", "asset_id": "fixture-library-id", "date": DATE,
                    "sha256": candidate["sha256"], "kind": "final_branded", "at": READ_TIME}
        approval = {"at": READ_TIME, "delivery_id": "delivery-1"}
        image.check_delivery(request, candidate, {"delivery": delivery, "at": READ_TIME}, approval)
        for change in ({"date": "2026-12-16"}, {"kind": "generator_preview"}, {"sha256": candidate["base_sha256"]}, {"asset_id": ""}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "final branded derivative"):
                image.check_delivery(request, candidate, {"delivery": {**delivery, **change}}, approval)
        with self.assertRaises(ValueError):
            image.check_delivery(request, candidate, {}, approval)
        with self.assertRaises(ValueError):
            image.check_delivery(request, candidate, {"delivery": delivery, "at": READ_TIME}, {**approval, "delivery_id": "other"})

    def test_docs_429_falls_back_to_same_file_and_preserves_meaningful_text(self):
        expected = b"Facebook\nhttps://example.test/post\n\nInstagram\nExact caption\n#Approved"
        matching = b"\xef\xbb\xbfFacebook\r\n\r\nhttps://example.test/post\r\n\r\nInstagram\r\nExact caption\r\n#Approved\r\n"
        observed = {"status": 200, "file_id": "existing", "revision": "v2", "text": matching}
        throttle = {"status": 429, "retry_after_seconds": 2}
        for text, verified in ((matching, True), (matching.replace(b"/post", b"/wrong"), False),
                               (matching.replace(b"Exact caption", b""), False),
                               (matching.replace(b"Exact caption", b" Exact caption"), False),
                               (matching.replace(b"#Approved", b"#Changed"), False),
                               (matching.replace(b"/post\r\n\r\n", b"/post\r\n"), False)):
            with self.subTest(verified=verified, text=text):
                docs, drive, wait = Mock(side_effect=[throttle, throttle]), Mock(return_value={**observed, "text": text}), Mock()
                result = publishing.verify_document_text("existing", "v2", expected, docs, drive, wait)
                self.assertIs(result["verified"], verified)
                self.assertEqual(docs.call_count, 2)
                wait.assert_called_once_with(2)
                drive.assert_called_once_with("existing")
        docs, drive, wait = Mock(return_value={**throttle, "retry_after_seconds": 120}), Mock(return_value={"status": 403}), Mock()
        self.assertFalse(publishing.verify_document_text("existing", "v2", expected, docs, drive, wait)["verified"])
        docs.assert_called_once()
        wait.assert_not_called()
        self.assertFalse(publishing.verify_document_text("existing", "stale", expected,
                                                        Mock(return_value=observed), drive, wait)["verified"])
        for text, verified in ((expected + b"\n", True), (expected.replace(b"\n#Approved", b"\n\n#Approved"), False)):
            with self.subTest(provider="Docs", verified=verified):
                docs = Mock(return_value={**observed, "text": text})
                self.assertIs(publishing.verify_document_text("existing", "v2", expected, docs, drive, wait)["verified"],
                              verified)

    def test_alumni_route_keeps_slack_and_drive_ids_independent(self):
        slack = alumni_handoff.CHANNEL
        self.assertTrue(publishing.valid_drive_folder_id("1-fixture-folder_ID"))
        self.assertFalse(publishing.valid_drive_folder_id(f"https://workspace.slack.com/archives/{slack}"))
        # A raw Slack channel ID is valid URL-safe syntax, but it cannot serve as
        # this independently verified Drive folder.
        text = publishing.two_link_message("https://docs.google.com/document/d/record", "https://drive.google.com/file/d/image")
        native = ("<https://docs.google.com/document/d/record|Approved Facebook and Instagram captions>\n"
                  "<https://drive.google.com/file/d/image|Approved image, collage, or clip>")
        attributed = native + " *Sent using* <@U0CBKBSUHAL>"
        self.assertEqual(publishing.slack_readback_text({"observed_text": attributed,
                                                        "provider_attribution": "chatgpt_connector"}), text)
        self.assertNotEqual(publishing.slack_readback_text({"observed_text": attributed}), text)
        self.assertNotEqual(publishing.slack_readback_text({"observed_text": text + "\nUnapproved extra text"}), text)

    def test_multiple_website_matches_hold_and_zero_matches_allow_scoped_retry(self):
        channel = alumni_handoff.CHANNEL
        operation = "fixture-website-slack"
        at = publishing.aware(READ_TIME)
        auth = {"actor": OWNER, "decision": "approved", "operation_digest": operation,
                "at": READ_TIME, "evidence_id": "owner"}
        intent = {"operation_id": operation, "at": READ_TIME, "authorization": auth, "evidence_id": "intent"}
        candidate = {"plan": {"channel_id": channel}}
        reconciliation = {"operation_id": operation, "at": READ_TIME, "evidence_id": "readback",
                          "channel_id": channel, "match_count": 2, "destination_checked": True, "outcome": "ambiguous"}
        attempts = publishing.HandoffAttempts()
        attempts.intent("slack", intent, candidate, [OWNER], operation, at, False)
        attempts.reconcile("slack", reconciliation)
        self.assertEqual(attempts.for_operation("slack", operation)["status"], "reconcile_required")
        with self.assertRaisesRegex(ValueError, "must be reconciled"):
            attempts.intent("slack", intent, candidate, [OWNER], operation, at, False)
        attempts.reconcile("slack", {**reconciliation, "outcome": "missing", "match_count": 0})
        self.assertEqual(attempts.for_operation("slack", operation)["status"], "retry_ready")



class DogValidationReplay(unittest.TestCase):
    def test_distinct_exact_dog_links_and_missing_or_wrong_dog(self):
        scope = {"dog_ids": ["a", "b"]}
        a = {"dog_id": "a", "purpose": "adoption_bio", "url": "https://example.test/dogs/a"}
        b = {"dog_id": "b", "purpose": "adoption_bio", "url": "https://example.test/dogs/b"}
        for first, second, valid in ((a, b, True), (a, {**b, "dog_id": "other"}, False),
                                     (a, {**b, "url": a["url"] + "?tracking=1"}, False)):
            links = [first, second]
            brief = {"dog": {"verified_public_links": links}}
            self.assertEqual(content.required_bios_present(brief, scope, {item["url"] for item in links}), valid)

    def test_prior_match_needs_complete_platform_evidence_and_scoped_fresh_angle(self):
        check = {"complete": True, "provider": "fixture", "evidence_id": "check",
                 "platform": "instagram", "from": "2026-12-09T00:00:00-05:00", "through": READ_TIME}
        prior = {"work_id": "fixture", "revision": 1, "as_of": "2026-12-14T15:30:00-05:00",
                 "duplicate_review": {"instagram": {"result": "match", "match_ids": ["prior-post"]}}}
        match = {"source_revision": 1, "evidence_id": "new-review", "still_present": True,
                 "fresh_angle_authorization": {"actor": OWNER, "decision": "approved", "at": READ_TIME,
                     "scope": {"work_id": "fixture", "platform": "instagram", "dog_ids": ["a"], "source_revision": 1,
                               "match_ids": ["prior-post"]}, "angle_evidence_id": "new-angle", "evidence_id": "owner-decision"}}
        row = {"result": "clear", "scheduled_checked": True, "published_checked": True, "record_refs": ["check"],
               "resolved_match": match, "history_coverage": {"scheduled": check, "published": deepcopy(check)}}
        current = {"work_id": "fixture", "revision": 2, "as_of": READ_TIME, "dog": {"identities": [{"id": "a"}]},
                   "duplicate_review": {"instagram": row}}
        self.assertIsNone(dogs.duplicate_hold([prior, current], "instagram", owner=OWNER))
        self.assertIn("both scheduled and published", dogs.duplicate_hold([prior, current], "facebook", owner=OWNER))
        row["history_coverage"]["published"]["blind_spots"] = ["feed_unavailable"]
        self.assertIn("published history coverage", dogs.duplicate_hold([prior, current], "instagram", owner=OWNER))
        del row["history_coverage"]["published"]["blind_spots"]
        match["fresh_angle_authorization"]["scope"]["dog_ids"] = ["other"]
        self.assertIn("previous duplicate match", dogs.duplicate_hold([prior, current], "instagram", owner=OWNER))


if __name__ == "__main__":
    unittest.main()
