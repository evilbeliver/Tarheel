# Workflow orchestration

Version 1.0

Use one durable work record to coordinate Research, Writing, Critique, Image and Publishing across the weekly and dog-story workflows. The orchestrator selects the next eligible capability using the record, applicable approvals, and verified outcomes. Each capability keeps responsibility for its existing checks.

The [weekly coordinator](../7-Day-Posts/WORKFLOW.md#use-the-local-coordinator) and [dog-story coordinator](../Dog-Stories/Local-Records.md) replay supplied evidence, save checkpoints, and report the next action. Operators handle authorized live scheduling and handoffs using Tarheel's established connector paths. [Publishing design and evidence](../Publishing-Workflow-Design.md)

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
| Drive and Slack | Dog stories with verified schedule or publication results and approved handoff scope | Verify the Drive story record and media before replying with the two links in the originating Slack thread. Record the reply permalink and carry any authorized partial status in Drive and the completion report. |

## Resume decision

1. Load the [state record](State-Management.md). Validate the work scope, versions and referenced artifact hashes. Replay the relevant existing workflow before relying on the summary.
2. Reconcile any unresolved external intent first. Preserve verified work on each platform independently.
3. Find the first eligible step in the affected scope. Return the exact input references and next action. If a [human gate](Approval-Gates.md) is pending, present that item for decision. Follow the [recovery contract](Failure-Recovery.md) for failed or interrupted work.
4. Persist each accepted output or receipt before advancing. Independent scopes can proceed when their own requirements are satisfied.

## Resume and recovery checks

Use the Workflow Learning role to review committed runs and explicit corrections in the local incident queue. Route an approved proposal to a separate implementation task. [Workflow learning](Workflow-Learning.md)

The offline acceptance checks cover fresh-process recovery, missing or changed artifacts, stale approvals, ambiguous readbacks, exhausted retries, and handoffs built from verified results. Dog-story acceptance cases are kept locally in `04-Workflows/Dog-Stories/Acceptance.md`. [Weekly acceptance](../7-Day-Posts/WORKFLOW.md#record-and-acceptance-checks)
