"""Validate an approved content package and replay offline publishing receipts."""

import argparse
from copy import deepcopy
from datetime import datetime, time
from hashlib import sha256
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

from content_workflow import (
    WorkflowError, content_digest, draft_checks, replay, require, valid_receipt,
)
from image_workflow import build_request, evaluate


EASTERN = ZoneInfo("America/New_York")
MAX_ATTEMPTS = 3
VERIFIED = {"scheduled_verified", "published_verified"}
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


def approved_media(workflow, subject, configs, base):
    result = {}
    for name, config in configs.items():
        record = read_json(base / config["record"])
        video = record["candidate"]["origin"] == "authentic_video"
        request = build_request(workflow, subject, "video" if video else "image")
        originals = {key: base / path for key, path in config.get("originals", {}).items()}
        checked = evaluate(workflow, request, record, base / config["file"], originals)
        require(checked["stage"] == ("video_approved" if video else "image_approved"),
                f"{name} has no current media approval")
        result[name] = {"kind": "video" if video else "image", "candidate_digest": checked["candidate_digest"],
                        "sha256": checked["candidate"]["sha256"], "origin": request["origin"],
                        "approved_at": checked["approval"]["at"], "platforms": request["platforms"],
                        "file_name": Path(config["file"]).name}
    return result


def required_destinations(brief, scope):
    dog = brief["dog"]
    story = scope["story"]
    kinds = {"dog_records"}
    for value in (dog["status"], story):
        if value in WEBSITE_DESTINATIONS:
            kinds.add(WEBSITE_DESTINATIONS[value])
    if dog["channel_prefix"] == "5" or story == "foster_fail":
        kinds.add("website_happy_tails")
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
    earliest = max([aware(brief["as_of"]), aware(copy["approval"]["at"])] +
                   [aware(entry["approved_at"]) for entry in chosen])
    return payload, earliest


def plan_operation(payload):
    return {"operation_id": content_digest(payload), "payload": payload,
            "stage": "blocked", "attempts": 0, "receipts": []}


def preflight(workflow, subject, record, base):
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
            media.update(approved_media(workflow, subject, {name: asset}, base))
        except (OSError, KeyError, TypeError, ValueError) as exc:
            asset_errors[name] = str(exc)
    operations = {}
    for platform, wanted in record["submissions"].items():
        operation = {"stage": "blocked", "attempts": 0, "receipts": []}
        try:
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
    return observed


def apply_platform(operation, event):
    require(event.get("operation_id") == operation.get("operation_id") and operation.get("operation_id"),
            "receipt belongs to a different platform operation")
    require(event.get("evidence_id"), "mock receipt requires an evidence reference")
    stage, kind = operation["stage"], event["kind"]
    if kind == "mock_submit":
        require(stage in {"ready", "retry_ready"} and operation["attempts"] < MAX_ATTEMPTS,
                "submission is blocked, already recorded, or exhausted")
        require(event["outcome"] in {"accepted", "timeout", "failed"}, "invalid mock submission result")
        if event["outcome"] == "accepted":
            require(event.get("planner_id"), "accepted receipt requires a planner ID")
            operation["planner_id"] = event["planner_id"]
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
        try:
            observed = compare_readback(operation, event)
        except WorkflowError as exc:
            operation["verification_issue"] = str(exc)
            if kind == "schedule_readback":
                operation["stage"] = "submitted_unverified"
            operation["receipts"].append(deepcopy(event))
            return
        operation.pop("verification_issue", None)
        operation["planner_id"] = observed["planner_id"]
        if kind == "schedule_readback":
            operation["stage"] = "scheduled_verified"
        else:
            operation["post_id"] = observed["post_id"]
            operation["stage"] = "published_verified"
    operation["receipts"].append(deepcopy(event))


def thread_equal(left, right):
    return (left == right and isinstance(left, dict) and bool(left.get("channel_id"))
            and bool(left.get("parent_ts")))


def platform_snapshot(operations):
    return {name: {"status": op["stage"], "operation_id": op.get("operation_id"),
                   "planner_id": op.get("planner_id"), "post_id": op.get("post_id"),
                   "scheduled_at": op.get("payload", {}).get("scheduled_at"),
                   "verification_issue": op.get("verification_issue")}
            for name, op in operations.items()}


