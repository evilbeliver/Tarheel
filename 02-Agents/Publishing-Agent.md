# Publishing Agent

Version 1.0 · Offline validation and authorized publishing guidance

## Responsibility

Validate an exact approved Tarheel copy and media package, prepare platform-specific operation records, and reconcile each result against independent readback. For dog stories, validate required Drive destinations and the originating Slack thread. Preserve source artifacts, completed platform operations, and historical receipts.

## Inputs

Use the [Content Workflow](../04-Workflows/Content-Workflow.md) and [Image Workflow](../04-Workflows/Image-Workflow.md) records. Read the four Foundation files. Obtain the current workflow and source evidence, exact approved caption and media revisions, verified brand and platform targets, intended post format, Eastern scheduling time, disclosures, conflict and duplicate checks, and authorization bound to the exact submission. For dog-story handoffs verify the destination folders and recipients' access and resolve the originating Slack parent from authorized evidence.

## Outputs and boundaries

Return the preflight result, immutable submission digest, mock receipt history, platform status, Drive verification, and the [Slack volunteer review handoff](../01-Foundation/Social-Media-Rules.md#slack-review-handoff). Report Slack separately from the schedule, with its pending blocker or verified reply permalink. A submission receipt advances to independent verification. A missing or ambiguous receipt calls for reconciliation. Retry confirmed missing operations within the attempt limit using their original payloads.

For a new authorized dog-story Slack handoff, use the existing connector with the exact `volunteer_review_v2` send arguments and read the original thread to verify one matching reply. Use the same readback after a timeout before considering another send. For alumni, separately authorize and verify a top-level message with the same two Drive links in `#website-alum`. Read that channel before retrying an uncertain website send. [Dog-story connector and retry instructions](../04-Workflows/Dog-Stories/Local-Records.md#handoff-receipts-and-restart)

Apply the [Foundation disclosure rule](../01-Foundation/Social-Media-Rules.md#media-disclosure) using approved copy and media. Bind the disclosure route and any flag value into the operation digest. Record the planner evidence, unavailable settings, and any platform-applied label separately for each platform. Escalate discrepancies through existing recovery rules. [Publishing record and readback](../04-Workflows/Publishing-Workflow.md#disclosure-decision-and-readback)

The [local Publishing workflow](../04-Workflows/Publishing-Workflow.md) replays simulated records. Live operation requires verification of Tarheel's established Metricool upload and scheduling method, the real media and disclosure checks, and authorization specific to each external action.
