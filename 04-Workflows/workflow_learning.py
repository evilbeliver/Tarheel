"""Review saved work and manage a local, human-gated improvement queue."""

import argparse
from copy import deepcopy
from datetime import datetime
from functools import lru_cache
import json
from pathlib import Path
import re
import sys

from content_workflow import content_digest, require, timestamp
from learning_evidence import PATTERNS, VERIFIED_SCHEDULES, collect
from workflow_state import WorkRecord


DEFAULT_QUEUE = Path(__file__).resolve().parents[1] / "06-Quality/Incidents/workflow-learning"
DECISIONS = ("approve", "request_revision", "one_off", "dismiss")
PROPOSALS = {
    "photo_recovery": ("Resume the exact authorized originals", ["04-Workflows/dog_story_rules.py", "04-Workflows/Dog-Stories/Local-Records.md"],
                       "Review the attachment binding and recover only outstanding originals using the saved IDs.",
                       "Replay an expired or failed transfer, resume the same attachments, and compare the unchanged copy approvals."),
    "render_recovery": ("Reconcile the deterministic render", ["04-Workflows/image_workflow.py"],
                        "Recover the existing render against the saved original and layout scope.",
                        "Replay an interrupted render and verify one unchanged candidate."),
    "drive_readback_retry": ("Verify the already written document", ["04-Workflows/publishing_workflow.py"],
                             "Use the known document ID for bounded read-only verification.",
                             "Replay a rate-limited Docs readback with exact Drive export and with mismatched content."),
    "adoption_bio_exception": ("Check public adoption bio readiness", ["04-Workflows/dog_story_rules.py"],
                               "Report missing same-dog bios for website readiness.",
                               "Replay a missing link and keep the default eligibility hold."),
    "approved_copy_unavailable": ("Preserve the exact approved captions", ["04-Workflows/dog_story_workflow.py", "04-Workflows/workflow_state.py"],
                                 "Check the approval checkpoint and recover the exact caption bytes by revision and digest.",
                                 "Remove the working caption file, restart, and verify the exact approved text without another approval."),
    "approval_requested_again": ("Reuse valid approvals on restart", ["04-Workflows/dog_story_workflow.py", "04-Workflows/Shared/Approval-Gates.md"],
                                "Trace where the resume path lost the current approval and reload its exact scoped receipt.",
                                "Restart with approved copy, resolve a blocked schedule, and count the approval requests and platform writes."),
    "schedule_conflict": ("Resolve the slot and preserve artifact approvals", ["04-Workflows/dog_story_workflow.py", "04-Workflows/weekly_workflow.py"],
                          "Review the timing hold and ask only for the unresolved scheduling decision.",
                          "Replay an occupied slot, clear it, and verify the exact payload once per authorized platform."),
    "schedule_uncertain": ("Reconcile uncertain schedules before retrying", ["04-Workflows/publishing_workflow.py"],
                           "Check that the original intent and verified platform results survive restart before proposing a retry.",
                           "Simulate a lost response and replay a matching planner receipt or a confirmed missing operation without duplicates."),
    "destination_unverified": ("Isolate the unverified handoff destination", ["04-Workflows/Shared/Operator-Reference.md", "04-Workflows/alumni_handoff.py"],
                               "Ask the owner to confirm the exact destination ID and its purpose. Hold the unresolved placement and preserve independent results.",
                               "Mock destination verification and retry an uncertain handoff. Verify one exact match and report any unverified placement as pending."),
    "destination_routing": ("Configure the verified handoff destination", ["04-Workflows/Shared/Operator-Reference.md"],
                            "Add the confirmed destination only to the approved handoff role and workflow.",
                            "Verify one handoff to that exact destination, then simulate a timeout and verify recovery without a duplicate."),
    "handoff_uncertain": ("Reconcile the exact handoff destination", ["04-Workflows/publishing_workflow.py"],
                          "Use the saved intent to identify the original handoff before a retry.",
                          "Simulate an uncertain response and replay one exact match without a duplicate send or upload."),
    "factual_correction": ("Trace the repeatable factual error", ["06-Quality/Evaluators/Factual-Accuracy.md"],
                           "Review the before-and-after evidence and add a scoped validation only where the same error can recur.",
                           "Compare revised output to the source and replay a negative case carrying the same factual error."),
    "copy_revision": ("Review a reusable writing pattern", ["06-Quality/Evaluators/Storytelling.md"],
                      "Capture the approved before-and-after as an example for the affected workflow and review gate.",
                      "Review several comparable drafts for the same improvement with varied wording."),
    "image_defect": ("Check the image defect at review", ["06-Quality/Evaluators/Image-Quality.md", "04-Workflows/image_workflow.py"],
                     "Use the saved candidate and correction to identify the smallest objective review check.",
                     "Compare the original and corrected candidates for identity, framing, layout, logo and approved bytes."),
    "image_direction": ("Review an optional layout pattern", ["04-Workflows/Image-Workflow.md"],
                        "Use the approved correction to propose a layout option for similar stories.",
                        "Review a comparable layout against authorized originals, visible heads, branding and current approval."),
    "content_attempt_failed": ("Review the interrupted content stage", ["04-Workflows/Content-Workflow.md"],
                               "Trace the failed stage and preserve any independent completed evidence during recovery.",
                               "Replay the recorded failure and verify that only its affected scope needs recovery."),
}


