"""Read digest-bound historical operator receipts for review and reporting."""

from datetime import date
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

import publishing_workflow as publishing
from content_workflow import content_digest, has_caption_disclosure, require
from learning_evidence import PATTERNS


OWNER = "David Cristinzio"


def approved(receipt):
    return receipt.get("actor") == OWNER and receipt.get("decision") == "approved"


def local_media_path(path, operation):
    local = Path(operation["media_path"])
    if local.is_absolute():
        index = local.parts.index(path.name)
        local = Path(*local.parts[index + 1:])
    return local.as_posix()


def approval_clock(receipt):
    value = receipt.get("at", receipt.get("date"))
    if value is None:
        return None, None
    try:
        day = date.fromisoformat(value.removesuffix(" Eastern"))
    except ValueError:
        stamp = publishing.aware(value)
        return stamp.astimezone(publishing.EASTERN).date(), stamp
    return day, None


def approval_order(receipts, scheduled):
    moments = [approval_clock(item) for item in receipts]
    days = [day for day, _ in moments if day is not None]
    stamps = [stamp for _, stamp in moments if stamp is not None]
    valid = (len(days) == len(receipts) and days == sorted(days) and days[-1] <= scheduled.date()
             and stamps == sorted(stamps) and all(stamp <= scheduled for stamp in stamps))
    return valid, "timestamp" if len(stamps) == len(receipts) else "date_only" if valid else "unknown"


