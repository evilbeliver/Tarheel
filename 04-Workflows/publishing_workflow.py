"""Validate an approved content package and replay offline publishing receipts."""

import argparse
from copy import deepcopy
from datetime import datetime, time
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from content_workflow import (
    DISCLOSURE_EFFECTIVE_AT, WorkflowError, content_digest, draft_checks, has_caption_disclosure, publisher_ready_links,
    replay, require, valid_receipt,
)
from image_workflow import build_request, evaluate
from workflow_state import WorkRecord


EASTERN = ZoneInfo("America/New_York")
MAX_ATTEMPTS = 3
VERIFIED = {"scheduled_verified", "published_verified"}
PLATFORM_EVENTS = {"schedule_intent", "mock_submit", "schedule_readback", "published_readback", "reconcile"}
VOLUNTEER_REVIEW = "volunteer_review_v1"
VOLUNTEER_REVIEW_LINKS = "volunteer_review_v2"
DRIVE_HOSTS = {"drive.google.com", "docs.google.com"}
WEBSITE_DESTINATIONS = {
    "adopted": "website_happy_tails",
    "alumni": "website_alum",
    "rainbow_bridge": "website_rainbow_bridge",
}
DOG_SLOTS = {
    "2": {time(15, 30), time(18, 30)},
    "3": {time(15, 30), time(18, 30)},
    "4": {time(18, 30)},
    "5": {time(18, 30)},
    "rainbow bridge": {time(18, 30)},
}


def aware(value):
    parsed = datetime.fromisoformat(value)
    require(parsed.utcoffset() is not None, "timestamp requires an explicit offset")
    return parsed


def eastern(value):
    local = aware(value)
    resolved = local.astimezone(EASTERN)
    require(local.isoformat() == resolved.isoformat(), "timestamp does not match the Eastern wall time and offset")
    return resolved


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def approved_media(workflow, subject, configs, base, *, references=None):
    work = WorkRecord(base)
    references = references or {}

    def media_path(path):
        return work.evidence_path(references[path]) if path in references else work.path(path)

    result = {}
    for name, config in configs.items():
        record = read_json(media_path(config["record"]))
        video = record["candidate"]["origin"] == "authentic_video"
        request = build_request(workflow, subject, "video" if video else "image")
        originals = {key: media_path(path) for key, path in config.get("originals", {}).items()}
        checked = evaluate(workflow, request, record, media_path(config["file"]), originals)
        require(checked["stage"] == ("video_approved" if video else "image_approved"),
                f"{name} has no current media approval")
        request = checked["request"]
        result[name] = {"kind": "video" if video else "image", "candidate_digest": checked["candidate_digest"],
                        "sha256": checked["candidate"]["sha256"], "origin": request["origin"],
                        "approved_at": checked["approval"]["at"], "platforms": request["platforms"],
                        "file_name": Path(config["file"]).name}
    return result


def website_destination(story, *, historical=False):
    if story == "alumni" and not historical:
        return None
    return WEBSITE_DESTINATIONS.get("adopted" if story == "foster_fail" else story)


def required_destinations(brief, scope):
    """Retain the historical standalone replay's status and prefix routing."""
    dog = brief["dog"]
    kinds = {"dog_records", website_destination(scope["story"], historical=True), WEBSITE_DESTINATIONS.get(dog["status"])}
    if dog["channel_prefix"] == "5":
        kinds.add(WEBSITE_DESTINATIONS["adopted"])
    kinds.discard(None)
    return kinds


def publishing_holds(brief, scope, platform):
    for finding in brief["findings"]:
        if finding.get("held_step") not in {"scheduling", "publishing", "release"}:
            continue
        target = finding["scope"]
        if target in ("facebook", "instagram") and target != platform:
            continue
        if isinstance(target, str) and len(target) == 10 and target[4:5] == "-" and target[7:8] == "-":
            if target != scope.get("date"):
                continue
        return True
    return False


def selection(request, platform, media, target):
    ids = request["assets"]
    require(isinstance(ids, list) and ids and len(ids) == len(set(ids)), "select distinct approved assets")
    require(set(ids) <= media.keys(), "the selected asset is missing or has no current approval")
    chosen = [media[name] for name in ids]
    require(all(platform in entry["platforms"] for entry in chosen), "media approval omits the target platform")
    permitted = target["formats"].get(request["format"], [])
    require([entry["kind"] for entry in chosen] in permitted,
            "selected media combination is not verified for this platform and format")
    return chosen


def slot_basis(brief, wanted, scheduled, workflow):
    if workflow == "weekly":
        return None
    prefix = brief["dog"]["channel_prefix"].casefold()
    moment = scheduled.time()
    regular = moment in DOG_SLOTS.get(prefix, set())
    if prefix in {"6", "alumni"}:
        regular = moment.hour >= 18
    if regular:
        return None
    exception = wanted.get("slot_exception", {})
    require(exception.get("evidence_id") and exception.get("at") == scheduled.isoformat(),
            "dog schedule needs a scoped Foundation slot exception")
    return exception["evidence_id"]


def approval_time(receipt, actors, digest, earliest, label):
    require(receipt.get("actor") in actors and receipt.get("decision") == "approved"
            and receipt.get("operation_digest") == digest, f"{label} needs explicit authorization for the exact operation")
    valid_receipt(receipt)
    at = aware(receipt["at"])
    require(at >= earliest, f"{label} authorization predates the required approval or evidence")
    return at


def scoped_receipt(evidence, digest, earliest):
    require(evidence.get("operation_digest") == digest and evidence.get("evidence_id"),
            "preflight evidence does not match this submission")
    checked_at = aware(evidence["checked_at"])
    require(checked_at >= earliest, "preflight predates current Research or scoped approvals")
    for key in ("scheduled_clear", "published_clear", "slot_clear", "privacy_clear", "destination_clear"):
        require(evidence.get(key) is True, f"{key} is not verified")
    return checked_at


