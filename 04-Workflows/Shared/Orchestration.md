# Workflow orchestration

Draft v0.1 · Phase 08 design · 2026-12-06

Use one durable work record to coordinate Research, Writing, Critique, Image and Publishing across the weekly and dog-story workflows. The orchestrator selects the next eligible capability using the record, applicable approvals, and verified outcomes. Each capability keeps responsibility for its existing checks.

This design starts with local state and offline recovery against the committed Phase 07.1 baseline at `d6a06b1`. Live scheduling and handoffs remain subject to the [publishing design gates](../Publishing-Workflow-Design.md) and Tarheel's established Metricool image handoff.

## Capability routing

| Capability | Scope and eligibility | Inputs and recorded output |
|---|---|---|
| Research | Weekly date range or authorized dog story | Authorized sources and request. Store the current source brief and scoped holds. |
| Writing | Date or dog story plus platform. Research must clear the scope. Weekly requires exact topic approval. | Current brief, applicable topic approval, requested platform and objective. Store the draft revision and digest. |
| Critique | One exact draft revision per platform | Draft, current brief and independent reviewer. Store structured verdict, findings and remediation route. |
| Copy approval | One exact passing draft per platform | Present the draft and verdict to an authorized human. Store the scoped receipt. |
| Image preparation and review | Approved copy on intended platforms for the subject. One shared weekly brief per date. For a dog story, each selected asset has its own provenance and permission. | Approved copy digests and the eligible image brief or original media. Store the candidate, digest and independent visual review. |
| Media approval | One reviewed asset revision | Present the exact candidate to an authorized human. Store the scoped receipt. |
| Scheduling and verification | Separate Facebook and Instagram operations | Current Research, approved copy and media, verified preflight, and explicit scheduling authorization. Store intent before submission, then receipts and independent readback. |
| Drive and Slack | Dog stories with verified schedule or publication results and approved handoff scope | Verified Drive destinations and links, required recipient access, and the originating Slack parent. Store Drive readback before verifying the Slack reply. Label an authorized partial handoff accurately. |

## Resume decision

1. Load the [state record](State-Management.md). Validate the work scope, versions and referenced artifact hashes. Replay the relevant existing workflow before relying on the summary.
2. Reconcile any unresolved external intent first. Preserve verified work on each platform independently.
3. Find the first eligible step in the affected scope. Return the exact input references and next action. If a [human gate](Approval-Gates.md) is pending, present that item for decision. Follow the [recovery contract](Failure-Recovery.md) for failed or interrupted work.
4. Persist each accepted output or receipt before advancing. Independent scopes can proceed when their own requirements are satisfied.

## First implementation increment for review

Add a local state loader and next-action planner that validates the schema and replays the existing offline records. Test a fresh process resuming a partial schedule, missing or changed artifacts, stale approvals, readback ambiguity, and retry exhaustion. Then test that recovery produces a handoff preview only from current verified results. The owner reviews this contract before the implementation increment.
