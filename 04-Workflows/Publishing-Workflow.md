# Publishing workflow

Version 1.0 · Offline validation and receipt replay

The [Publishing Agent](../02-Agents/Publishing-Agent.md) prepares immutable platform operations from [approved content](Content-Workflow.md) and [approved media](Image-Workflow.md). The local runner reads supplied work records and replays mock receipts. The [approved design](Publishing-Workflow-Design.md) records the read-only capability checks and live gates.

```sh
python3 -B 04-Workflows/publishing_workflow.py path/to/content-record.json post path/to/publishing-record.json
```

`post` is the Content Workflow subject ID. Media paths are relative to the publishing record. The output contains a state and receipt history for each requested platform, any asset errors, and the status of required Drive and Slack handoffs.

## Publishing record

| Field | Contents |
|---|---|
| `mode`, `as_of` | `offline_mock` and the preflight timestamp with explicit offset. |
| `trusted_targets` | Verified brand ID, allowed scheduling actors, and platform records with account ID, format-to-media combinations, and supported disclosure states. Mock target evidence applies only to the replay. |
| `media` | Named media assets with a local image or video approval `record`, actual `file`, and authorized `originals` mapping where required. |
| `submissions` | One record per platform with brand and account IDs, exact `copy_digest`, format, requested `scheduled_at` in Eastern with offset, ordered approved asset IDs, and truthful `disclosure`. Include a scoped slot exception with its evidence reference when applicable. |
| `preflight` | For each platform, operation digest, evidence ID, `checked_at`, and affirmative checks for scheduled duplicates, published duplicates, slot availability, privacy, and destination. |
| `schedule_authorizations` | For each platform, trusted actor, `decision: "approved"`, time, evidence ID, and authorized operation digest. |
| `trusted_handoff`, `handoff` | For dog stories, verified folder IDs by required role and exact Slack `channel_id` and `parent_ts`. Include the authorized handoff actors with the trusted record. Supply verified file names and digests for `caption:<platform>` and `media:<asset>`, and a name for the versioned operational record. |
| `events[]` | Ordered, uniquely identified mock receipts. Use the appropriate platform or handoff operation digest to bind each receipt. |

A ready operation supplies the exact copy, asset hashes, target account, disclosure, and scheduling timestamp. An approval for a changed payload requires a new digest. The command can display a derived operation digest before mock preflight and scheduling approval are present. Its state stays blocked until both are provided.

## Tarheel connector recovery