def open_store(path):
    path = Path(path)
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return WorkRecord(path)


def save(store, previous, updated):
    if previous == updated:
        return
    updated["revision"] = previous["revision"] + 1 if previous else 1
    store.commit(previous, updated)


def checked_store(store):
    state = store.load()
    if state:
        require(store.read(store.archive_reference(state)) == state, "learning record differs from its archive")
    return state


def run_context(work):
    state = work.load()
    require(state, "the work record has no saved checkpoint")
    if state["workflow"] == "dog_story":
        from dog_story_workflow import load_run
        run, review = load_run(work, state)
    else:
        from weekly_workflow import load_run
        run, review, _ = load_run(work, state)
    return state, run, review


def origin(run, state, work, kind):
    dog = state["workflow"] == "dog_story"
    return {"workflow": state["workflow"], "owner": run.policy["owner"] if dog else run.plan["owner"],
            "work_id": state["work_id"], "intake": run.intake["event_id"] if dog else state["work_id"],
            "work_directory": str(work.root), "evidence_kind": kind,
            "story_type": run.intake.get("story") if dog else None}


def feedback_signals(work, state):
    path = work.path(".learning")
    saved = checked_store(WorkRecord(path)) if path.is_dir() else None
    signals = {}
    for item in (saved or {}).get("events", []):
        reference = item["reference"]
        feedback = work.read(reference)
        require(feedback["evidence_kind"] == item["evidence_kind"], "feedback evidence kind differs from the saved receipt")
        if feedback["subject"] not in state["subjects"]:
            continue
        if earlier_id := feedback.get("recovers"):
            work.bytes(feedback["after"])
            signals[earlier_id].update(status="recovered", after=feedback["after"])
            continue
        stage, expected, observed, category = PATTERNS[feedback["pattern"]]
        signals[item["id"]] = {"pattern": feedback["pattern"], "stage": stage, "category": category, "subject": feedback["subject"],
               "scope": feedback.get("scope", "story"), "reference": reference, "event_id": item["id"],
               "artifact_revision": feedback.get("artifact_revision"), "expected": expected, "observed": observed,
               "status": "recovered" if feedback.get("outcome") == "verified" else "open", "disposition": feedback.get("disposition", "review"),
               "before": feedback.get("before"), "after": feedback.get("after"), "checkpoint": item["checkpoint"],
               "evidence_kind": item["evidence_kind"], "pattern_detail": feedback.get("pattern_detail"),
               **({"destination": feedback["destination"]} if feedback["pattern"] == "destination_routing" else {})}

    return list(signals.values())

