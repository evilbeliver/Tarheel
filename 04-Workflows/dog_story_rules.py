"""Intake, classification and schedule rules for the offline dog workflow."""

from datetime import date, time
import re
from urllib.parse import urlsplit

import content_workflow as content
import publishing_workflow as publishing


require = content.require
CLASSES = {
    "2": {"release": {"released"}, "transport": {"released", "transport"},
          "foster_update": {"in_foster"}, "progress_update": {"released", "transport", "in_foster"}},
    "3": {"adoption": {"adoption_ready"}},
    "4": {"medical_update": {"in_care", "medical", "hospice"}, "hospice": {"hospice"},
          "progress_update": {"in_care", "medical", "hospice"}},
    "5": {"adopted": {"adopted"}, "foster_fail": {"adopted"}},
    "6": {"courtesy": {"courtesy"}},
    "alumni": {"alumni": {"alumni", "adopted"}},
    "rainbow bridge": {"rainbow_bridge": {"deceased"}},
}
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
SLACK_TS = re.compile(r"[0-9]+\.[0-9]+")


def check_intake(intake, policy, ledger):
    require(intake["mode"] == "offline_mock" and ledger["workflow"] == "dog_story", "dog workflow accepts offline dog-story records only")
    require(ID.fullmatch(intake["event_id"]) and ID.fullmatch(intake["work_id"]) and intake["work_id"] == ledger["work_id"]
            and intake["workspace_id"] == policy["workspace_id"], "wrong dog work ID or Slack workspace")
    require(len(ledger["subjects"]) == 1, "a dog record requires one Content subject")
    subject = ledger["subjects"][0]
    require(ID.fullmatch(subject["id"]) and subject["scope"]["story"] == intake["story"]
            and sorted(subject["scope"]["dog_ids"]) == sorted(intake["dog_ids"])
            and len(set(intake["dog_ids"])) == len(intake["dog_ids"]) and all(map(ID.fullmatch, intake["dog_ids"]))
            and sorted(subject["platforms"]) == sorted(intake["platforms"]), "Content scope differs from intake")
    thread = intake["thread"]
    require(thread.keys() == {"channel_id", "parent_ts"} and ID.fullmatch(thread["channel_id"])
            and SLACK_TS.fullmatch(thread["parent_ts"]) and thread["channel_id"] in policy["source_channels"],
            "unverified or unauthorized Slack source parent")
    permalink = urlsplit(intake["permalink"])
    require(permalink.scheme == "https" and permalink.netloc == policy["slack_host"]
            and permalink.path == f"/archives/{thread['channel_id']}/p{thread['parent_ts'].replace('.', '')}"
            and not permalink.fragment, "intake permalink differs from the verified Slack parent")
    auth = intake["authorization"]
    content.valid_receipt(auth)
    require(policy["owner"] in ledger["roles"]["human"] and auth["event_id"] == intake["event_id"]
            and auth.get("purpose") == "prepare_story", "intake lacks trusted authorization for this event")
    if auth["kind"] == "owner_request":
        require(auth["actor"] == policy["owner"], "direct intake requires the configured owner")
    elif auth["kind"] == "slack_tag":
        require(thread["channel_id"] in policy["monitored_channels"] and auth["actor"] in policy["requesters"]
                and policy["owner"] in auth["explicit_mentions"] and SLACK_TS.fullmatch(auth["message_ts"]),
                "monitored intake requires an explicit owner tag from an authorized requester")
    else:
        raise content.WorkflowError("unattended status transitions and courtesy reposts are disabled")
    request = subject["research_inputs"]["request"]
    require(request["source_ref"] == intake["permalink"] and request["intake_authorization"] == auth["evidence_id"],
            "Content source or authorization differs from verified intake")
    return subject["id"]


