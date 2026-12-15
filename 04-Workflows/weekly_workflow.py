"""Checkpoint and inspect Tarheel's seven-day workflow using offline evidence."""

import argparse
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys

import content_workflow as content
import image_workflow as image
import publishing_workflow as publishing
from workflow_state import SUPPORTED_SCHEMA_VERSIONS, WorkRecord, approval, schedule_state


require = content.require
PLATFORMS = content.PLATFORMS
WEEKLY_CHECKPOINT_VERSION = "1.1"
SCOPE_FIELDS = ("schema_version", "work_id", "mode", "timezone", "start_date", "end_date")
RECORDS = {"weekly_input", "weekly_plan", "holiday_exclusions", "content", "media", "publishing"}


def text(value):
    return isinstance(value, str) and bool(value.strip())


def dates_for(intake):
    require(intake.keys() == set(SCOPE_FIELDS) | {"objective", "platforms", "source_scope", "reservations"},
            "invalid weekly intake fields")
    require(intake["schema_version"] in SUPPORTED_SCHEMA_VERSIONS
            and (intake["mode"], intake["timezone"]) == ("offline_mock", str(publishing.EASTERN)),
            "weekly intake needs the supported offline version and Eastern timezone")
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", intake["work_id"]) and text(intake["objective"]),
            "weekly intake needs a work ID and objective")
    require(isinstance(intake["platforms"], list) and sorted(intake["platforms"]) == sorted(PLATFORMS),
            "weekly intake requires Facebook and Instagram")
    sources = intake["source_scope"]
    require(isinstance(sources, list) and sources and all(map(text, sources)) and len(sources) == len(set(sources)),
            "weekly intake needs distinct authorized Research sources")
    start, end = (date.fromisoformat(intake[key]) for key in ("start_date", "end_date"))
    require(intake["start_date"] == start.isoformat() and intake["end_date"] == end.isoformat()
            and (end - start).days == 6, "weekly intake needs seven consecutive ISO dates")
    return [(start + timedelta(days=number)).isoformat() for number in range(7)]


def checked_owner_decision(receipt, actors, scope):
    require(receipt["actor"] in actors and receipt["decision"] == "approved"
            and all(receipt.get(key) == value for key, value in scope.items()), "decision requires matching owner authorization")
    content.valid_receipt(receipt)


def topic_key(name):
    require(text(name), "holiday needs a name")
    return "".join(char for char in name.casefold() if char.isalnum())


def verify_plan(plan, exclusions, ledger, dates, reservations):
    require(plan.keys() == {"work_id", "owner", "days", "skips"} and plan["work_id"] == ledger["work_id"]
            and plan["owner"] in ledger["roles"]["human"], "wrong weekly plan record or owner")
    eligible_dates = set(dates) - reservations.keys()
    require(plan["days"].keys() <= eligible_dates and plan["skips"].keys() <= eligible_dates,
            "plan contains an out-of-range or reserved date")
    blocked = {topic_key(name) for entry in exclusions["topics"] for name in [entry["name"], *entry.get("aliases", [])]}
    research = {(event["subject"], event["brief"]["revision"]): event["brief"]
                for event in ledger["events"] if event["kind"] == "research"}
    for day, receipt in plan["skips"].items():
        checked_owner_decision(receipt, [plan["owner"]], {"date": day, "action": "skip"})
    screened = {}
    for day, revisions in plan["days"].items():
        prior = 0
        for row in revisions:
            revision = row["source_revision"]
            require(type(revision) is int and revision > prior, "plan revisions must be in Research revision order")
            prior = revision
            brief = research[day, revision]
            sources = {source["id"]: source["locator"] for source in brief["sources"]}
            rejected = {topic_key(item["observance"]) for item in row.get("excluded", [])}
            for candidate in (row["selected"], *row.get("alternates", [])):
                review = candidate["screening"]
                require(review["decision"] == "eligible" and review["actor"] in ledger["roles"]["research"]
                        and text(review["evidence_id"]) and topic_key(candidate["observance"]) not in blocked | rejected,
                        "holiday lacks clearance under the weekly ignore list")
                require(candidate["date"] == day and text(candidate["angle"]) and text(candidate["source_link"])
                        and candidate["source_link"] == sources.get(candidate["source_id"]),
                        "proposed holiday lacks same-date Research evidence")
                require(candidate.get("kind", "observance") in {"observance", "tarheel_topic"}, "unknown weekly topic kind")
            selected = row["selected"]
            evidence = next(item for item in brief["weekly_days"] if item["date"] == day)
            require(evidence["eligible_for_topic_review"] is True and selected["observance"] == evidence["observance"]
                    and selected["angle"] == evidence["proposed_angle"] and selected["source_id"] in evidence["source_ids"],
                    "weekly plan differs from the Research proposal")
            screened[day, revision] = selected
    for event in ledger["events"]:
        if event["kind"] == "topic_approval":
            selected = screened.get((event["subject"], event["source_revision"]))
            require(event["actor"] == plan["owner"] and selected and selected["observance"] == event["scope"]["observance"],
                    "topic approval requires the owner's decision for the screened proposal")
            require(selected.get("kind") != "tarheel_topic" or event.get("topic_kind") == "tarheel_topic",
                    "a Tarheel topic requires explicit approval as a date exception")
    return screened


