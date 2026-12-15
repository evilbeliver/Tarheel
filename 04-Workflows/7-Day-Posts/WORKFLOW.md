# 7-Day Tarheel Post Workflow

Version 1.0 · Initial design approved by David Cristinzio on December 6, 2026

Use this workflow to coordinate a week of Tarheel Weimaraner Rescue Facebook and Instagram posts. It follows the [Foundation](../../01-Foundation/Social-Media-Rules.md) and uses the existing [Content](../Content-Workflow.md), [Image](../Image-Workflow.md) and [Publishing](../Publishing-Workflow.md) contracts. The offline coordinator replays supplied capability records, saves the work state, and shows the weekly plan, receipts and next steps. Live scheduling depends on verification of the established Metricool media handoff and destination configuration and explicit authorization for the actual posts.

## Start a week

Provide the inclusive start and end dates, the weekly objective, the authorized Research scope, and any owner-approved campaign reservations. Use the [input schema](Input-Schema.json) and [weekly plan template](Templates/Weekly-Plan.md). Confirm the exact seven consecutive calendar dates in `America/New_York` before Research. The standard slot is 9:30 AM Eastern on each approved date, with the offset calculated for that date. An occupied slot without a documented resolution holds the affected work.

## Run the workflow

| Step | Action and evidence |
|---|---|
| 1. Confirm dates | Create a stable weekly work ID and one subject per date. Record both target platforms. Capture any campaign reservation with its date, scope and owner authorization. |
| 2. Research observances | Use the Research Agent’s brief and the [holiday sources and ignore list](Holiday-Selection.md). Check the occurrence date and location, screen political or controversial topics out, and record the direct source and proposed dog-related angle. Find a verified same-date alternate when available. |
| 3. Approve the weekly plan | Present all seven dates together, including alternatives, holds and reservations. The owner can approve all eligible dates, approve individual dates, swap topics, or skip dates. Bind the decision to each exact date, observance and Research revision. Start Writing only for dates with explicit topic approval. |
| 4. Draft for both platforms | Send the approved topic and eligible Research facts to the Writing Agent. Capture the separate captions, one primary CTA, 3–5 relevant hashtags including `#TarheelWeimaranerRescue`, the final Instagram count of at most 2,200 characters, and the shared daily image concept and prompt. Apply the [Facebook caption disclosure rule](../../01-Foundation/Social-Media-Rules.md#media-disclosure) before copy approval. |
| 5. Critique and remediate | Record the authorized operator’s findings for each exact caption revision before presenting it for approval. Block failed required checks, route issues to their owner, and preserve passing work. Apply the [existing retry and recovery rules](../Shared/Failure-Recovery.md). |
| 6. Approve copy | Obtain written human approval from an authorized reviewer other than the preparer for each passing caption revision. Use the [daily review template](Templates/Day-Review.md). Both platform captions for the date must have current approval before image preparation. |
| 7. Prepare daily images | Prepare one independent 1:1 image for each approved date, shared by that day’s Facebook and Instagram posts. Match the scene to its observance. Apply the supplied TWR logo quietly after generation and keep every dog’s full head visible and prominent at feed size. Follow the [Foundation Image Rules](../../01-Foundation/Image-Rules.md). |
| 8. Approve images | Record the operator’s checks on the final branded image, then obtain David Cristinzio’s image approval. Bind the approval to the date, final branded delivery, candidate revision, file digest and both approved copy revisions. [Final delivery evidence](../Image-Workflow.md#final-weekly-delivery) |
| 9. Validate the schedule | Check date, Eastern time, correct brand and platform account, approved copy, date-to-image mapping, applicable disclosure, privacy, existing campaign reservations and duplicate status in scheduled and published records. Require explicit authorization for each exact scheduling operation. |
| 10. Schedule in Metricool | For authorized live work, use the established Metricool method. Record submission intent and the response per date and platform. For offline work, use simulated receipts. |
| 11. Verify and archive | Independently match the Facebook and Instagram planner records against each approved operation’s date, time, caption, asset, and [disclosure decision](../Publishing-Workflow.md#disclosure-decision-and-readback). Archive evidence and report seven date rows, including partial results, using the [output schema](Output-Schema.json) and [execution receipt template](Templates/Execution-Receipt.md). A verified schedule records what is queued. Publication requires its own evidence. |

## Exceptions and recovery

- **Reserved campaign**. Keep the owner-approved date visible in the plan and report it as reserved. Leave the existing campaign alone. A weekly run requires its own approved scope to create or change campaign content.
- **Unavailable holiday source**. Hold the date until Research verifies the observance or finds a supported replacement. Obtain topic approval for the replacement. Other eligible dates can advance.
- **Topic swap or skip**. Keep the original date. Verify and screen the replacement, update the plan and capture explicit approval for the changed topic before Writing. Record a skipped date as held at the owner's request. Keep valid approvals for other dates.
- **Rejected copy or mismatched media**. Hold the affected date. Use the finding to revise the affected caption or correct the approved image mapping. Preserve the other caption’s approval when its covered evidence and revision still match. Recheck approvals and scheduling authorizations for any changed scope.
- **Partial or uncertain scheduling**. Keep verified receipts. Check both scheduled and published records for the unresolved platform operation before retrying. Retry only a confirmed missing operation with the same approved payload, within the existing Publishing attempt limit and while the approved slot is still in the future. Escalate ambiguous readbacks, expired slots or exhausted attempts.
- **Interrupted session**. Reload the last durable work record, verify file references and hashes, and replay existing evidence. Reconcile unresolved scheduling intent before retrying. Resume the next eligible step using saved approvals and artifacts.

## Record and acceptance checks

Apply the [shared state contract](../Shared/State-Management.md) and [approval gates](../Shared/Approval-Gates.md). Keep immutable Research, plan, caption, critique, image, and Publishing evidence in the authorized work record. Store the last state and digest-bound archive manifest, including incomplete runs. Weekly archival uses the work record. Drive and Slack handoffs apply to dog stories under their own rules.

The schemas cover record shape. The coordinator also verifies that dates are consecutive and match across input, Research, state and output, that exceptions are in range and unique, and that each verified receipt resolves to the correct current operation. Validate 9:30 AM with the date’s Eastern offset. Use exactly one approved image for both platforms on an ordinary date, with a distinct image for each ordinary date. A changed topic, caption, media file or schedule operation reopens only gates whose underlying evidence changes. Scope weekly copy inputs to the subject’s supported facts and retain the full Research brief in the archive.

The offline acceptance set covers a standard week, a reserved fundraising campaign, an unavailable holiday source, a wrong-date image, rejected copy and remediation, partial scheduling failure, interrupted recovery, holiday screening, and a same-date swap that preserves other date approvals. Test cases and results live in the Git-ignored `06-Quality/Test-Cases/End-to-End/7-Day-Posts/` directory.

## Use the local coordinator

Keep the manifest and immutable evidence files in an authorized local work directory. Start with revision `0`. To checkpoint later evidence, save a new manifest and pass the last reported revision. Running the command with just the directory reloads and validates the saved state in a fresh process. [Local record format](Local-Records.md)

```sh
python3 -B 04-Workflows/weekly_workflow.py /path/to/work-directory manifest-1.json --expect-revision 0
python3 -B 04-Workflows/weekly_workflow.py /path/to/work-directory
```

## Live operating requirements

Confirm Tarheel’s established Metricool media upload steps, actual accounts and supported disclosure settings using the [live connector reference](../Shared/Operator-Reference.md). Obtain separate authorization for the exact approved posts before any live submission.
