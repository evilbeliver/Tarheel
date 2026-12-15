# Live connector reference

Maintain one current operator reference in authorized storage. A private local copy can use `operator-reference.local.md` at the repository root. Keep credentials in the connected services or their approved credential store.

For each setting, record the exact target or capability, the verification date, who checked it, and the source or receipt. Mark a setting `verified` when the evidence confirms its exact scope. Leave candidate destinations and unavailable capabilities `pending`. Update the reference when an account, destination, access grant, or connector behavior changes.

| Setting | Evidence to record |
|---|---|
| Metricool brand and account mapping | Brand ID and name, Eastern timezone, and the separate Facebook and Instagram account identifiers returned by the connected account. |
| Metricool upload and format support | The established attachment path, supported format and media combinations by platform, and the authorized result that verifies each combination. |
| Metricool verification and disclosure | The provider fields used to match planner and publication records. Record supported controls and observed readbacks for each platform and media origin. |
| Google Drive destinations | Approved folder IDs for `dog_records`, `website_happy_tails`, and `website_rainbow_bridge`, with the applicable filename convention and checks for intended recipient access. |
| Slack workspace and source channels | Verified workspace ID and host, authorized source and monitored channel IDs, and the confirmed Rainbow Bridge source. Verify the exact originating parent from each request. |
| Alumni website Slack destination | Use the owner-supplied `#website-alum` channel ID `C0BF2LPAPHR`. Verify the channel in the connected workspace and confirm both story links open for the website reviewers. Use the shared `dog_records` package and record the original request thread and the website channel message independently. |
| Operator and reviewer authority | Authorized identities and scopes for requests, reviews, schedules, Drive handoffs, and Slack replies, with the approval record that establishes each scope. |

Use the relevant confirmed values when preparing [Publishing records](../Publishing-Workflow.md#publishing-record) and [dog-story intake records](../Dog-Stories/Local-Records.md#manifest-and-intake-evidence). Save current operation-specific evidence and authorization with each work record. If a required value is pending, hold the affected action and record the missing evidence. [Approval gates](Approval-Gates.md) · [Existing connector evidence](../Publishing-Workflow-Design.md#read-only-capability-verification)
