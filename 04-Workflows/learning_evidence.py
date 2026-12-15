"""Extract bounded learning signals from validated Tarheel work records."""


# The reports use fixed summaries and evidence pointers. Raw captions, excerpts,
# connector errors and feedback remain in the authorized work record.
PATTERNS = {
    "photo_recovery": ("image", "Authorized originals remain retrievable by attachment ID.",
                       "A photo access or transfer failure interrupted retrieval.", "integration"),
    "render_recovery": ("image", "A render uses the saved layout and can be recovered after interruption.",
                        "A cache or transport failure interrupted deterministic rendering.", "integration"),
    "adoption_bio_exception": ("research", "The adoptable dog's exact public bio is available.",
                               "A missing bio required a story-specific owner exception.", "exception"),
    "drive_readback_retry": ("handoff", "Verify the existing document after write.",
                             "The Docs readback was rate limited.", "integration"),
    "approved_copy_unavailable": ("copy_approval", "The exact approved caption is available on restart.",
                                  "An approved caption could not be recovered for the next step.", "integration"),
    "approval_requested_again": ("copy_approval", "A current approval carries forward to the next step.",
                                "The operator was asked again for an approval already on record.", "integration"),
    "schedule_conflict": ("scheduling", "Each intended platform has a clear slot.",
                          "The planner showed an occupied slot for the requested operation.", "workflow"),
    "schedule_uncertain": ("scheduling", "Each submitted operation has one verified result.",
                           "A submission failed or its result was uncertain.", "integration"),
    "destination_unverified": ("handoff", "The destination and placement are verified for this handoff.",
                               "The handoff was held because its destination or placement could not be verified.", "destination"),
    "destination_routing": ("handoff", "The verified destination is available for its approved purpose.",
                            "The owner supplied a verified destination for a scoped handoff.", "destination"),
    "handoff_uncertain": ("handoff", "One verified readback confirms the authorized handoff.",
                           "A handoff attempt required reconciliation at its exact destination.", "integration"),
    "content_attempt_failed": ("content", "The stage produces its required evidence.",
                               "The transcript records a failed content attempt.", "workflow"),
    "factual_correction": ("critique", "Claims match the verified evidence and scope.",
                           "The review found a factual defect or routed the draft to Research.", "factual"),
    "copy_revision": ("writing", "The draft meets the scoped review criteria.",
                      "A reviewer requested a change to the draft.", "writing"),
    "image_defect": ("image", "The candidate meets image and approval requirements.",
                     "The image review found an objective or unverified requirement.", "image"),
    "image_direction": ("image", "The candidate follows the agreed story-specific direction.",
                        "The operator recorded editorial image direction for this story.", "editorial"),
}

VERIFIED_SCHEDULES = {"scheduled_verified", "published_verified"}