def disclosure_plan(draft, target, origin, as_of):
    if as_of < DISCLOSURE_EFFECTIVE_AT and "disclosure_route" not in draft and "ai_generated_flag_supported" not in target:
        return None  # Preserve the operation digests of historical offline records.
    if origin == "generated" and draft["platform"] == "facebook":
        route = draft.get("disclosure_route", "caption")
        require(route in {"caption", "ai_flag"}, "unknown Facebook disclosure route")
        if route == "caption":
            require(has_caption_disclosure(draft["caption"]), "Facebook caption disclosure must be in the exact approved copy")
            return {"route": "caption"}
    support = target.get("ai_generated_flag_supported")
    require(type(support) is bool, "AI-generated flag control is unverified")
    if support:
        return {"route": "ai_flag", "is_ai_generated": origin == "generated"}
    require(origin == "authentic", "generated media requires a supported disclosure route")
    return {"route": "unavailable"}


def submission(workflow, subject, platform, wanted, config, media, as_of, brief, scope):
    status = workflow.status()["subjects"][subject]["items"][platform]
    require(status["stage"] == "approved", "current approved copy is required")
    copy = status["approved_copy"]
    draft = copy["draft"]
    target = config["platforms"][platform]
    require(wanted["brand_id"] == config["brand_id"] and wanted["account_id"] == target["account_id"],
            "submission targets the wrong brand or platform account")
    require(wanted["copy_digest"] == copy["digest"], "caption digest does not match the approved revision")
    require(not draft_checks(draft, brief), "current mandatory caption checks failed")
    require(brief["result"] != "blocked" and not publishing_holds(brief, scope, platform),
            "current Research blocks scheduling on this platform")
    if workflow.workflow == "dog_story":
        require(brief["dog"]["channel_prefix"] not in {"2a", "7"}, "the dog status blocks this publishing scope")
    scheduled = eastern(wanted["scheduled_at"])
    require(scheduled > as_of, "scheduled time must be in the future")
    if workflow.workflow == "weekly":
        require(scheduled.date().isoformat() == scope["date"] and scheduled.time() == time(9, 30),
                "weekly posts require 9:30 AM Eastern on the approved date")
    slot_exception = slot_basis(brief, wanted, scheduled, workflow.workflow)
    chosen = selection(wanted, platform, media, target)
    disclosure = wanted["disclosure"]
    require(disclosure in target["disclosures"]
            and disclosure == ("generated" if any(item["origin"] == "generated" for item in chosen) else "authentic"),
            "media disclosure or platform support is unverified")
    payload = {
        "work_id": workflow.work_id, "subject": subject, "scope": scope, "platform": platform,
        "brand_id": config["brand_id"], "account_id": target["account_id"], "format": wanted["format"],
        "scheduled_at": scheduled.isoformat(), "caption": draft["caption"], "copy_digest": copy["digest"],
        "media": chosen, "disclosure": disclosure, "slot_exception": slot_exception,
    }
    if workflow.workflow == "dog_story" and (draft.get("publisher_ready") is True
                                              or {"auto_publish", "owner_schedule_evidence_id"} & wanted.keys()):
        require(type(wanted.get("auto_publish")) is bool, "record the approved auto-publish setting")
        require(publisher_ready_links(draft["caption"]), "approve the platform-ready caption with plain URLs")
        payload["auto_publish"] = wanted["auto_publish"]
        if "owner_schedule_evidence_id" in wanted:
            require(wanted["owner_schedule_evidence_id"], "record the owner schedule decision evidence ID")
            payload["owner_schedule_evidence_id"] = wanted["owner_schedule_evidence_id"]
    if plan := disclosure_plan(draft, target, disclosure, as_of):
        payload["disclosure_plan"] = plan
    earliest = max([aware(brief["as_of"]), aware(copy["approval"]["at"])] +
                   [aware(entry["approved_at"]) for entry in chosen])
    return payload, earliest


def plan_operation(payload):
    return {"operation_id": content_digest(payload), "payload": payload,
            "stage": "blocked", "attempts": 0, "receipts": []}


def preflight(workflow, subject, record, base, *, platform_holds=None, media_references=None):
    require(record["mode"] == "offline_mock", "this runner accepts offline mock records only")
    as_of = aware(record["as_of"])
    status = workflow.status()["subjects"][subject]
    scope = status["scope"]
    brief = workflow.current_research(subject)
    require(brief is not None, "current Research is required")
    config = record["trusted_targets"]
    require(config["brand_id"], "verified brand is required")
    require(isinstance(config["schedule_actors"], list) and config["schedule_actors"]
            and set(config["schedule_actors"]) <= set(workflow.roles["human"]),
            "schedule authority must be a scoped subset of the authorized human roster")
    require(record["submissions"].keys() <= status["items"].keys(),
            "submission includes a platform outside the approved work scope")
    media = {}
    asset_errors = {}
    for name, asset in record["media"].items():
        try:
            media.update(approved_media(workflow, subject, {name: asset}, base, references=media_references))
        except (OSError, KeyError, TypeError, ValueError) as exc:
            asset_errors[name] = str(exc)
    operations = {}
    for platform, wanted in record["submissions"].items():
        operation = {"stage": "blocked", "attempts": 0, "receipts": []}
        try:
            if platform_holds and platform in platform_holds:
                raise WorkflowError(platform_holds[platform])
            payload, earliest = submission(workflow, subject, platform, wanted, config, media, as_of, brief, scope)
            operation = plan_operation(payload)
            digest = operation["operation_id"]
            checked = scoped_receipt(record["preflight"].get(platform, {}), digest, earliest)
            require(checked <= as_of, "preflight evidence is later than this record")
            at = approval_time(record["schedule_authorizations"].get(platform, {}), config["schedule_actors"],
                               digest, earliest, "schedule")
            require(at <= as_of and at < aware(payload["scheduled_at"]), "schedule authorization time is invalid")
            operation["stage"] = "ready"
        except (KeyError, TypeError, ValueError) as exc:
            operation["reason"] = str(exc)
        operations[platform] = operation
    for platform in status["items"].keys() - operations.keys():
        operations[platform] = {"stage": "blocked", "reason": "no scheduling request on this platform",
                                "attempts": 0, "receipts": []}
    return operations, media, asset_errors


