"""Replay a Tarheel content work record and report its current text handoffs."""

import argparse
from copy import deepcopy
from datetime import date, datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import parse_qsl, urlsplit


PLATFORMS = ("facebook", "instagram")
MAX_ATTEMPTS = 3
MANDATORY = {"F1", "F2", "F3", "F4", "F5", "F6", "P1", "P2", "P3"}
EDITORIAL = {"B1", "S1", "H1"}
URL = re.compile(r"https?://[^\s<>]+")
WRAPPED_URL = re.compile(r"\]\(\s*https?://|<https?://", re.IGNORECASE)
HASHTAG = re.compile(r"(?<!\w)#(\w+)")
# Matches the effective date and caption route in Foundation's Media disclosure rule.
DISCLOSURE_EFFECTIVE_AT = datetime.fromisoformat("2026-12-07T00:00:00-05:00")
AI_DISCLOSURE_SENTENCE = "Image generated with AI."


class WorkflowError(ValueError):
    """An event cannot be accepted into the work record."""


def require(condition, message):
    if not condition:
        raise WorkflowError(message)


def content_digest(draft):
    data = json.dumps(draft, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(data.encode("utf-8")).hexdigest()


def timestamp(value):
    parsed = datetime.fromisoformat(value)
    require(parsed.utcoffset() is not None, "timestamp requires an explicit offset")


def valid_receipt(event, earliest=None):
    require(isinstance(event.get("evidence_id"), str) and event["evidence_id"].strip(),
            "human decision or resume requires an evidence ID")
    timestamp(event["at"])
    if earliest is not None:
        require(datetime.fromisoformat(event["at"]) >= datetime.fromisoformat(earliest),
                "human decision predates its Research evidence")


def clean_links(caption):
    return {link.rstrip(".,!?:;)") for link in URL.findall(caption)}


def publisher_ready_links(caption):
    return not WRAPPED_URL.search(caption)


def has_caption_disclosure(caption):
    return caption.rstrip("\r\n").splitlines()[-1:] == [AI_DISCLOSURE_SENTENCE]


def dog_links(brief, scope):
    return [
        link for link in brief["dog"]["verified_public_links"]
        if link.get("dog_id") is None or link["dog_id"] in scope["dog_ids"]
    ]


def adoption_links(brief, scope):
    return {
        link["url"] for link in dog_links(brief, scope)
        if link["purpose"] == "adoption_bio" and link.get("dog_id") in scope["dog_ids"]
    }


def required_bios_present(brief, scope, links):
    pages = {}
    for link in dog_links(brief, scope):
        if link["purpose"] != "adoption_bio" or link.get("dog_id") not in scope["dog_ids"] or link["url"] not in links:
            continue
        parsed = urlsplit(link["url"])
        path = parsed.path.rstrip("/")
        if parsed.scheme == "https" and parsed.hostname and path and not parsed.username and not parsed.password:
            query = tuple(sorted((key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
                                 if not key.casefold().startswith("utm_")
                                 and key.casefold() not in {"fbclid", "gclid", "tracking"}))
            key = (parsed.hostname.removeprefix("www."), path, query)
            pages.setdefault(key, set()).add(link["dog_id"])
    linked_dogs = {next(iter(dogs)) for dogs in pages.values() if len(dogs) == 1}
    return set(scope["dog_ids"]) <= linked_dogs


def writing_brief(brief, scope):
    """Project only the evidence and scoped holds needed to write public copy."""
    def fields(record, *keys):
        return {key: record[key] for key in keys if key in record}

    result = fields(brief, "work_id", "revision", "as_of", "workflow", "result")
    result["sources"] = []
    for source in brief["sources"]:
        source_fields = fields(source, "id", "type", "access_scope", "source_date", "lookup_time")
        if source.get("access_scope") == "public" and "locator" in source:
            source_fields["locator"] = source["locator"]
        result["sources"].append(source_fields)
    result["public_facts"] = [fields(fact, "id", "text", "source_ids", "dog_id", "dog_ids", "verified_public_urls")
                              for fact in brief["public_facts"]]
    result["findings"] = [fields(finding, "scope", "held_step", "severity") for finding in brief["findings"]]
    result["handoff"] = {"advance": "Use the verified facts within the cleared writing scope.",
                         "human_gate": "copy_approval_after_critique", "held_work": result["findings"]}
    if brief["workflow"] == "weekly":
        result["weekly_days"] = [fields(row, "date", "observance", "source_ids", "objective", "proposed_angle", "eligible_for_topic_review")
                                 for row in brief["weekly_days"] if row["date"] == scope["date"]]
    else:
        dog = brief["dog"]
        for projected, fact in zip(result["public_facts"], brief["public_facts"]):
            projected.update(fields(fact, "story_role", "fit"))
        result["dog"] = fields(dog, "status", "effective_date", "channel_prefix", "status_source_ids",
                               "preparation_permission_source_ids", "story_focus")
        result["dog"]["identities"] = [fields(identity, "id", "name") for identity in dog["identities"] if identity["id"] in scope["dog_ids"]]
        result["dog"]["verified_public_links"] = [fields(link, "purpose", "url", "dog_id", "source_ids") for link in dog_links(brief, scope)]
    return result


def selected_scope(subject, brief):
    scope = deepcopy(subject["request"]["scope"])
    if brief["workflow"] == "weekly":
        matches = [row for row in brief["weekly_days"] if row["date"] == scope["date"]]
        require(len(matches) == 1, "Research must account for the requested weekly date exactly once")
        return {**scope, "observance": matches[0].get("observance")}, matches[0]
    return scope, None


def eligibility(brief, scope, row, platform):
    if brief["result"] == "blocked":
        return False
    for finding in brief["findings"]:
        if finding["held_step"] in {"writing", "drafting", "research", "source_validation", "topic_approval"}:
            affected = finding["scope"]
            if affected not in PLATFORMS or affected == platform:
                if isinstance(affected, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", affected):
                    if affected != scope.get("date"):
                        continue
                return False
    if row is not None:
        return bool(row.get("eligible_for_topic_review") is True and scope.get("observance"))
    dog = brief["dog"]
    identities = {identity["id"] for identity in dog["identities"]}
    if not set(scope["dog_ids"]) <= identities or not dog.get("status") or not dog.get("effective_date"):
        return False
    if not dog.get("status_source_ids") or not dog.get("preparation_permission_source_ids"):
        return False
    return dog["channel_prefix"] != "3" or required_bios_present(brief, scope, adoption_links(brief, scope))


def validate_brief(brief, work_id, workflow):
    require((brief["work_id"], brief["workflow"]) == (work_id, workflow), "Research work ID or workflow differs")
    require(type(brief["revision"]) is int and brief["revision"] > 0, "invalid Research revision")
    timestamp(brief["as_of"])
    require(brief["result"] in {"ready", "partial", "blocked"}, "invalid Research result")
    require(isinstance(brief["handoff"], dict) and {"advance", "human_gate", "held_work"} <= brief["handoff"].keys(),
            "invalid Research handoff")
    require(isinstance(brief["findings"], list), "Research findings must be a list")
    source_ids = {source["id"] for source in brief["sources"]}
    require(len(source_ids) == len(brief["sources"]), "duplicate Research source IDs")
    facts = brief["public_facts"]
    require(len({fact["id"] for fact in facts}) == len(facts), "duplicate Research fact IDs")
    for fact in facts:
        require(fact["text"] and fact["source_ids"] and set(fact["source_ids"]) <= source_ids,
                "public fact lacks a trace to the Research sources")
    if workflow == "weekly" and brief["result"] != "blocked":
        dates = [date.fromisoformat(row["date"]) for row in brief["weekly_days"]]
        require(len(set(dates)) == 7 and (max(dates) - min(dates)).days == 6,
                "weekly brief must account for seven consecutive dates")
        for row in brief["weekly_days"]:
            if row.get("eligible_for_topic_review") is True:
                require(row["source_ids"] and set(row["source_ids"]) <= source_ids,
                        "weekly topic lacks a trace to the Research sources")
    elif brief["result"] != "blocked":
        dog = brief["dog"]
        focus = dog.get("story_focus")
        require(focus in {None, "foster_progress", "still_waiting"}, "unknown dog-story focus")
        require(focus != "still_waiting" or dog["status"] == "adoption_ready", "still-waiting focus requires verified adoption availability")
        require(all(fact.get("story_role") in {None, "lead", "context"}
                    and fact.get("fit") in {None, "requirement", "recommendation"} for fact in facts),
                "invalid dog-story fact role or fit classification")
        ids = [identity["id"] for identity in dog["identities"]]
        require(len(ids) == len(set(ids)), "duplicate dog identities in the brief")
        for field in ("status_source_ids", "preparation_permission_source_ids"):
            require(set(dog[field]) <= source_ids, "dog status or permission source is absent")
        for link in dog["verified_public_links"]:
            require(URL.fullmatch(link["url"]) and link["source_ids"] and set(link["source_ids"]) <= source_ids,
                    "verified public link lacks a valid URL or Research source")


def approval_basis(brief, scope, row, eligible):
    if not eligible:
        return None
    source_ids = {sid for fact in brief["public_facts"] for sid in fact["source_ids"]}
    details = row
    if row is None:
        dog = brief["dog"]
        details = {key: dog[key] for key in (
            "identities", "status", "effective_date", "channel_prefix",
            "status_source_ids", "preparation_permission_source_ids",
        )}
        details["verified_public_links"] = dog_links(brief, scope)
        if "story_focus" in dog:
            details["story_focus"] = dog["story_focus"]
        source_ids.update(dog["status_source_ids"] + dog["preparation_permission_source_ids"])
        source_ids.update(sid for link in details["verified_public_links"] for sid in link["source_ids"])
    else:
        source_ids.update(row["source_ids"])
    sources = [
        {key: value for key, value in source.items() if key != "lookup_time"}
        for source in brief["sources"] if source["id"] in source_ids
    ]
    return content_digest({"scope": scope, "details": details, "facts": brief["public_facts"], "sources": sources})


def draft_checks(draft, brief, *, as_of=None):
    """Return mandatory check IDs that can be verified mechanically from the draft."""
    caption = draft["caption"]
    links = clean_links(caption)
    verified = set()
    for fact in brief["public_facts"]:
        verified.update(fact.get("verified_public_urls", []))
    errors = set()
    if brief["workflow"] == "dog_story":
        if draft.get("publisher_ready") is True and not publisher_ready_links(caption):
            errors.add("P1")
        verified.update(link["url"] for link in dog_links(brief, draft["scope"]))
        if brief["dog"]["channel_prefix"] == "3" and not required_bios_present(brief, draft["scope"], links):
            errors.add("F4")
    target = draft["cta"].get("target")
    if links - verified or (target and target not in verified):
        errors.add("F4")

    tags = [tag.casefold() for tag in HASHTAG.findall(caption)]
    if {"fyp", "viral", "explorepage"} & set(tags):
        errors.add("P2")
    if brief["workflow"] == "weekly" and (
        not 3 <= len(tags) <= 5 or "tarheelweimaranerrescue" not in tags or len(set(tags)) < 2
    ):
        errors.add("P2")
    if draft["platform"] == "instagram" and (
        draft.get("character_count") != len(caption) or len(caption) > 2200
    ):
        errors.add("P3")
    if brief["workflow"] == "weekly" and draft["platform"] == "facebook" and (
        "disclosure_route" in draft or (as_of or datetime.fromisoformat(brief["as_of"])) >= DISCLOSURE_EFFECTIVE_AT
    ):
        route = draft.get("disclosure_route", "caption")
        if route not in {"caption", "ai_flag"} or (route == "caption" and not has_caption_disclosure(caption)):
            errors.add("P1")
    return errors


def check_story_evidence(finding, brief, draft):
    focus = brief.get("dog", {}).get("story_focus")
    if not focus or finding["status"] != "PASS":
        return
    evidence = finding.get("story_evidence", {})
    caption = draft["caption"]

    def quoted(value):
        return isinstance(value, str) and bool(value.strip()) and value in caption

    for role, detail in (("lead", "new observable moment"), ("context", "verified prior context")):
        fact_ids = {fact["id"] for fact in brief["public_facts"] if fact.get("story_role") == role}
        if role == "context" and not fact_ids:
            continue
        item = evidence.get(role, {})
        require(item.get("fact_id") in fact_ids.intersection(draft["fact_ids"]) and quoted(item.get("quote")),
                f"Storytelling PASS must quote the {detail} and cite the matching fact")
        if role == "context":
            connection = evidence.get("connection", "")
            require(isinstance(connection, str) and connection.strip(), "Explain how the new moment connects to prior context")
    if focus == "still_waiting":
        headline = next(line.strip() for line in caption.splitlines() if line.strip())
        require(evidence.get("headline") == headline, "Storytelling PASS must quote the current-status headline")
        require(quoted(evidence.get("bio_invitation")), "Storytelling PASS must quote the dog-specific bio invitation")
        require(quoted(evidence.get("application_step")), "Storytelling PASS must quote the application step")


def critique_decision(report, scope, platform, detected, brief, draft):
    findings = report["findings"]
    by_id = {row["requirement"]: row for row in findings}
    require(by_id.keys() == MANDATORY | EDITORIAL and len(findings) == len(by_id),
            "Critique requires one finding per rubric check")
    failures = set()
    inapplicable = {"P3"} if platform == "facebook" else set()
    if brief["workflow"] == "weekly":
        inapplicable.add("F3")
    if not clean_links(draft["caption"]) and not draft["cta"].get("target") and (
        brief["workflow"] == "weekly" or brief["dog"]["channel_prefix"] != "3"
    ):
        inapplicable.add("F4")
    if brief["workflow"] == "dog_story" and not HASHTAG.search(draft["caption"]):
        inapplicable.add("P2")
    for key, finding in by_id.items():
        severity = "MANDATORY" if key in MANDATORY else "EDITORIAL"
        require(finding["scope"] == {"platform": platform, **scope}, "Critique finding scope differs")
        require(finding["severity"] == severity and finding["status"] in {"PASS", "FAIL", "NOT_APPLICABLE"},
                f"invalid severity or status for {key}")
        require(bool(finding["evidence"]), f"missing Critique evidence for {key}")
        if finding["status"] == "NOT_APPLICABLE":
            require(key in inapplicable, f"required check {key} marked inapplicable")
        if platform == "facebook" and key == "P3":
            require(finding["status"] == "NOT_APPLICABLE", "Instagram count check must be inapplicable on Facebook")
        if finding["status"] == "FAIL":
            require(bool(finding["remediation"]), f"missing remediation for {key}")
            failures.add(key)
    require(detected <= failures, "Critique omitted a mechanically detected mandatory failure")
    check_story_evidence(by_id["S1"], brief, draft)
    result = "REJECTED" if failures & MANDATORY else "REVISE" if failures else "PASS"
    require(report["decision"] == result, "Critique decision contradicts its findings")
    return result


class ContentWorkflow:
    def __init__(self, record):
        self.work_id = record["work_id"]
        self.workflow = record["workflow"]
        require(self.work_id and self.workflow in {"weekly", "dog_story"}, "invalid work ID or workflow")
        self.roles = deepcopy(record["roles"])
        require(self.roles.keys() == {"research", "writing", "critique", "human"} and all(
            isinstance(actors, list) and actors and all(isinstance(actor, str) and actor for actor in actors)
            for actors in self.roles.values()
        ), "role assignments require an explicit list of trusted actor IDs")
        self.subjects = {}
        self.events = {}
        for request in record["subjects"]:
            key = request["id"]
            platforms = request["platforms"]
            require(key and key not in self.subjects, "duplicate or empty subject ID")
            require(platforms and len(platforms) == len(set(platforms)) and set(platforms) <= set(PLATFORMS),
                    "invalid requested platforms")
            require(request["objective"], "subject objective is required")
            research_inputs = request["research_inputs"]
            require(bool(research_inputs["source_scope"]), "authorized Research source scope is required")
            intake = research_inputs["request"]
            if self.workflow == "weekly":
                selected = date.fromisoformat(request["scope"]["date"])
                start, end = (date.fromisoformat(intake[key]) for key in ("start_date", "end_date"))
                require(start <= selected <= end and (end - start).days == 6, "weekly subject must lie in the requested seven-day range")
                require(not any(s["request"]["scope"]["date"] == request["scope"]["date"]
                                for s in self.subjects.values()),
                        "duplicate weekly date scope")
            else:
                require(not self.subjects and request["scope"]["dog_ids"] and request["scope"]["story"],
                        "a dog work record requires one story scope with dog IDs")
                require(intake["story_type"] == request["scope"]["story"] and intake["source_ref"]
                        and intake["intake_authorization"], "dog Research requires source and intake evidence for the requested story")
            self.subjects[key] = {
                "request": deepcopy(request), "briefs": [], "topic_approval": None, "research_failures": 0,
                "items": {platform: {"stage": "research", "eligible": False, "writing_attempts": 0,
                                      "critique_attempts": 0, "drafts": [], "active": None,
                                      "remediation": [], "approval": None} for platform in platforms},
            }
        require(self.subjects, "at least one subject is required")

    def apply(self, event):
        event_id = event["id"]
        require(isinstance(event_id, str) and event_id, "event ID is required")
        fingerprint = content_digest(event)
        if event_id in self.events:
            require(self.events[event_id] == fingerprint, "event ID replay conflicts with the recorded payload")
            return
        role, handler = {
            "research": ("research", self.research),
            "topic_approval": ("human", self.topic_approval),
            "draft": ("writing", self.draft),
            "critique": ("critique", self.critique),
            "copy_approval": ("human", self.copy_decision),
            "copy_feedback": ("human", self.copy_decision),
            "copy_amendment": ("human", self.copy_amendment),
            "attempt_failed": (event.get("step"), self.attempt_failed),
            "resume": ("human", self.resume),
        }.get(event["kind"], (None, None))
        require(handler is not None and role in self.roles and event["actor"] in self.roles[role],
                "event kind or actor is unauthorized")
        subject = self.subjects[event["subject"]]
        handler(subject, event)
        self.events[event_id] = fingerprint

    def research(self, subject, event):
        brief = event["brief"]
        validate_brief(brief, self.work_id, self.workflow)
        require(subject["research_failures"] < MAX_ATTEMPTS, "Research retry limit reached")
        require(brief["revision"] == len(subject["briefs"]) + 1, "Research revision is stale or out of sequence")
        if brief["result"] == "blocked":
            scope, row = subject["request"]["scope"], None
        else:
            scope, row = selected_scope(subject, brief)
        cleared_platforms = event["cleared_platforms"]
        require(isinstance(cleared_platforms, list) and len(cleared_platforms) == len(set(cleared_platforms))
                and set(cleared_platforms) <= subject["items"].keys(), "invalid scoped Research clearance")
        decisions = {}
        for platform in subject["items"]:
            cleared = platform in cleared_platforms
            require(not cleared or eligibility(brief, scope, row, platform),
                    f"Research clearance contradicts evidence for {platform}")
            decisions[platform] = cleared, approval_basis(brief, scope, row, cleared)
        subject["briefs"].append({"brief": deepcopy(brief), "actor": event["actor"]})
        subject["scope"] = scope
        subject["research_failures"] = (
            0 if all(cleared for cleared, _ in decisions.values()) else subject["research_failures"] + 1
        )
        subject["topic_approval"] = None
        subject.pop("weekly_image_baselines", None)
        for platform, item in subject["items"].items():
            cleared, basis = decisions[platform]
            previous_stage = item["stage"]
            item.pop("amendment", None)
            item["eligible"] = cleared
            if item["approval"] and item["approval"]["basis"] == basis and cleared:
                continue
            if item["approval"]:
                item["approval"] = None
                item["writing_attempts"] = 0
            item["active"] = None
            item["critique_attempts"] = 0
            item["basis"] = basis
            if not cleared:
                item["stage"] = "research_hold"
            elif item.get("manual_hold"):
                item["stage"] = "human_hold"
            elif previous_stage in {"retry_exhausted", "human_hold"}:
                item["stage"] = previous_stage
            elif item["writing_attempts"] >= MAX_ATTEMPTS or item.get("exhausted_step"):
                item["stage"] = "retry_exhausted"
            else:
                item["stage"] = "topic_approval" if self.workflow == "weekly" else "writing"

    def topic_approval(self, subject, event):
        require(self.workflow == "weekly", "topic approval is only for weekly work")
        require(event.get("decision") == "approved", "topic approval requires an explicit approved decision")
        require(any(item["stage"] == "topic_approval" for item in subject["items"].values()),
                "no verified topic is awaiting approval")
        latest = subject["briefs"][-1]
        require(event["actor"] != latest["actor"], "topic reviewer must be separate from the preparer")
        require(event["source_revision"] == latest["brief"]["revision"] and event["scope"] == subject["scope"],
                "topic approval must identify the exact Research revision and topic scope")
        valid_receipt(event, earliest=latest["brief"]["as_of"])
        subject["topic_approval"] = deepcopy(event)
        for item in subject["items"].values():
            if item["stage"] == "topic_approval":
                item["stage"] = "writing"

    def draft(self, subject, event):
        draft = event["draft"]
        item = subject["items"][draft["platform"]]
        require(item["stage"] == "writing" and item["writing_attempts"] < MAX_ATTEMPTS,
                "scope is not eligible for Writing or reached its retry limit")
        brief = subject["briefs"][-1]["brief"]
        if self.workflow == "weekly":
            approval = subject["topic_approval"]
            require(approval and approval["source_revision"] == brief["revision"] and approval["scope"] == subject["scope"],
                    "Writing requires topic approval for this exact date and Research revision")
        require((draft["work_id"], draft["source_revision"], draft["scope"], draft["objective"]) ==
                (self.work_id, brief["revision"], subject["scope"], subject["request"]["objective"]),
                "draft work ID, source revision, scope or objective differs")
        require(draft["draft_revision"] == len(item["drafts"]) + 1, "draft revision is stale or out of sequence")
        require(isinstance(draft["caption"], str) and draft["caption"].strip()
                and draft["copy_approval"] == "pending", "expected submitted caption with pending human approval")
        require(draft["fact_ids"] and set(draft["fact_ids"]) <= {fact["id"] for fact in brief["public_facts"]},
                "draft uses fact references outside the current brief")
        require(draft["cta"]["action"] and isinstance(draft["held_items"], list), "draft handoff fields are incomplete")
        require("target" in draft["cta"], "draft CTA is missing its target field")
        if self.workflow == "weekly":
            package = draft["weekly_copy_package"]
            require(all(package[key] == subject["scope"][key] for key in ("date", "observance"))
                    and all(package.get(key) for key in ("objective", "angle", "image_concept", "image_prompt")),
                    "weekly text package is incomplete or belongs to another topic")
        if amendment := item.get("amendment"):
            previous = amendment["draft"]
            changed = {key for key in previous.keys() | draft.keys()
                       if key not in previous or key not in draft or previous[key] != draft[key]}
            allowed = {"draft_revision", "caption", "character_count", "disclosure_route", "revision_note"}
            require(changed <= allowed and changed & {"caption", "disclosure_route"},
                    "a caption amendment must change copy or disclosure and preserve its source, CTA, and image brief")
        revision = {"draft": deepcopy(draft), "actor": event["actor"], "digest": content_digest(draft),
                    "detected": sorted(draft_checks(draft, brief)), "critique": None, "approval": None}
        item["drafts"].append(revision)
        item.update(stage="critique", active=len(item["drafts"]) - 1, critique_attempts=0)
        item["writing_attempts"] += 1

    def critique(self, subject, event):
        platform = event["platform"]
        item = subject["items"][platform]
        require(item["stage"] == "critique" and item["critique_attempts"] < MAX_ATTEMPTS,
                "scope is not eligible for Critique or reached its retry limit")
        revision = item["drafts"][item["active"]]
        report = event["report"]
        draft = revision["draft"]
        require(report["reviewer_id"] == event["actor"], "Critique reviewer must match the event actor")
        require((report["work_id"], report["source_revision"], report["draft_revision"], event["digest"]) ==
                (self.work_id, draft["source_revision"], draft["draft_revision"], revision["digest"]),
                "Critique must bind to the exact draft and Research revision")
        decision = critique_decision(report, subject["scope"], platform, set(revision["detected"]),
                                     subject["briefs"][-1]["brief"], draft)
        route = event.get("route")
        require((decision == "PASS" and route is None) or
                (decision != "PASS" and route in {"writing", "research", "human"}),
                "failed Critique requires a scoped remediation route")
        revision["critique"] = deepcopy(event)
        item["critique_attempts"] += 1
        item["remediation"] = [row for row in report["findings"] if row["status"] == "FAIL"]
        if decision == "PASS":
            item["stage"] = "copy_approval"
        elif route == "writing":
            item["stage"] = "writing" if item["writing_attempts"] < MAX_ATTEMPTS else "retry_exhausted"
            if item["stage"] == "retry_exhausted":
                item["exhausted_step"] = "writing"
        else:
            item["stage"] = "research_hold" if route == "research" else "human_hold"
            if route == "human":
                item["manual_hold"] = True

    def checked_copy_decision(self, subject, item, event):
        revision = item["drafts"][item["active"]]
        draft = revision["draft"]
        require(event["actor"] != revision["actor"], "copy reviewer must be separate from the draft preparer")
        require((event["source_revision"], event["draft_revision"], event["digest"], event["scope"]) ==
                (draft["source_revision"], draft["draft_revision"], revision["digest"], draft["scope"]),
                "copy decision must identify the exact caption revision and scope")
        earliest = subject["briefs"][-1]["brief"]["as_of"]
        if amendment := item.get("amendment"):
            earliest = max(earliest, amendment["at"], key=datetime.fromisoformat)
        valid_receipt(event, earliest=earliest)
        return revision

    def copy_amendment(self, subject, event):
        item = subject["items"][event["platform"]]
        require(self.workflow == "weekly" and item["stage"] == "approved" and subject["topic_approval"],
                "a caption amendment requires approved weekly copy and topic")
        revision = self.checked_copy_decision(subject, item, event)
        require(isinstance(event.get("reason"), str) and event["reason"].strip(), "a caption amendment needs a reason")
        valid_receipt(event, earliest=item["approval"]["receipt"]["at"])
        if all(entry["stage"] == "approved" for entry in subject["items"].values()):
            approvals = {platform: self.approved_copy(entry) for platform, entry in subject["items"].items()}
            subject.setdefault("weekly_image_baselines", []).append({"approvals": approvals, "until": event["at"]})
        item.update(stage="writing", approval=None, active=None, writing_attempts=0, critique_attempts=0,
                    amendment={"draft": revision["draft"], "at": event["at"]},
                    remediation=[{"evidence": event["evidence_id"], "remediation": event["reason"]}])

    def copy_decision(self, subject, event):
        item = subject["items"][event["platform"]]
        require(item["stage"] == "copy_approval", "a passing Critique is required before copy approval")
        revision = self.checked_copy_decision(subject, item, event)
        draft = revision["draft"]
        if event["kind"] == "copy_feedback":
            route = event.get("route")
            require(route in {"writing", "research"} and event.get("feedback"),
                    "human copy feedback requires specific feedback and a remediation route")
            revision["feedback"] = deepcopy(event)
            item["remediation"] = [{"evidence": event["evidence_id"], "remediation": event["feedback"]}]
            if route == "research":
                item["stage"] = "research_hold"
            elif item["writing_attempts"] < MAX_ATTEMPTS:
                item["stage"] = "writing"
            else:
                item.update(stage="retry_exhausted", exhausted_step="writing")
            return
        require(event.get("decision") == "approved", "copy approval requires an explicit approved decision")
        require(not draft_checks(draft, subject["briefs"][-1]["brief"], as_of=datetime.fromisoformat(event["at"])),
                "copy approval requires a compliant final caption including applicable disclosure")
        revision["approval"] = deepcopy(event)
        item["approval"] = {"draft_index": item["active"], "basis": item["basis"], "receipt": deepcopy(event)}
        item["stage"] = "approved"

    def attempt_failed(self, subject, event):
        step = event["step"]
        require(step in {"research", "writing", "critique"} and event.get("reason"),
                "record a reason for a failed Research, Writing or Critique attempt")
        if step == "research":
            require(any(item["stage"] in {"research", "research_hold"} for item in subject["items"].values())
                    and subject["research_failures"] < MAX_ATTEMPTS, "Research is not retryable")
            current = subject["briefs"][-1]["brief"]["revision"] if subject["briefs"] else None
            require(event["source_revision"] == current, "failed Research attempt refers to a stale revision")
            subject["research_failures"] += 1
            return
        item = subject["items"][event["platform"]]
        require(item["stage"] == step, "the failed attempt is not the current step")
        match = ("source_revision", "draft_revision", "digest") if step == "critique" else ("source_revision",)
        if step == "critique":
            current = item["drafts"][item["active"]]
            identity = {**current["draft"], "digest": current["digest"]}
        else:
            identity = {"source_revision": subject["briefs"][-1]["brief"]["revision"]}
        require(all(event[key] == identity[key] for key in match), "failed attempt refers to stale evidence")
        counter = f"{step}_attempts"
        item[counter] += 1
        if item[counter] >= MAX_ATTEMPTS:
            item["stage"] = "retry_exhausted"
            item["exhausted_step"] = step

    def resume(self, subject, event):
        valid_receipt(event)
        require(event.get("reason"), "resume requires a human reason")
        if event.get("step") == "research":
            require(subject["research_failures"] >= MAX_ATTEMPTS, "Research has not exhausted retries")
            subject["research_failures"] = 0
            return
        item = subject["items"][event["platform"]]
        require(item["stage"] in {"retry_exhausted", "human_hold"} and item["eligible"],
                "scope is not eligible for a human resume")
        item.pop("manual_hold", None)
        if item.pop("exhausted_step", None) == "critique" and item["active"] is not None:
            item.update(stage="critique", critique_attempts=0)
        else:
            stage = "topic_approval" if self.workflow == "weekly" and not subject["topic_approval"] else "writing"
            item.update(stage=stage, writing_attempts=0)

    def status(self):
        result = {"work_id": self.work_id, "workflow": self.workflow, "subjects": {}}
        for key, subject in self.subjects.items():
            current = subject["briefs"][-1]["brief"] if subject["briefs"] else None
            summary = {"scope": subject.get("scope", subject["request"]["scope"]),
                       "objective": subject["request"]["objective"],
                       "source_revision": current["revision"] if current else None,
                       "research_failures": subject["research_failures"],
                       "research_exhausted": subject["research_failures"] >= MAX_ATTEMPTS, "items": {}}
            for platform, item in subject["items"].items():
                entry = {key: deepcopy(item[key]) for key in ("stage", "writing_attempts", "critique_attempts", "remediation")}
                if item.get("exhausted_step"):
                    entry["exhausted_step"] = item["exhausted_step"]
                if item["active"] is not None:
                    record = item["drafts"][item["active"]]
                    entry["current_draft"] = {"revision": record["draft"]["draft_revision"], "digest": record["digest"]}
                if item["approval"]:
                    entry["approved_copy"] = self.approved_copy(item)
                elif item.get("amendment"):
                    entry["amendment_pending"] = True
                if current:
                    entry["research_findings"] = deepcopy(current["findings"])
                summary["items"][platform] = entry
            result["subjects"][key] = summary
        return deepcopy(result)

    @staticmethod
    def approved_copy(item):
        record = item["drafts"][item["approval"]["draft_index"]]
        return {"draft": deepcopy(record["draft"]), "digest": record["digest"],
                "approval": deepcopy(item["approval"]["receipt"])}

    def handoff(self, subject_id, platform):
        return deepcopy(self._handoff(subject_id, platform))

    def current_research(self, subject_id):
        briefs = self.subjects[subject_id]["briefs"]
        return deepcopy(briefs[-1]["brief"]) if briefs else None

    def _handoff(self, subject_id, platform):
        subject = self.subjects[subject_id]
        item = subject["items"][platform]
        stage = item["stage"]
        scope = subject.get("scope", subject["request"]["scope"])
        packet = {"work_id": self.work_id, "workflow": self.workflow, "subject": subject_id,
                  "platform": platform, "scope": scope, "objective": subject["request"]["objective"],
                  "stage": stage, "remediation": item["remediation"]}
        current = subject["briefs"][-1] if subject["briefs"] else None
        if stage in {"research", "research_hold"}:
            if subject["research_failures"] >= MAX_ATTEMPTS:
                return {**packet, "stage": "research_retry_exhausted"}
            return {**packet, "contract": "02-Agents/Research-Agent.md",
                    "next_source_revision": len(subject["briefs"]) + 1,
                    **subject["request"]["research_inputs"]}
        if stage == "topic_approval":
            return {**packet, "source_revision": current["brief"]["revision"],
                    "eligible_humans": [actor for actor in self.roles["human"] if actor != current["actor"]]}
        if stage == "writing":
            skill = {"facebook": "Facebook-Writing", "instagram": "Instagram-Writing"}[platform]
            if amendment := item.get("amendment"):
                packet["prior_approved_draft"] = amendment["draft"]
            return {**packet, "contract": "02-Agents/Writing-Agent.md", "skill": f"03-Skills/{skill}/SKILL.md",
                    "source_brief": writing_brief(current["brief"], scope), "topic_approval": subject["topic_approval"],
                    "next_draft_revision": len(item["drafts"]) + 1}
        if stage in {"critique", "copy_approval", "approved"}:
            revision = item["drafts"][item["active"]]
            packet.update(draft=revision["draft"], digest=revision["digest"])
            if stage == "critique":
                packet.update(contract="02-Agents/Critique-Agent.md", skill="03-Skills/Content-Critique/SKILL.md",
                              source_brief=current["brief"], preparer=revision["actor"],
                              topic_approval=subject["topic_approval"],
                              eligible_critics=list(self.roles["critique"]))
            else:
                packet["critique"] = revision["critique"]["report"]
                packet["eligible_humans"] = [actor for actor in self.roles["human"] if actor != revision["actor"]]
                if stage == "approved":
                    packet["approval"] = revision["approval"]
        return packet


def replay(record):
    workflow = ContentWorkflow(record)
    for index, event in enumerate(record["events"], start=1):
        try:
            workflow.apply(event)
        except (AttributeError, KeyError, IndexError, TypeError, ValueError) as exc:
            event_id = event.get("id", "?") if isinstance(event, dict) else "?"
            raise WorkflowError(f"event {index} ({event_id}): {exc}") from exc
    return workflow


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path, help="local JSON work record")
    parser.add_argument("--handoff", nargs=2, metavar=("SUBJECT", "PLATFORM"),
                        help="print the next handoff for a specific item")
    args = parser.parse_args()
    try:
        record = json.loads(args.record.read_text(encoding="utf-8"))
        workflow = replay(record)
        result = workflow.handoff(*args.handoff) if args.handoff else workflow.status()
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (AttributeError, OSError, KeyError, IndexError, TypeError, ValueError) as exc:
        print(f"Work record rejected: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