def recovery_reference(incident, state, review):
    subject = state["subjects"].get(incident["subject"], {})
    scope = incident["scope"]
    pattern = incident["pattern"]
    if pattern == "destination_unverified" and review.get(scope, {}).get("status") == "verified":
        return state["records"]["publishing"].get(incident["subject"])
    if pattern == "schedule_conflict" and subject.get("platforms", {}).get(scope, {}).get("schedule", {}).get("status") in VERIFIED_SCHEDULES:
        return state["records"]["publishing"].get(incident["subject"])
    if pattern == "image_defect":
        key = scope.removesuffix(".review")
        media_key = key if state["workflow"] == "dog_story" else "still"
        approval = subject.get("media", {}).get(media_key, {}).get("approval", {})
        if approval.get("status") == "approved":
            return approval["receipt"]
    return None


def approved_copy_recovery(work, state, run, signal):
    subject, platform = signal["subject"], signal["scope"]
    original = work.read(signal["checkpoint"])
    first = original["subjects"][subject]["platforms"].get(platform, {}).get("copy_approval", {})
    current = state["subjects"][subject]["platforms"].get(platform, {}).get("copy_approval", {})
    if current.get("status") != "approved" or not first.get("scope_digest"):
        return None
    approved = run.workflow.status()["subjects"][subject]["items"][platform]["approved_copy"]
    if first["scope_digest"] == current.get("scope_digest") == approved["digest"] and (
        signal["artifact_revision"] in (None, approved["draft"]["draft_revision"])
    ):
        return current["receipt"]
    return None


def review_run(work, state, run, review, queue, *, kind="replay"):
    require(kind in {"replay", "recorded"}, "invalid learning evidence kind")
    run_origin = origin(run, state, work, kind)
    checkpoint = work.archive_reference(state)
    queue = Path(queue).resolve()
    require(not queue.is_relative_to(work.root) and not work.root.is_relative_to(queue),
            "keep the learning queue separate from the workflow work directory")
    store = open_store(queue)
    previous = checked_store(store)
    updated = deepcopy(previous) if previous else {"incidents": {}, "proposals": {}}
    by_scope = {}
    for incident in updated["incidents"].values():
        by_scope.setdefault(incident.get("scope_id", incident["id"]), []).append(incident)

    @lru_cache(maxsize=None)
    def has_evidence(path, digest):
        try:
            work.bytes({"path": path, "sha256": digest})
        except (OSError, ValueError):
            return False
        return True

    def shares_checkpoints(incident):
        return "checkpoint" in incident and all(has_evidence(ref["path"], ref["sha256"])
                   for ref in (incident["first_checkpoint"], incident["checkpoint"]))

    observed_ids = set()
    signals = collect(work, state, run, review)
    signals.extend(item for item in feedback_signals(work, state) if item["evidence_kind"] == kind)
    for signal in signals:
        identity = {key: value for key, value in run_origin.items() if key not in {"work_directory", "story_type"}}
        identity.update({key: signal[key] for key in ("pattern", "stage", "subject", "scope", "event_id")})
        if signal["pattern"] == "image_defect":
            identity["artifact_revision"] = signal["artifact_revision"]
        scope_id = content_digest(identity)
        previous_signal = next((item for item in by_scope.get(scope_id, []) if shares_checkpoints(item)), None)
        if previous_signal:
            incident_id = previous_signal["id"]
        elif scope_id in by_scope:
            incident_id = content_digest((scope_id, checkpoint["sha256"]))
        else:
            incident_id = scope_id
        observed_ids.add(incident_id)
        if previous_signal and previous_signal["last_revision"] > state["revision"]:
            continue
        incident = {**run_origin, **signal, "id": incident_id, "last_revision": state["revision"],
                    "checkpoint": checkpoint,
                    "observed_at": previous_signal["observed_at"] if previous_signal else state["updated_at"],
                    "first_checkpoint": previous_signal["first_checkpoint"] if previous_signal else signal.get("checkpoint", checkpoint),
                    "first_reference": previous_signal["first_reference"] if previous_signal else signal["reference"]}
        if incident_id != scope_id:
            incident["scope_id"] = scope_id
        if signal["pattern"] == "approved_copy_unavailable" and signal["status"] == "open":
            recovered = approved_copy_recovery(work, state, run, signal)
            earlier = previous_signal.get("after") if previous_signal else None
            if earlier and has_evidence(earlier["path"], earlier["sha256"]):
                recovered = earlier
            if recovered:
                incident.update(status="recovered", after=recovered)
        if incident["status"] == "recovered" and not incident.get("after"):
            incident["after"] = signal["reference"]
        updated["incidents"][incident_id] = incident
    for incident_id, incident in updated["incidents"].items():
        if incident_id in observed_ids or any(
            incident[key] != run_origin[key] for key in ("work_id", "intake", "owner", "workflow", "evidence_kind")
        ) or not shares_checkpoints(incident):
            continue
        if incident["status"] == "open" and state["revision"] >= incident["last_revision"]:
            if recovered := recovery_reference(incident, state, review):
                incident.update(status="recovered", after=recovered, checkpoint=checkpoint,
                                last_revision=state["revision"], work_directory=str(work.root))
        observed_ids.add(incident_id)

    update_proposals(updated)
    save(store, previous, updated)
    return review_report(updated, run_origin, observed_ids)


