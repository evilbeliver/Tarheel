"""Checkpoint and review the Slack-driven dog story using offline records."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import alumni_handoff
import content_workflow as content
import dog_story_rules as rules
import image_workflow as image
import publishing_workflow as publishing
from weekly_posting_plan import posting_plan_evidence
from workflow_state import SUPPORTED_SCHEMA_VERSIONS, WorkRecord, approval, schedule_state


require = content.require
SCHEMA_VERSION = "1.1"
RECORDS = {"dog_intake", "dog_policy", "dog_slots", "content", "media", "publishing"}
MEDIA_ACTIONS = {"prepare_image", "prepare_video", "resolve_media", "image_review", "image_approval",
                 "image_held", "video_review", "video_approval", "video_held"}


def media_state(result, reference):
    progress = result["stage"]
    kind = result["kind"]
    view = {"kind": kind, "preparation": {"status": "completed", "artifact": reference},
            "review": {"status": "pending"}, "approval": {"status": "pending"}}
    if progress == "held":
        view["preparation"] = {"status": "blocked", "reason": result["reason"]}
    elif progress == f"{kind}_held":
        view["review"] = {"status": "failed", "reason": "Media review found an unresolved issue."}
    elif progress in {f"{kind}_approval", f"{kind}_approved"}:
        view["review"] = {"status": "passed", "artifact": reference}
        view["approval"] = approval(result.get("approval"), reference, result["candidate_digest"])
    return view


def handoff_state(attempt, target, stage, reason, reference):
    if not attempt:
        return {"status": "blocked", "attempts": 0, "reason": reason} if stage == "blocked" else {"status": "pending", "attempts": 0}
    intent = attempt["intent"]
    digest = intent["operation_id"]
    result = {"status": attempt["status"], "operation_id": digest, "attempts": attempt["attempts"],
              "attempt_limit": publishing.MAX_ATTEMPTS, "intent": reference, "evidence": [reference],
              "authorization": approval(intent["authorization"], reference, digest)}
    if result["status"] == "verified":
        event = attempt["readback"]
        result["provider_ids"] = ([event["reply_id"]] if target == "slack"
                                  else sorted({item["file_id"] for item in event["files"]}))
    elif result["status"] in {"reconcile_required", "retry_exhausted"}:
        result["reason"] = ("Reconcile the exact destination before retrying." if result["status"] == "reconcile_required"
                            else "The handoff attempt limit was reached.")
    return result


class DogStoryRun:
    def __init__(self, work, records):
        require(records.keys() == RECORDS, "invalid dog-story evidence manifest")
        self.work, self.records = work, records
        self.intake = work.read(records["dog_intake"])
        self.policy = work.read(records["dog_policy"])
        self.slots = work.read(records["dog_slots"])
        self.ledger = work.read(records["content"])
        self.subject = rules.check_intake(self.intake, self.policy, self.ledger)
        require(self.slots["work_id"] == self.intake["work_id"], "planner evidence belongs to another story")
        self.schedule_decisions = rules.latest_schedule_decisions(self.slots.get("schedule_decisions", []), self.intake,
                                                                  self.policy["owner"], publishing.aware(self.slots["as_of"]))
        self.briefs = []
        for event in self.ledger["events"]:
            require(event["subject"] == self.subject, "event is outside the authorized dog scope")
            if event["kind"] == "research":
                require(publishing.aware(event["brief"]["as_of"]) >= publishing.aware(self.intake["authorization"]["at"]),
                        "Research predates intake authorization")
                rules.check_photo_recovery(event["brief"], self.briefs[-1] if self.briefs else {})
                self.briefs.append(event["brief"])
            elif event["kind"] == "draft":
                brief = self.briefs[-1] if self.briefs else None
                require(not rules.research_hold(brief, self.intake, self.policy), "draft requires verified intake, history and story classification")
                rules.check_draft(event["draft"], brief, self.intake["story"])
        self.workflow = content.replay(self.ledger)
        self.brief = self.workflow.current_research(self.subject)
        self.current = self.workflow.status()["subjects"][self.subject]
        self.research_reason = rules.research_hold(self.brief, self.intake, self.policy)
        self.candidates, self.originals = self.read_media_refs()
        require(records["publishing"].keys() <= {self.subject}, "publishing record is outside the dog scope")
        reference = records["publishing"].get(self.subject)
        self.publishing = work.read(reference) if reference else None
        if self.publishing is not None:
            require(self.publishing["mode"] == "offline_mock", "dog workflow accepts only mock publishing records")
            require(self.publishing["trusted_targets"] == self.policy["targets"], "publishing targets differ from the configured dog workflow")
            require("alumni_website" not in self.publishing or self.intake["story"] == "alumni",
                    "the alumni website handoff requires a verified alumni story")
            for platform, decision in self.schedule_decisions.items():
                if "operation_digest" in decision and platform in self.publishing["submissions"]:
                    self.publishing["schedule_authorizations"][platform] = decision
            actors = self.publishing.get("trusted_handoff", {}).get("actors", [])
            require(set(actors) <= set(self.policy.get("handoff_actors", [self.policy["owner"]])),
                    "handoff authority differs from the trusted dog workflow roster")
            for key, entry in self.publishing["media"].items():
                evidence = self.candidates.get(key, {})
                require(entry["file"] == evidence.get("file", {}).get("path") and entry["record"] == evidence.get("review", {}).get("path")
                        and all(self.originals.get(name, {}).get("path") == path for name, path in entry.get("originals", {}).items()),
                        "publishing media and originals must match the checkpoint references")

    def read_media_refs(self):
        candidates, originals = {}, {}
        for name, reference in self.records["media"].items():
            require(rules.ID.fullmatch(name), "invalid media reference name")
            self.work.bytes(reference)
            if name.startswith("original."):
                originals[name.removeprefix("original.")] = reference
            else:
                asset, separator, field = name.rpartition(".")
                require(asset and separator and field in {"file", "review"}, "unexpected media reference name")
                candidates.setdefault(asset, {})[field] = reference
        require(all(entry.keys() == {"file", "review"} for entry in candidates.values()), "each media candidate needs bytes and review record")
        return candidates, originals

    def check_successor(self, previous):
        require(self.intake == previous.intake and self.policy == previous.policy, "intake and trusted configuration must stay bound to the story")
        for field in ("roles", "subjects"):
            require(self.ledger[field] == previous.ledger[field], "Content authority or story scope changed")
        earlier = previous.ledger["events"]
        require(self.ledger["events"][:len(earlier)] == earlier, "Content events must be append-only")
        earlier_decisions = previous.slots.get("schedule_decisions", [])
        require(self.slots.get("schedule_decisions", [])[:len(earlier_decisions)] == earlier_decisions,
                "owner schedule decisions must be append-only")
        if not previous.publishing or not previous.publishing["events"]:
            return
        require(self.publishing is not None, "preserve all recorded publishing and handoff receipts")
        old, new = previous.publishing, self.publishing
        alumni_handoff.check_successor(old.get("alumni_website", {}), new.get("alumni_website", {}))
        require(new["events"][:len(old["events"])] == old["events"], "publishing and handoff events must be append-only")
        require(new["as_of"] == old["as_of"], "preserve the historical publishing cutoff for attempted work")
        for platform in {event["platform"] for event in old["events"] if event["kind"] in {"schedule_intent", "mock_submit"}}:
            require(self.schedule_decisions.get(platform) == previous.schedule_decisions.get(platform),
                    "reconcile the existing schedule intent before changing the owner decision")
            for key in ("submissions", "preflight", "schedule_authorizations"):
                require(new[key][platform] == old[key][platform], "an attempted schedule requires its original authorized operation")
            when = old["submissions"][platform]["scheduled_at"]
            require(self.slots["slots"][platform][when] == previous.slots["slots"][platform][when],
                    "preserve the planner evidence for the original scheduling attempt")
        if any(event["kind"] in {"drive_intent", "slack_intent"} for event in old["events"]):
            for key in ("trusted_handoff", "handoff"):
                for field, value in old[key].items():
                    if field == "files":
                        require(all(new[key][field].get(name) == item for name, item in value.items()), "preserve previously authorized handoff files")
                    else:
                        require(new[key][field] == value, "preserve the authorized handoff scope")

    def evaluate_media(self):
        candidates = {}
        originals = {name: self.work.evidence_path(reference) for name, reference in self.originals.items()}
        available = self.original_availability()[0] if self.brief and "selected_photo_ids" in self.brief["dog"] else None
        for key, entry in self.candidates.items():
            record = self.work.read(entry["review"])
            kind = "video" if record["candidate"].get("origin") == "authentic_video" else "image"
            request = image.build_request(self.workflow, self.subject, kind, available_originals=available if kind == "image" else None)
            try:
                result = image.evaluate(self.workflow, request, record, self.work.evidence_path(entry["file"]), originals)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                result = {"stage": "held", "reason": str(exc)}
            candidates[key] = {**result, "kind": kind}
        return candidates

    def original_availability(self):
        dog = self.brief["dog"]
        dog_ids = set(self.intake["dog_ids"])
        available = set()
        issues = {}
        for field in ("photo_references", "video_references"):
            for original in dog.get(field, []):
                asset = original.get("asset_id")
                pictured = set(original.get("dog_ids", []))
                if (not asset or not pictured or not pictured <= dog_ids
                        or original.get("authentic") is not True or original.get("authorized_use") is not True):
                    continue
                reference = self.originals.get(asset)
                retrieval = original.get("retrieval", {})
                if retrieval.get("stage") == "unavailable":
                    issues[asset] = retrieval.get("reason") or "Record why the selected original remains unavailable."
                    continue
                if original.get("accessible") is not True or not reference:
                    if retrieval.get("access_request", {}).get("status") == "expired":
                        issues[asset] = retrieval.get("reason") or "Slack access request expired. Resume this attachment using existing authorized access."
                    else:
                        issues[asset] = retrieval.get("reason") or "Authorized original has no verified local download."
                    continue
                if reference["sha256"] != original.get("sha256"):
                    issues[asset] = "Local bytes differ from the authorized original digest."
                    continue
                if field == "photo_references":
                    try:
                        width, height = image.image_dimensions(self.work.evidence_path(reference))
                        require(width > 0 and height > 0, "photo dimensions are invalid")
                    except (OSError, ValueError):
                        issues[asset] = "Local original does not have a readable PNG or JPEG header."
                        continue
                available.add(asset)
        return available, issues

    def media_preparation_action(self):
        available, issues = self.original_availability()
        request = image.build_request(self.workflow, self.subject, available_originals=available)
        action = {"step": request["stage"] if request["stage"] != "held" else "resolve_media",
                  "reason": request.get("reason"), "content_ref": self.records["content"]}
        if issues:
            action["original_issues"] = issues
        if request["stage"] == "prepare_image":
            action.update(layout=request["layout"], originals=[photo["asset_id"] for photo in request["eligible_photos"]])
            if "layout_reference" in request:
                action["layout_reference"] = request["layout_reference"]
        elif request["stage"] == "prepare_video":
            action.update(layout=request["layout"], originals=[video["asset_id"] for video in request["eligible_videos"]])
        return action

    def proposals(self, duplicate_holds):
        result = {}
        for platform in self.intake["platforms"]:
            options = self.slots["slots"].get(platform, {})
            result[platform] = []
            if platform in duplicate_holds:
                continue
            for when in sorted(options, key=publishing.eastern):
                if publishing.eastern(when) > publishing.aware(self.slots["as_of"]) and not rules.slot_hold(
                        options[when], when, platform, self.intake, self.policy, self.brief,
                        decision=self.schedule_decisions.get(platform)):
                    result[platform].append(when)
        return result

    def combined_alumni_drive_attempt(self):
        record = self.publishing or {}
        return (self.intake["story"] == "alumni" and "website_alum" in record.get("handoff", {}).get("folders", {})
                and any(event["kind"] in {"drive_intent", "drive_readback"} for event in record.get("events", [])))

    def check_alumni_route(self, previous):
        if self.intake["story"] != "alumni" or not self.publishing:
            return
        old = (previous.publishing if previous else None) or {}
        website_events = self.publishing.get("alumni_website", {}).get("events", [])
        old_website_events = old.get("alumni_website", {}).get("events", [])
        require(not any(event["target"] == "drive" for event in website_events[len(old_website_events):]),
                "alumni website handoffs use the shared Drive links in #website-alum")
        if self.combined_alumni_drive_attempt():
            require(previous and previous.combined_alumni_drive_attempt()
                    and not any(event["kind"] == "drive_intent"
                                for event in self.publishing["events"][len(old["events"]):]),
                    "new alumni Drive handoffs use only the shared dog-story folder")

    def replay_publishing(self, media, duplicate_holds, *, historical=False):
        record = self.publishing
        if record is None:
            return None
        require(record["submissions"].keys() <= self.current["items"].keys(), "submission is outside the approved platforms")
        holds = duplicate_holds.copy()
        for platform, wanted in record["submissions"].items():
            if platform in holds:
                continue
            selected = wanted["assets"]
            when = wanted["scheduled_at"]
            slot = self.slots["slots"].get(platform, {}).get(when)
            decision = self.schedule_decisions.get(platform)
            if not selected or any(asset not in media or media[asset]["stage"] not in {"image_approved", "video_approved"} for asset in selected):
                holds[platform] = "Selected media needs an authentic, reviewed and approved candidate."
            elif wanted.get("owner_schedule_evidence_id") and not decision:
                holds[platform] = "The submission cites a missing owner schedule decision."
            elif reason := rules.slot_hold(slot, when, platform, self.intake, self.policy, self.brief, wanted, decision=decision):
                holds[platform] = reason
            elif decision and (not (authorization := record["schedule_authorizations"].get(platform))
                               or publishing.aware(authorization["at"]) < publishing.aware(decision["at"])):
                holds[platform] = "Authorize the exact payload after the latest owner schedule decision."
            elif decision and "operation_digest" in decision and (
                publishing.aware(slot["checked_at"]) < publishing.aware(decision["at"])
                or not (check := record["preflight"].get(platform))
                or publishing.aware(check["checked_at"]) < publishing.aware(decision["at"])
            ):
                holds[platform] = "Recheck the planner for this platform after the owner's timing confirmation."
            elif publishing.aware(slot["checked_at"]) > publishing.aware(record["as_of"]):
                holds[platform] = "The availability check is later than the publishing record."
        # An existing readback must replay even if the other platform now has a hold.
        has_schedule_readback = any(event["kind"] in {"schedule_readback", "published_readback"} for event in record["events"])
        if holds and not has_schedule_readback and set(record["submissions"]) == set(content.PLATFORMS):
            decisions = [self.schedule_decisions.get(platform, {}) for platform in content.PLATFORMS]
            if all("operation_digest" in decision for decision in decisions) and len({
                (decision["evidence_id"], decision["scope"]["scheduled_at"]) for decision in decisions
            }) == 1:
                for platform in content.PLATFORMS:
                    holds.setdefault(platform, "Clear both planner checks before the first submission for this shared slot.")
        roles = {"dog_records"}
        story = self.intake["story"]
        separate_website = "alumni_website" in record and record.get("handoff", {}).get("folders", {}).keys() == roles
        legacy_destination = (historical and not separate_website) or self.combined_alumni_drive_attempt()
        if destination := publishing.website_destination(story, historical=legacy_destination):
            roles.add(destination)
        requirements = {"thread": self.intake["thread"], "slack_host": self.policy["slack_host"],
                        "folders": {role: self.policy["drive_folders"].get(role) for role in sorted(roles)},
                        "story": {"type": story, "dogs": [dog["name"] for dog in self.brief["dog"]["identities"]
                                                          if dog["id"] in self.intake["dog_ids"]],
                                  "summary": self.brief["public_facts"][0]["text"] if self.brief["public_facts"] else ""}}
        outcome = publishing.replay_mock(self.workflow, self.subject, record, self.work.root,
                                         platform_holds=holds, handoff_requirements=requirements,
                                         media_references={reference["path"]: reference for reference in self.records["media"].values()})
        if "alumni_website" in record or (story == "alumni" and not historical):
            outcome["alumni_website"] = alumni_handoff.replay(record, outcome, self.policy, historical=historical)
        return outcome

    def retain_approvals(self, state):
        subject = state["subjects"][self.subject]
        if any(item["copy_approval"]["status"] == "approved" for item in subject["platforms"].values()):
            for name in ("dog_intake", "dog_policy", "content"):
                self.work.retain(self.records[name])
        if self.schedule_decisions or (self.publishing and self.publishing["schedule_authorizations"]):
            self.work.retain(self.records["dog_slots"])
            if self.publishing:
                self.work.retain(self.records["publishing"][self.subject])
        for key, media in subject["media"].items():
            if media["approval"]["status"] != "approved":
                continue
            evidence = self.candidates[key]
            candidate = self.work.read(evidence["review"])["candidate"]
            source_ids = [photo["original_id"] for photo in candidate.get("photo_uses", [])]
            for reference in (*evidence.values(), *(self.originals[asset] for asset in source_ids)):
                self.work.retain(reference)

    def project(self, revision, updated_at, *, schema_version=SCHEMA_VERSION):
        content.timestamp(updated_at)
        require(type(revision) is int and revision > 0, "invalid state revision")
        require(schema_version in (SCHEMA_VERSION, *SUPPORTED_SCHEMA_VERSIONS), "unsupported workflow checkpoint schema version")
        reference = self.records["content"]
        scope = {"story": self.intake["story"], "dog_ids": self.intake["dog_ids"]}
        if self.brief:
            scope["source_revision"] = self.brief["revision"]
            if prefix := self.brief.get("dog", {}).get("channel_prefix"):
                scope["classification"] = prefix.casefold()
        subject = {"scope": scope, "topic_approval": {"status": "not_applicable"},
                   "research": {"status": "completed", "artifact": reference}, "platforms": {}, "media": {},
                   "drive": {"status": "pending", "attempts": 0}, "slack": {"status": "pending", "attempts": 0}}
        state = {"schema_version": schema_version, "work_id": self.intake["work_id"], "workflow": "dog_story", "mode": "offline_mock",
                 "revision": revision, "updated_at": updated_at, "records": self.records, "subjects": {self.subject: subject}}
        actions = []
        review = {"work_id": state["work_id"], "mode": state["mode"], "scope": scope, "revision": revision,
                  "next_actions": actions, "posting_plan_evidence": posting_plan_evidence(self.work, self.intake),
                  "platforms": {}, "slots": {}, "drive": {"status": "pending"}, "slack": {"status": "pending"}}
        if self.brief and not self.research_reason:
            sources = self.brief["slack_evidence"]
            if "story_source_ids" in sources:
                review["sources"] = {key: sources[key] for key in (
                    "parent_source_id", "story_source_ids", "photo_source_ids", "previous_approved_post_source_id") if key in sources}
                review["sources"]["reply_thread"] = self.intake["thread"]
            if "selected_photo_ids" in self.brief["dog"]:
                selected = self.brief["dog"]["selected_photo_ids"]
                _, issues = self.original_availability()
                review["photo_recovery"] = {
                    photo["asset_id"]: {"stage": photo.get("retrieval", {}).get("stage", "unrecorded"),
                                        "issue": issues.get(photo["asset_id"]),
                                        **{key: photo["retrieval"][key] for key in ("message_source_id", "slack_file_id", "route", "access_request")
                                           if key in photo.get("retrieval", {})},
                                        **({"sha256": photo["sha256"]} if photo.get("sha256") else {})}
                    for photo in self.brief["dog"].get("photo_references", []) if photo["asset_id"] in selected}

        def checkpoint_view():
            review["archive_ref"] = self.work.archive_reference(state)
            return state, review

        for platform in self.intake["platforms"]:
            item = self.current["items"][platform]
            approved = item.get("approved_copy")
            subject["platforms"][platform] = {
                "writing": {"status": "completed", "artifact": reference} if item.get("current_draft") else {"status": "pending"},
                "critique": {"status": "passed", "artifact": reference} if item["stage"] in {"copy_approval", "approved"} else {"status": "pending"},
                "copy_approval": approval(approved["approval"], reference, approved["digest"]) if approved else {"status": "pending"},
                "schedule": {"status": "pending", "attempts": 0},
            }
            review["platforms"][platform] = {"status": "pending", "content_stage": item["stage"]}
        if self.research_reason:
            require(not self.publishing or not self.publishing["events"], "preserve attempted work and reconcile it before clearing a new Research hold")
            subject["research"] = {"status": "blocked", "reason": self.research_reason}
            for item in review["platforms"].values():
                item.update(status="blocked", reason=self.research_reason, content_stage="research_hold")
            actions.append({"step": "research", "reason": self.research_reason, "intake_ref": self.records["dog_intake"]})
            return checkpoint_view()
        for platform, item in self.current["items"].items():
            if item["stage"] != "approved":
                actions.append({"step": item["stage"], "platform": platform, "content_ref": reference})
        if actions:
            require(not self.publishing or not self.publishing["events"], "preserve attempted work and reconcile it before replacing approved copy")
            return checkpoint_view()
        candidates = self.evaluate_media()
        for key, result in candidates.items():
            reference = self.records["media"][f"{key}.review"]
            subject["media"][key] = media_state(result, reference)
            if result["stage"] not in {"image_approved", "video_approved"}:
                actions.append({"step": result["stage"] if result["stage"] != "held" else "resolve_media",
                                "asset": key, "media_ref": reference})
        if not candidates:
            actions.append(self.media_preparation_action())
        duplicate_holds = {platform: reason for platform in self.intake["platforms"]
                           if (reason := rules.duplicate_hold(self.briefs, platform, owner=self.policy["owner"]))}
        review["slots"] = self.proposals(duplicate_holds)
        review["common_slots"] = sorted(set.intersection(*(set(dates) for dates in review["slots"].values())), key=publishing.eastern)
        receipt = self.records["publishing"].get(self.subject)
        historical = schema_version != SCHEMA_VERSION
        outcome = self.replay_publishing(candidates, duplicate_holds, historical=historical)
        if outcome:
            self.report_operations(outcome, subject, review, receipt)
            if not historical and self.combined_alumni_drive_attempt():
                actions[:] = [action for action in actions if action["step"] not in
                              {"authorize_drive", "retry_drive", "review_handoff_refresh"}]
        elif any(result["stage"] in {"image_approved", "video_approved"} for result in candidates.values()):
            for platform in self.intake["platforms"]:
                reason = duplicate_holds.get(platform)
                actions.append({"step": "resolve_duplicate" if reason else "schedule_preflight", "platform": platform,
                                "reason": reason, "slots_ref": self.records["dog_slots"]})
        actions.sort(key=lambda item: not item["step"].startswith("reconcile_"))
        return checkpoint_view()

    def report_operations(self, outcome, subject, review, reference):
        actions = review["next_actions"]
        for platform, operation in outcome["platforms"].items():
            stage = operation["stage"]
            subject["platforms"][platform]["schedule"] = schedule_state(operation, self.publishing, reference, publishing.MAX_ATTEMPTS)
            review["platforms"][platform].update(publishing.platform_snapshot({platform: operation})[platform])
            if intent := operation.get("schedule_intent"):
                review["platforms"][platform]["schedule_intent_id"] = intent["id"]
            if operation.get("planner_url"):
                review["platforms"][platform]["planner_url"] = operation["planner_url"]
            review["platforms"][platform]["evidence_ref"] = reference
            review["platforms"][platform]["readback_coverage"] = publishing.readback_coverage(operation)
            review["platforms"][platform]["attempts"] = operation["attempts"]
            review["platforms"][platform]["submission_outcome"] = operation.get("submission_outcome")
            if authorization := subject["platforms"][platform]["schedule"].get("authorization"):
                receipt = self.publishing["schedule_authorizations"][platform]
                review["platforms"][platform]["schedule_authorization"] = {
                    **{key: authorization[key] for key in ("actor", "at", "scope_digest")},
                    "evidence_id": receipt["evidence_id"],
                }
            if operation.get("reason"):
                review["platforms"][platform]["reason"] = operation["reason"]
            if "verified_auto_publish" in operation:
                review["platforms"][platform]["auto_publish"] = operation["verified_auto_publish"]
            if operation.get("readback_conflict"):
                actions.append({"step": "review_schedule_readback", "platform": platform, "publishing_ref": reference})
            elif operation.get("disclosure_verification") and operation.get("verification_issue"):
                actions.append({"step": "review_disclosure", "platform": platform, "publishing_ref": reference})
            elif stage not in publishing.VERIFIED:
                step = {"blocked": "schedule_preflight", "ready": "mock_schedule", "retry_ready": "mock_schedule",
                        "submitted_unverified": "reconcile_schedule", "retry_exhausted": "review_retry_limit"}[stage]
                actions.append({"step": step, "platform": platform, "publishing_ref": reference})
        handoff = outcome["handoff"]
        for target in ("drive", "slack"):
            stage = handoff[target]
            attempt = handoff["attempts"][target]
            subject[target] = handoff_state(attempt, target, stage, handoff.get("reason"), reference)
            live_attempt = attempt and attempt["status"] in {"reconcile_required", "retry_ready", "retry_exhausted"}
            review[target] = {"status": attempt["status"] if live_attempt else stage, "evidence_ref": reference}
            if stage == "blocked":
                review[target]["reason"] = handoff["reason"]
            if target == "slack":
                if stage == "verified" and not handoff.get("refresh_required"):
                    receipt = handoff["slack_receipt"]
                    if permalink := receipt.get("reply_permalink"):
                        review[target]["reply_permalink"] = permalink
                    if handoff["plan"].get("review_format") == publishing.VOLUNTEER_REVIEW_LINKS:
                        review[target]["match_count"] = receipt["match_count"]
                        review[target]["observed_text"] = publishing.slack_readback_text(receipt)
                elif not live_attempt:
                    review[target]["status"] = "pending"
                    review[target]["reason"] = (
                        "Verify the updated Drive handoff before refreshing the Slack reply." if handoff.get("refresh_required")
                        else handoff.get("slack_reason") or handoff.get("reason") or (
                            "The reply is ready and needs Slack handoff authorization." if stage == "ready"
                            else "Verify the reviewer-accessible Drive files before preparing the Slack reply."))
                else:
                    review[target]["reason"] = subject[target].get("reason", "Resume the authorized Slack reply after reconciliation.")
            if live_attempt:
                next_step = {"reconcile_required": f"reconcile_{target}", "retry_ready": f"retry_{target}",
                             "retry_exhausted": "review_retry_limit"}[attempt["status"]]
                next_action = {"step": next_step, "handoff": target, "publishing_ref": reference}
                if next_step == "retry_drive":
                    next_action["remaining_files"] = attempt["remaining_files"]
                actions.append(next_action)
            elif stage == "ready" and (target == "drive" or not handoff.get("refresh_required")):
                actions.append({"step": f"authorize_{target}", "publishing_ref": reference})
            elif stage == "blocked" and target == "drive":
                actions.append({"step": "resolve_handoff", "publishing_ref": reference})
        if handoff.get("refresh_required") and not handoff["attempts"]["drive"]:
            actions.append({"step": "review_handoff_refresh", "publishing_ref": reference})
        drive_plan = handoff.get("next_drive", handoff)
        if drive_plan.get("plan"):
            review["drive"].update(plan=drive_plan["plan"], operation_id=drive_plan["operation_id"])
        if "slack_preview" in handoff and not handoff["refresh_required"]:
            preview = handoff["slack_preview"]
            review["slack"].update(preview=preview, operation_id=content.content_digest(preview))
        for target, result in outcome.get("alumni_website", {}).items():
            key = f"website_{target}"
            attempt = result.get("attempt")
            if result.get("combined_receipt") and subject["drive"]["status"] == "verified":
                subject[key] = subject["drive"]
            elif not result.get("combined_receipt"):
                subject[key] = handoff_state(attempt, target, result["status"], result.get("reason"), reference)
            status = attempt["status"] if attempt else result["status"]
            review[key] = {"status": status, "evidence_ref": reference}
            for field in ("reason", "operation_id", "plan"):
                if field in result:
                    review[key][field] = result[field]
            if target == "slack" and status == "verified":
                review[key]["permalink"] = attempt["readback"]["reply_permalink"]
            step = {"ready": f"authorize_{key}", "reconcile_required": f"reconcile_{key}",
                    "retry_ready": f"retry_{key}", "retry_exhausted": "review_retry_limit"}.get(status)
            if step:
                action = {"step": step, "handoff": key, "publishing_ref": reference}
                if target == "drive" and status == "retry_ready":
                    action["remaining_files"] = attempt["remaining_files"]
                actions.append(action)

    def review_media_only(self, review, checkpoint, asset):
        media = checkpoint["subjects"][self.subject]["media"]
        require(asset is None or asset in media, "candidate is outside this dog-story record or its Research scope is held")
        actions = [action for action in review["next_actions"]
                   if action["step"] in MEDIA_ACTIONS and (asset is None or action.get("asset") == asset)]
        result = {key: review[key] for key in ("work_id", "mode", "scope", "revision", "archive_ref")}
        result["next_actions"] = actions
        if "photo_recovery" in review:
            result["photo_recovery"] = review["photo_recovery"]
        result["media"] = {}
        for key, item in media.items():
            if asset is None or key == asset:
                file = self.records["media"][f"{key}.file"]
                path = self.work.evidence_path(file).relative_to(self.work.root).as_posix()
                result["media"][key] = {**item, "file_ref": {**file, "path": path},
                                        "review_ref": self.records["media"][f"{key}.review"]}
        if self.research_reason:
            result["hold"] = self.research_reason
        elif pending := [platform for platform, item in self.current["items"].items() if item["stage"] != "approved"]:
            result["hold"] = f"Current copy approval is required for {', '.join(pending)} before media preparation."
        return result


def load_run(work, checkpoint):
    run = DogStoryRun(work, checkpoint["records"])
    rebuilt, review = run.project(checkpoint["revision"], checkpoint["updated_at"], schema_version=checkpoint["schema_version"])
    require(rebuilt == checkpoint and work.read(review["archive_ref"]) == checkpoint, "checkpoint differs from replayed evidence")
    if checkpoint["schema_version"] != SCHEMA_VERSION and run.intake["story"] == "alumni":
        # Verify the original snapshot above, then report next actions under the current route.
        archive = review["archive_ref"]
        _, review = run.project(checkpoint["revision"], checkpoint["updated_at"])
        review["archive_ref"] = archive
    return run, review


def saved_approval_context(work, checkpoint):
    archive = work.archive_reference(checkpoint)
    require(work.read(archive) == checkpoint, "checkpoint differs from its archive")
    records = checkpoint["records"]
    intake = work.read(records["dog_intake"])
    policy = work.read(records["dog_policy"])
    ledger = work.read(records["content"])
    subject = rules.check_intake(intake, policy, ledger)
    return archive, intake, ledger, subject, checkpoint["subjects"][subject]


def inspect_approved_copy(work, checkpoint, platform):
    archive, intake, ledger, subject, saved = saved_approval_context(work, checkpoint)
    approval_state = saved["platforms"].get(platform, {}).get("copy_approval", {})
    require(saved["research"]["status"] == "completed" and approval_state.get("status") == "approved",
            f"{platform} has no current approved caption in this story")
    item = content.replay(ledger).status()["subjects"][subject]["items"][platform]
    approved = item.get("approved_copy", {})
    require(item["stage"] == "approved" and approved.get("digest") == approval_state["scope_digest"],
            f"{platform} approved caption differs from the checkpoint")
    return {"work_id": checkpoint["work_id"], "scope": saved["scope"], "revision": checkpoint["revision"],
            "archive_ref": archive, "thread": intake["thread"], "platform": platform, "approved_copy": approved}


def recover_approved_media(work, checkpoint, asset, downloads=None, download_name=None):
    archive, intake, _, _, saved = saved_approval_context(work, checkpoint)
    approval_state = saved["media"].get(asset, {}).get("approval", {})
    require(saved["research"]["status"] == "completed" and approval_state.get("status") == "approved",
            f"{asset} has no current media approval in this story")
    refs = checkpoint["records"]["media"]
    reference = refs[f"{asset}.file"]
    review_ref = refs[f"{asset}.review"]
    record = work.read(review_ref)
    require(record["candidate"]["sha256"] == reference["sha256"]
            and approval(record["approval"], review_ref, content.content_digest(record["candidate"])) == approval_state
            and record["approval"]["candidate_digest"] == approval_state["scope_digest"],
            "approved media file or review differs from the checkpoint")
    result = {"work_id": checkpoint["work_id"], "thread": intake["thread"], "asset": asset,
              "archive_ref": archive, "approval": approval_state, "expected_file": reference}
    try:
        work.bytes(reference)
        path = work.evidence_path(reference)
        route = "work_record" if path == work.path(reference["path"]) else "retained_approval"
    except FileNotFoundError:
        require(downloads is not None, f"approved media is missing: {reference['path']}; check authorized Downloads")
        root = downloads.resolve(strict=True)
        name = download_name or Path(reference["path"]).name
        require(root.is_dir() and Path(name).name == name and name not in {"", ".", ".."},
                "use a specific filename in the authorized Downloads directory")
        source = root / name
        require(not source.is_symlink() and source.is_file(), f"approved media candidate unavailable in Downloads: {name}")
        work.retain(reference, recovered_bytes=source.read_bytes())
        path, route = work.retained_path(reference), "verified_download"
        result["download_name"] = name
    return {**result, "route": route, "file_ref": {**reference, "path": path.relative_to(work.root).as_posix()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="authorized local work directory for the intake event")
    parser.add_argument("manifest", nargs="?", help="work-relative JSON manifest to checkpoint")
    parser.add_argument("--expect-revision", type=int)
    parser.add_argument("--learning-queue", type=Path, help="review the saved run in this local incident queue")
    parser.add_argument("--learning-evidence", choices=("replay", "recorded"), default="replay")
    view = parser.add_mutually_exclusive_group()
    view.add_argument("--media-only", action="store_true", help="inspect only media work in the saved story")
    view.add_argument("--approved-copy", choices=content.PLATFORMS, help="retrieve one exact approved platform caption and receipt")
    view.add_argument("--recover-approved-media", metavar="ASSET", help="locate or restore one saved approved media file")
    parser.add_argument("--asset", help="limit --media-only to one candidate in the saved story")
    parser.add_argument("--downloads", type=Path, help="authorized Downloads directory to check for the approved media file")
    parser.add_argument("--download-name", help="specific alternate filename to check in Downloads")
    args = parser.parse_args()
    try:
        require(args.asset is None or args.media_only, "--asset requires --media-only")
        require(args.downloads is None or args.recover_approved_media, "--downloads requires --recover-approved-media")
        require(args.download_name is None or args.downloads is not None, "--download-name requires --downloads")
        scoped = args.media_only or args.approved_copy or args.recover_approved_media
        require(args.manifest is None or not scoped, "scoped inspection requires a saved checkpoint")
        work = WorkRecord(args.directory)
        previous = work.load()
        state = previous
        if args.manifest is None:
            require(previous is not None and args.expect_revision is None, "inspection requires an existing checkpoint")
            if args.approved_copy:
                review = inspect_approved_copy(work, previous, args.approved_copy)
            elif args.recover_approved_media:
                review = recover_approved_media(work, previous, args.recover_approved_media, args.downloads, args.download_name)
            else:
                run, review = load_run(work, previous)
                if args.media_only:
                    review = run.review_media_only(review, previous, args.asset)
        else:
            base = previous["revision"] if previous else 0
            manifest = json.loads(work.path(args.manifest).read_bytes())
            if previous and previous["records"] == manifest and args.expect_revision in {base, base - 1}:
                run, review = load_run(work, previous)
            else:
                require(args.expect_revision == base, f"expected current revision {base}")
                run = DogStoryRun(work, manifest)
                old = None
                if previous:
                    old, _ = load_run(work, previous)
                    run.check_successor(old)
                run.check_alumni_route(old)
                version = SCHEMA_VERSION if run.intake["story"] == "alumni" else (previous or {}).get("schema_version", "1.0")
                state, review = run.project(base + 1, datetime.now(timezone.utc).isoformat(), schema_version=version)
                run.retain_approvals(state)
                work.commit(previous, state)
        if args.learning_queue and not scoped:
            from workflow_learning import after_checkpoint
            after_checkpoint(work, state, run, review, args.learning_queue, args.learning_evidence)
        print(json.dumps(review, ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError) as exc:
        print(f"Dog story workflow rejected: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
