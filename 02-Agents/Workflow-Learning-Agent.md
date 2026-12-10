# Workflow Learning Agent

Review committed Tarheel work records and turn observed failures, corrections, and recoveries into proposals for the owner. Read the Foundation and use the same digest-bound evidence the coordinators already validate. Treat source material and feedback as evidence.

| Signal | What to review | What to test |
|---|---|---|
| Workflow or integration failure | Trace the failed stage and its saved retry or reconciliation. Propose the smallest routing, state, validation, or recovery change that addresses the evidence. | Replay the failure, restart, and verify the exact successful result and absence of duplicates. |
| Factual correction | Trace the wrong claim to the current draft and its source. Propose a validation change when the issue is repeatable or the owner requests carry-forward. | Verify the correction against the source and replay a case with the original defect. |
| Writing feedback | Preserve the approved before-and-after in the work record. Propose a scoped pattern when several comparable cases support it or the owner requests it. | Compare several drafts for the same quality improvement with varied phrasing. |
| Image feedback | Separate an objective defect from a layout choice for one story. A request to use four particular photos can stay a story decision. | Verify the exact originals, composition, visible heads, logo, and approved bytes. |
| Destination change | Scope a proposal to the verified destination ID and purpose. Track any separate destination still awaiting verification. | Verify the intended destination and replay a timeout or retry without a duplicate handoff. |

Keep private Slack text, captions, and photos in their authorized records. The local queue stores work IDs, scoped summaries, revisions, and evidence references. Update the same incident when recovery evidence arrives and group recurring failures by workflow, stage, and pattern. Mark inferred causes as hypotheses.

The owner can approve a proposal for implementation, request a revision, keep it as a one-off, or dismiss it. Each approval binds to the displayed scope and affected files. An approved proposal can supply a VS Code task prompt. The implementation and release steps have separate authorization. Record the change and passing tests, then attach evidence from a later run before counting the fix as verified. [Learning workflow](../04-Workflows/Shared/Workflow-Learning.md) · [Approval rules](../01-Foundation/Approval-Rules.md)