def research_hold(brief, intake, policy):
    if not brief:
        return "Research the originating Slack thread and relevant dog history."
    if brief["result"] == "blocked":
        return "Research has an unresolved source, permission or status hold."
    review = brief.get("slack_evidence", {})
    if review.get("workspace_id") != intake["workspace_id"] or review.get("thread") != intake["thread"]:
        return "Research did not verify the originating Slack parent."
    sources = {source["id"]: source for source in brief["sources"]}
    parent = sources.get(review.get("parent_source_id"), {})
    if parent.get("type") != "slack_thread" or parent.get("locator") != intake["permalink"]:
        return "The parent permalink lacks matching Research evidence."
    if review.get("replies_checked") is not True or review.get("history_checked") is not True:
        return "Check the parent replies and relevant dog history."
    for source_id in review.get("history_source_ids", []) + review.get("reply_source_ids", []):
        source = sources.get(source_id, {})
        if source.get("channel_id") not in policy["source_channels"]:
            return "Research includes a reply or history source outside the authorized channels."
    dog = brief["dog"]
    if "story_source_ids" in review:
        checked = {review["parent_source_id"], *review.get("history_source_ids", []), *review.get("reply_source_ids", [])}
        story_sources = set(review["story_source_ids"])
        if not story_sources or not story_sources <= checked:
            return "Identify the actual story source in the verified Slack parent, replies or history."
        photo_sources = set(review.get("photo_source_ids", []))
        supplied = {key for key, source in sources.items()
                    if source.get("type") == "owner_attachment" and source.get("evidence_id")}
        if not photo_sources <= checked | supplied:
            return "Identify each photo source in the verified Slack history or authorized owner attachments."
        for key in (story_sources | photo_sources) - supplied - {review["parent_source_id"]}:
            source = sources[key]
            locator = urlsplit(source.get("locator", ""))
            if (locator.scheme != "https" or locator.netloc != policy["slack_host"] or locator.fragment
                    or not re.fullmatch(rf"/archives/{re.escape(source['channel_id'])}/p[0-9]+", locator.path)):
                return "The story or photo source permalink differs from its verified Slack channel."
        for fact in brief["public_facts"]:
            if fact.get("story_role") == "lead" and not set(fact["source_ids"]) & story_sources:
                return "The lead observation needs evidence from the actual story source."
        prior = review.get("previous_approved_post_source_id")
        if prior is not None and (prior not in sources or not sources[prior].get("evidence_id")):
            return "Cite the verified prior approved post or record that it was unavailable."
    prefix = dog["channel_prefix"].casefold()
    if prefix == "2a":
        return "The unsigned release blocks posting."
    if prefix not in CLASSES:
        return "The channel classification has no enabled posting policy."
    if intake["story"] == "courtesy" and review.get("is_repost") is not False:
        return "Confirm this is the first courtesy post. Automated courtesy repeats are disabled."
    statuses = CLASSES[prefix].get(intake["story"], set())
    per_dog = review.get("status_by_dog", {})
    if per_dog.keys() != set(intake["dog_ids"]) or dog["status"] not in statuses:
        return "The verified dog status conflicts with the requested story."
    for dog_id, evidence in per_dog.items():
        if evidence.get("status") not in statuses or evidence.get("source_id") not in dog["status_source_ids"]:
            return f"Current status evidence is missing for {dog_id}."
        if intake["story"] == "foster_fail" and evidence.get("adopted_by_foster") is not True:
            return "The foster's adoption is unconfirmed."
        if intake["story"] in {"courtesy", "rainbow_bridge"} and evidence.get("story_permission") is not True:
            return "Specific permission for this story is unconfirmed."
    if (not set(intake["dog_ids"]) <= {item["id"] for item in dog["identities"]}
            or not dog.get("status_source_ids") or not dog.get("preparation_permission_source_ids")
            or not dog.get("effective_date") or date.fromisoformat(dog["effective_date"]) > publishing.aware(brief["as_of"]).astimezone(publishing.EASTERN).date()):
        return "Research has not cleared the dogs, permissions or required adoption links."
    scope = {"dog_ids": intake["dog_ids"]}
    if prefix == "3":
        if not content.required_bios_present(brief, scope, content.adoption_links(brief, scope)):
            return "Verify a distinct public full-bio or adoption page for every featured dog."
    return None