def schedules(work, entry, files, weekly):
    suffix = "-1" if weekly else ""
    intent = files[f"schedule-intent{suffix}.json"]
    receipt = files.get(f"schedule-receipt{suffix}.json", {}).get("readbacks", [])
    inventory = {(row["date"], row["platform"]) for row in entry["operations"]}
    operations = intent["operations"]
    require({(row["date"], row["platform"]) for row in operations} == inventory
            and len(operations) == len(inventory), "recorded operation scope differs from the inventory")
    by_key = {(row.get("date") if weekly else "", row["platform"]): row for row in receipt}
    require(len(by_key) == len(receipt) and set(by_key) <= {
        (row["date"] if weekly else "", row["platform"]) for row in operations
    }, "recorded schedule readbacks contain duplicate or unrelated operations")

    if weekly:
        copy = files.get("copy-approval-1.json", {})
        images = files.get("image-approval-1.json", {})
        copy_digests = {row[0]: dict(zip(("facebook", "instagram"), row[1:])) for row in copy.get("scope", [])}
        candidates = {row["date"]: row for row in files.get("image-review-1.json", [])}
        image_rows = {row["date"]: row for row in images.get("scope", [])}
        deliveries = {row["id"] for row in files.get("branded-review-delivery.json", {}).get("files", [])}
    else:
        draft = files.get("draft-review.json", {})
        copy = draft.get("copy_approval") or draft.get("review", {}).get("copy_approval", {})
        images = (draft.get("image_approval") or draft.get("review", {}).get("image_approval")
                  or files.get("image-review.json", {}).get("image_approval", {}))
        draft_copy = draft.get("captions", draft.get("copy", draft))

    result = []
    provider_ids = set()
    for op in operations:
        date, platform = op["date"], op["platform"]
        local = publishing.eastern(date)
        day = local.date().isoformat()
        payload = op["payload"]
        publication = {"dateTime": local.replace(tzinfo=None).isoformat(), "timezone": publishing.EASTERN.key}
        require(platform in {"facebook", "instagram"} and payload["providers"] == [{"network": platform}]
                and payload["publicationDate"] == publication and op["account"] and op["brand"],
                "recorded scheduling target differs from its payload")
        caption_digest = sha256(payload["text"].encode()).hexdigest()
        media_path = local_media_path(work.root, op)
        require(caption_digest == op["copy_sha256"] and work.reference(media_path)["sha256"] == op["media_sha256"],
                "recorded caption or media bytes differ from scheduling intent")
        if weekly:
            image = image_rows.get(day, {})
            candidate = candidates.get(day, {})
            copy_match = copy_digests.get(day, {}).get(platform) == caption_digest
            media_match = (image.get("sha256") == candidate.get("sha256") == op["media_sha256"]
                           and image.get("candidate_revision") == candidate.get("candidate_revision")
                           and image.get("copy_digests") == list(copy_digests.get(day, {}).values())
                           and image.get("review_library_file_id") in deliveries
                           and local.time().isoformat() == "09:30:00")
        else:
            copy_match = (copy.get("sha256", {}).get(platform) == caption_digest
                          and draft_copy.get(platform) == payload["text"])
            media_match = images.get("sha256") == op["media_sha256"]

        row = by_key.get((date if weekly else "", platform), {})
        if row:
            require(row.get("id") and row["id"] not in provider_ids,
                    "recorded readbacks must have distinct provider IDs")
            provider_ids.add(row["id"])
        disclosure = ({"route": "caption", "verified": row.get("captionMatches") is True
                       and has_caption_disclosure(payload["text"])}
                      if platform == "facebook" and weekly else
                      {"route": "native_flag_unavailable"} if platform == "facebook" else
                      {"route": "instagram_flag", "expected": weekly,
                       "verified": payload.get("instagramData", {}).get("isAiGenerated") is weekly
                       and row.get("igAi", weekly if row.get("disclosure") == "AI flag true" else None) is weekly})
        receipt_matches = (row.get("verified") is True and type(row.get("matchCount")) is int and row["matchCount"] == 1
                           and row.get("captionMatches") is True and row.get("mediaMatches") is True and row.get("media")
                           and row.get("autoPublish") is True and row.get("draft") is False
                           and (row.get("publicationDate") == publication if weekly else row.get("dateMatches") is True)
                           and (not row.get("digest") or row["digest"] == op.get("digest"))
                           and [provider.get("network") for provider in row.get("provider", [])] == [platform]
                           and row["provider"][0].get("status") == "PENDING"
                           and disclosure.get("verified", True))
        approval_matches = approved(copy) and approved(images) and copy_match and media_match
        time_valid, precision = approval_order((copy, images, intent), local)
        authorized = intent.get("actor") == OWNER and (intent.get("decision") == "approved"
                                                       or intent.get("authorization") == "Approve Scheduling")
        result.append({"platform": platform, "scheduled_at": date, "brand": op["brand"], "account": op["account"],
                       "copy_sha256": op["copy_sha256"], "media_sha256": op["media_sha256"],
                       "recorded_operation_digest": op.get("digest"),
                       "copy_approval": "recorded" if approved(copy) and copy_match else "unknown",
                       "image_approval": "recorded" if approved(images) and media_match else "unknown",
                       "schedule_authorization": "recorded" if authorized else "unknown",
                       "approval_time_precision": precision,
                       "status": "scheduled_verified" if receipt_matches and approval_matches and authorized and time_valid else
                       "reconcile_required" if row else "authorized" if authorized and approval_matches and time_valid else "unknown",
                       "provider_id": row.get("id"), "publication": "unverified",
                       "provider_media": "reference_matched" if row.get("mediaMatches") is True else "unverified",
                       "disclosure": disclosure})
    return result