def compare_readback(operation, event):
    observed = event["observed"]
    expected = operation["payload"]
    require(event.get("match_count") == 1, "readback must identify one exact match")
    comparable = ("platform", "brand_id", "account_id", "format", "caption", "disclosure")
    require(all(observed.get(key) == expected[key] for key in comparable),
            "readback differs from the approved platform payload")
    require(observed.get("media_sha256") == [entry["sha256"] for entry in expected["media"]],
            "readback media differs or is unverified")
    require(observed.get("planner_id"), "readback needs a planner ID")
    require(not operation.get("planner_id") or observed["planner_id"] == operation["planner_id"],
            "readback matches a different planner record")
    if event["kind"] == "schedule_readback":
        require(observed["status"] == "scheduled" and eastern(observed["scheduled_at"]) == eastern(expected["scheduled_at"]),
                "readback schedule time or state differs")
    else:
        require(observed["status"] == "published" and observed.get("post_id")
                and aware(observed["published_at"]) >= aware(expected["scheduled_at"]),
                "readback does not verify the publication")
    if "auto_publish" in expected and (event["kind"] == "schedule_readback" or "auto_publish" in observed):
        require(observed.get("auto_publish") is expected["auto_publish"],
                "planner auto-publish setting differs from the approved payload or is unverified")
    return observed


def https_link(value, hosts):
    if not isinstance(value, str) or not value or any(char.isspace() for char in value):
        return False
    try:
        parsed = urlsplit(value)
    except ValueError:
        return False
    return parsed.scheme == "https" and parsed.netloc in hosts and parsed.path.startswith("/")


def check_disclosure_readback(operation, observed, kind):
    plan = operation["payload"].get("disclosure_plan")
    if plan is None:
        return
    route = plan["route"]
    flag = observed.get("is_ai_generated")
    result = {"route": route, "status": "unverified"}
    if type(flag) is bool:
        result["is_ai_generated"] = flag
    if label := observed.get("platform_label"):
        result["platform_label"] = label
    if observed.get("disclosure_required") is True:
        result["disclosure_required"] = True
    if label or result.get("disclosure_required"):
        result["status"] = "review_required"
    elif route == "caption":
        result["status"] = "verified"  # The caption already matched the approved payload.
    elif type(flag) is bool and flag is not plan.get("is_ai_generated", False):
        result["status"] = "mismatch"
    elif kind == "published_readback" and route == "ai_flag":
        # Publication history may omit this flag. Carry forward independent planner evidence.
        prior = operation.get("disclosure_verification", {})
        if prior.get("status") == "verified":
            result = prior
    elif type(flag) is bool:
        result["status"] = "verified"
    operation["disclosure_verification"] = result
    require(result["status"] != "review_required", "platform label or required disclosure needs review")
    require(result["status"] != "mismatch", "AI-generated media flag differs from the approved disclosure")
    require(route != "ai_flag" or result["status"] == "verified", "AI-generated media flag readback is unverified")


def apply_platform(operation, event, *, preflight_at=None, protect_verified=False, report_verified_conflict=False):
    require(event.get("operation_id") == operation.get("operation_id") and operation.get("operation_id"),
            "receipt belongs to a different platform operation")
    require(event.get("evidence_id"), "mock receipt requires an evidence reference")
    stage, kind = operation["stage"], event["kind"]
    intent = operation.get("schedule_intent")
    if kind == "schedule_intent":
        require(stage in {"ready", "retry_ready"} and operation["attempts"] < MAX_ATTEMPTS,
                "schedule intent is blocked, already outstanding or verified, or exhausted")
        at = aware(event["at"])
        earliest = aware(preflight_at)
        if intent:
            earliest = aware(operation["receipts"][-1]["at"])
        require(earliest <= at < aware(operation["payload"]["scheduled_at"]),
                "schedule intent must follow preflight or reconciliation and precede the approved slot")
        operation.update(schedule_intent=deepcopy(event), attempts=operation["attempts"] + 1,
                         stage="submitted_unverified")
        operation.pop("submission_outcome", None)
        operation.pop("verification_issue", None)
        operation["receipts"].append(deepcopy(event))
        return
    if intent:
        require(event.get("intent_id") == intent["id"], "receipt must match the schedule intent")
        require(aware(event["at"]) >= aware(operation["receipts"][-1]["at"]),
                "schedule receipt predates the preceding evidence for this intent")
    if kind == "mock_submit":
        if intent:
            require(stage == "submitted_unverified" and "submission_outcome" not in operation,
                    "an outstanding schedule intent can record its submission outcome once")
        else:
            require(stage in {"ready", "retry_ready"} and operation["attempts"] < MAX_ATTEMPTS,
                    "submission is blocked, already recorded, or exhausted")
        require(event["outcome"] in {"accepted", "timeout", "failed"}, "invalid mock submission result")
        if event["outcome"] == "accepted":
            require(event.get("planner_id"), "accepted receipt requires a planner ID")
            operation["planner_id"] = event["planner_id"]
        if intent:
            operation["submission_outcome"] = event["outcome"]
        else:
            operation["attempts"] += 1
        operation["stage"] = "submitted_unverified"
    elif kind == "reconcile":
        require(stage == "submitted_unverified", "only an unresolved submission can be reconciled")
        require(event["outcome"] in {"missing", "failed", "ambiguous"}, "invalid reconciliation result")
        if event["outcome"] != "ambiguous":
            require(event.get("scheduled_checked") is True and event.get("published_checked") is True
                    and event.get("match_count") == 0 and event.get("slot_clear") is True,
                    "retry requires both record sets, no match, and a clear slot")
            operation["stage"] = "retry_ready" if operation["attempts"] < MAX_ATTEMPTS else "retry_exhausted"
            operation.pop("planner_id", None)
    else:
        require(stage in {"submitted_unverified", "scheduled_verified"},
                "readback requires a submitted operation and cannot replace a verified publication")
        preserve_verified = stage in VERIFIED and (report_verified_conflict or "auto_publish" in operation["payload"])
        try:
            observed = compare_readback(operation, event)
        except WorkflowError as exc:
            if preserve_verified:
                operation["readback_conflict"] = str(exc)
            elif protect_verified and stage in VERIFIED:
                raise
            else:
                operation["verification_issue"] = str(exc)
                if kind == "schedule_readback":
                    operation["stage"] = "submitted_unverified"
            operation["receipts"].append(deepcopy(event))
            return
        disclosure = operation.copy() if preserve_verified else operation
        try:
            check_disclosure_readback(disclosure, observed, kind)
        except WorkflowError as exc:
            if preserve_verified:
                operation["readback_conflict"] = str(exc)
            else:
                operation["verification_issue"] = str(exc)
            operation["receipts"].append(deepcopy(event))
            return
        if "disclosure_verification" in disclosure:
            operation["disclosure_verification"] = disclosure["disclosure_verification"]
        operation.pop("readback_conflict", None)
        operation.pop("verification_issue", None)
        operation["planner_id"] = observed["planner_id"]
        if "auto_publish" in operation["payload"] and "auto_publish" in observed:
            operation["verified_auto_publish"] = observed["auto_publish"]
        planner_url = observed.get("planner_url")
        if https_link(planner_url, {"app.metricool.com"}) and urlsplit(planner_url).path.startswith("/planner/"):
            operation["planner_url"] = planner_url
        if kind == "schedule_readback":
            operation["stage"] = "scheduled_verified"
            operation["planner_readback_verified"] = True
        else:
            operation["post_id"] = observed["post_id"]
            operation["published_at"] = observed["published_at"]
            operation["stage"] = "published_verified"
    operation["receipts"].append(deepcopy(event))