def update_proposals(updated):
    groups = {}
    for incident in updated["incidents"].values():
        if incident.get("disposition") == "one_off":
            continue
        dimensions = tuple(incident[key] for key in ("owner", "workflow", "stage", "pattern", "evidence_kind"))
        group = (*dimensions, incident.get("pattern_detail"),
                 content_digest(incident["destination"]) if "destination" in incident else None)
        if incident["category"] in {"writing", "factual", "editorial"}:
            group += (incident.get("story_type"),)
        groups.setdefault(group, []).append(incident)
    for group, incidents in groups.items():
        owner, workflow, stage, pattern, evidence_kind, detail, _, *story_types = group
        if incidents[0]["category"] in {"writing", "factual", "editorial"} and not (
            (detail and len({(item["work_id"], item["intake"]) for item in incidents}) > 1)
            or any(item.get("disposition") == "reusable" for item in incidents)
        ):
            continue
        proposal_id = content_digest(group)
        title, paths, change, test = PROPOSALS[pattern]
        if pattern in {"schedule_conflict", "destination_unverified"}:
            excluded = "weekly_workflow.py" if workflow == "dog_story" else "dog_story_workflow.py"
            paths = [path for path in paths if not path.endswith(excluded)]
        if workflow == "weekly" and pattern in {"approved_copy_unavailable", "approval_requested_again"}:
            paths = ["04-Workflows/weekly_workflow.py", "04-Workflows/workflow_state.py"]
        scope = {"workflow": workflow, "stage": stage, "pattern": pattern, "title": title, "affected_files": paths,
                 "change": change, "acceptance_test": test, "cause": "hypothesis", "pattern_detail": detail}
        if "destination" in incidents[0]:
            scope["destination"] = incidents[0]["destination"]
        if story_types and story_types[0]:
            scope["story_type"] = story_types[0]
        proposal = updated["proposals"].setdefault(proposal_id, {"id": proposal_id, "owner": owner,
                    "evidence_kind": evidence_kind, "scope": scope, "scope_digest": content_digest(scope),
                    "status": "awaiting_review", "decisions": []})
        proposal["incident_ids"] = sorted(item["id"] for item in incidents)
        if fix := proposal.get("implementation"):
            proposal["recurrences"] = sorted(item["id"] for item in incidents if [item["work_id"], item["intake"]] not in fix["runs"]
                                             and item.get("observed_at") and datetime.fromisoformat(item["observed_at"]) > datetime.fromisoformat(fix["at"]))


