"""Resolve local workflow evidence and save versioned state checkpoints."""

import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile

from content_workflow import require


SCHEMA_VERSION = "1.0"
SUPPORTED_SCHEMA_VERSIONS = (SCHEMA_VERSION, "0.1")


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")


def approval(receipt, reference, digest):
    if not receipt:
        return {"status": "pending"}
    return {"status": "approved", "actor": receipt["actor"], "at": receipt["at"],
            "scope_digest": digest, "receipt": reference}


def schedule_state(operation, record, reference, attempt_limit):
    stage = operation["stage"]
    status = "reconcile_required" if stage == "submitted_unverified" else stage
    result = {"status": status, "attempts": operation["attempts"]}
    if status in {"blocked", "reconcile_required", "retry_exhausted"}:
        defaults = {"reconcile_required": "Check scheduled and published records for the exact operation.",
                    "retry_exhausted": "The scheduling attempt limit was reached."}
        result["reason"] = operation.get("reason") or operation.get("verification_issue") or defaults.get(status, "Schedule is blocked.")
    if stage == "blocked":
        return result
    platform = operation["payload"]["platform"]
    identifier = operation["operation_id"]
    result.update(operation_id=identifier, attempt_limit=attempt_limit,
                  authorization=approval(record["schedule_authorizations"][platform], reference, identifier))
    if operation["attempts"]:
        result.update(intent=reference, evidence=[reference])
    if stage in {"scheduled_verified", "published_verified"}:
        result["provider_ids"] = list(dict.fromkeys(operation[key] for key in ("planner_id", "post_id") if key in operation))
    return result


class WorkRecord:
    def __init__(self, root):
        self.root = Path(root).resolve(strict=True)
        require(self.root.is_dir(), "work record must be a directory")

    def path(self, name):
        relative = Path(name)
        require(name and not relative.is_absolute() and ".." not in relative.parts
                and not any(char in name for char in ":\\\r\n"), "invalid work-record-relative path")
        path = self.root / relative
        require(path.resolve().is_relative_to(self.root), "work record path escapes its directory")
        return path

    def reference(self, name):
        return {"path": name, "sha256": sha256(self.path(name).read_bytes()).hexdigest()}

    def bytes(self, reference):
        require(isinstance(reference, dict) and reference.keys() == {"path", "sha256"}, "invalid evidence reference")
        data = self.path(reference["path"]).read_bytes()
        require(sha256(data).hexdigest() == reference["sha256"], f"evidence digest differs for {reference['path']}")
        return data

    def read(self, reference):
        return json.loads(self.bytes(reference))

    def load(self):
        path = self.path("state.json")
        return json.loads(path.read_bytes()) if path.exists() else None

    def _replace(self, path, data):
        with tempfile.NamedTemporaryFile(dir=self.root, delete=False) as temporary:
            staged = Path(temporary.name)
            try:
                temporary.write(data)
                temporary.flush()
                os.fsync(temporary.fileno())
                os.replace(staged, path)
            finally:
                staged.unlink(missing_ok=True)

    def commit(self, previous, state):
        """Compare and replace under a lock, retaining the previous state."""
        with self.path(".state.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            require(self.load() == previous, "state changed since it was loaded")
            next_revision = previous["revision"] + 1 if previous else 1
            require(state["revision"] == next_revision, "unexpected state revision")
            directory = os.open(self.root, os.O_RDONLY)
            try:
                self._snapshot(state)
                os.fsync(directory)
                self._replace(self.path("state.json"), json_bytes(state))
                os.fsync(directory)
            finally:
                os.close(directory)

    def archive_reference(self, state):
        digest = sha256(json_bytes(state)).hexdigest()
        return {"path": f"state-{state['revision']:06d}-{digest}.json", "sha256": digest}

    def _snapshot(self, state):
        reference = self.archive_reference(state)
        path = self.path(reference["path"])
        if path.exists():
            require(path.read_bytes() == json_bytes(state), "archived state revision differs")
        else:
            self._replace(path, json_bytes(state))