def thread_equal(left, right):
    return (left == right and isinstance(left, dict) and bool(left.get("channel_id"))
            and bool(left.get("parent_ts")))


def readback_coverage(operation):
    status = operation["stage"]
    return {"planner": "verified" if operation.get("planner_readback_verified") and status in VERIFIED else "unverified",
            "publication": "verified" if status == "published_verified" else "unverified",
            "media": "replay_digest_matched" if status in VERIFIED else "unverified"}


def platform_snapshot(operations):
    return {name: {"status": op["stage"], "operation_id": op.get("operation_id"),
                   "planner_id": op.get("planner_id"), "post_id": op.get("post_id"),
                   "scheduled_at": op.get("payload", {}).get("scheduled_at"),
                   "verification_issue": op.get("readback_conflict") or op.get("verification_issue"),
                   **({"disclosure_plan": op["payload"]["disclosure_plan"]} if "disclosure_plan" in op.get("payload", {}) else {}),
                   **({"disclosure_verification": op["disclosure_verification"]} if "disclosure_verification" in op else {})}
            for name, op in operations.items()}


def handoff_plan(workflow, subject, record, operations, media, requirements=None):
    if workflow.workflow == "weekly":
        return {"drive": "not_applicable", "slack": "not_applicable"}
    brief = workflow.current_research(subject)
    scope = workflow.status()["subjects"][subject]["scope"]
    trusted = record.get("trusted_handoff", {})
    proposed = record.get("handoff", {})
    review_format = proposed.get("review_format")
    require(review_format in {None, VOLUNTEER_REVIEW, VOLUNTEER_REVIEW_LINKS}, "unknown volunteer review format")
    required = required_destinations(brief, scope) if requirements is None else requirements["folders"].keys()
    folders = proposed.get("folders", {})
    if folders.keys() != required or any(not valid_drive_folder_id(value) or trusted.get("folders", {}).get(key) != value
                                          for key, value in folders.items()):
        return {"drive": "blocked", "slack": "blocked", "reason": "required Drive destinations are unverified"}
    if not thread_equal(proposed.get("thread"), trusted.get("thread")):
        return {"drive": "blocked", "slack": "blocked", "reason": "originating Slack parent is unverified"}
    if review_format == VOLUNTEER_REVIEW_LINKS and requirements is None:
        return {"drive": "blocked", "slack": "blocked", "reason": "the dog-story coordinator must verify the intake parent"}
    if requirements is not None:
        if not thread_equal(proposed["thread"], requirements["thread"]):
            return {"drive": "blocked", "slack": "blocked", "reason": "Slack target differs from the verified intake parent"}
        if folders != requirements["folders"] or any(not folder for folder in folders.values()) or len(set(folders.values())) != len(folders):
            return {"drive": "blocked", "slack": "blocked", "reason": "Drive targets differ from the verified story destinations"}
    actors = trusted.get("actors")
    if not isinstance(actors, list) or not actors or not set(actors) <= set(workflow.roles["human"]):
        return {"drive": "blocked", "slack": "blocked", "reason": "handoff reviewer roster is unverified"}
    if not any(op["stage"] in VERIFIED for op in operations.values()):
        return {"drive": "waiting", "slack": "waiting"}
    manifest = proposed.get("files", {})
    expected = {}
    verified = {name: op for name, op in operations.items() if op["stage"] in VERIFIED}
    for platform, operation in verified.items():
        expected[f"caption:{platform}"] = sha256(operation["payload"]["caption"].encode("utf-8")).hexdigest()
        for key, item in media.items():
            if item in operation["payload"]["media"]:
                expected[f"media:{key}"] = item["sha256"]
    review_fields = {}
    if review_format == VOLUNTEER_REVIEW_LINKS:
        scheduled_media = [f"media:{asset}" for platform in ("facebook", "instagram") if platform in verified
                           for asset in record["submissions"][platform]["assets"]]
        review_media = proposed.get("review_media", scheduled_media[0])
        if review_media not in scheduled_media:
            return {"drive": "blocked", "slack": "blocked",
                    "reason": "the Slack media link must identify an approved scheduled asset"}
        review_fields = {"review_format": review_format, "review_media": review_media,
                         "slack_host": requirements["slack_host"]}
    image_keys = {f"media:{name}" for name, entry in media.items() if entry["kind"] == "image"}
    if requirements is not None and len(folders) > 1 and not image_keys.intersection(expected):
        website_image = proposed.get("website_image")
        if not website_image or f"media:{website_image}" not in image_keys:
            return {"drive": "blocked", "slack": "blocked", "reason": "the website handoff requires an approved still image"}
        expected[f"media:{website_image}"] = media[website_image]["sha256"]
    if not expected.keys() <= manifest.keys() or any(manifest[key].get("sha256") != digest
                                                    or not manifest[key].get("name") for key, digest in expected.items()):
        return {"drive": "blocked", "slack": "blocked", "reason": "Drive file manifest differs from verified work"}
    files = {key: manifest[key] for key in expected}
    platforms = platform_snapshot(operations)
    record_content = platforms
    if review_format == VOLUNTEER_REVIEW_LINKS:
        planner_links = [op.get("planner_url") for op in verified.values()]
        if not all(planner_links) or len(set(planner_links)) != len(planner_links):
            return {"drive": "blocked", "slack": "blocked",
                    "reason": "verify a distinct planner link for each scheduled platform in the Drive story record"}
        record_content = {"work_id": workflow.work_id, "subject": subject, "story": requirements["story"],
                          "platforms": deepcopy(platforms)}
        for name, op in verified.items():
            record_content["platforms"][name].update(caption=op["payload"]["caption"], planner_url=op["planner_url"])
        review_fields["record_content"] = record_content
    record_digest = content_digest(record_content)
    if not proposed.get("record_name"):
        return {"drive": "blocked", "slack": "blocked", "reason": "Drive record name has not been verified"}
    files["record"] = {"name": f"{proposed['record_name']}-{record_digest[:12]}.json", "sha256": record_digest}
    names = [file["name"] for file in files.values()]
    if len(names) != len(set(names)):
        return {"drive": "blocked", "slack": "blocked", "reason": "Drive record has duplicate file names"}
    placements = {role: sorted(files if role == "dog_records" else
                               (key for key in files if key.startswith("caption:") or key in image_keys))
                  for role in folders}
    plan = {"folders": folders, "files": files, "placements": placements,
            "thread": proposed["thread"], "platforms": platforms,
            "work_id": workflow.work_id, "subject": subject, **review_fields}
    if requirements is not None:
        plan["story"] = requirements["story"]
        plan["media"] = {key: media[key.removeprefix("media:")]["kind"] for key in expected if key.startswith("media:")}
    if review_format == VOLUNTEER_REVIEW:
        plan["review_captions"] = {platform: op["payload"]["caption"] for platform, op in operations.items()
                                   if op["stage"] in VERIFIED}
        if requirements is not None:
            plan["slack_host"] = requirements["slack_host"]
    return {"drive": "ready", "slack": "waiting", "operation_id": content_digest(plan), "plan": deepcopy(plan)}