class WeeklyRun:
    def __init__(self, work, records):
        require(records.keys() == RECORDS, "invalid weekly evidence manifest")
        self.work, self.records = work, records
        self.intake = work.read(records["weekly_input"])
        self.dates = dates_for(self.intake)
        self.ledger = work.read(records["content"])
        self.plan = work.read(records["weekly_plan"])
        exclusions = work.read(records["holiday_exclusions"])
        require((self.ledger["work_id"], self.ledger["workflow"]) == (self.intake["work_id"], "weekly"), "wrong weekly Content record")
        self.reservations = {}
        for item in self.intake["reservations"]:
            day = item["date"]
            require(item.keys() == {"date", "campaign", "approval_ref"} and day in self.dates
                    and day not in self.reservations and text(item["campaign"]), "invalid or duplicate campaign reservation")
            checked_owner_decision(work.read(item["approval_ref"]), [self.plan["owner"]],
                                   {"date": day, "campaign": item["campaign"], "action": "reserve"})
            self.reservations[day] = item
        active = set(self.dates) - self.reservations.keys()
        require(isinstance(self.intake["reservations"], list) and isinstance(exclusions["topics"], list), "invalid reservations or ignore list")
        require({item["id"] for item in self.ledger["subjects"]} == active, "Content subjects must cover the unreserved dates")
        for item in self.ledger["subjects"]:
            day = item["id"]
            require(item["scope"] == {"date": day} and sorted(item["platforms"]) == sorted(PLATFORMS)
                    and item["objective"] == self.intake["objective"]
                    and item["research_inputs"] == {"source_scope": self.intake["source_scope"],
                         "request": {key: self.intake[key] for key in ("start_date", "end_date")}}, "Content intake differs from the weekly request")
        for event in self.ledger["events"]:
            require(event["subject"] in active, "Content event is outside the weekly scope")
            if event["kind"] == "research" and event["brief"]["result"] != "blocked":
                require(sorted(row["date"] for row in event["brief"]["weekly_days"]) == self.dates,
                        "Research dates differ from weekly intake")
        self.workflow = content.replay(self.ledger) if active else None
        self.screened = verify_plan(self.plan, exclusions, self.ledger, self.dates, self.reservations)
        media = records["media"]
        require(media.keys() <= {f"{day}.{kind}" for day in active for kind in ("image", "review")}
                and all((f"{day}.image" in media) == (f"{day}.review" in media) for day in active)
                and records["publishing"].keys() <= active, "manifest contains incomplete or out-of-scope media or publishing evidence")
        for reference in media.values():
            work.bytes(reference)
        self.publishing_records = {day: work.read(ref) for day, ref in records["publishing"].items()}

    def check_successor(self, previous):
        require(self.intake == previous.intake, "weekly intake changed; use a separate work ID")
        require(self.plan["owner"] == previous.plan["owner"], "weekly plan owner changed")
        require(self.records["holiday_exclusions"] == previous.records["holiday_exclusions"], "use the saved policy snapshot for this work record")
        for field in ("roles", "subjects"):
            require(self.ledger[field] == previous.ledger[field], "Content authority or subject scope changed")
        events = previous.ledger["events"]
        require(self.ledger["events"][:len(events)] == events, "Content events must be append-only")
        amended = {(event["subject"], event["platform"]) for event in self.ledger["events"][len(events):]
                   if event["kind"] == "copy_amendment"}
        for day, revisions in previous.plan["days"].items():
            require(self.plan["days"].get(day, [])[:len(revisions)] == revisions, "screened plan revisions must be append-only")
        for day, old in previous.publishing_records.items():
            events = old["events"]
            if not events:
                continue
            new = self.publishing_records.get(day, {})
            require(new.get("events", [])[:len(events)] == events, "preserve all recorded publishing receipts")
            for platform in {event["platform"] for event in events}:
                require((day, platform) not in amended, "reconcile the original attempted schedule before amending its platform caption")
                for field in ("submissions", "preflight", "schedule_authorizations"):
                    require(new[field][platform] == old[field][platform], "an attempted schedule requires its original authorized operation")

    def media(self, day, request):
        refs = self.records["media"]
        if f"{day}.image" not in refs:
            return None, None
        reference = refs[f"{day}.review"]
        try:
            result = image.evaluate(self.workflow, request, self.work.read(reference),
                                    self.work.path(refs[f"{day}.image"]["path"]), {})
        except (OSError, TypeError, ValueError, KeyError) as exc:
            return {"stage": "image_held", "reason": str(exc)}, reference
        return result, reference

    def scheduling(self, day, media, *, protect_readbacks_from):
        if day not in self.publishing_records:
            return {}
        record = self.publishing_records[day]
        refs = self.records["media"]
        require(record["mode"] == "offline_mock" and not any(field in record for field in ("handoff", "trusted_handoff")),
                "weekly scheduling accepts only offline weekly records")
        require(all(event["kind"] in publishing.PLATFORM_EVENTS for event in record["events"]),
                "weekly scheduling accepts only platform receipts")
        if not media or media["stage"] != "image_approved":
            require(not record["events"], "preserve and reconcile attempted schedules before changing their approved media")
            return {}
        selected = record["media"]
        wanted = {"still": {"file": refs[f"{day}.image"]["path"], "record": refs[f"{day}.review"]["path"]}}
        if selected != wanted or any(item["assets"] != ["still"] for item in record["submissions"].values()):
            reason = "Both platforms must select the same validated daily image."
            require(not record["events"], reason)
            return {platform: {"stage": "blocked", "attempts": 0, "reason": reason} for platform in PLATFORMS}
        return publishing.replay_mock(self.workflow, day, record, self.work.root,
                                      protect_readbacks_from=protect_readbacks_from)["platforms"]

    def project(self, revision, updated_at, *, schema_version=WEEKLY_CHECKPOINT_VERSION, legacy_receipt_counts=None):
        content.timestamp(updated_at)
        require(type(revision) is int and revision > 0, "invalid state revision")
        require(schema_version in (*SUPPORTED_SCHEMA_VERSIONS, WEEKLY_CHECKPOINT_VERSION),
                "unsupported workflow checkpoint schema version")
        state = {"schema_version": schema_version, "work_id": self.intake["work_id"], "mode": "offline_mock",
                 "workflow": "weekly", "revision": revision, "updated_at": updated_at,
                 "records": self.records, "subjects": {}}
        legacy_receipt_counts = legacy_receipt_counts or {}
        if legacy_receipt_counts:
            require(schema_version == WEEKLY_CHECKPOINT_VERSION and all(
                type(count) is int and 0 < count <= len(self.publishing_records.get(day, {}).get("events", ()))
                for day, count in legacy_receipt_counts.items()
            ), "invalid legacy publishing receipt counts")
            state["legacy_receipt_counts"] = legacy_receipt_counts
        report = {**{key: self.intake[key] for key in SCOPE_FIELDS}, "schema_version": schema_version, "days": []}
        summary = self.workflow.status()["subjects"] if self.workflow else {}
        actions = []
        for day in self.dates:
            row = {"date": day, "status": "pending", "topic": None, "notes": [], "platforms": {}}
            report["days"].append(row)
            subject = {"scope": {"date": day}, "research": {"status": "pending"}, "topic_approval": {"status": "pending"},
                       "platforms": {}, "media": {}, **{name: {"status": "not_applicable", "attempts": 0} for name in ("drive", "slack")}}
            state["subjects"][day] = subject
            if day in self.reservations:
                row.update(status="reserved", topic=self.reservations[day]["campaign"], notes=["Preserve the existing campaign."])
                subject.update(research={"status": "not_applicable"}, topic_approval={"status": "not_applicable"})
                for platform in PLATFORMS:
                    row["platforms"][platform] = {"status": "not_applicable"}
                    subject["platforms"][platform] = {
                        **{name: {"status": "not_applicable"} for name in ("writing", "critique", "copy_approval")},
                        "schedule": {"status": "not_applicable", "attempts": 0},
                    }
                continue
            current = summary[day]
            selected = self.screened.get((day, current["source_revision"]))
            if selected:
                row["topic"] = selected["observance"]
                subject["scope"]["observance"] = selected["observance"]
                reference = self.records["content"]
                subject["research"] = {"status": "completed", "artifact": reference}
                receipt = self.workflow.subjects[day]["topic_approval"]
                if receipt:
                    scope = {"scope": receipt["scope"], "source_revision": receipt["source_revision"]}
                    subject["topic_approval"] = approval(receipt, reference, content.content_digest(scope))
            elif current["source_revision"]:
                subject["research"] = {"status": "blocked", "reason": "The date needs a verified and screened topic."}
            if day in self.plan["skips"]:
                require(not self.publishing_records.get(day, {}).get("events"), "a previously attempted date needs reconciliation before skipping")
                row.update(status="held", notes=["Skipped at the owner's request."])
            else:
                protect_from = legacy_receipt_counts.get(day, 0) if schema_version == WEEKLY_CHECKPOINT_VERSION else None
                self.day_actions(day, current, subject, row, actions, protect_readbacks_from=protect_from)
            for platform, item in current["items"].items():
                operation = row["platforms"].setdefault(platform, {"status": "blocked" if row["status"] == "held" else "pending"})
                steps = subject["platforms"].setdefault(platform, {
                    "schedule": {"status": operation["status"], "attempts": 0},
                })
                if operation["status"] == "blocked" and "reason" not in steps["schedule"]:
                    steps["schedule"]["reason"] = row["notes"][0]
                strict = self.records["content"]
                approved = item.get("approved_copy")
                steps.update(writing={"status": "completed", "artifact": strict} if item.get("current_draft") else {"status": "pending"},
                             critique={"status": "passed", "artifact": strict} if item["stage"] in {"copy_approval", "approved"} else {"status": "pending"},
                             copy_approval=approval(approved["approval"], strict, approved["digest"]) if approved else {"status": "pending"})
        report["archive_ref"] = self.work.archive_reference(state)
        return state, report, sorted(actions, key=lambda action: action["step"] != "reconcile_schedule")

    def day_actions(self, day, current, subject, row, actions, *, protect_readbacks_from):
        def action(step, **fields):
            actions.append({"date": day, "step": step, **fields})

        if not row["topic"]:
            require(not self.publishing_records.get(day, {}).get("events"), "a previously attempted date needs reconciliation before changing its topic")
            if current["source_revision"]:
                row.update(status="held", notes=[subject["research"]["reason"]])
            action("research", source_ref=self.records["weekly_input"])
            return
        pending = {}
        for platform, item in current["items"].items():
            stage = item["stage"]
            if stage == "approved":
                continue
            pending[platform] = item
            if item["remediation"] or stage in {"research_hold", "retry_exhausted", "human_hold"}:
                row["status"] = "held"
                row["notes"].append(f"{platform.capitalize()} needs review or remediation.")
            fields = {"plan_ref": self.records["weekly_plan"], "source_revision": current["source_revision"]}
            if stage != "topic_approval":
                fields = {"platform": platform, "content_ref": self.records["content"]}
            if stage != "topic_approval" or not any(a["step"] == stage and a["date"] == day for a in actions):
                action(stage, **fields)
        attempts = self.publishing_records.get(day, {}).get("events", [])
        if pending:
            scoped_amendment = all(item.get("amendment_pending") for item in pending.values())
            require(not attempts or scoped_amendment and all(event["platform"] not in pending for event in attempts),
                    "a previously attempted platform needs reconciliation before changing copy")
            if not scoped_amendment:
                return
        request = image.build_request(self.workflow, day)
        media, reference = self.media(day, request)
        if pending and (not media or media["stage"] != "image_approved"):
            require(not attempts, "preserve and reconcile attempted schedules before changing their approved media")
            return
        if (request["stage"] == "held" and not pending) or (media and media["stage"] == "image_held"):
            row.update(status="held", notes=[request.get("reason") or media.get("reason", "Image review found a defect.")])
            action("resolve_image", content_ref=self.records["content"])
        elif not media:
            action("prepare_image", content_ref=self.records["content"])
        elif media["stage"] != "image_approved":
            action(media["stage"], media_ref=reference)
        if media and "candidate_digest" in media:
            checked = media["stage"] in {"image_approval", "image_approved"}
            subject["media"]["still"] = {
                "kind": "image", "preparation": {"status": "completed", "artifact": reference},
                "review": {"status": "passed", "artifact": reference} if checked else {"status": "pending"},
                "approval": approval(media.get("approval"), reference, media["candidate_digest"]),
            }
        if media and media["stage"] == "image_approved":
            digest = media["candidate"]["sha256"]
            other_days = [key[:-6] for key, ref in self.records["media"].items()
                          if key.endswith(".image") and key != f"{day}.image" and ref["sha256"] == digest]
            if other_days and self.publishing_records.get(day, {}).get("events"):
                require(not any(self.publishing_records.get(other, {}).get("events") for other in other_days),
                        "scheduling receipts reuse the same daily image across multiple dates")
            if other_days and not self.publishing_records.get(day, {}).get("events"):
                row.update(status="held", notes=["Daily image bytes are also assigned to another date."])
                action("resolve_image", media_ref=reference)
                return
            row["image_sha256"] = digest
        operations = self.scheduling(day, media, protect_readbacks_from=protect_readbacks_from)
        if media and media["stage"] == "image_approved" and not operations and not pending:
            action("schedule_preflight", media_ref=reference)
        for platform, operation in operations.items():
            stage = operation["stage"]
            ref = self.records["publishing"][day]
            schedule = schedule_state(operation, self.publishing_records[day], ref, publishing.MAX_ATTEMPTS)
            subject["platforms"][platform] = {"schedule": schedule}
            result = {"status": stage, "readback_coverage": publishing.readback_coverage(operation)}
            row["platforms"][platform] = result
            if plan := operation.get("payload", {}).get("disclosure_plan"):
                result["disclosure_plan"] = plan
            if verification := operation.get("disclosure_verification"):
                result["disclosure_verification"] = verification
            if stage != "blocked":
                result["operation_id"] = operation["operation_id"]
            if intent := operation.get("schedule_intent"):
                result["schedule_intent_id"] = intent["id"]
            if stage in publishing.VERIFIED:
                result.update(planner_id=operation["planner_id"], scheduled_at=operation["payload"]["scheduled_at"], readback_ref=ref)
            if stage == "published_verified":
                result.update(post_id=operation["post_id"], published_at=operation["published_at"])
            if platform in pending:
                continue
            if conflict := operation.get("readback_conflict"):
                result["readback_conflict"] = conflict
                row["notes"].append(f"{platform.capitalize()}: {conflict}")
                action("review_schedule_readback", platform=platform, publishing_ref=ref)
            elif verification and operation.get("verification_issue"):
                action("review_disclosure", platform=platform, publishing_ref=ref)
                row["notes"].append(f"{platform.capitalize()}: {operation['verification_issue']}")
            elif stage not in publishing.VERIFIED:
                next_step = {"submitted_unverified": "reconcile_schedule", "retry_exhausted": "review_retry_limit",
                             "blocked": "schedule_preflight", "ready": "mock_schedule", "retry_ready": "mock_schedule"}[stage]
                action(next_step, platform=platform, publishing_ref=ref)
                if schedule.get("reason"):
                    row["notes"].append(f"{platform.capitalize()}: {schedule['reason']}")
        if operations:
            stages = [operation["stage"] for operation in operations.values()]
            published = stages.count("published_verified")
            queued = stages.count("scheduled_verified")
            if published:
                row["status"] = "published_verified" if published == len(PLATFORMS) else "partially_published"
            elif queued:
                row["status"] = "scheduled_verified" if queued == len(PLATFORMS) else "partially_verified"
            elif any(stage in {"submitted_unverified", "retry_ready", "retry_exhausted"} for stage in stages):
                row["status"] = "schedule_unresolved"
            else:
                row["status"] = "ready" if stages == ["ready", "ready"] else "held"

    def plan_for_review(self, state, report):
        rows = []
        for result in report["days"]:
            day = result["date"]
            row = {"date": day, "topic": result["topic"], "objective": self.intake["objective"]}
            if day in self.reservations or day in self.plan["skips"]:
                row["status"] = "reserved" if day in self.reservations else "skipped"
            else:
                subject = state["subjects"][day]
                brief = self.workflow.current_research(day)
                revision = brief["revision"] if brief else None
                proposal = next((entry for entry in self.plan["days"].get(day, []) if entry["source_revision"] == revision), None)
                if proposal:
                    row.update(status=subject["topic_approval"]["status"], source_revision=revision,
                               selected=proposal["selected"], alternates=proposal.get("alternates", []))
                else:
                    row.update(status="held" if brief else "pending", notes=result["notes"])
            rows.append(row)
        return rows


