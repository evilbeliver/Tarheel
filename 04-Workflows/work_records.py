"""Find local work records and build digest-bound manifests from supplied files."""

import argparse
from datetime import date
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
from urllib.parse import parse_qs, urlsplit

import content_workflow as content
import dog_story_rules as dogs
import dog_story_workflow
import weekly_workflow
from content_workflow import require
from workflow_state import WorkRecord, json_bytes


INTAKE = {"weekly": "weekly_input", "dog_story": "dog_intake"}
MANIFEST_KEYS = {"weekly": weekly_workflow.RECORDS, "dog_story": dog_story_workflow.RECORDS}


def week_key(start, end):
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    require((start, end) == (first.isoformat(), last.isoformat()) and (last - first).days == 6,
            "weekly lookup requires seven consecutive ISO dates")
    return f"weekly-{start}_{end}"


def story_key(permalink):
    link = urlsplit(permalink)
    parent = re.fullmatch(r"/archives/([A-Za-z0-9]+)/p([0-9]+)", link.path)
    require(link.scheme == "https" and re.fullmatch(r"[A-Za-z0-9.-]+", link.netloc) and parent and not link.fragment,
            "use the original Slack parent permalink")
    channel, timestamp = parent.groups()
    requested_parent = parse_qs(link.query).get("thread_ts", [])
    require(all(value.replace(".", "") == timestamp for value in requested_parent),
            "use the original Slack parent permalink instead of a reply link")
    return f"dog-{link.netloc.lower()}-{channel}-{timestamp}"


def saved_records(root, workflow):
    for item in sorted(root.iterdir()):
        if item.is_symlink() or not item.is_dir() or not (item / "state.json").exists():
            continue
        work = WorkRecord(item)
        state = work.load()
        if state["workflow"] != workflow:
            continue
        intake = work.read(state["records"][INTAKE[workflow]])
        require(intake["work_id"] == state["work_id"], f"checkpoint intake has a different work ID in {item}")
        yield work, state, intake


def find_record(root, workflow, key, *, create=False):
    root = WorkRecord(root).root
    preferred = root / key
    matches = []
    for work, _, intake in saved_records(root, workflow):
        current = (week_key(intake["start_date"], intake["end_date"]) if workflow == "weekly"
                   else story_key(intake["permalink"]))
        if current == key:
            matches.append(work.root)
    require(len(matches) <= 1, f"multiple checkpoints match this request: {', '.join(str(path) for path in matches)}")
    if matches:
        return matches[0]
    require(not preferred.is_symlink() and not (preferred / "state.json").exists(),
            f"the expected work directory is already assigned or is a symbolic link: {preferred}")
    if create:
        preferred.mkdir(mode=0o700, exist_ok=True)
    require(preferred.is_dir(), f"work record not found: {preferred}")
    return preferred


def find_story(root, identifier, names, *, create=False):
    parent = story_key(identifier) if identifier and "://" in identifier else None
    require(identifier or names, "provide a work ID, original Slack parent permalink or verified dog names")
    require(not create or (parent and not names), "create a story directory using its original Slack parent permalink")
    if parent and not names:
        return find_record(root, "dog_story", parent, create=create)

    def normalized(name):
        return " ".join(name.casefold().split()).removeprefix("alum ")

    requested = {normalized(name) for name in names}
    require("" not in requested, "provide complete dog names")
    matches = []
    for work, state, intake in saved_records(WorkRecord(root).root, "dog_story"):
        if parent and story_key(intake["permalink"]) != parent:
            continue
        if identifier and not parent and identifier != intake["work_id"]:
            continue
        if requested:
            ledger = work.read(state["records"]["content"])
            policy = work.read(state["records"]["dog_policy"])
            subject = dogs.check_intake(intake, policy, ledger)
            brief = content.replay(ledger).current_research(subject)
            if dogs.research_hold(brief, intake, policy):
                continue
            verified = {normalized(dog["name"]) for dog in brief["dog"]["identities"] if dog["id"] in intake["dog_ids"]}
            if not requested <= verified:
                continue
        matches.append((work.root, intake["work_id"], intake["permalink"]))
    require(bool(matches), "no saved story matches the requested work ID, original parent and verified dog names")
    labels = ", ".join(f"{record} ({permalink})" for _, record, permalink in matches)
    require(len(matches) == 1, f"multiple checkpoints match this request. Which saved story should resume: {labels}?")
    return matches[0][0]


def build_manifest(work, workflow, evidence_name):
    evidence = json.loads(work.path(evidence_name).read_bytes())
    require(isinstance(evidence, dict) and evidence.keys() == MANIFEST_KEYS[workflow],
            "evidence map must list the coordinator's manifest keys")
    manifest = {}
    for key, value in evidence.items():
        if key in {"media", "publishing"}:
            require(isinstance(value, dict), f"{key} must map evidence names to local paths")
            manifest[key] = {name: work.reference(path) for name, path in value.items()}
        else:
            manifest[key] = work.reference(value)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    weekly = commands.add_parser("find-week", help="find a weekly record by inclusive dates")
    weekly.add_argument("root", type=Path, help="authorized directory containing work records")
    weekly.add_argument("start")
    weekly.add_argument("end")
    weekly.add_argument("--create", action="store_true")
    dog = commands.add_parser("find-story", help="find a dog record by work ID, original Slack parent or verified names")
    dog.add_argument("root", type=Path, help="authorized directory containing work records")
    dog.add_argument("identifier", nargs="?", help="work ID or original Slack parent permalink")
    dog.add_argument("--dog", action="append", default=[], help="named dog to verify against the saved story; repeat as needed")
    dog.add_argument("--create", action="store_true")
    manifest = commands.add_parser("manifest", help="hash the local paths in an evidence map")
    manifest.add_argument("directory", type=Path)
    manifest.add_argument("workflow", choices=MANIFEST_KEYS)
    manifest.add_argument("evidence", help="work-record-relative JSON evidence map")
    manifest.add_argument("--output", help="new work-record-relative manifest file; defaults to stdout")
    args = parser.parse_args()
    try:
        if args.command == "find-week":
            print(find_record(args.root, "weekly", week_key(args.start, args.end), create=args.create))
        elif args.command == "find-story":
            print(find_story(args.root, args.identifier, args.dog, create=args.create))
        else:
            work = WorkRecord(args.directory)
            payload = json_bytes(build_manifest(work, args.workflow, args.evidence))
            if args.output:
                destination = work.path(args.output)
                with NamedTemporaryFile(dir=destination.parent) as staged:
                    staged.write(payload)
                    staged.flush()
                    os.link(staged.name, destination)
                print(destination)
            else:
                sys.stdout.buffer.write(payload)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Work record lookup or manifest generation failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
