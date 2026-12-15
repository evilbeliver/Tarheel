# Workflow learning

The local runner reads committed dog-story and weekly work records. Content, Image, Publishing, and checkpoint files remain the authoritative evidence. The review queue lives in Git-ignored `06-Quality/Incidents/workflow-learning/` by default. Its records are private to authorized operators. Run reviewed cases offline before enabling routine capture on live work. [Learning Agent](../../02-Agents/Workflow-Learning-Agent.md)

## Review a saved run

```sh
python3 -B 04-Workflows/workflow_learning.py review /path/to/work-record
python3 -B 04-Workflows/workflow_learning.py list
```

The report includes the work ID, affected stage and scope, expected and observed outcome, artifact revision when available, and references to the underlying evidence. Keep the work directory and archived revisions available to reviewers. Replaying a checkpoint updates an existing incident when both its original and latest checkpoint are available in that work record. Independent replays with reused work and intake IDs keep their own checkpoint references. If an older replay queue already contains references from different records in one incident, rerun the affected scenarios into a fresh replay queue and keep the original queue for its history. The queue groups comparable incidents into one proposal per workflow and stage. Dog-story factual and editorial proposals also retain the story type.

To review automatically as work progresses, pass `--learning-queue /path/to/private-queue` to either coordinator. The coordinator reviews the committed checkpoint after a save or resume, including blockers and completions. It reports a queue failure separately from the saved checkpoint. Use `review` to catch up. Explicit corrections enter through `capture`, which immediately reviews the record. Use `--kind recorded` with the learning CLI or `--learning-evidence recorded` with the coordinator only for authorized records backed by actual run evidence. The default `replay` keeps rehearsals separate from recorded outcomes.

## Capture a correction

Save the operator's feedback JSON in the authorized work directory. Include `id`, verified `actor`, `pattern`, `subject`, `evidence_kind`, `evidence_id`, `expected`, and `observed`. Supply `scope` and `artifact_revision` when known. Optional `before` and `after` use existing work-relative `{path, sha256}` references. With an independently verified correction, include `outcome: "verified"` and its `after` reference. Set `disposition: "one_off"` for directions that apply only to the story. The owner can set `disposition: "reusable"` to request a proposal. The capture command keeps the original evidence with the work record.

For `approved_copy_unavailable`, specify the platform as `scope`. If the feedback checkpoint contains an approval digest, the runner can record recovery when the exact approved copy is readable again and matches that digest and any supplied draft revision. It retains the approval record as recovery evidence.

Use `photo_recovery`, `approved_copy_unavailable`, `approval_requested_again`, `schedule_conflict`, `schedule_uncertain`, `handoff_uncertain`, `destination_unverified`, `destination_routing`, `content_attempt_failed`, `factual_correction`, `copy_revision`, `image_defect`, or `image_direction` as the pattern. Supply a short stable `pattern_detail` label when grouping a specific recurring factual or editorial issue. For `destination_routing`, the owner records the verified `destination` with its `service`, exact `id`, and `role`. If a caption or image correction is already present in the validated transcript, review the saved work before adding separate feedback.

```sh
python3 -B 04-Workflows/workflow_learning.py capture /path/to/work-record feedback.json
```

## Decide and verify an improvement

Inspect `scope`, `scope_digest`, `affected_files`, and `acceptance_test` before deciding. `--actor`, `--evidence`, `--digest`, and `--at` record the actual owner decision and its scope. These local receipts record authority verified by the operator.

```sh
python3 -B 04-Workflows/workflow_learning.py decide PROPOSAL approve \
  --actor OWNER_ID --evidence RECEIPT_ID --digest SCOPE_DIGEST --at OWNER_DECISION_TIMESTAMP
python3 -B 04-Workflows/workflow_learning.py task PROPOSAL
```

Other decisions are `request_revision`, `one_off`, and `dismiss`. After a revision request, `revise PROPOSAL revision.json` takes the same receipt flags. The JSON gives `title`, `affected_files`, `change`, and `acceptance_test`. The revised scope needs its own approval. The `task` command prints an implementation prompt for VS Code. Use an independent authorized implementation and release process.

After implementation and passing tests, record `implemented PROPOSAL --change CHANGE_REFERENCE --test-evidence TEST_REFERENCE` with the receipt flags. For a later run that exercised the fix, use `verify PROPOSAL /path/to/later-work proof.json` with the receipt flags. The work-relative proof JSON records `scope_digest`, `result: "passed"`, `evidence_kind`, and the exact later `checkpoint` reference. A recurrence remains visible in the same proposal. `list` reports repeat failures, repeated requests for prior approval, and fixes verified by later runs separately for recorded and replay evidence.

## Review operator receipts from a historical live run

Pass the operator-verified evidence inventory explicitly when a run predates coordinator checkpoints. Keep the work directory, inventory and queue in authorized storage. The command checks the inventory references, saved approvals, exact captions and media bytes, and available readbacks. It adds findings to the existing learning queue and returns a read-only projection. The inventory and projection cannot authorize or resume an external action.

```sh
python3 -B 04-Workflows/workflow_learning.py --queue /path/to/private-queue \
  review /path/to/work-record --kind recorded --inventory /path/to/evidence.json
```

For new authorized work, save operation evidence as it arrives and use the existing coordinator learning hook. Capture a manual render failure or rate-limited Drive verification with `render_recovery` or `drive_readback_retry`. Capture recovery as a new feedback receipt with its own ID, `recovers` set to the original feedback ID, and a digest-bound `after` artifact. Keep the subject, pattern, scope and evidence kind the same. A repeat delivery of the same receipt is idempotent. The original incident and its recovery stay together, and approval and later-run evidence remain required for the proposal lifecycle.