def load_run(work, state):
    run = WeeklyRun(work, state["records"])
    rebuilt, report, actions = run.project(state["revision"], state["updated_at"], schema_version=state["schema_version"],
                                           legacy_receipt_counts=state.get("legacy_receipt_counts"))
    require(rebuilt == state and work.read(report["archive_ref"]) == state, "checkpoint differs from replayed evidence")
    return run, report, actions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="authorized local work directory")
    parser.add_argument("manifest", nargs="?", help="work-relative JSON manifest to commit")
    parser.add_argument("--expect-revision", type=int)
    parser.add_argument("--learning-queue", type=Path, help="review the saved run in this local incident queue")
    parser.add_argument("--learning-evidence", choices=("replay", "recorded"), default="replay")
    args = parser.parse_args()
    try:
        work = WorkRecord(args.directory)
        previous = work.load()
        if args.manifest is None:
            require(previous is not None, "work record has no checkpoint")
            require(args.expect_revision is None, "a revision expectation requires a manifest")
            run, report, actions = load_run(work, previous)
            revision = previous["revision"]
            state = previous
        else:
            revision = previous["revision"] + 1 if previous else 1
            require(args.expect_revision == revision - 1, f"expected current revision {revision - 1}")
            manifest = json.loads(work.path(args.manifest).read_bytes())
            run = WeeklyRun(work, manifest)
            legacy_receipt_counts = None
            if previous:
                old, _, _ = load_run(work, previous)
                run.check_successor(old)
                legacy_receipt_counts = previous.get("legacy_receipt_counts")
                if previous["schema_version"] in SUPPORTED_SCHEMA_VERSIONS:
                    legacy_receipt_counts = {day: len(record["events"]) for day, record in old.publishing_records.items()
                                             if record["events"]}
            state, report, actions = run.project(revision, datetime.now(timezone.utc).isoformat(),
                                                 legacy_receipt_counts=legacy_receipt_counts)
            work.commit(previous, state)
        if args.learning_queue:
            from workflow_learning import after_checkpoint
            after_checkpoint(work, state, run, report, args.learning_queue, args.learning_evidence)
        print(json.dumps({"revision": revision, "plan": run.plan_for_review(state, report), "report": report,
                          "next_actions": actions}, ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, StopIteration) as exc:
        print(f"Weekly workflow rejected: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
