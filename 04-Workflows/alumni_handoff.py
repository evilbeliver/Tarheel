"""Replay the alumni website Slack handoff and historical Drive receipts."""

from copy import deepcopy

import publishing_workflow as publishing
from content_workflow import content_digest, require


CHANNEL = "C0BF2LPAPHR"


def check_successor(previous, updated):
    events = previous.get("events", [])
    require(updated.get("events", [])[:len(events)] == events, "alumni website receipts must be append-only")
    if events:
        keys = {"channel_id", "drive_operation_id"}
        if any(event["target"] == "slack" for event in events):
            keys.update(("channel_evidence_id", "access"))
        if any(event["target"] == "drive" for event in events):
            keys.add("drive_destination")
        require(all(updated.get(key) == previous.get(key) for key in keys),
                "preserve the exact alumni website scope after an attempted handoff")


def website_plans(config, base, policy, *, historical=False):
    results = {"slack": {"status": "pending", "reason": "Verify the alumni website channel and reviewer access to both Drive links."}}
    if historical:
        results["drive"] = {"status": "pending", "reason": "The Website-Alum Drive folder or placement is unverified."}
    if not base:
        results["slack"]["reason"] = "Verify the story record and approved image in Drive first."
        return results
    plan = base["plan"]
    require(plan.get("review_format") == publishing.VOLUNTEER_REVIEW_LINKS,
            "alumni website handoff requires the verified two-link story record")
    media_key = plan["review_media"]
    if plan["media"].get(media_key) != "image":
        results["slack"]["reason"] = "Verify an approved alumni still image for the website handoff."
        return results
    observed = publishing.observed_drive_files(base["drive_receipt"]["files"])
    story, image = publishing.review_drive_files(plan, observed)
    drive_at = publishing.aware(base["drive_receipt"]["verified_at"])
    access = config.get("access", {})
    if (config.get("channel_id") == CHANNEL and config.get("channel_evidence_id")
            and access.get("evidence_id") and access.get("verified") is True
            and access.get("drive_operation_id") == base["operation_id"]
            and set(access.get("file_ids", [])) == {story["file_id"], image["file_id"]}):
        access_at = publishing.aware(access["at"])
        require(access_at >= drive_at, "website reviewer access evidence predates the verified Drive files")
        text = publishing.two_link_message(story["link"], image["link"])
        results["slack"] = {"status": "ready", "earliest": access_at, "plan": {
            "work_id": plan["work_id"], "channel_id": CHANNEL, "drive_operation_id": base["operation_id"], "text": text,
            "send_args": {"channel_id": CHANNEL, "message": text, "unfurl_app_links": False}}}

    if not historical:
        return results

    folder = policy["drive_folders"].get("website_alum")
    destination = config.get("drive_destination")
    if destination:
        require(destination.get("actor") == policy["owner"] and destination.get("evidence_id")
                and publishing.valid_drive_folder_id(destination.get("folder_id")) and destination["folder_id"] != CHANNEL
                and (not folder or destination["folder_id"] == folder),
                "Website-Alum Drive destination needs matching verified owner evidence")
        folder = destination["folder_id"]
    if publishing.valid_drive_folder_id(folder) and folder not in {CHANNEL, plan["folders"]["dog_records"]}:
        if plan["folders"].get("website_alum") == folder:
            results["drive"] = {"status": "verified", "combined_receipt": True}
        else:
            files = {key: entry for key, entry in plan["files"].items() if key.startswith("caption:") or key == media_key}
            results["drive"] = {"status": "ready", "earliest": drive_at, "plan": {
                "work_id": plan["work_id"], "drive_operation_id": base["operation_id"],
                "folders": {"website_alum": folder}, "files": files, "placements": {"website_alum": sorted(files)}}}
    return results


def replay(record, outcome, policy, *, historical=False):
    config = record.get("alumni_website", {})
    events = [event for event in config.get("events", []) if historical or event["target"] != "drive"]
    base_id = config.get("drive_operation_id")
    require(not events or base_id, "website attempts must bind a verified story Drive operation")
    base = next((handoff for handoff in (outcome["handoff"], *outcome["previous_handoffs"])
                 if handoff["drive"] == "verified" and (not base_id or handoff["operation_id"] == base_id)), None)
    results = website_plans(config, base, policy, historical=historical)
    attempts = publishing.HandoffAttempts()
    actors = record.get("trusted_handoff", {}).get("actors", [])
    seen = {}
    for event in events:
        key, digest = event["id"], content_digest(event)
        require(key and (key not in seen or seen[key] == digest), "alumni website receipt ID conflicts with saved evidence")
        if key in seen:
            continue
        seen[key] = digest
        target, kind = event["target"], event["kind"]
        if target == "slack":
            require(config.get("channel_id") == CHANNEL, "alumni website Slack destination must be #website-alum")
        result = results[target]
        require(result["status"] == "ready", "website handoff prerequisites are unverified")
        plan, earliest = result["plan"], result["earliest"]
        operation_id = content_digest(plan)
        if kind == "intent":
            partial = any(item["status"] not in publishing.VERIFIED or item.get("verification_issue")
                          for item in base["plan"]["platforms"].values())
            attempts.intent(target, event, {"plan": plan}, actors, operation_id, earliest, partial)
        elif kind == "reconcile":
            attempts.reconcile(target, event)
        elif kind == "readback":
            pending = attempts.verified(target, event, event["operation_id"])
            if target == "slack":
                require(event.get("channel_id") == CHANNEL and event.get("thread_ts") is None
                        and type(event.get("match_count")) is int and event["match_count"] == 1
                        and publishing.slack_readback_text(event) == plan["text"]
                        and publishing.slack_message_link(event.get("reply_permalink"), CHANNEL, event["reply_id"], policy["slack_host"]),
                        "website Slack readback must identify one exact channel message and permalink")
            else:
                handoff = {"drive": "ready", "plan": deepcopy(plan), "operation_id": pending["intent"]["operation_id"]}
                publishing.drive_readback(handoff, event, actors, earliest)
            attempts.finish(target, event)
        else:
            require(False, "unknown alumni website handoff event")
    for target, result in results.items():
        if plan := result.get("plan"):
            result["operation_id"] = content_digest(plan)
            result["attempt"] = attempts.for_operation(target, result["operation_id"])
    return results