def authorize_handoff_readback(event, actors, digest, earliest, label):
    authorized = approval_time(event.get("authorization", {}), actors, digest, earliest, label)
    require(aware(event["verified_at"]) >= authorized, f"{label} readback predates its authorization")


def drive_files(plan):
    return {(folder, plan["files"][key]["name"]): plan["files"][key]["sha256"]
            for role, folder in plan["folders"].items() for key in plan["placements"][role]}


def valid_drive_folder_id(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]+", value) is not None


def observed_drive_files(observed):
    actual = {(item["folder_id"], item["name"]): item for item in observed}
    require(len(actual) == len(observed) and all(item.get("file_id") and item.get("link")
                                                and item.get("recipient_access_verified") is True for item in observed),
            "Drive file, link or recipient access differs from the approved handoff")
    return actual


def review_drive_files(plan, actual):
    folder = plan["folders"]["dog_records"]
    return [actual[folder, plan["files"][key]["name"]] for key in ("record", plan["review_media"])]


def drive_export_text_matches(expected, exported):
    """Allow export transport formatting while preserving every saved line."""
    wanted = expected.decode("utf-8").replace("\r\n", "\n").split("\n")
    observed = iter(exported.decode("utf-8-sig").replace("\r\n", "\n").split("\n"))
    for line in wanted:
        actual = next(observed, None)
        while line and actual == "":
            actual = next(observed, None)
        if actual != line:
            return False
    return all(line == "" for line in observed)


def verify_document_text(file_id, revision, expected, read_docs, read_drive, wait, *, max_delay=30):
    """Verify an existing document through bounded, read-only provider callbacks.

    A callback returns a status, known file ID and revision, and raw text bytes.
    Status 429 may include retry_after_seconds. The caller persists this result
    next to the saved create/write receipt and handles missing verification.
    """
    require(file_id and revision and isinstance(expected, bytes), "document readback needs a saved file, revision and expected text")
    result = {"file_id": file_id, "revision": revision, "verified": False, "attempts": [],
              "expected_sha256": sha256(expected).hexdigest()}

    skip_docs_retry = False
    for method, reader in (("docs", read_docs), ("docs_retry", read_docs), ("drive_export", read_drive)):
        if method == "docs_retry" and skip_docs_retry:
            continue
        observed = reader(file_id)
        status = observed["status"]
        result["attempts"].append({"method": method, "status": status})
        if status == 200:
            if observed.get("file_id") != file_id or observed.get("revision") != revision:
                return {**result, "reason": "document identity or revision differs"}
            text = observed["text"]
            try:
                if method == "drive_export":
                    matches = drive_export_text_matches(expected, text)
                else:
                    matches = text in (expected, expected + b"\n")
            except UnicodeError:
                matches = False
            return {**result, "verified": matches, "observed_sha256": sha256(text).hexdigest(),
                    "method": method, **({} if matches else {"reason": "document text differs"})}
        if status != 429:
            break
        if method == "docs":
            delay = observed.get("retry_after_seconds", 0)
            if type(delay) in (int, float) and 0 <= delay <= max_delay:
                wait(delay)
            else:
                # Respect a long Retry-After by skipping the immediate Docs retry.
                skip_docs_retry = True
    return {**result, "reason": "existing document could not be verified"}