def review_inventory(work, inventory, queue):
    from recorded_evidence import OWNER, inspect

    projection, signals = inspect(work, inventory)
    queue = Path(queue).resolve()
    require(not queue.is_relative_to(work.root) and not work.root.is_relative_to(queue),
            "keep the learning queue separate from the workflow work directory")
    store = open_store(queue)
    previous = checked_store(store)
    updated = deepcopy(previous) if previous else {"incidents": {}, "proposals": {}}
    work_id = projection["work_id"]
    references = projection["evidence"]
    recorded = updated.setdefault("recorded_inventories", {})
    require(work_id not in recorded or recorded[work_id] == references,
            "recorded evidence references differ from the inventory already reviewed")
    recorded[work_id] = references
    context = {"owner": OWNER, "workflow": projection["workflow"], "work_id": work_id,
               "intake": work_id, "evidence_kind": "recorded", "evidence_source": "historical_operator_receipts",
               "work_directory": str(work.root), "story_type": None}
    observed_ids = set()
    for signal in signals:
        incident_id = content_digest((work_id, context["evidence_source"], signal["pattern"], signal["event_id"]))
        observed_ids.add(incident_id)
        updated["incidents"][incident_id] = {**context, **signal, "id": incident_id,
                                            "first_reference": signal["reference"], "observed_at": None}
    update_proposals(updated)
    save(store, previous, updated)
    return {**review_report(updated, context, observed_ids), "projection": projection}


def review_report(data, run_origin, observed_ids):
    return {"work_id": run_origin["work_id"], "evidence_kind": run_origin["evidence_kind"],
            "incidents": [data["incidents"][key] for key in sorted(observed_ids)],
            "proposals": [item for item in data["proposals"].values() if observed_ids.intersection(item["incident_ids"])]}


def capture_feedback(work, state, run, filename, kind):
    reference = work.reference(filename)
    feedback = work.read(reference)
    require({"id", "actor", "pattern", "subject", "evidence_kind", "evidence_id", "expected", "observed"} <= feedback.keys()
            and feedback["id"] and feedback["evidence_id"] and feedback["expected"] and feedback["observed"]
            and feedback["evidence_kind"] == kind and feedback["pattern"] in PATTERNS
            and feedback["subject"] in state["subjects"] and feedback["actor"] in run.ledger["roles"]["human"],
            "feedback requires a scoped pattern, evidence, and an authorized human reviewer")
    disposition = feedback.get("disposition", "review")
    require(disposition in {"review", "one_off", "reusable"}, "unknown feedback disposition")
    for key in ("scope", "pattern_detail", "id"):
        if key in feedback:
            require(isinstance(feedback[key], str) and re.fullmatch(r"[A-Za-z0-9._:-]{1,100}", feedback[key]),
                    f"feedback {key} must be a label rather than quoted source text")
    if feedback["pattern"] == "destination_routing":
        destination = feedback.get("destination", {})
        require(feedback["actor"] == origin(run, state, work, kind)["owner"] and destination.keys() == {"service", "id", "role"}
                and destination["service"] in {"slack", "drive"}
                and all(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,100}", value) for value in destination.values()),
                "destination routing needs owner evidence for an exact service, destination ID, and role")
    require(feedback.get("outcome") in {None, "verified"} and (feedback.get("outcome") is None or feedback.get("after")),
            "verified corrections require an after-artifact reference")
    if disposition == "reusable":
        require(feedback["actor"] == origin(run, state, work, kind)["owner"], "the owner must authorize carry-forward direction")
    for key in ("before", "after"):
        if feedback.get(key):
            work.bytes(feedback[key])
    work.retain(reference)
    store = open_store(work.path(".learning"))
    previous = checked_store(store)
    updated = deepcopy(previous) if previous else {"events": []}
    item = next((event for event in updated["events"] if event["id"] == feedback["id"]), None)
    if item:
        require(item["reference"] == reference, "feedback event ID already identifies different evidence")
        return
    if earlier_id := feedback.get("recovers"):
        earlier = next((signal for signal in feedback_signals(work, state) if signal["event_id"] == earlier_id), None)
        require(earlier and earlier["status"] == "open" and feedback.get("outcome") == "verified"
                and earlier["pattern"] == feedback["pattern"] and earlier["subject"] == feedback["subject"]
                and earlier["scope"] == feedback.get("scope", "story") and earlier["evidence_kind"] == kind,
                "recovery must verify an open feedback incident in the same evidence scope")
    updated["events"].append({"id": feedback["id"], "reference": reference, "checkpoint": work.archive_reference(state),
                               "evidence_kind": kind})
    save(store, previous, updated)


