# Workflow state management

Version 1.0

Store one JSON state file per work record in authorized local storage. The [Workflow State schema](../Schemas/Workflow-State.schema.json) defines its shape. The state indexes the existing Content, Image and Publishing records. Those records retain the exact copy, media, approvals, events and receipts. The state can be reloaded in a fresh session without chat history.

| Record | Contents |
|---|---|
| Top level | Schema version, stable work ID, workflow type, execution mode, monotonically increasing revision, timestamp, and artifact references. Local checkpoints use `offline_mock` mode. |
| Subject | One weekly date or one dog story with stable dog IDs. Track Research, topic approval, and the exact intended platform set. |
| Platform | Track Writing, Critique, copy approval, and scheduling separately for Facebook and Instagram. Preserve the attempted operation and its actual readback. |
| Media | Track each candidate and approval separately. A supplied clip has its own entry when it accompanies a still. |
| Handoffs | Track Drive and Slack separately for dog stories. Weekly subjects can mark these steps inapplicable. |

## References and updates

- Every reference points to a work-record-relative file and its SHA-256 digest. The digest here checks file bytes. A publishing operation ID instead binds the canonical submission payload as defined by the existing [Publishing Workflow](../Publishing-Workflow.md). Keep approval and receipt records with their original revisions.
- Resolve paths inside the authorized work directory and verify file hashes before replay. Keep credentials, private artifacts, and real work records in authorized storage. Persist immutable artifact versions or copies before updating their references.
- Use the state revision to reject stale updates. The local writer serializes check-and-replace under a work-record lock and replaces the state atomically after flushing the new file. After interruption, reload the last committed revision and verify references before continuing.
- New weekly checkpoints use schema version `1.1`. New alumni checkpoints use `1.1`. Other dog-story checkpoints use `1.0`. The coordinators replay older checkpoints using their saved rules and digest. The next evidence commit advances the checkpoint while retaining earlier snapshots and receipts.
- Store per-operation intent and results before returning a new next action. Keep prior receipts in the referenced records. A state summary cannot serve as proof by itself.

## Backup and restore

Keep each authorized backup outside the live work directory. Include the latest `state.json`, the matching archived checkpoint, referenced inputs, evidence files, approval records, and original and approved media. Keep restricted records in authorized storage. Restore to a separate directory and inspect it through the corresponding coordinator. Compare the revision, receipts, and pending actions before resuming. Reconcile any uncertain external operation before retrying.

## Invariants checked by the planner

Schema validation checks required fields, state values, digest syntax, and evidence prerequisites on individual entries. The planner also verifies file hashes, subject and platform membership, actor authority, exact approval and payload bindings, valid state transitions, and actual matches in the underlying records. It checks each operation's attempt count against its active limit and requires the correct receipt and evidence type. If schema or evidence validation fails, hold the affected scope and preserve the last committed state.

## Historical operator records

Use the recorded inventory review for work with historical receipts and no coordinator checkpoint. The projection checks the saved payload and artifact approvals, shows whether a legacy operation digest exists, and reports each platform and handoff from its own evidence. Earlier draft and review status fields describe their original stage. Missing evidence remains unknown. Continue a live operation only from the original authorization and current provider reconciliation. [Historical inventory review](Workflow-Learning.md#review-operator-receipts-from-a-historical-live-run)
