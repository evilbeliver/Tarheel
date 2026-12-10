# Local weekly work records

Version 1.0 · Local evidence and checkpoint guide

The [weekly coordinator](../weekly_workflow.py) accepts `offline_mock` records and reports `plan`, `report`, and `next_actions`. It validates and saves evidence from the existing workflow runners. Research lookups, editorial screening, caption writing, critique, image preparation and human approvals are supplied as records. The command performs local file operations only.

## Manifest

Use one JSON object with the following keys. Each reference is `{"path":"relative/file.json","sha256":"<64 lowercase hex characters>"}`. Use the local work-record tool to find the date range and generate these references from the exact file bytes. Preserve each referenced file when saving a new version. Publishing file and record paths in this manifest resolve from the work directory. [Work-record commands](../../README.md#run-or-resume-a-local-work-record)

| Key | Evidence |
|---|---|
| `weekly_input` | The [weekly input](Input-Schema.json). Use `schema_version: "1.0"` for a new intake. A reservation receipt supplies `actor`, `decision: "approved"`, `at`, `evidence_id`, `action: "reserve"`, date and campaign name. |
| `holiday_exclusions` | A local snapshot of [Holiday-Exclusions.json](Holiday-Exclusions.json). |
| `content` | The [Content record](../Content-Workflow.md). Create one subject per unreserved date and use the ISO date as its subject ID. Include the same weekly range, objective, platform set and Research scope in each subject. Keep Content events in their original order and append new events. |
| `weekly_plan` | See the plan structure below. A new run can start with empty `days` and `skips` maps. |
| `media` | A map of `<date>.image` to the image file reference and `<date>.review` to the matching [Image record](../Image-Workflow.md) reference. Supply both when a candidate exists. |
| `publishing` | A map of date to [Publishing record](../Publishing-Workflow.md) reference. Use the media key `still` with the approved date’s image and review files and select `assets: ["still"]` for both platforms. Append receipts to the exact attempted operation. |

## Plan record

Set `work_id` to the weekly ID and `owner` to the owner's actor ID in the trusted Content roster. `days` maps a date to an ordered list of proposals, one per Research revision. Each proposal contains `source_revision` and a `selected` object, plus optional `alternates` and `excluded` arrays. A candidate has `date`, `observance`, `source_id`, `source_link`, `angle`, and `screening` with an eligible decision, authorized Research actor and evidence ID. Save source verification and geography in the referenced Research evidence. `excluded` items can record `observance` and the reason. A candidate with `kind: "tarheel_topic"` requires `topic_kind: "tarheel_topic"` in the owner's exact topic approval event. That lets the weekly plan label a Tarheel topic without presenting it as a holiday.

`skips` maps a date to the owner's explicit `approved` decision. Include `date`, `action: "skip"`, `actor`, `at`, and `evidence_id`. To change a topic, append its Research revision and screened proposal, then record the owner's approval for the replacement. Preserve approved copy for independent dates. A date with recorded scheduling attempts needs separate reconciliation and authorization before changing the attempted payload.

## Caption amendments

When approved wording needs to change before that platform is submitted, append a `copy_amendment` event to the [Content transcript](../Content-Workflow.md#record-and-handoffs). Bind it to the current date, platform and approved draft digest. Append the revised draft, a passing independent Critique, and a fresh human copy approval. Keep the existing topic and other platform's approval. If the exact shared artwork was reviewed and approved before the amendment, its approval is reusable against the same image brief and bytes. New artwork follows the current copy approvals.

An existing schedule on the other platform retains its original operation and readback. Record fresh preflight evidence and authorization for the amended platform's new operation digest before submitting it. An attempted schedule on the amended platform requires its original operation to be reconciled through the [recovery procedure](../Shared/Failure-Recovery.md#reconciliation-and-retry).

## Checkpoints and recovery

The coordinator validates the seven dates, actor scope, recorded evidence hashes and next steps before writing `state.json`. It retains a digest-bound state snapshot for each checkpoint. To continue a partial schedule, reload the saved record and append an exact planner readback or reconciliation receipt for the unresolved platform. Keep the Publishing record’s historical preflight timestamp for replay. Missing approvals hold the affected step. Stale revisions, changed evidence bytes and reused receipt IDs with different evidence prevent a checkpoint. Keep all referenced files available for replay and archival.

After independently verifying that a platform went live, append a `published_readback` to that platform's existing operation. Include the matching planner ID, platform post ID and actual publication timestamp in `observed`. The platform report advances to `published_verified` and retains the planner ID and approved schedule slot. The date is `partially_published` while only one platform has verified publication.

Keep older weekly intake files with their original manifests. The coordinator replays saved v0.1 and v1.0 checkpoints using their original rules. New checkpoints and reports use v1.1. When upgrading a checkpoint, the coordinator records how many existing receipts still use the original replay rules. A new conflicting readback preserves the verified schedule and adds a `review_schedule_readback` action. Append a fresh, matching provider readback to resolve the conflict. [State contract](../Shared/State-Management.md#references-and-updates)