def handoffs(work_id, files):
    result = {}
    drive = files.get("drive-handoff-receipt.json", {})
    drive_intent = files.get("drive-handoff-intent.json", {})
    actual = drive.get("files", [])
    domain_readback = all(any(permission.get("type") == "domain" and permission.get("role") == "reader"
                              and permission.get("domain") == "tarheelweimrescue.org" for permission in item.get("permissions", []))
                          for item in actual)
    verified = (drive.get("verified") is True and drive_intent.get("actor") == OWNER
                and drive_intent.get("authorization") and drive.get("folder") == drive_intent.get("folder")
                and len(actual) == 2 and len({item["id"] for item in actual}) == 2
                and all(drive["folder"] in item["parent_ids"] and item.get("permissions")
                        and publishing.https_link(item["url"], publishing.DRIVE_HOSTS) for item in actual)
                and drive.get("media_verified") is True
                and any(drive.get("document_verified", {}).get(key) is True for key in
                        ("normalized_text_matches", "exact_record_matches", "captions"))
                and domain_readback and (drive.get("reviewer_access_verified") is True
                     or ("reviewer_access_verified" not in drive and drive_intent.get("reviewer_access"))))
    result["drive"] = "verified" if verified else "unverified" if drive or drive_intent else "not_requested"
    result["website_drive"] = "unverified" if drive.get("website_drive") else "not_requested"
    result["slack"] = {}
    intent = files.get("slack-handoff-intent.json", {})
    receipt = files.get("slack-handoff-receipt.json", {})
    if "targets" in intent:
        targets = list(zip(("source_thread", "website_alum"), intent["targets"]))
    elif intent:
        targets = [("source_thread", intent.get("send_args", intent))]
    else:
        targets = []
    for role, target in targets:
        observed = receipt.get("thread" if role == "source_thread" else role, {}) if "targets" in intent else receipt
        evidence = observed.get("message_context", observed)
        channel = evidence.get("channel_id")
        message_id = evidence.get("message_ts", evidence.get("reply_id"))
        link = observed.get("message_link", observed.get("reply_permalink", observed.get("permalink")))
        parent = target.get("thread_ts")
        count = observed.get("match_count", observed.get("matching_reply_count", observed.get("reply_count")))
        if role == "source_thread":
            destination_ok = bool(parent and target.get("reply_broadcast") is False
                                  and observed.get("thread_ts", parent) == parent
                                  and observed.get("reply_broadcast", False) is False and message_id != parent)
        else:
            from alumni_handoff import CHANNEL
            destination_ok = channel == CHANNEL and parent is None
        docs = [item for item in actual if item.get("mime_type") == "application/vnd.google-apps.document"]
        media = [item for item in actual if item.get("mime_type", "").startswith(("image/", "video/"))]
        expected = publishing.two_link_message(docs[0]["url"], media[0]["url"]) if len(docs) == len(media) == 1 else None
        message = target.get("message", intent.get("message"))
        text = observed.get("observed_text")
        if text is None and observed.get("readback"):
            reply = observed["readback"].split(f"Message TS: {message_id}\n", 1)
            text = "\n".join(line.removeprefix("> ") for line in reply[-1].splitlines() if line.startswith("> "))
        match = (verified and expected and publishing.slack_readback_text({"observed_text": message}) == expected
                 and (text is None or publishing.slack_readback_text(
                     {"observed_text": text, "provider_attribution": "chatgpt_connector"}) == expected)
                 and intent.get("actor") == OWNER and intent.get("authorization")
                 and channel == target["channel_id"] and destination_ok
                 and observed.get("verified") is True and type(count) is int and count == 1
                 and link and (urlsplit(link).hostname or "").endswith(".slack.com")
                 and publishing.slack_message_link(link, channel, message_id, urlsplit(link).hostname))
        result["slack"][role] = {"status": "verified" if match else "unverified",
                                 "channel_id": target["channel_id"], "thread_ts": parent,
                                 "projection_key": content_digest((work_id, role, target["channel_id"], parent, message)),
                                 "readback_coverage": ("recorded_message_text" if text is not None
                                                       else "recorded_match_assertion" if observed else "unverified")}
    if "website_alum" in result["slack"]:
        result["alumni_website_route"] = "shared_drive_two_slack_destinations"
    return result