def owner_receipt(proposal, args):
    require(args.actor == proposal["owner"] and args.evidence, "this decision requires the configured owner's evidence")
    require(args.digest == proposal["scope_digest"], "the proposal scope changed; review the current digest")
    timestamp(args.at)
    return {"actor": args.actor, "evidence_id": args.evidence, "at": args.at, "scope_digest": args.digest}


def change_proposal(store, args):
    previous = checked_store(store)
    require(previous and args.proposal in previous["proposals"], "proposal not found")
    updated = deepcopy(previous)
    proposal = updated["proposals"][args.proposal]
    receipt = owner_receipt(proposal, args)
    if args.command == "decide":
        require(proposal["status"] in {"awaiting_review", "revision_requested"}, "the proposal has a recorded decision")
        require(proposal["status"] != "revision_requested" or args.decision in {"one_off", "dismiss"},
                "submit a new scoped revision before approving this proposal")
        proposal["decisions"].append({**receipt, "decision": args.decision})
        proposal["status"] = {"approve": "approved", "request_revision": "revision_requested",
                              "one_off": "one_off", "dismiss": "dismissed"}[args.decision]
    elif args.command == "revise":
        require(proposal["status"] == "revision_requested", "revision requires a recorded request from the owner")
        revision = json.loads(args.file.read_text())
        fields = {"title", "affected_files", "change", "acceptance_test"}
        require(isinstance(revision, dict) and revision.keys() == fields and all(revision.values()),
                "provide a title, affected files, change and acceptance test for the revised proposal")
        paths = revision["affected_files"]
        require(isinstance(paths, list) and all(isinstance(path, str) and path and not Path(path).is_absolute()
                and ".." not in Path(path).parts for path in paths), "affected files must be repository-relative paths")
        scope = {**proposal["scope"], **revision}
        proposal.setdefault("prior_scopes", []).append(proposal["scope"])
        proposal.update(scope=scope, scope_digest=content_digest(scope), status="awaiting_review")
    elif args.command == "implemented":
        require(proposal["status"] == "approved" and args.change and args.test_evidence,
                "implementation requires an approved proposal, change reference and passing test evidence")
        require(datetime.fromisoformat(args.at) >= datetime.fromisoformat(proposal["decisions"][-1]["at"]),
                "implementation evidence predates approval")
        runs = sorted({(updated["incidents"][key]["work_id"], updated["incidents"][key]["intake"]) for key in proposal["incident_ids"]})
        proposal.update(status="implemented", implementation={**receipt, "change": args.change, "passing_tests": args.test_evidence,
                        "runs": [list(run) for run in runs]}, recurrences=[])
    else:
        require(proposal["status"] in {"implemented", "verified"}, "verify a fix only after implementation and passing tests")
        work = WorkRecord(args.work)
        state, run, review = run_context(work)
        context = origin(run, state, work, proposal["evidence_kind"])
        fix = proposal["implementation"]
        require(context["owner"] == proposal["owner"] and context["workflow"] == proposal["scope"]["workflow"]
                and (not proposal["scope"].get("story_type") or context["story_type"] == proposal["scope"]["story_type"])
                and [context["work_id"], context["intake"]] not in fix["runs"]
                and datetime.fromisoformat(args.at) >= datetime.fromisoformat(state["updated_at"]) > datetime.fromisoformat(fix["at"]),
                "fix verification requires a later checkpoint from a separate run in the approved workflow")
        signals = collect(work, state, run, review) + [item for item in feedback_signals(work, state)
                                                      if item["evidence_kind"] == context["evidence_kind"]]
        require(not any(all(item.get(key) == proposal["scope"].get(key) for key in ("pattern", "stage", "pattern_detail", "destination"))
                        and item.get("disposition") != "one_off" for item in signals),
                "the same failure recurred in this run")
        proof = work.reference(args.proof)
        checks = work.read(proof)
        require(checks.get("scope_digest") == proposal["scope_digest"] and checks.get("result") == "passed"
                and checks.get("checkpoint") == work.archive_reference(state) and checks.get("evidence_kind") == proposal["evidence_kind"],
                "record passing scoped verification evidence for this exact checkpoint")
        confirmation = {**receipt, **context, "checkpoint": work.archive_reference(state), "proof": proof}
        verifications = proposal.setdefault("verifications", [])
        if not any((item["work_id"], item["intake"]) == (context["work_id"], context["intake"]) for item in verifications):
            verifications.append(confirmation)
        proposal["status"] = "verified"
    save(store, previous, updated)
    return proposal


