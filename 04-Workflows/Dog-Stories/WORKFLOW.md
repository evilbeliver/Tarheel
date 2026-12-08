# Dog Story Workflow

v0.1 · Offline baseline accepted by David Cristinzio on December 6, 2026 · Implementation commit `0dfc2f5`

Turn an authorized Slack story into verified Facebook and Instagram results, a Drive record, and a reply in the originating Slack thread. Reuse the [Research Agent](../../02-Agents/Research-Agent.md), [Content Workflow](../Content-Workflow.md), [Image Workflow](../Image-Workflow.md), [Publishing Workflow](../Publishing-Workflow.md), and [shared state contract](../Shared/State-Management.md). The [Foundation operating rules](../../01-Foundation/Social-Media-Rules.md) and [approval rules](../../01-Foundation/Approval-Rules.md) govern each action.

## Intake and execution

| Step | Action and evidence |
|---|---|
| 1. Open one work record | Accept a direct owner request with a Slack source, or a qualifying request that explicitly tags David Cristinzio in authorized monitored intake. Record the intake authorization, stable Slack channel ID and parent timestamp, source permalink, requested story, and intended platforms. Repeated delivery of the same intake event reopens the existing record. A later authorized update stays in its originating thread. |
| 2. Research the dog and history | Read the parent, replies and relevant authorized history for the same dog. Record the reply destination, actual story source, and photo sources separately. Compare a follow-up with the last approved post when available. Bind current facts and media permissions to stable dog IDs and keep private material in restricted evidence. |
| 3. Classify and check for duplicates | Treat the channel prefix as a clue and verify it against current status, outcome, permissions and dated history. Hold unknown or conflicting classifications. Check scheduled and published records for each intended platform. A duplicate match or incomplete evidence holds that platform until resolved. A new general preflight assertion cannot clear a recorded match. |
| 4. Write and critique | Draft distinct Facebook and Instagram captions from verified public-safe facts. Lead a follow-up with one new observable moment and use relevant prior details for context. Keep confirmed requirements and attributed recommendations distinct. Check facts, tone, and platform requirements independently, then checkpoint each passing caption and written approval. [Local work record](Local-Records.md#handoff-receipts-and-restart) |
| 5. Prepare and approve authentic media | Resolve each intended original before choosing a layout. Choose an approved [collage reference](../../05-Knowledge/Brand/Dog-Story-Collage.md) before rendering when it fits the photos. Preserve original bytes, full heads and unobtrusive branding. Independently review and obtain human approval for each image or clip revision. An image-only revision retains approved captions. [Photo recovery](Local-Records.md#slack-originals) · [Image Rules](../../01-Foundation/Image-Rules.md) |
| 6. Propose slots and authorize scheduling | Apply the priority table below in Eastern time. Check the actual planner for collisions, existing campaigns and protected weekly posts. Show the exact slot, accounts, caption and media revisions, format and disclosure in the scheduling authorization. Obtain explicit approval for that exact operation before any live submission. |
| 7. Schedule and verify | Use Tarheel's established Metricool media handoff. Persist intent per platform before submission. Independently verify each result against planner records, including date, time, identifiers, media, and [authentic-media disclosure and flag readback](../Publishing-Workflow.md#disclosure-decision-and-readback). Track publication separately when supported by post-level evidence. Preserve the verified platform when the other platform needs reconciliation. |
| 8. Verify Drive handoff | Use the [approved destination rules](#drive-and-slack). Obtain authorization for the exact file-to-folder manifest. Verify file IDs, the expected files and links in their actual folders, and intended recipient access. |
| 9. Verify Slack handoff | Obtain separate authorization for the exact [two-link review reply](../../01-Foundation/Social-Media-Rules.md#slack-review-handoff). Send it under the verified parent bound at intake with channel broadcast disabled. Independently verify one exact reply and record its permalink. Report Slack as pending with the blocker until that evidence exists. |

## Classification and scheduling

All times use `America/New_York`. Compare competing eligible work before proposing the 3:30 PM slot. Preserve any already approved or scheduled operation and escalate unresolved conflicts. Review current status and duplicates again for a later slot or week. A slot suggestion never authorizes publication.

| Class | Evidence and default behavior | Slot preference |
|---|---|---|
| `2a` unsigned release | Hold posting until the release and classification are verified. | None |
| `2` release, transport, or foster update | Confirm release and current state. Use a foster CTA only when supported. | First priority at 3:30 PM, then 6:30 PM for foster overflow |
| `3` adoption-ready | Verify current availability and the public dog-specific full-bio or adoption link for every featured adoptable dog. | Second priority at 3:30 PM, then 6:30 PM |
| `4` medical or hospice | Use verified updates and appropriate tone. Preserve uncertainty and review privacy before drafting. | 6:30 PM |
| `5` adopted, including foster fail | Confirm the completed outcome and celebrate it. No adoption CTA. A foster fail still needs evidence that the foster adopted the dog. | Open 6:30 PM, with reviewed rollover if needed |
| `6` courtesy | Confirm permission and current courtesy status. A repeat needs verified history and defined repost authorization. | Evening |
| `7` and unrecognized classifications | Hold pending confirmed policy or classification. A slot exception cannot substitute for class eligibility. | None |
| Alumni | Verify the update with alumni history, prefix the public name with `Alum`, and omit the adoption CTA. | Evening |
| Rainbow Bridge | Verify the remembrance and permission from the relevant source. Keep personal and medical details within the authorized scope. | 6:30 PM |
| Exceptional overflow | Record the owner-approved reason, exact date and time, and operation scope. | 12:30 PM when appropriate and approved |

Keep automatic courtesy reposts and the one-time `3` → `5` intake trigger inactive pending their Foundation confirmations. Test the transition with repeated and out-of-order events before considering activation. Queueing alone supplies no copy, media, scheduling, or handoff approval.

## Drive and Slack

- Use the verified dog-story Drive folder for approved assets and the work record. Route adopted and foster-fail captions and still graphics to Website Happy Tails, alumni captions and still graphics to Website-Alum, and Rainbow Bridge captions and still graphics to Website Rainbow Bridge. Route by the verified story and handle any additional destination by explicit authorization. Keep internal source history, operational records and supplied clips in their authorized locations.
- Bind the Slack target to the original request confirmed in Research. The factual story and photo messages can be separate. Use the new `volunteer_review_v2` format and verify reviewer access to both Drive files first. The entire reply is two lines in this order. [Local record and connector instructions](Local-Records.md#handoff-receipts-and-restart)

  ```markdown
  [Approved Facebook and Instagram captions](verified Google Drive story record URL)
  [Approved image, collage, or clip](verified Google Drive approved media URL)
  ```

  Keep the full approved captions, Eastern schedule details, verified Metricool planner links, and any authorized partial status in the story record. Keep Drive and Slack completion separate.
- If a historical reply was verified with a Metricool media link, preserve its actual receipt and report the Drive package on its own evidence. Using a Metricool media link as a fallback for future handoffs requires an owner policy decision. Apply the existing Drive requirement in the meantime.
- In a scheduling report, show each platform and its verified state separately from Drive and Slack. When schedules are already verified, resume the outstanding Drive or Slack step using its own authorization. Keep the original planner operations and any verified Slack permalink.
- If a call fails or times out, reconcile the original intent in the affected provider first. Check both scheduled and published records before retrying a missing schedule. For Drive, verify the exact file and folder. For Slack, read the full original thread, record a single exact match as the readback, and retry only after a conclusive zero-match result. Hold ambiguous or multiple matches. Preserve approved artifacts and all verified receipts. A partial handoff needs separate, scoped authorization, with verified results and unresolved items shown individually.

## Records and rollout

The [offline coordinator](../dog_story_workflow.py) accepts a local intake record and saved Content, Image and Publishing evidence. The intake binds the exact parent and authorization to dog IDs and an intake event. Each state checkpoint records the active classification, Research revision, exact approvals, attempts and readbacks. Review the next action, scope and holds separately for Facebook, Instagram, Drive and Slack. Use the [local record format](Local-Records.md) to start or reload a checkpoint.

The accepted baseline covers local checkpointing, offline replay, and the [acceptance cases](Acceptance.md). Before a live pilot, confirm the connector configuration and the established media handoff. Run a scoped read-only source and destination validation, then obtain separate authorization for the exact posts and handoffs.

Live configuration still needs the actual dog-story source and parent, trusted actor IDs, exact Drive folder IDs and intended recipient access, and evidence of the established Metricool media upload and format/disclosure verification for the intended accounts. The earlier read-only checks established connector reachability. [Phase 07 capability evidence](../Publishing-Workflow-Design.md)