def handoff_plan(workflow, subject, record, operations, media):
    if workflow.workflow == "weekly":
        return {"drive": "not_applicable", "slack": "not_applicable"}
    brief = workflow.current_research(subject)
    scope = workflow.status()["subjects"][subject]["scope"]
    trusted = record.get("trusted_handoff", {})
    proposed = record.get("handoff", {})
    required = required_destinations(brief, scope)
    folders = proposed.get("folders", {})
    if folders.keys() != required or any(not value or trusted.get("folders", {}).get(key) != value
                                          for key, value in folders.items()):
        return {"drive": "blocked", "slack": "blocked", "reason": "required Drive destinations are unverified"}
    if not thread_equal(proposed.get("thread"), trusted.get("thread")):
        return {"drive": "blocked", "slack": "blocked", "reason": "originating Slack parent is unverified"}
    actors = trusted.get("actors")
    if not isinstance(actors, list) or not actors or not set(actors) <= set(workflow.roles["human"]):
        return {"drive": "blocked", "slack": "blocked", "reason": "handoff reviewer roster is unverified"}
    if not any(op["stage"] in VERIFIED for op in operations.values()):
        return {"drive": "waiting", "slack": "waiting"}
    manifest = proposed.get("files", {})
    expected = {}
    for platform, operation in operations.items():
        if operation["stage"] in VERIFIED:
            expected[f"caption:{platform}"] = sha256(operation["payload"]["caption"].encode("utf-8")).hexdigest()
            for key, item in media.items():
                if item in operation["payload"]["media"]:
                    expected[f"media:{key}"] = item["sha256"]
    if not expected.keys() <= manifest.keys() or any(manifest[key].get("sha256") != digest
                                                    or not manifest[key].get("name") for key, digest in expected.items()):
        return {"drive": "blocked", "slack": "blocked", "reason": "Drive file manifest differs from verified work"}
    files = {key: manifest[key] for key in expected}
    platforms = platform_snapshot(operations)
    record_digest = content_digest(platforms)
    if not proposed.get("record_name"):
        return {"drive": "blocked", "slack": "blocked", "reason": "Drive record name has not been verified"}
    files["record"] = {"name": f"{proposed['record_name']}-{record_digest[:12]}.json", "sha256": record_digest}
    names = [file["name"] for file in files.values()]
    if len(names) != len(set(names)):
        return {"drive": "blocked", "slack": "blocked", "reason": "Drive record has duplicate file names"}
    image_keys = {f"media:{name}" for name, entry in media.items() if entry["kind"] == "image"}
    placements = {role: sorted(files if role == "dog_records" else
                               (key for key in files if key.startswith("caption:") or key in image_keys))
                  for role in folders}
    plan = {"folders": folders, "files": files, "placements": placements,
            "thread": proposed["thread"], "platforms": platforms,
            "work_id": workflow.work_id, "subject": subject}
    return {"drive": "ready", "slack": "waiting", "operation_id": content_digest(plan), "plan": deepcopy(plan)}


def authorize_handoff_readback(event, actors, digest, earliest, label):
    authorized = approval_time(event.get("authorization", {}), actors, digest, earliest, label)
    require(aware(event["verified_at"]) >= authorized, f"{label} readback predates its authorization")


def drive_readback(handoff, event, actors, earliest):
    require(handoff["drive"] == "ready" and event.get("operation_id") == handoff["operation_id"],
            "Drive readback has no eligible matching handoff")
    require(event.get("evidence_id"), "Drive readback requires evidence")
    authorize_handoff_readback(event, actors, handoff["operation_id"], earliest, "Drive handoff")
    plan = handoff["plan"]
    observed = event["files"]
    expected = {(folder, plan["files"][key]["name"]): plan["files"][key]["sha256"]
                for role, folder in plan["folders"].items() for key in plan["placements"][role]}
    actual = {(item["folder_id"], item["name"]): item["sha256"] for item in observed}
    require(len(actual) == len(observed) and actual == expected and all(
        item.get("file_id") and item.get("link") and item.get("recipient_access_verified") is True for item in observed
    ), "Drive folder, file, link or recipient access differs from the approved handoff")
    handoff.update(drive="verified", slack="ready", drive_receipt=deepcopy(event))


def slack_preview(handoff):
    receipt = handoff["drive_receipt"]
    platforms = handoff["plan"]["platforms"]
    all_verified = all(op["status"] in VERIFIED and not op.get("verification_issue") for op in platforms.values())
    status = "PARTIAL"
    if all_verified:
        status = "PUBLISHED & VERIFIED" if all(op["status"] == "published_verified"
                                               for op in platforms.values()) else "SCHEDULED & VERIFIED"
    return {"status": status, "thread": handoff["plan"]["thread"],
            "platforms": platforms,
            "drive_links": [item["link"] for item in receipt["files"]]}


def replay_mock(workflow, subject, record, base):
    operations, media, asset_errors = preflight(workflow, subject, record, base)
    seen = {}
    handoff = None
    previous_handoffs = []
    for event in record["events"]:
        key, digest = event["id"], content_digest(event)
        require(key, "receipt event ID is required")
        if key in seen:
            require(seen[key] == digest, "receipt ID was reused with changed evidence")
            continue
        seen[key] = digest
        kind = event["kind"]
        if kind in {"mock_submit", "schedule_readback", "published_readback", "reconcile"}:
            apply_platform(operations[event["platform"]], event)
        elif kind == "drive_readback":
            next_handoff = handoff_plan(workflow, subject, record, operations, media)
            require(handoff is None or next_handoff.get("operation_id") != handoff["operation_id"],
                    "Drive handoff is already verified")
            drive_readback(next_handoff, event, record["trusted_handoff"]["actors"], aware(record["as_of"]))
            if handoff:
                previous_handoffs.append(handoff)
            handoff = next_handoff
        elif kind == "slack_readback":
            require(handoff and handoff["slack"] == "ready" and event.get("evidence_id") and event.get("reply_id"),
                    "Slack readback needs verified Drive evidence and a reply ID")
            require(handoff["plan"]["platforms"] == platform_snapshot(operations),
                    "published results changed since this Drive handoff")
            preview = slack_preview(handoff)
            require(thread_equal(event.get("thread"), preview["thread"])
                    and event.get("message_digest") == content_digest(preview),
                    "Slack reply differs from the verified preview or originating parent")
            authorize_handoff_readback(event, record["trusted_handoff"]["actors"], event["message_digest"],
                                       aware(handoff["drive_receipt"]["verified_at"]), "Slack handoff")
            handoff.update(slack="verified", slack_receipt=deepcopy(event))
        else:
            require(False, "unknown offline receipt event")
    if handoff is None:
        handoff = handoff_plan(workflow, subject, record, operations, media)
    if handoff["drive"] == "verified":
        handoff["slack_preview"] = slack_preview(handoff)
        handoff["refresh_required"] = handoff["plan"]["platforms"] != platform_snapshot(operations)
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