def drive_readback(handoff, event, actors, earliest):
    require(handoff["drive"] == "ready" and event.get("operation_id") == handoff["operation_id"],
            "Drive readback has no eligible matching handoff")
    require(event.get("evidence_id"), "Drive readback requires evidence")
    authorize_handoff_readback(event, actors, handoff["operation_id"], earliest, "Drive handoff")
    actual = observed_drive_files(event["files"])
    require({key: item["sha256"] for key, item in actual.items()} == drive_files(handoff["plan"]),
            "Drive folder, file or digest differs from the approved handoff")
    plan = handoff["plan"]
    links_only = plan.get("review_format") == VOLUNTEER_REVIEW_LINKS
    if "review_captions" in plan or links_only:
        require(all(https_link(item["link"], DRIVE_HOSTS) for item in actual.values()),
                "volunteer review needs verified Google Drive links for the approved files")
    if links_only:
        story, media = review_drive_files(plan, actual)
        require(story["file_id"] != media["file_id"] and story["link"] != media["link"]
                and all(not re.search(r"[()\[\]<>\\]", item["link"]) for item in (story, media)),
                "Slack needs two distinct verified Google Drive file links usable in Markdown")
    verification = event.get("document_verification")
    if verification is not None:
        record = plan["files"]["record"]
        document = actual[plan["folders"]["dog_records"], record["name"]]
        require(verification.get("verified") is True and verification.get("file_id") == document["file_id"]
                and verification.get("revision") == document.get("revision") and verification.get("revision")
                and verification.get("expected_sha256") == record["sha256"]
                and re.fullmatch(r"[0-9a-f]{64}", verification.get("observed_sha256") or ""),
                "Drive story document needs verified text for the exact saved file revision")
    handoff.update(drive="verified", slack="ready", drive_receipt=deepcopy(event))


def slack_preview(handoff, operations=None):
    receipt = handoff["drive_receipt"]
    plan = handoff["plan"]
    platforms = plan["platforms"]
    all_verified = all(op["status"] in VERIFIED and not op.get("verification_issue") for op in platforms.values())
    status = "PARTIAL"
    if all_verified:
        status = "PUBLISHED & VERIFIED" if all(op["status"] == "published_verified"
                                               for op in platforms.values()) else "SCHEDULED & VERIFIED"
    if plan.get("review_format") == VOLUNTEER_REVIEW_LINKS:
        story, media = review_drive_files(plan, observed_drive_files(receipt["files"]))
        text = two_link_message(story["link"], media["link"])
        thread = plan["thread"]
        return {"status": status, "review_format": VOLUNTEER_REVIEW_LINKS, "thread": thread,
                "drive_operation_id": handoff["operation_id"], "text": text,
                "send_args": {"channel_id": thread["channel_id"], "thread_ts": thread["parent_ts"],
                              "reply_broadcast": False, "unfurl_app_links": False, "message": text}}
    preview = {"status": status, "thread": plan["thread"],
               "platforms": platforms, "drive_links": [item["link"] for item in receipt["files"]]}
    if "story" in handoff["plan"]:
        preview.update(story=handoff["plan"]["story"], approved_media=handoff["plan"]["media"])
    if "review_captions" in plan:
        captions = plan["review_captions"]
        planner_urls = {platform: (operations or {}).get(platform, {}).get("planner_url") for platform in captions}
        if not all(planner_urls.values()) or len(set(planner_urls.values())) != len(planner_urls):
            return None
        actual = observed_drive_files(receipt["files"])
        folder = plan["folders"]["dog_records"]
        drive_links = {key: actual[folder, plan["files"][key]["name"]]["link"]
                       for key in plan["placements"]["dog_records"]}
        sections = [status]
        if "story" in plan:
            story = plan["story"]
            sections.insert(0, f"{', '.join(story['dogs'])} — {story['type'].replace('_', ' ').title()}")
        sections.append("Google Drive review files\n" + "\n".join(
            f"{plan['files'][key]['name']}: {link}" for key, link in drive_links.items()))
        for platform in ("facebook", "instagram"):
            label = platform.title()
            if platform not in captions:
                if platform in platforms:
                    sections.append(f"{label}: {platforms[platform]['status']}")
                continue
            slot = eastern(platforms[platform]["scheduled_at"])
            scheduled = f"{slot:%A, %B} {slot.day}, {slot.year} at {slot:%I:%M %p}".replace(" at 0", " at ")
            sections.append(f"{label} — scheduled {scheduled} Eastern\nPlanner: {planner_urls[platform]}\n\n{captions[platform]}")
        preview.update(drive_review_files=drive_links, planner_links=planner_urls, text="\n\n".join(sections))
    return preview


def two_link_message(captions, image):
    return (f"[Approved Facebook and Instagram captions]({captions})\n"
            f"[Approved image, collage, or clip]({image})")


def slack_readback_text(event):
    text = event.get("observed_text")
    if not isinstance(text, str):
        return text
    if event.get("provider_attribution") == "chatgpt_connector":
        text = text.removesuffix("\n*Sent using* <@U0CBKBSUHAL|ChatGPT>").removesuffix(
            " *Sent using* <@U0CBKBSUHAL>")
    return re.sub(r"(?m)^<(https://[^|<>\s]+)\|([^<>\n]+)>$", r"[\2](\1)", text)


