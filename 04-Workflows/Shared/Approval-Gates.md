# Workflow approval gates

Draft v0.1 · Phase 08 design

An approval applies to the exact artifact or operation shown to the reviewer. Store the authorized human actor, timestamp, exact scope digest and evidence receipt. The referenced Content, Image, or Publishing record remains the authority for the specific approval. A stored approval state alone cannot authorize an external action.

| Gate | Exact scope | Depends on |
|---|---|---|
| Weekly topic | Date, topic and Research revision | Verified weekly Research. |
| Copy | Platform, caption revision and digest for that subject | Current eligible Research, weekly topic approval when applicable, and a passing independent Critique on that revision. |
| Media | Candidate revision, file digest, selected media and associated approved copy | Ready image request and passing independent review. Approve each still or supplied clip on its own. |
| Schedule | Brand, account, platform, date and Eastern time, format, caption and media digests, and applicable disclosure settings | Copy and media approvals, current preflight and explicit scheduling authorization. |
| Drive | Exact destinations, file manifest and scope | Verified platform results and intended recipient access. |
| Slack | Exact originating channel and parent timestamp and authorized two-link dog-story reply | Verified platform status and reviewer access to the Drive story record and approved media. |

The orchestrator may request or replay an approval receipt from an authorized human other than the preparer where required. Critique and human approval are separate records. Feedback routes work for revision. Before live execution, validate that the current real-world authority and source evidence support the action.

If a caption changes, re-open copy review and any affected downstream approvals. If media changes, preserve the copy approval and obtain new image review and approval for the affected asset, then renew any affected schedule or handoff authorization. If only target, timing or settings change, renew the exact operation authorization. Retain unchanged approvals and historical receipts.

[Foundation Approval Rules](../../01-Foundation/Approval-Rules.md)