def collect(work, state, run, review):
    """Read only the records already bound to a validated checkpoint."""
    records = state["records"]
    signals = []

    def add(pattern, subject, scope, reference, *, event=None, revision=None, recovered=False, stage=None, detail=None):
        stage_id, expected, observed, category = PATTERNS[pattern]
        signals.append({"pattern": pattern, "stage": stage or stage_id, "category": category, "subject": subject,
                        "scope": scope, "expected": expected, "observed": observed, "artifact_revision": revision,
                        "reference": reference, "event_id": event, "status": "recovered" if recovered else "open",
                        "pattern_detail": detail})

    ledger = work.read(records["content"])
    for event in ledger["events"]:
        kind = event["kind"]
        subject = event["subject"]
        platform = event.get("platform", "all")
        scope = state["subjects"][subject]["platforms"].get(platform, {})
        approved = scope.get("copy_approval", {}).get("status") == "approved"
        if kind == "attempt_failed":
            stage = event["step"]
            complete = state["subjects"][subject]["research"]["status"] == "completed" if stage == "research" else approved
            add("content_attempt_failed", subject, platform, records["content"], event=event["id"],
                revision=event.get("draft_revision", event.get("source_revision")), recovered=complete, stage=stage)
        if kind == "copy_feedback" or (kind == "critique" and event["report"]["decision"] != "PASS"):
            report = event.get("report", {})
            factual = event.get("route") == "research" or any(
                finding["requirement"].startswith("F") and finding["status"] == "FAIL" for finding in report.get("findings", []))
            failures = sorted(finding["requirement"] for finding in report.get("findings", []) if finding["status"] == "FAIL")
            add("factual_correction" if factual else "copy_revision", subject, platform, records["content"],
                event=event["id"], revision=event.get("draft_revision", report.get("draft_revision")), recovered=approved,
                detail="-".join(failures) or None)

    for name, reference in records["media"].items():
        if not name.endswith(".review"):
            continue
        record = work.read(reference)
        findings = record.get("review", {}).get("findings", {})
        if any(item["status"] in {"FAIL", "UNVERIFIED"} for item in findings.values()):
            candidate = record["candidate"]
            subject = run.subject if state["workflow"] == "dog_story" else name.removesuffix(".review")
            add("image_defect", subject, name, reference, revision=candidate["revision"])

    for subject, reference in records["publishing"].items():
        record = work.read(reference)
        platforms = state["subjects"][subject]["platforms"]
        for event in record["events"]:
            if event["kind"] == "mock_submit" and event["outcome"] in {"failed", "timeout"}:
                platform = event["platform"]
                schedule = platforms[platform]["schedule"]
                recovered = schedule["status"] in VERIFIED_SCHEDULES and schedule.get("operation_id") == event["operation_id"]
                add("schedule_uncertain", subject, platform, reference, event=event["id"], recovered=recovered)
            if event["kind"] in {"drive_reconcile", "slack_reconcile"}:
                target = event["kind"].removesuffix("_reconcile")
                handoff = state["subjects"][subject][target]
                recovered = handoff["status"] == "verified" and handoff.get("operation_id") == event["operation_id"]
                add("handoff_uncertain", subject, target, reference, event=event["id"], recovered=recovered, detail=target)
        for event in record.get("alumni_website", {}).get("events", []):
            if event["kind"] == "reconcile":
                target = f"website_{event['target']}"
                handoff = state["subjects"][subject].get(target, {})
                recovered = handoff.get("status") == "verified" and handoff.get("operation_id") == event["operation_id"]
                add("handoff_uncertain", subject, target, reference, event=event["id"], recovered=recovered, detail=target)

    if state["workflow"] == "dog_story" and run.brief:
        subject = run.subject
        for photo in run.brief.get("dog", {}).get("photo_references", []):
            retrieval = photo.get("retrieval", {})
            if (retrieval.get("connector_failure") or retrieval.get("access_request", {}).get("status") == "expired"
                    or retrieval.get("route") == "signed_in_slack" or retrieval.get("stage") == "unavailable"):
                info = review.get("photo_recovery", {}).get(photo["asset_id"], {})
                recovered = info.get("stage") == "visually_verified" and not info.get("issue")
                add("photo_recovery", subject, photo["asset_id"], records["content"],
                    revision=run.brief["revision"], recovered=recovered)
        for platform, request in (run.publishing or {}).get("submissions", {}).items():
            slot = run.slots["slots"].get(platform, {}).get(request["scheduled_at"], {})
            if slot.get("planner_checked") is True and (slot.get("clear") is False or slot.get("conflict_reason")):
                recovered = state["subjects"][subject]["platforms"][platform]["schedule"]["status"] in VERIFIED_SCHEDULES
                add("schedule_conflict", subject, platform, records["dog_slots"], recovered=recovered)
        for key in ("drive", "website_drive"):
            entry = review.get(key, {})
            if (entry.get("status") == "blocked" or (key == "website_drive" and entry.get("status") == "pending")):
                add("destination_unverified", subject, key, records["publishing"][subject])
    return signals
