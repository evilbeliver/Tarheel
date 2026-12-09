"""Exercise work-record discovery and manifest generation from the CLI."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


CLI = Path(__file__).resolve().parents[1] / "04-Workflows/work_records.py"
START, END = "2026-12-07", "2026-12-13"
PARENT = "https://fixture.slack.com/archives/CFIXTURE/p1796745600000100"


class WorkRecordToolsTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()

    def run_cli(self, *args, fails=None):
        result = subprocess.run([sys.executable, "-B", str(CLI), *map(str, args)],
                                capture_output=True, text=True)
        if fails:
            self.assertEqual(result.returncode, 1)
            self.assertIn(fails, result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def save_lookup_record(self, name, workflow, intake_key, intake):
        directory = self.root / name
        directory.mkdir()
        raw = json.dumps({**intake, "work_id": name}).encode()
        (directory / "intake.json").write_bytes(raw)
        state = {"work_id": name, "workflow": workflow,
                 "records": {intake_key: {"path": "intake.json", "sha256": sha256(raw).hexdigest()}}}
        (directory / "state.json").write_text(json.dumps(state), encoding="utf-8")
        return directory

    def test_existing_week_is_found_by_verified_intake_and_duplicate_holds(self):
        fields = {"start_date": START, "end_date": END}
        saved = self.save_lookup_record("old-week-name", "weekly", "weekly_input", fields)
        self.assertEqual(self.run_cli("find-week", self.root, START, END, "--create"), str(saved))
        self.save_lookup_record("second-match", "weekly", "weekly_input", fields)
        self.run_cli("find-week", self.root, START, END, fails="multiple checkpoints match")

    def test_existing_story_is_found_by_original_slack_parent(self):
        saved = self.save_lookup_record("older-story-name", "dog_story", "dog_intake", {"permalink": PARENT})
        self.assertEqual(self.run_cli("find-story", self.root, PARENT), str(saved))
        reply = PARENT.replace("p1796745600000100", "p1796745600000300") + "?thread_ts=1796745600.000100"
        self.run_cli("find-story", self.root, reply, fails="original Slack parent permalink")

    def test_new_directory_is_created_only_on_request_and_reused(self):
        self.run_cli("find-week", self.root, START, END, fails="work record not found")
        self.assertEqual(list(self.root.iterdir()), [])
        allocated = Path(self.run_cli("find-week", self.root, START, END, "--create"))
        self.assertTrue(allocated.is_dir())
        self.assertEqual(self.run_cli("find-week", self.root, START, END), str(allocated))

    def test_manifest_hashes_supplied_files_and_preserves_existing_output(self):
        paths = {key: f"{key}.json" for key in ("weekly_input", "weekly_plan", "holiday_exclusions", "content")}
        for path in paths.values():
            (self.root / path).write_bytes(path.encode())
        (self.root / "fixture.png").write_bytes(b"synthetic bytes")
        paths.update(media={"still": "fixture.png"}, publishing={})
        (self.root / "paths.json").write_text(json.dumps(paths), encoding="utf-8")
        self.run_cli("manifest", self.root, "weekly", "paths.json", "--output", "manifest-1.json")
        manifest = self.root / "manifest-1.json"
        first = manifest.read_bytes()
        self.assertEqual(json.loads(first)["media"]["still"],
                         {"path": "fixture.png", "sha256": sha256(b"synthetic bytes").hexdigest()})
        self.run_cli("manifest", self.root, "weekly", "paths.json", "--output", "manifest-1.json", fails="File exists")
        self.assertEqual(manifest.read_bytes(), first)
        paths["media"]["still"] = "../other-record.png"
        (self.root / "paths.json").write_text(json.dumps(paths), encoding="utf-8")
        self.run_cli("manifest", self.root, "weekly", "paths.json", "--output", "manifest-2.json", fails="relative path")
        self.assertFalse((self.root / "manifest-2.json").exists())
