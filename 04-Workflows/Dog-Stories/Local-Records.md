# Local dog-story records

This record format supports the accepted Phase 10 v0.1 offline baseline. [Acceptance record](Acceptance.md)

The coordinator replays supplied evidence in `offline_mock` mode and keeps digest-bound checkpoints. Use one authorized local work directory per intake event. The intake event ID and originating parent stay fixed. Reopening the same manifest returns the saved checkpoint. New evidence goes in new files and advances the last reported revision. The command performs local file operations. Slack collection, writing, critique, rendering media and readbacks are supplied as records.

```sh
python3 -B 04-Workflows/dog_story_workflow.py /path/to/story-work-directory manifest-1.json --expect-revision 0
python3 -B 04-Workflows/dog_story_workflow.py /path/to/story-work-directory
python3 -B 04-Workflows/dog_story_workflow.py /path/to/story-work-directory --media-only
python3 -B 04-Workflows/dog_story_workflow.py /path/to/story-work-directory --approved-copy facebook
```

On “try again,” reload the checkpoint for the known work ID or originating Slack parent. Use the saved next action and its exact artifact reference for the affected step. When the owner asks to focus on images, use `--media-only` on that same checkpoint. Add `--asset <candidate-id>` when a specific candidate is in scope. If the story or requested step cannot be identified, resolve that ambiguity before acting. These inspection commands return evidence for the operator and keep the checkpoint revision intact.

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

For new records, include `story_source_ids` and `photo_source_ids` in `slack_evidence`. Resolve the story and photo message permalinks against the verified parent, replies or history. Authorized files supplied directly by the owner can cite an `owner_attachment` source with an `evidence_id`. Keep `parent_source_id` and the intake thread bound to the original request even when the story and photos came from other messages. For a follow-up, record `previous_approved_post_source_id` when the last approved post is available. The source entry carries its approval or verification `evidence_id`. In `public_facts`, use `story_role` (`lead` or `context`) and `fit` (`requirement` or `recommendation`) where applicable. The lead observation cites the actual story source. These tags pass to Writing without exposing private Slack locations.

### Slack originals

1. Record the authorized message permalink and Slack file ID with each original. Bind the reference to the pictured dog IDs and existing Research source IDs. Record discovered attachments with `accessible: false` until the bytes are retrieved and opened. Keep the retrieval attempt and failure reason in the restricted source evidence.
2. Try the connector download. If the message is readable but download fails, recover the same file from the same message in the signed-in, authorized Slack app when available. Confirm the workspace, message and file ID. Open the photo or play the clip and check that it matches the authorized source. Record the route and SHA-256 of the original bytes. If both routes fail, report the exact attachment and reason and hold that asset. Another authorized original may proceed if it meets the story's media requirements.
3. Add recovered bytes as `media.original.<asset_id>`. Mark the source reference accessible with the same digest in a new Research revision when availability or the digest was previously unknown. The coordinator checks the local digest and photo header before returning a preparation action. Opening the original and checking visible content or clip audio remain operator checks.

List the intended originals in `dog.selected_photo_ids`. Record `retrieval.stage` on each photo as `located`, `downloaded`, `visually_verified`, or `unavailable`. Use `visually_verified` only after inspecting the original and supply its `evidence_id`. Record the recovery route and Slack file ID where applicable. If a selected original remains unavailable after checking available routes, record `retrieval.reason` for that asset. The coordinator holds layout selection while any selected original remains unresolved. Once each has a disposition, use the verified photos that fit. When selecting a specific approved collage reference, set `dog.collage_reference` before rendering. Record a new Research revision for changes to those media fields.

In `duplicate_review`, record the result, `scheduled_checked`, `published_checked`, and evidence references per platform. Clearing an earlier match requires `resolved_match` with the matched Research `source_revision`, `still_present: false`, and an evidence ID. An overflow candidate needs an `overflow_authorization` from the owner with `decision`, `at`, `evidence_id`, `reason`, and the exact `scope` of `work_id`, `platform`, and `scheduled_at`. The Publishing request cites that same receipt and carries a fresh operation authorization.

## Handoff receipts and restart

At copy approval, checkpoint the full `draft.caption` and matching `copy_approval` event for each platform in the existing Content record. Save exact line breaks, emoji and hashtags. Carry that record forward as the manifest links the media revision and scoped schedule authorization. `--approved-copy facebook` and `--approved-copy instagram` each return the current approved draft, digest and receipt. If a platform's exact copy or approval is missing or differs, hold that submission and identify the missing evidence. Preserve the other platform's verified results and any separately valid approval. A missing or unverifiable shared asset holds every submission that uses it. Treat summaries and superseded drafts as historical context.

For an image-only revision, retain the exact caption receipts and save the new candidate as a separate file and review record. Obtain independent image review and human image approval for that candidate digest. If it changes an authorized schedule payload, obtain a new scoped schedule authorization. Retain any earlier verified schedule and reconcile it before addressing a change to an attempted operation.

The review output lists platform states, slot proposals, a Drive plan or hold, and a Slack preview after verified Drive evidence. No live operation can be inferred from a mock state. The Phase 10 mock Publishing transcript supports `drive_intent` and `slack_intent`, each with the exact operation digest, timestamp, evidence ID and authorization. Include `allow_partial: true` only for an explicitly authorized partial handoff. A readback binds to that intent, verifies the exact operation, and records the result. Provide an independently approved `website_image` candidate when the story requires a website still and its social post uses video alone.

For new dog-story handoffs, set `handoff.review_format` to `volunteer_review_v1` before the Drive intent. Keep the legacy format when replaying already recorded handoffs so their original authorization digests remain valid. Record each planner deep link in its verified platform readback as `observed.planner_url`. The coordinator builds `slack.preview.text` using each platform's exact approved caption, its Eastern time and planner link, and the recipient-verified Google Drive links from the dog-record folder. Use the preview as the plain-text reply to the originating message. After readback, record `reply_id` as the actual reply timestamp, `reply_permalink`, `match_count: 1`, and the exact normalized `observed_text` alongside the existing parent, message digest and authorization. [Publishing record fields](../Publishing-Workflow.md#mock-receipt-handling)

After an interrupted handoff, append `drive_reconcile` or `slack_reconcile`. Use the original operation ID, authorization-bound destination, timestamp, evidence ID, and outcome. A provider match is recorded as a readback. For no match or a partial Drive upload, include `destination_checked: true`, `match_count`, and the exact `folders` or `thread` reconciled. Include the already present verified Drive `files` with their IDs, digests, links and access evidence. A Drive retry cites the exact `remaining_files` from the report, and the final readback must preserve previously verified files. An ambiguous result stays held.

Keep the original authorization and cutoff for attempted schedules when resuming. Changes that would rewrite an attempted payload or erase its readback require reconciliation before a new operation can be proposed. Retain each checkpoint and the files it references for audit and recovery.