Use the [live connector reference](Shared/Operator-Reference.md) to confirm the established upload path, brand, accounts and supported settings. Before an authorized dog-story submission, verify the approved local media bytes and obtain the exact approved copy and receipts from the [dog-story record](Dog-Stories/Local-Records.md#handoff-receipts-and-restart). If a prerequisite is unavailable, report the affected platform or shared artifact and retain the saved approvals.

Before calling Metricool, checkpoint a `schedule_intent` for the ready platform operation and confirm the checkpoint succeeded. After an interruption, reconcile the saved intent against the planner and publication history even if the response is missing. Preserve each verified platform result. Retry only a confirmed absent operation with a clear slot, within the existing attempt budget and with the same approved caption, file, and schedule. Checkpoint a new intent before each retry. [Shared recovery rules](Shared/Failure-Recovery.md#reconciliation-and-retry)

## Disclosure decision and readback

Apply the [Foundation media disclosure rule](../01-Foundation/Social-Media-Rules.md#media-disclosure) on the established Metricool upload path. Set `trusted_targets.platforms.<platform>.ai_generated_flag_supported` from verified account capability when the route uses or checks a flag. Record `submissions.<platform>.disclosure` as `generated` or `authentic`, matching the approved candidate provenance. Local replay derives `payload.disclosure_plan` and binds it to the operation digest with the exact approved caption and file hashes.

| Workflow and platform | Approved decision | Planner evidence |
|---|---|---|
| Weekly Facebook | `route: "caption"` uses the disclosure line already included in approved copy. A separately selected native `ai_flag` route requires verified support and approval of that route. | Exact final caption, including its disclosure line, or the native flag for the approved flag route. |
| Weekly Instagram | `route: "ai_flag"` and `is_ai_generated: true`. | Metricool's `instagramData.isAiGenerated`, recorded as `observed.is_ai_generated: true` in the normalized planner receipt. |
| Dog story on Facebook or Instagram | An available native control uses `route: "ai_flag"` and `is_ai_generated: false`. A verified lack of control uses `route: "unavailable"`. | Normalize the observed flag when exposed. An unavailable readback stays `unverified`. An independent match can verify the schedule even when the platform exposes neither the control nor the setting. |

`disclosure_verification` records the observed result. Carry platform-applied labels in `observed.platform_label` and provider disclosure requirements in `observed.disclosure_required`. Route these observations and flag discrepancies for review. Native flag verification requires planner evidence. Publication history that omits the flag can carry forward that planner evidence. Follow the [reapproval rules](../01-Foundation/Approval-Rules.md#human-gates) when an approved caption or image changes. The December 7, 2026 Eastern rule preserves the digests of earlier offline records that lack the newer disclosure fields.

Record schedule and disclosure states separately for each platform. The Colt pilot receipt records a verified Facebook schedule with disclosure readback unavailable and a verified Instagram flag off. Require separate evidence of control availability for each target. A supported control with a missing flag readback remains unresolved. Keep an authentic-media flag off where it is controllable.

## Mock receipt handling

- `schedule_intent` records `id`, `platform`, `operation_id`, `evidence_id`, and `at` after preflight and before the platform call. It counts one attempt and leaves the platform awaiting reconciliation on restart. Include its `id` as `intent_id` and an evidence timestamp `at` on subsequent platform receipts. A matching readback can resolve an intent even when the submission outcome is missing.
- `mock_submit` records `accepted`, `failed`, or `timeout`. An accepted receipt names the planner ID. All outcomes require independent readback or reconciliation. Historical mock records can replay their original receipts directly.
- `schedule_readback` and `published_readback` compare one reported match with the intended platform, account, caption, media, format, and disclosure. Schedule verification checks the intended time, planner ID, and exact `observed.auto_publish` when the operation binds `auto_publish`. For dog-story review, carry the actual verified Metricool deep link as `observed.planner_url`. Publication verification also requires an actual post ID and publication time. Save mismatches as unresolved evidence for that platform and reconcile an uncertain write before retrying.
- `reconcile` records `missing`, `failed`, or `ambiguous`. Retry only when both the schedule and publication records were checked, there is no match, and the slot is clear. The attempt limit is three per operation. An exact event replay is idempotent.
- `drive_readback` binds the reported folder and file manifest, content digests, actual links, recipient access, and scoped approval to its operation. Keep the operational record in the dog-record destination. Website destinations receive the verified copy and approved still imagery. For new dog-story handoffs, `handoff.review_format: "volunteer_review_v2"` binds the digest to the canonical JSON `plan.record_content`, which includes the approved captions and verified platform schedules and planner links. Historical formats use the canonical platform snapshot for their record digest.
- `slack_readback` binds the originating channel and parent, reply ID, verified preview digest, and separate approval. Both versioned formats verify one exact reply with `observed_text`, `match_count: 1`, and its `reply_permalink`. Version 2 uses the dog-story coordinator's verified intake parent and two recipient-verified Drive links. The coordinator exposes the exact thread-only connector arguments in `slack.preview.send_args`. Historical formats retain their original previews and digests. Report partial status in the story record and completion report. When the platform state advances, retain earlier verified handoffs and recheck the updated preview before using it. [Dog-story connector and retry instructions](Dog-Stories/Local-Records.md#handoff-receipts-and-restart)

## Verify the offline increment

```sh
python3 -B 06-Quality/Test-Cases/Publishing-Workflow/verify.py
```

The test fixtures build from the approved content and image workflow shapes with simulated brand, media, approval, and receipt records. Before live work, verify Tarheel's established Metricool media upload steps, actual format and disclosure controls, real-asset approval, and the exact Drive destinations. Live scheduling and handoff authorization remain bound to their respective payloads.

## Document readback recovery

Persist the created document ID and written revision alongside its exact authorized text before attempting readback. The read-only `verify_document_text` helper takes the existing file and revision, expected bytes and the established Docs and Drive read callbacks. Each callback returns the provider status and, on success, the same file ID, revision and text bytes. For a 429, use the provider's parsed Retry-After seconds when available. The helper retries Docs once within the wait limit and tries a Drive export for the same file if quota prevents Docs verification. Evidence retains the methods, status and expected and observed hashes. Docs readback compares the exact text and allows the document's terminal newline. Drive export comparison allows a leading UTF-8 BOM, CRLF and extra empty lines. It preserves existing lines, spacing within lines, words, links and hashtags.

Treat an existing document with unreadable content or uncertain permissions as unresolved. Record known existing file IDs during reconciliation, using `existing_unverified` when appropriate. A new upload requires verified absence under the original Drive intent. Verify folder placement, exact media digest and recipient access separately before Slack. For alumni, use the same verified story record and media links in the originating thread and in the authorized top-level message to `#website-alum`.

Planner and publication readbacks are reported separately. For recorded live receipts, a provider media-reference match and a hash match against the approved local file are different checks. Keep the Facebook and Instagram disclosure results scoped to the provider fields actually exposed.