def verify_review_reply(event, preview, plan):
    text = slack_readback_text(event) if preview.get("review_format") == VOLUNTEER_REVIEW_LINKS else event.get("observed_text")
    require(type(event.get("match_count")) is int and event["match_count"] == 1 and text == preview["text"],
            "Slack readback must show one exact volunteer review reply")
    if preview.get("review_format") == VOLUNTEER_REVIEW_LINKS:
        require(event.get("reply_broadcast", False) is False, "Slack review reply was broadcast to the channel")
    reply_id = event["reply_id"]
    require(isinstance(reply_id, str) and re.fullmatch(r"[0-9]+\.[0-9]+", reply_id)
            and reply_id != preview["thread"]["parent_ts"], "Slack review needs the actual reply timestamp")
    require(slack_message_link(event.get("reply_permalink"), preview["thread"]["channel_id"], reply_id, plan.get("slack_host")),
            "Slack reply permalink must identify the verified reply in the originating channel")


def slack_message_link(permalink, channel, timestamp, host):
    return (isinstance(timestamp, str) and re.fullmatch(r"[0-9]+\.[0-9]+", timestamp)
            and https_link(permalink, {"app.slack.com", host})
            and urlsplit(permalink).path == f"/archives/{channel}/p{timestamp.replace('.', '')}")


class HandoffAttempts:
    """Replay separately authorized, bounded mock Drive and Slack attempts."""

    def __init__(self):
        self.operations = {}
        self.active = {}

    def intent(self, target, event, candidate, actors, digest, earliest, partial):
        require(event.get("operation_id") == digest and event.get("evidence_id"), "handoff intent needs the exact operation and evidence")
        require(target not in self.active, "an existing handoff attempt must be reconciled")
        auth = event.get("authorization", {})
        authorized = approval_time(auth, actors, digest, earliest, f"{target} handoff")
        require(aware(event["at"]) >= authorized, "handoff intent predates authorization")
        require(not partial or auth.get("allow_partial") is True, "partial handoff requires explicit authorization")
        operation = self.operations.setdefault((target, digest), {"status": "ready", "attempts": 0})
        require(operation["status"] in {"ready", "retry_ready"} and operation["attempts"] < MAX_ATTEMPTS,
                "handoff is already recorded or exhausted")
        if target == "drive" and operation["status"] == "retry_ready":
            require(event.get("remaining_files") == operation["remaining_files"], "Drive retry must name only the missing files")
        operation.update(status="reconcile_required", attempts=operation["attempts"] + 1, intent=deepcopy(event),
                         candidate=deepcopy(candidate))
        self.active[target] = operation

    def pending(self, target, event, digest, at_field):
        operation = self.active.get(target)
        require(operation and operation["intent"]["operation_id"] == digest and event.get("evidence_id"),
                "handoff receipt requires an outstanding matching intent")
        require(aware(event[at_field]) >= aware(operation["intent"]["at"]), "handoff evidence predates intent")
        return operation

    def reconcile(self, target, event):
        operation = self.pending(target, event, event["operation_id"], "at")
        outcome = event["outcome"]
        require(outcome in {"ambiguous", "missing", "partial"}, "unknown handoff reconciliation outcome")
        plan = operation["candidate"]["plan"]
        if target == "slack":
            if "channel_id" in plan:
                require(event.get("channel_id") == plan["channel_id"] and event.get("thread_ts") is None,
                        "Slack reconciliation must cover the approved website channel")
            else:
                require(thread_equal(event.get("thread"), plan["thread"]), "Slack reconciliation must cover the original parent")
        else:
            require(event.get("folders") == plan["folders"], "Drive reconciliation must cover the approved folders")
        if outcome != "ambiguous":
            require(not event.get("existing_unverified"), "reconcile known existing files before retrying their upload")
            require(event.get("destination_checked") is True and type(event.get("match_count")) is int,
                    "handoff retry requires verified absence in the exact destination")
            if target == "drive":
                files = drive_files(plan)
                actual = observed_drive_files(event.get("files", []))
                require(actual.keys() < files.keys() and all(item["sha256"] == files[key] for key, item in actual.items())
                        and event["match_count"] == len(actual) and bool(actual) == (outcome == "partial"),
                        "Drive reconciliation must identify the exact existing files and missing placements")
                previous = observed_drive_files(operation.get("verified_files", []))
                require(all(actual.get(key) == item for key, item in previous.items()),
                        "Drive reconciliation must preserve previously verified files")
                operation["verified_files"] = list(actual.values())
                operation["remaining_files"] = [{"folder_id": folder, "name": name, "sha256": files[folder, name]}
                                                for folder, name in sorted(files.keys() - actual.keys())]
            else:
                require(outcome == "missing" and event["match_count"] == 0, "Slack retry requires no matching reply")
            operation["status"] = "retry_ready" if operation["attempts"] < MAX_ATTEMPTS else "retry_exhausted"
            del self.active[target]
        operation["reconciliation"] = deepcopy(event)

    def verified(self, target, event, digest):
        operation = self.pending(target, event, digest, "verified_at")
        require(event.get("authorization") == operation["intent"]["authorization"], "readback authorization differs from the intent")
        if target == "drive" and operation.get("verified_files"):
            actual = observed_drive_files(event["files"])
            previous = observed_drive_files(operation["verified_files"])
            require(all(actual.get(key) == item for key, item in previous.items()),
                    "Drive readback must preserve previously verified files")
        return operation

    def finish(self, target, event):
        self.active.pop(target).update(status="verified", readback=deepcopy(event))

    def for_operation(self, target, digest):
        operation = self.active.get(target) or self.operations.get((target, digest))
        if operation:
            return {key: value for key, value in operation.items() if key != "candidate"}