def overview(data):
    result = {}
    for kind in ("replay", "recorded"):
        incidents = [item for item in data["incidents"].values() if item["evidence_kind"] == kind]
        proposals = [item for item in data["proposals"].values() if item["evidence_kind"] == kind]
        groups = {}
        for item in incidents:
            if item["category"] == "editorial" or item.get("disposition") == "one_off":
                continue
            key = (item["owner"], item["workflow"], item["stage"], item["pattern"], item.get("pattern_detail"))
            groups.setdefault(key, set()).add((item["work_id"], item["intake"]))
        result[kind] = {"repeat_failures": sum(len(runs) > 1 for runs in groups.values()),
                        "repeated_approval_requests": sum(item["pattern"] == "approval_requested_again" for item in incidents),
                        "fixes_verified_on_later_runs": sum(item["status"] == "verified" and not item.get("recurrences") for item in proposals)}
    return result


def after_checkpoint(work, state, run, review, queue, kind):
    """Review a committed checkpoint without making queue availability a posting gate."""
    try:
        review_run(work, state, run, review, queue, kind=kind)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        print(f"Learning review pending for saved revision {state['revision']}: {exc}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, default=DEFAULT_QUEUE)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("review", "capture"):
        command = commands.add_parser(name)
        command.add_argument("work", type=Path)
        command.add_argument("--kind", choices=("replay", "recorded"), default="replay")
        if name == "review":
            command.add_argument("--inventory", type=Path, help="operator-verified historical evidence inventory")
        if name == "capture":
            command.add_argument("file", help="work-record-relative feedback JSON file")
    commands.add_parser("list")
    task = commands.add_parser("task", help="print a VS Code implementation prompt for an approved proposal")
    task.add_argument("proposal")
    for name in ("decide", "revise", "implemented", "verify"):
        command = commands.add_parser(name)
        command.add_argument("proposal")
        for field in ("actor", "evidence", "digest", "at"):
            command.add_argument(f"--{field}", required=True)
        if name == "decide":
            command.add_argument("decision", choices=DECISIONS)
        elif name == "revise":
            command.add_argument("file", type=Path)
        elif name == "implemented":
            command.add_argument("--change", required=True)
            command.add_argument("--test-evidence", required=True)
        else:
            command.add_argument("work", type=Path)
            command.add_argument("proof", help="work-relative JSON file with a digest-bound verification result")
    args = parser.parse_args()
    try:
        if args.command in {"review", "capture"}:
            work = WorkRecord(args.work)
            inventory = getattr(args, "inventory", None)
            if inventory:
                require(args.kind == "recorded", "historical inventory review requires explicit recorded mode")
                result = review_inventory(work, json.loads(inventory.read_bytes()), args.queue)
            else:
                state, run, review = run_context(work)
                if args.command == "capture":
                    capture_feedback(work, state, run, args.file, args.kind)
                result = review_run(work, state, run, review, args.queue, kind=args.kind)
        else:
            store = WorkRecord(args.queue)
            if args.command == "list":
                data = checked_store(store) or {"incidents": {}, "proposals": {}}
                result = {**data, "measures": overview(data)}
            elif args.command == "task":
                proposal = (checked_store(store) or {}).get("proposals", {}).get(args.proposal)
                require(proposal and proposal["status"] == "approved", "a VS Code task requires an owner-approved proposal")
                result = {"proposal_id": proposal["id"], "scope_digest": proposal["scope_digest"],
                          "implementation_prompt": proposal["scope"], "approval": proposal["decisions"][-1],
                          "incident_ids": proposal["incident_ids"]}
            else:
                result = change_proposal(store, args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        print(f"Learning review rejected: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
