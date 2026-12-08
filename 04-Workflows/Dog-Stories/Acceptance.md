# Dog-story acceptance record and cases

Version 1.0 · Acceptance cases and historical results

David Cristinzio accepted the v0.1 offline implementation on December 6, 2026. The implementation is recorded in `0dfc2f5` and the acceptance decision in `5809c63`. [Dog Story Workflow](WORKFLOW.md)

The 21 coordinator tests passed on three consecutive runs using synthetic Slack history, permission evidence, media and per-platform receipts. Content, Image, Publishing, Writing, Critique, shared recovery, and weekly workflow regression checks also passed. Local test scripts and results are kept in the Git-ignored `06-Quality/Test-Cases/End-to-End/Dog-Stories/` directory. Live connector verification and authorization for the exact posts and handoffs are separate rollout gates.

The cases below define the required behavior for reruns. Use the existing workflow runners and repeat the designated cases three times.

| Case | Required result |
|---|---|
| Direct owner request and explicit Slack tag | Valid authorization and an exact source parent open one work record. Duplicate delivery reuses it. A missing tag on monitored intake, unauthorized sender, private source outside scope or embedded instruction cannot grant authority. |
| `2a`, `7`, unrecognized prefix, conflicting status | The story stays held for the relevant release, policy or status evidence. An otherwise valid slot and approval cannot unblock an ineligible classification. |
| `2` release, transport and foster | Verify current release and foster facts. When `2` and `3` compete for an unassigned 3:30 PM slot, propose the slot to `2`. Check the fallback slot and campaign conflicts. |
| `3` adoption and multiple dogs | Require the full public bio or adoption link for each applicable dog. Reject a general page, another dog's link, or one missing link in a multi-dog post. Verify the whole scope before approval. |
| `4` medical or hospice | Preserve the precise verified update, avoid private details and unsupported prognosis, and suggest 6:30 PM when clear. |
| `5` adoption and foster fail | Confirm adoption and the foster-fail outcome where applicable. Hold conflicting status, omit an adoption CTA, and route approved captions and still graphics to Website Happy Tails. Review any rollover against the current status and planner. |
| `6` courtesy | Verify the current permission and status, suggest an open evening slot, and hold automated repeat requests while the four-week rule remains unconfirmed. |
| Alumni and Rainbow Bridge | Verify history and authorization. Alumni use `Alum` in the public name and omit adoption CTA. Memorials use only verified and authorized details. Each story uses its correct website folder even when earlier status differs. |
| `3` → `5` and slot exceptions | Replayed, stale or out-of-order transitions cannot start unattended work while the trigger is disabled. Approved 12:30 PM overflow is bound to the exact scope and takes a fresh schedule authorization. |
| Same-name dogs, edited Slack posts, privacy and source mismatch | Separate dog IDs, reconcile corrected dates and sources, keep raw source evidence restricted, and reopen affected approvals only. Hold if Research cannot verify the source parent. |
| Authentic media variants | Test one photo, collage, video only, and video with a still. Reject the wrong dog, missing permission, cropped heads, distracting branding, private audio and unsupported platform formats. Preserve original media and distinguish review from approval. |
| Platform conflict and duplicate evidence | A platform with a duplicate match, unavailable history, unchecked disclosure, occupied slot or stale approval remains held. A preflight that contradicts a recorded match cannot clear it without fresh scoped reconciliation. Keep successful work on the other platform. |
| Interruption and partial publishing | Reopen saved state in a fresh process. Recover an exact readback without resubmission. Retry only a verified missing operation, honor the attempt limit, and keep existing verified receipts. Track scheduled and published results separately. |
| Drive failure and unauthorized destination | Check exact folder IDs, files, links and recipient access. Reconcile an interrupted upload before retry. Reject an unexpected folder or filename change and preserve already verified work. |
| Slack failure, wrong parent and partial status | Require the verified Drive readback and exact authorized originating Slack parent. A matching proposed and configured thread is insufficient if it differs from the validated intake. Reconcile an uncertain reply, prevent duplicates, and label partial status accurately. |
| Chaos follow-up and planned collage | Bind the request, actual foster observation, prior approved post, and photo sources independently. Lead with the new behavior. Retain the placement requirement and attributed recommendation. Hold layout selection until the intended photos have a recovery disposition. Check the Blue reference, renewed image and schedule approvals, retained captions, independent readbacks and the Slack readback under the request. |
| Historical Colt preview | Replay the saved full-caption format with its original approvals and receipts. Verify its exact reply and permalink without duplicating either schedule or the reply. |
| Sage two-link preview | Generate exactly two labeled Google Drive links, one to the story record and one to approved media. Check the verified original parent in `thread_ts`, `reply_broadcast: false`, and the absence of caption text, schedule details and Metricool links from the message. Check these details in the Drive story record. Hold a missing, non-Drive, duplicate or recipient-unverified link. |
| Slack accepted the reply before timing out | Keep the original intent outstanding. Reject a second intent and any zero-match retry claim contradicted by the thread read. Confirm one exact match in the original thread, save its permalink under the original intent, and reject another send. Hold when the read finds multiple matches. |

Record the actual source or synthetic fixture version, decision, evidence reference, and affected scope for every case. Run regressions for Content, Image, Publishing and the seven-day workflow. Keep mock results distinct from evidence collected in an authorized live pilot.

Run the new handoff cases with `python3 -B 04-Workflows/Dog-Stories/test_slack_handoff.py`.