def check_photo_recovery(brief, previous):
    current = brief.get("dog", {}).get("photo_references", [])
    prior = {photo["asset_id"]: photo for photo in previous.get("dog", {}).get("photo_references", [])}
    review = brief.get("slack_evidence", {})
    checked = {review.get("parent_source_id"), *review.get("reply_source_ids", []), *review.get("history_source_ids", [])}
    for photo in current:
        retrieval = photo.get("retrieval", {})
        earlier = prior.get(photo["asset_id"], {})
        old = earlier.get("retrieval", {})
        source_id = retrieval.get("message_source_id")
        file_id = retrieval.get("slack_file_id")
        access = retrieval.get("access_request")
        if access is not None:
            require(source_id and access.get("request_id") and access.get("evidence_id")
                    and access.get("status") in {"pending", "expired", "granted"},
                    "record the Slack access request and its disposition for the exact attachment")
        if old.get("access_request", {}).get("status") == "expired":
            require(access == old["access_request"], "preserve the expired Slack access request as recovery evidence")
        if old.get("message_source_id"):
            require((source_id, file_id) == (old["message_source_id"], old.get("slack_file_id")),
                    "Slack recovery must keep the original file ID and source message")
            require(not earlier.get("sha256") or photo.get("sha256") == earlier["sha256"],
                    "Slack recovery must preserve the verified original hash")
        require(retrieval.get("route") != "verified_local" or source_id is not None,
                "local Slack recovery needs the verified source message")
        if source_id is not None:
            require(isinstance(file_id, str) and ID.fullmatch(file_id) and source_id in photo["source_ids"]
                    and source_id in checked and source_id in review.get("photo_source_ids", []),
                    "Slack attachment must identify its exact verified photo source message and file ID")
            if retrieval.get("route") == "verified_local":
                require(old.get("stage") == "visually_verified" and old.get("evidence_id")
                        and (source_id, file_id) == (old.get("message_source_id"), old.get("slack_file_id"))
                        and earlier.get("sha256") == photo.get("sha256")
                        and earlier.get("authorized_use") is True and photo.get("authorized_use") is True,
                        "local recovery needs prior verified bytes and permission for the same Slack attachment")
            if retrieval.get("route") == "signed_in_slack":
                failure = retrieval.get("connector_failure", {})
                if access and access["status"] == "expired":
                    require(retrieval.get("signed_in_access_evidence_id"),
                            "signed-in Slack recovery after expiration needs separate existing access evidence")
                else:
                    require(failure.get("evidence_id") and failure.get("reason"),
                            "signed-in Slack recovery needs the connector failure evidence")
            if retrieval.get("stage") == "visually_verified":
                require(re.fullmatch(r"[0-9a-f]{64}", photo.get("sha256") or ""),
                        "verified Slack original must record its SHA-256")
        if retrieval.get("stage") == "visually_verified" and retrieval.get("route") == "signed_in_slack":
            old_id = old.get("slack_file_id")
            require(isinstance(file_id, str) and ID.fullmatch(file_id)
                    and (not old_id or (file_id == old_id and set(photo["source_ids"]) == set(earlier["source_ids"]))),
                    "signed-in Slack recovery must keep the original file ID and source message")


def check_draft(draft, brief, story):
    if story in {"adopted", "foster_fail", "alumni"}:
        action = draft["cta"]["action"].casefold()
        require(not action.startswith("adopt") and not content.adoption_links(brief, draft["scope"]).intersection(content.clean_links(draft["caption"])),
                "adopted and alumni stories cannot carry an adoption CTA or adoption link")
    if story == "alumni":
        require(all(f"Alum {dog['name']}" in draft["caption"] for dog in brief["dog"]["identities"]
                    if dog["id"] in draft["scope"]["dog_ids"]), "alumni captions require the Alum name prefix")


def duplicate_hold(briefs, platform, *, owner=None):
    current = briefs[-1].get("duplicate_review", {}).get(platform, {})
    if current.get("result") == "match":
        return "Research found a duplicate on this platform."
    if (current.get("result"), current.get("scheduled_checked"), current.get("published_checked")) != ("clear", True, True) or not current.get("record_refs"):
        return "Verify both scheduled and published histories for this platform."
    coverage = current.get("history_coverage")
    if coverage is not None:
        cutoff = publishing.aware(briefs[-1]["as_of"])
        for kind in ("scheduled", "published"):
            check = coverage.get(kind, {})
            if (check.get("complete") is not True or not check.get("provider") or not check.get("evidence_id")
                    or check.get("platform") != platform or check.get("blind_spots")
                    or not check.get("from") or not check.get("through")
                    or not publishing.aware(check["from"]) <= cutoff <= publishing.aware(check["through"])):
                return f"Verify complete {kind} history coverage for this platform."
    prior_match = next((brief for brief in reversed(briefs[:-1]) if brief.get("duplicate_review", {}).get(platform, {}).get("result") == "match"), None)
    if prior_match:
        for brief in briefs[briefs.index(prior_match) + 1:]:
            resolved = brief.get("duplicate_review", {}).get(platform, {}).get("resolved_match", {})
            if resolved.get("source_revision") != prior_match["revision"] or not resolved.get("evidence_id"):
                continue
            if resolved.get("still_present") is False:
                return None
            repeat = resolved.get("fresh_angle_authorization", {})
            matches = prior_match["duplicate_review"][platform].get("match_ids")
            if (owner and matches and repeat.get("actor") == owner and repeat.get("decision") == "approved"
                    and repeat.get("scope") == {"work_id": brief["work_id"], "platform": platform,
                                                "dog_ids": sorted(dog["id"] for dog in brief["dog"]["identities"]),
                                                "source_revision": prior_match["revision"], "match_ids": matches}
                    and repeat.get("angle_evidence_id") and repeat.get("evidence_id")
                    and coverage is not None and publishing.aware(prior_match["as_of"]) <= publishing.aware(repeat["at"])
                    <= publishing.aware(brief["as_of"])):
                return None
        return "Reconcile the previous duplicate match with scoped evidence."
    return None


