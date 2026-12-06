# Workflow failure recovery

Draft v0.1 · Phase 08 design

Recover by resuming the affected capability. Keep approved copy and media, original request and receipts, and successful results from other platforms. Use Tarheel's established Metricool upload and scheduling path once verified and authorized.

## Reconciliation and retry

| Recorded state | Next action |
|---|---|
| `pending` or `blocked` | Resolve the prerequisite or approval. The stage may become ready when the exact scope is eligible. |
| `in_progress` after interruption, or `reconcile_required` | Inspect actual system state for the original operation. An accepted request, failed response, or timeout alone cannot establish the outcome. A restarted session must not submit the same operation again just because the receipt is missing. |
| One exact match | Record the provider ID and independent readback against the original payload. Preserve the matching scheduled or published result and continue only dependent unfinished work. |
| Confirmed failure or no match | Record scoped evidence. For a schedule retry, verify both schedule and publication records and a clear slot. For Drive or Slack, check the exact folder and file or originating thread for an existing result. Retry the same approved payload only after reconciliation clears it. |
| Ambiguous result | Keep the item unresolved and route it for review. Preserve another platform's verified result. |
| `retry_exhausted` | Record the reason and keep the item held. Further work requires a scoped human decision and a new documented attempt budget. |

Use the existing three-attempt budget per scheduling operation in the offline Publishing Workflow. For other capabilities, honor their recorded limits. Extend a budget only through the applicable authorized resume path, without erasing historical attempts. Re-delivery of an identical receipt event does not consume a new attempt. Reuse of an event ID with changed evidence requires review.

## Partial Dog Story example

The Research, Writing, Critique, copy approval, media preparation and media approval records are complete. Facebook scheduling is independently verified. Instagram returned a failure without conclusive readback. Drive and Slack are pending.

1. Inspect Instagram's planner and publication records for the same brand, platform, schedule, and approved copy and media. If there is one exact match, record its real result. If both record sets confirm absence and the slot is clear, retry Instagram within the existing budget. Hold an ambiguous match.
2. Keep Facebook's planner ID and verification receipt. Use the same approved captions and media. Leave successful steps closed.
3. Continue required Drive verification and the originating Slack handoff when prerequisites and scoped authorization are present. If the owner authorizes a partial handoff, report Facebook's verified status and Instagram's actual status separately. Refresh the handoff when verified results change.

[Foundation recovery and verification rules](../../01-Foundation/Approval-Rules.md) · [Publishing replay behavior](../Publishing-Workflow.md)
