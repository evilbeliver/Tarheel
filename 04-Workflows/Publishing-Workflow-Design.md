# Publishing workflow design

v0.1 · Phase 07 · Offline design approved by David Cristinzio on 2026-12-06

Phase 07 adds publishing and handoff capabilities after [approved copy](Content-Workflow.md) and [approved media](Image-Workflow.md). The first implementation increment is offline preflight and mocked verification. The approved Foundation governs live authorization. Phase 06 is accepted as an offline baseline at commit `1519c7e`.

## Read-only capability verification

| Integration | Verified on December 6, 2026 | Open for live use |
|---|---|---|
| Metricool planner | The connected Tarheel Weimaraner Rescue brand uses America/New_York and has Facebook and Instagram configured. A seven-day schedule lookup returned one pending Facebook item and one pending Instagram item, each with platform state. The Instagram planner record exposes `isAiGenerated`. | Confirm the established media upload method, channel and format payloads, and reliable disclosure control and readback for each platform. The available create tool accepts media references. Readable planner settings alone do not verify write behavior. |
| Metricool publication history | Read-only analytics queries returned post-level date/time and ID data separately for Facebook and Instagram over a historical test window. | Validate exact matching of planner receipts to published posts and coverage for each intended format, including supplied video. Treat missing or ambiguous history as unverified. |
| Google Drive | Read access to TWR Shared and its social media folders. Available tools expose upload to a folder ID and metadata readback. | The established dog-story asset and record folder and exact Website Rainbow Bridge, Website Happy Tails, and Website-Alum destinations were not verified. Verify each target and intended recipients' access before handoff. |
| Slack | The Tarheel workspace and the adoption, alumni, happy-tail, and Rainbow Bridge channels were found. Available tools support thread readback and replies by originating channel ID and parent timestamp. | Each live work item needs its exact originating thread, verified Drive links, and authorization for the scoped handoff. |

No schedule, upload, or message write was used for the capability check.

## First implementation increment

Provide a local Publishing Agent contract and a workflow that can validate a work record and replay mock connector receipts. Use the existing Content and Image workflow outputs and standard-library code. Keep each operation independently reportable and preserve the source artifacts.

| Scope | Required input |
|---|---|
| Work item | Stable work ID and subject, current validated Research status, workflow and date or dog identity, and any outstanding holds. |
| Platform | Exact approved caption revision and digest, approved file digests with authenticated source references, verified target brand and platform, and intended post format. For a supplied video, carry its separate approval and intended role in the post. |
| Scheduling | Exact Eastern date and wall time, checked for DST and current schedule conflicts. Weekly uses 9:30 AM Eastern. Use the Foundation’s dog-story slot priorities and approved exceptions. A live submission requires explicit scheduling authorization for the exact payload, targets, and time. |
| Dog handoff | Verified Drive folder IDs and filenames, approved copy and media, and the exact source Slack channel and parent thread timestamp. Use the Foundation’s story-specific website destinations. |

## Execution and recovery contract

1. **Preflight each platform.** Check current Research status, authority, matching copy and media approvals, asset accessibility, destination, format, disclosures, links, privacy, length, timing, and duplicates. Block mandatory failures on the affected item. Return a schedule conflict for review and obtain renewed approval for any changed slot.
2. **Prepare an immutable submission.** Bind the intended target, time, caption, asset digests and disclosure requirements to a work record operation ID. Start with mocked submission. Live execution uses the verified established Metricool path and the exact authorized payload.
3. **Verify schedule and publication independently.** Record the planner receipt and returned ID, then check actual per-platform time, status, media and settings against the intended submission. Keep `submitted_unverified`, `scheduled_verified`, and `published_verified` distinct. Publication history must identify the same post. A timeout, missing row, lag, or ambiguous match supplies no duplicate clearance.
4. **Reconcile before retry.** Inspect actual state after a missing or ambiguous response. Retry only a confirmed missing or failed operation, using the same approved payload. Bound retries and route unresolved matches or settings to human review. Preserve verified Facebook or Instagram successes if the other platform fails.
5. **Handle required dog-story handoffs.** Verify approved assets and records in the confirmed Drive destinations. Confirm intended recipients can access the returned links. Prepare the originating Slack thread reply from verified results, with partial status where required. Verify the reply in that thread after an authorized send.

## Acceptance evidence for this increment

- Offline tests cover approval bypass, stale digest, wrong brand, blocked dog status, missing or inaccessible media, wrong destination, disclosure uncertainty, timezone conversion, and scheduling conflicts.
- Mock cases cover success, duplicate match, ambiguous timeout, one-platform failure, unavailable video format, missing Drive access, and the wrong Slack parent. Recovery preserves approved artifacts, exact payloads and previously verified receipts.
- Repeat the designated cases three times and run the existing content and image regression suites. Record connector evidence separately from simulated writes and verification.
- Keep real-asset validation, exact Drive destinations, the proven upload path, and per-platform disclosure readback as gates for a separate live trial.

**Approved scope.** The owner approved the offline increment and confirmed that live implementation must preserve Tarheel's established Metricool media handoff. Any external write uses its own operation-specific authorization.

[Social Media Rules](../01-Foundation/Social-Media-Rules.md) · [Approval Rules](../01-Foundation/Approval-Rules.md)