def latest_schedule_decisions(records, intake, owner, cutoff):
    latest = {}
    for receipt in records:
        scope = receipt["scope"]
        platform = scope["platform"]
        content.valid_receipt(receipt, intake["authorization"]["at"])
        at = publishing.aware(receipt["at"])
        require(receipt["actor"] == owner and receipt["decision"] == "approved"
                and scope["work_id"] == intake["work_id"] and scope["intake_event_id"] == intake["event_id"]
                and platform in intake["platforms"] and at <= cutoff and at < publishing.eastern(scope["scheduled_at"]),
                "schedule decision must bind the owner, intake, platform and exact future Eastern slot")
        if "operation_digest" in receipt:
            require(isinstance(receipt["operation_digest"], str) and re.fullmatch(r"[0-9a-f]{64}", receipt["operation_digest"]),
                    "owner confirmation must identify the exact approved scheduling payload")
        prior = latest.get(platform)
        require(not prior or at > publishing.aware(prior["at"]), "owner schedule decisions must be in time order per platform")
        latest[platform] = receipt
    return latest


def slot_hold(slot, when, platform, intake, policy, brief, wanted=None, *, decision=None):
    if decision:
        if when != decision["scope"]["scheduled_at"]:
            return "Use the latest owner-authorized slot for this story and platform."
        if wanted is not None and wanted.get("owner_schedule_evidence_id") != decision["evidence_id"]:
            return "Bind the submission to the latest owner schedule decision."
    if not slot or not slot.get("evidence_id") or slot.get("planner_checked") is not True or slot.get("clear") is not True:
        if slot and slot.get("planner_checked") is True and slot.get("evidence_id") and slot.get("conflict_reason"):
            return slot["conflict_reason"]
        return "Planner evidence for this slot and platform is missing or shows a conflict."
    if publishing.aware(slot["checked_at"]) < publishing.aware(brief["as_of"]):
        return "Slot evidence predates the current Research revision."
    for claim in slot.get("pending_claims", []):
        if not claim.get("work_id") or not claim.get("evidence_id"):
            return "Resolve the unverified pending claim for this slot."
        if claim["work_id"] != intake["work_id"]:
            return "The planner slot is free but another work record has a pending claim."
    prefix = brief["dog"]["channel_prefix"].casefold()
    local = publishing.eastern(when)
    if local.time() == time(15, 30) and prefix in {"2", "3"}:
        priority = {"2": 1, "3": 2}
        if any(other["work_id"] != intake["work_id"] and other.get("eligible") is True
               and priority.get(other["class"], 3) <= priority[prefix] for other in slot.get("competing", [])):
            return "A competing dog story has equal or higher 3:30 PM priority."
    try:
        publishing.slot_basis(brief, {}, local, "dog_story")
    except content.WorkflowError:
        exception = slot.get("overflow_authorization", {})
        if decision and decision.get("slot_exception_reason"):
            exception = decision
        elif not (local.time() == time(12, 30) and exception.get("actor") == policy["owner"]
                and exception.get("decision") == "approved" and exception.get("scope") == {
                    "work_id": intake["work_id"], "platform": platform, "scheduled_at": when}
                and exception.get("reason") and exception.get("evidence_id")):
            return "The requested time needs a scoped owner-approved overflow exception."
        content.valid_receipt(exception)
        if wanted is not None and wanted.get("slot_exception") != {"at": when, "evidence_id": exception["evidence_id"]}:
            return "The publishing request does not identify the authorized overflow exception."
    return None