def signals_for(files, refs, work_id, operations, handoff_status):
    signals = []

    def add(pattern, filename, detail, *, recovery=False, after=None, disposition="review"):
        stage, expected, observed, category = PATTERNS[pattern]
        signals.append({"pattern": pattern, "stage": stage, "category": category, "subject": work_id,
                        "scope": detail, "pattern_detail": detail, "expected": expected, "observed": observed,
                        "artifact_revision": None, "reference": refs[filename], "event_id": detail,
                        "status": "recovered" if recovery else "open", "disposition": disposition})
        if after:
            signals[-1]["after"] = refs[after]

    solo = files.get("image-recovery-incident.json", {})
    image = files.get("image-review.json", {})
    issue = image.get("incident") or image.get("recovery") or image.get("retrieval") or {}
    failure = issue.get("failure", issue.get("connector_failure", ""))
    if solo.get("events") and "Could not resolve host" in solo["events"][0]["observed"]:
        add("photo_recovery", "image-recovery-incident.json", "connector_dns", recovery=True,
            after="draft-review.json" if "draft-review.json" in refs else None)
        if any("module cache" in item["failure"] for item in solo["events"]):
            add("render_recovery", "image-recovery-incident.json", "swift_cache", recovery=True)
        if any("transport disconnected" in item["failure"] for item in solo["events"]):
            add("render_recovery", "image-recovery-incident.json", "render_disconnect", recovery=True)
    elif "DNS" in failure or "Could not resolve host" in failure:
        add("photo_recovery", "image-review.json", "connector_dns", recovery=bool(
            issue.get("recovery") or issue.get("resolution")))
    delivery = files.get("branded-review-delivery.json", {})
    if "unbranded" in delivery.get("issue", ""):
        add("image_defect", "branded-review-delivery.json", "generator_preview",
            recovery=all(row["image_approval"] == "recorded" for row in operations),
            after="image-approval-1.json" if "image-approval-1.json" in refs else None)
    intent = files.get("schedule-intent.json", {})
    if intent.get("exception"):
        add("adoption_bio_exception", "schedule-intent.json", "missing_bio", disposition="one_off")
    drive = files.get("drive-handoff-receipt.json", {})
    if "429" in drive.get("document_verified", {}).get("readback", ""):
        add("drive_readback_retry", "drive-handoff-receipt.json", "docs_429",
            recovery=drive["document_verified"].get("normalized_text_matches") is True)
    if drive.get("website_drive"):
        add("destination_unverified", "drive-handoff-receipt.json", "website_drive", disposition="one_off")
    website = handoff_status["slack"].get("website_alum", {})
    if website.get("status") == "verified":
        add("destination_routing", "slack-handoff-intent.json", "website_alum", recovery=True,
            after="slack-handoff-receipt.json")
        signals[-1]["destination"] = {"service": "slack", "id": website["channel_id"], "role": "website_alum"}
    return signals


def inspect(work, inventory):
    entries = [entry for entry in inventory["works"] if entry["work_id"] == work.root.name]
    require(len(entries) == 1 and inventory.get("kind") == "recorded evidence inventory; not a coordinator checkpoint or approval",
            "supply the recorded evidence inventory for this exact work ID")
    entry = entries[0]
    work_id = entry["work_id"]
    refs = {}
    files = {}
    for path, digest in entry["evidence_sha256"].items():
        relative = Path(path)
        require(relative.parts[:2] == ("07-Workspace", work_id) and len(relative.parts) == 3,
                "inventory evidence points outside this record")
        ref = {"path": relative.name, "sha256": digest}
        data = work.read(ref)
        require(not isinstance(data, dict) or data.get("work_id", work_id) == work_id,
                "recorded evidence has an unrelated work ID")
        files[relative.name] = data
        refs[relative.name] = ref
    weekly = "schedule-intent-1.json" in files
    operations = schedules(work, entry, files, weekly)
    projection = {"work_id": work_id, "workflow": "weekly" if weekly else "dog_story",
                  "evidence_kind": "recorded", "record_type": "historical_operator_receipts",
                  "schedule": operations, "handoffs": handoffs(work_id, files), "weekly_posting_plan": "unavailable_in_inventory",
                  "duplicate_coverage": {
                      "status": "requires_scope_review",
                      "reference": refs["schedule-intent-1.json" if weekly else "schedule-intent.json"]}, "evidence": refs}
    return projection, signals_for(files, refs, work_id, operations, projection["handoffs"])