def replay_mock(workflow, subject, record, base, *, platform_holds=None, handoff_requirements=None,
                protect_readbacks_from=None, media_references=None):
    operations, media, asset_errors = preflight(workflow, subject, record, base, platform_holds=platform_holds,
                                               media_references=media_references)
    seen = {}
    handoff = None
    previous_handoffs = []
    attempts = HandoffAttempts() if handoff_requirements is not None else None

    def current_plan():
        return handoff_plan(workflow, subject, record, operations, media, handoff_requirements)

    def handoff_is_current(candidate):
        if candidate["plan"].get("review_format") == VOLUNTEER_REVIEW_LINKS:
            return candidate["operation_id"] == current_plan().get("operation_id")
        return candidate["plan"]["platforms"] == platform_snapshot(operations)

    for index, event in enumerate(record["events"]):
        key, digest = event["id"], content_digest(event)
        require(key, "receipt event ID is required")
        if key in seen:
            require(seen[key] == digest, "receipt ID was reused with changed evidence")
            continue
        seen[key] = digest
        kind = event["kind"]
        if kind in PLATFORM_EVENTS:
            apply_platform(operations[event["platform"]], event, preflight_at=record["as_of"],
                           protect_verified=attempts is not None,
                           report_verified_conflict=protect_readbacks_from is not None and index >= protect_readbacks_from)
        elif attempts is not None and kind in {"drive_intent", "slack_intent"}:
            target = kind.split("_")[0]
            actors = record["trusted_handoff"]["actors"]
            if target == "drive":
                candidate = current_plan()
                require(candidate["drive"] == "ready", "Drive intent requires a verified schedule and matching destinations")
                digest, earliest = candidate["operation_id"], aware(record["as_of"])
                partial = any(item["status"] not in VERIFIED or item.get("verification_issue") for item in candidate["plan"]["platforms"].values())
            else:
                require(handoff and handoff["slack"] == "ready" and handoff_is_current(handoff),
                        "Slack intent requires current verified Drive evidence")
                preview = slack_preview(handoff, operations)
                require(preview is not None, "Slack intent requires verified planner links for the review reply")
                candidate = {**handoff, "authorized_preview": preview}
                digest, earliest = content_digest(preview), aware(handoff["drive_receipt"]["verified_at"])
                partial = preview["status"] == "PARTIAL"
            attempts.intent(target, event, candidate, actors, digest, earliest, partial)
        elif attempts is not None and kind in {"drive_reconcile", "slack_reconcile"}:
            attempts.reconcile(kind.split("_")[0], event)
        elif kind == "drive_readback":
            if attempts is not None:
                pending = attempts.verified("drive", event, event["operation_id"])
                next_handoff = deepcopy(pending["candidate"])
            else:
                next_handoff = current_plan()
            require(handoff is None or next_handoff.get("operation_id") != handoff["operation_id"],
                    "Drive handoff is already verified")
            drive_readback(next_handoff, event, record["trusted_handoff"]["actors"], aware(record["as_of"]))
            if handoff:
                previous_handoffs.append(handoff)
            handoff = next_handoff
            if attempts is not None:
                attempts.finish("drive", event)
        elif kind == "slack_readback":
            if attempts is not None:
                pending = attempts.verified("slack", event, event["message_digest"])
                candidate = next((item for item in [handoff, *previous_handoffs]
                                  if item and item["operation_id"] == pending["candidate"]["operation_id"]), None)
            else:
                candidate = handoff
            require(candidate and candidate["slack"] == "ready" and event.get("evidence_id") and event.get("reply_id"),
                    "Slack readback needs verified Drive evidence and a reply ID")
            require(attempts is not None or candidate["plan"]["platforms"] == platform_snapshot(operations),
                    "published results changed since this Drive handoff")
            preview = pending["candidate"]["authorized_preview"] if attempts is not None else slack_preview(candidate, operations)
            require(preview is not None and thread_equal(event.get("thread"), preview["thread"])
                    and event.get("message_digest") == content_digest(preview),
                    "Slack reply differs from the verified preview or originating parent")
            if "text" in preview:
                verify_review_reply(event, preview, candidate["plan"])
            authorize_handoff_readback(event, record["trusted_handoff"]["actors"], event["message_digest"],
                                       aware(candidate["drive_receipt"]["verified_at"]), "Slack handoff")
            candidate.update(slack="verified", slack_receipt=deepcopy(event))
            candidate["verified_slack_preview"] = preview
            if attempts is not None:
                attempts.finish("slack", event)
        else:
            require(False, "unknown offline receipt event")
    if handoff is None:
        handoff = current_plan()
    if handoff["drive"] == "verified":
        pending = attempts.active.get("slack") if attempts is not None else None
        if pending and pending["candidate"]["operation_id"] == handoff["operation_id"]:
            preview = pending["candidate"]["authorized_preview"]
        else:
            preview = handoff.get("verified_slack_preview") or slack_preview(handoff, operations)
        if preview is not None:
            handoff["slack_preview"] = preview
        elif handoff["slack"] == "ready":
            handoff["slack"] = "waiting"
            missing = [platform.title() for platform in handoff["plan"]["review_captions"]
                       if not operations[platform].get("planner_url")]
            handoff["slack_reason"] = (f"Verify the {' and '.join(missing)} planner link for the Slack reply." if missing
                                       else "Verify distinct Facebook and Instagram planner links for the Slack reply.")
        handoff["refresh_required"] = not handoff_is_current(handoff)
    if attempts is not None:
        planned = current_plan() if handoff.get("refresh_required") else handoff
        if handoff.get("refresh_required"):
            handoff["next_drive"] = planned
        handoff["attempts"] = {
            "drive": attempts.for_operation("drive", planned.get("operation_id")),
            "slack": attempts.for_operation("slack", content_digest(handoff["slack_preview"]) if "slack_preview" in handoff else None),
        }
    return {"mode": "offline_mock", "platforms": operations, "asset_errors": asset_errors,
            "handoff": handoff, "previous_handoffs": previous_handoffs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("content_record", type=Path)
    parser.add_argument("subject")
    parser.add_argument("publishing_record", type=Path)
    args = parser.parse_args()
    try:
        record = read_json(args.publishing_record)
        workflow = replay(read_json(args.content_record))
        result = replay_mock(workflow, args.subject, record, args.publishing_record.parent)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (AttributeError, OSError, KeyError, IndexError, TypeError, ValueError) as exc:
        print(f"Publishing replay rejected: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
