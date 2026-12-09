# Publishing workflow design

Version 1.0 · Initial offline design approved by David Cristinzio on December 6, 2026

The Publishing Workflow handles scheduling and handoffs after [approved copy](Content-Workflow.md) and [approved media](Image-Workflow.md). The local runner performs offline preflight and replays mock verification. The Foundation governs live authorization. The initial image workflow baseline was accepted at commit `1519c7e`.

## Read-only capability verification

This section records the December 6 rehearsal. Use the [live connector reference](Shared/Operator-Reference.md) for current settings and evidence.

| Integration | Verified on December 6, 2026 | Open for live use |
|---|---|---|
| Metricool planner | The connected Tarheel Weimaraner Rescue brand uses America/New_York and has Facebook and Instagram configured. A seven-day schedule lookup returned one pending Facebook item and one pending Instagram item, each with platform state. The Instagram planner record exposes `isAiGenerated`. | Confirm the established media upload method, channel and format payloads, and reliable disclosure control and readback for each platform. The available create tool accepts media references. Readable planner settings alone do not verify write behavior. |
| Metricool publication history | Read-only analytics queries returned post-level date/time and ID data separately for Facebook and Instagram over a historical test window. | Validate exact matching of planner receipts to published posts and coverage for each intended format, including supplied video. Treat missing or ambiguous history as unverified. |
| Google Drive | Read access to TWR Shared and its social media folders. Available tools expose upload to a folder ID and metadata readback. | The established dog-story asset and record folder and exact Website Rainbow Bridge, Website Happy Tails, and Website-Alum destinations were not verified. Verify each target and intended recipients' access before handoff. |
| Slack | The Tarheel workspace and the adoption, alumni, happy-tail, and Rainbow Bridge channels were found. Available tools support thread readback and replies by originating channel ID and parent timestamp. | Each live work item needs its exact originating thread, verified Drive links, and authorization for the scoped handoff. |

No schedule, upload, or message write was used for the capability check.

## Publishing inputs

The Publishing Agent uses the Content and Image outputs to prepare each platform's exact operation. The publishing record defines the scope, approved copy and media, targets, preflight and receipts. [Publishing record fields](Publishing-Workflow.md#publishing-record) · [Approval gates](Shared/Approval-Gates.md)

## Execution and recovery contract

Follow the shared procedure for replay, authorization, independent verification and recovery. Use the dog-story workflow for website destinations, Drive verification, and the reply to the originating Slack parent. [Orchestration](Shared/Orchestration.md) · [Failure recovery](Shared/Failure-Recovery.md) · [Dog-story handoffs](Dog-Stories/WORKFLOW.md#drive-and-slack)

## Acceptance evidence

- Offline tests cover approval bypass, stale digest, wrong brand, blocked dog status, missing or inaccessible media, wrong destination, disclosure uncertainty, timezone conversion, and scheduling conflicts.
- Mock cases cover success, duplicate match, ambiguous timeout, one-platform failure, unavailable video format, missing Drive access, and the wrong Slack parent. Recovery preserves approved artifacts, exact payloads and previously verified receipts.
- Repeat the designated cases three times and run the existing content and image regression suites. Record connector evidence separately from simulated writes and verification.
- Keep real-asset validation, exact Drive destinations, the proven upload path, and per-platform disclosure readback as gates for a separate live trial.

**Approved scope.** The owner approved the offline increment and confirmed that live implementation must preserve Tarheel's established Metricool media handoff. Any external write uses its own operation-specific authorization.

[Social Media Rules](../01-Foundation/Social-Media-Rules.md) · [Approval Rules](../01-Foundation/Approval-Rules.md)
