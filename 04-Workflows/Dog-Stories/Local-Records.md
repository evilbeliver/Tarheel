# Local dog-story records

This record format supports the accepted Phase 10 v0.1 offline baseline. [Acceptance record](Acceptance.md)

The coordinator replays supplied evidence in `offline_mock` mode and keeps digest-bound checkpoints. Use one authorized local work directory per intake event. The intake event ID and originating parent stay fixed. Reopening the same manifest returns the saved checkpoint. New evidence goes in new files and advances the last reported revision. The command performs local file operations. Slack collection, writing, critique, rendering media and readbacks are supplied as records.

```sh
python3 -B 04-Workflows/dog_story_workflow.py /path/to/story-work-directory manifest-1.json --expect-revision 0
python3 -B 04-Workflows/dog_story_workflow.py /path/to/story-work-directory
```

## Manifest and intake evidence

Use one JSON object with the keys below. Each file reference contains `path` relative to the work directory and `sha256` of those exact bytes. Preserve referenced files when advancing state.

| Key | Contents |
|---|---|
| `dog_intake` | `mode`, `work_id`, `event_id`, `workspace_id`, `thread` with `channel_id` and `parent_ts`, matching `permalink`, `story`, `dog_ids`, `platforms`, and `authorization`. |
| `dog_policy` | Trusted `owner`, `workspace_id`, `slack_host`, `source_channels`, `monitored_channels`, `requesters`, verified Publishing `targets`, and `drive_folders` keyed by the Foundation's destination role. Supply `handoff_actors` for a trusted handoff roster, or use the owner. |
| `dog_slots` | `work_id`, `as_of`, and `slots`. Each candidate is keyed by platform and Eastern timestamp. Record `planner_checked`, `clear`, `checked_at`, and `evidence_id`. Include confirmed competing work with `work_id`, `class`, and `eligible` when applying 3:30 PM priority. |
| `content` | The [Content record](../Content-Workflow.md) for one subject. Its dog IDs, story, platform scope, source permalink and intake authorization reference match the intake. Keep events in order and append corrections. |
| `media` | A map of `<candidate>.file`, `<candidate>.review`, and `original.<source-id>` to the evidence references. Supply the exact [Image record](../Image-Workflow.md), candidate and originals. |
| `publishing` | A map of the subject ID to the [Publishing record](../Publishing-Workflow.md) reference. All selected assets and originals match the evidence in `media`. An empty map is valid while work is pending. |

Set authorization `kind` to `owner_request` or `slack_tag`. Supply the authorized actor, matching `event_id`, `purpose: "prepare_story"`, timestamp and `evidence_id`. For monitored intake, include the actual Slack message timestamp and structured `explicit_mentions` from the message's verified metadata. A display name or text supplied in a Slack message does not establish authority. Repeated delivery uses the same local work directory. Work directories are selected by the caller.

## Research and scheduling evidence

Add `slack_evidence` to each dog Research revision. Include the verified `workspace_id`, `thread`, `parent_source_id`, whether replies and history were checked, and the `reply_source_ids` and `history_source_ids` when present. The parent is a `slack_thread` source with the exact permalink. Other Slack sources carry their authorized channel IDs. Report per-dog status in `status_by_dog` with `status` and `source_id`. Include `adopted_by_foster` or `story_permission` when the story requires it. Record `is_repost: false` for an initial courtesy story. Use the [classification table](WORKFLOW.md#classification-and-scheduling) and the existing Research findings to hold conflicts or uncertain permissions.

In `duplicate_review`, record the result, `scheduled_checked`, `published_checked`, and evidence references per platform. Clearing an earlier match requires `resolved_match` with the matched Research `source_revision`, `still_present: false`, and an evidence ID. An overflow candidate needs an `overflow_authorization` from the owner with `decision`, `at`, `evidence_id`, `reason`, and the exact `scope` of `work_id`, `platform`, and `scheduled_at`. The Publishing request cites that same receipt and carries a fresh operation authorization.

## Handoff receipts and restart

The review output lists platform states, slot proposals, a Drive plan or hold, and a Slack preview after verified Drive evidence. No live operation can be inferred from a mock state. The Phase 10 mock Publishing transcript supports `drive_intent` and `slack_intent`, each with the exact operation digest, timestamp, evidence ID and authorization. Include `allow_partial: true` only for an explicitly authorized partial handoff. A readback binds to that intent, verifies the exact operation, and records the result. Provide an independently approved `website_image` candidate when the story requires a website still and its social post uses video alone.

After an interrupted handoff, append `drive_reconcile` or `slack_reconcile`. Use the original operation ID, authorization-bound destination, timestamp, evidence ID, and outcome. A provider match is recorded as a readback. For no match or a partial Drive upload, include `destination_checked: true`, `match_count`, and the exact `folders` or `thread` reconciled. Include the already present verified Drive `files` with their IDs, digests, links and access evidence. A Drive retry cites the exact `remaining_files` from the report, and the final readback must preserve previously verified files. An ambiguous result stays held.

Keep the original authorization and cutoff for attempted schedules when resuming. Changes that would rewrite an attempted payload or erase its readback require reconciliation before a new operation can be proposed. Retain each checkpoint and the files it references for audit and recovery.
