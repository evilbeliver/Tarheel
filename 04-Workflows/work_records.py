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


def find_record(root, workflow, key, *, create=False):
    root = WorkRecord(root).root
    preferred = root / key
    matches = []
    for item in sorted(root.iterdir()):
        if item.is_symlink() or not item.is_dir() or not (item / "state.json").exists():
            continue
        work = WorkRecord(item)
        state = work.load()
        if state["workflow"] != workflow:
            continue
        intake = work.read(state["records"][INTAKE[workflow]])
        require(intake["work_id"] == state["work_id"], f"checkpoint intake has a different work ID in {item}")
        current = (week_key(intake["start_date"], intake["end_date"]) if workflow == "weekly"
                   else story_key(intake["permalink"]))
        if current == key:
            matches.append(item)
    require(len(matches) <= 1, f"multiple checkpoints match this request: {', '.join(str(path) for path in matches)}")
    if matches:
        return matches[0]
    require(not preferred.is_symlink() and not (preferred / "state.json").exists(),
            f"the expected work directory is already assigned or is a symbolic link: {preferred}")
    if create:
        preferred.mkdir(mode=0o700, exist_ok=True)
    require(preferred.is_dir(), f"work record not found: {preferred}")
    return preferred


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
    dog = commands.add_parser("find-story", help="find a dog record by its original Slack parent")
    dog.add_argument("root", type=Path, help="authorized directory containing work records")
    dog.add_argument("permalink")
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
            print(find_record(args.root, "dog_story", story_key(args.permalink), create=args.create))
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
