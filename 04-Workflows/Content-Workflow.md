# Content workflow

Version 1.0 · Initial workflow approved by David Cristinzio on December 6, 2026

The Content Workflow connects [Research](../02-Agents/Research-Agent.md), [Writing](../02-Agents/Writing-Agent.md), and [Critique](../02-Agents/Critique-Agent.md) through a local, replayable work record. The runner validates submitted artifacts, returns the next handoff, and ends at human-approved copy. Each role uses its own contract and the four Foundation files.

The owner approved the Phase 05 workflow, local runner, and offline validation. The reviewed implementation is checked in at `72d80d3`.

## Run a work record

```sh
python3 04-Workflows/content_workflow.py path/to/work-record.json
python3 04-Workflows/content_workflow.py path/to/work-record.json --handoff post facebook
```

The first command displays the state by subject and platform. The second returns the applicable role contract, current inputs, and revision information for one handoff. The operator supplies the authorized Research brief, Writing output, independent Critique report, and human decision records. The runner reads and replays the supplied record. It does not invoke models or connect to services. Keep work records containing private evidence in authorized storage.

The Writing handoff includes verified public fact text and links, the selected writing scope, minimal source references, and structured holds. Private source locations, raw source notes, media permissions and duplicate-check receipts stay in the restricted work record for the roles that need them. Review the Research classification of public facts before drafting.

For weekly Facebook, `draft.disclosure_route` records `caption` or a verified native `ai_flag` route. The current default is `caption`. Critique checks the final line under P1 when the [Foundation caption rule](../01-Foundation/Social-Media-Rules.md#media-disclosure) applies. The copy approval digest covers the exact draft and its disclosure decision.

## Record and handoffs

| Field | Purpose |
|---|---|
| `work_id`, `workflow` | Stable work ID and `weekly` or `dog_story`. |
| `roles` | Trusted actor IDs supplied by the operator as lists under `research`, `writing`, `critique`, and `human`. Verify actual identities and authority before recording them. |
| `subjects[]` | A stable `id`, objective, requested platforms, scope, and `research_inputs`. Use one subject per weekly date. A dog work record identifies one story, with one or more dog IDs. |
| `research_inputs` | Authorized `source_scope` and `request`. Weekly input includes `start_date` and `end_date`. Dog input includes `story_type`, `source_ref`, and verified `intake_authorization`. Use the Research contract for the intake rules. |
| `events[]` | Ordered records of accepted outputs, scoped failures, and human decisions. Each event carries a unique `id`, `kind`, `actor`, and `subject`. |

| Event | Evidence supplied |
|---|---|
| `research` | Full `brief` in the [Research Agent shape](../02-Agents/Research-Agent.md) and `cleared_platforms` confirmed from its handoff. This explicit list translates the prose handoff to the tracked scope. An ineligible item stays held. |
| `topic_approval` | For weekly copy, an authorized human records `decision: "approved"`, `source_revision`, exact topic `scope`, timestamp `at` with offset, and `evidence_id`. The approver is separate from the Research preparer. |
| `draft` | One platform's Writing output with the work ID, exact source and draft revisions, scope and objective, caption, CTA and target, fact IDs, held items, and pending copy approval. Include the Instagram count and weekly text package where applicable. |
| `critique` | Platform, exact draft `digest`, and scoped Critique `report`. On failure include the remediation `route` as `writing`, `research`, or `human`. Each finding has evidence and failed findings include a proposed repair. |
| `copy_approval` | An authorized human records `decision: "approved"`, platform, source and draft revisions, digest, scope, timestamp and evidence ID after an independent Critique pass. |
| `copy_feedback` | An authorized human identifies the same exact review scope and records specific `feedback` and a `route` to Writing or Research. The affected draft returns to review after repair. |
| `copy_amendment` | An authorized human reopens one approved weekly caption using its platform, source and draft revisions, digest and exact scope. Include `reason`, `at`, and `evidence_id`. Append a new draft revision, independent Critique, and new copy approval. |
| `attempt_failed` | Step, reason, current source revision, and platform where applicable. For Critique also provide the draft revision and digest. Check for a previously recorded outcome before recording a timeout. |
| `resume` | An authorized human records a reason, timestamp and evidence ID to reopen the affected scope after exhaustion or a human hold. Use `step: "research"` for the subject's Research budget, or the affected platform for Writing or Critique. |

Apply repairs at the cited scope. A Writing repair creates a new draft revision. A Research repair returns a new brief revision before Writing can resume. A Critique timeout retries the same draft and digest. A failed mandatory finding overrides every pass in that item. The runner checks fact-reference membership, verified destinations, weekly hashtag rules, and exact Instagram counts. Independent Critique verifies semantic claims, individual dog facts, tone, and all other rubric judgments against the brief.

## Retry and preservation rules

This phase uses at most three attempts per budget. Failed or incomplete Research attempts count against the subject's unresolved Research. Writing counts submissions and reported failures per platform within the review cycle. Critique counts attempts against the exact draft. An exhausted step returns a human gate. A new brief cannot reset an unapproved item's exhausted Writing or Critique budget. Exact event replays are idempotent and a changed payload using the same event ID is rejected.

Platform repairs preserve the other platform's approved copy. Submit material evidence changes to each affected subject. Research updates preserve an approved revision when its scoped copy basis is unchanged. Changed evidence or withdrawn clearance returns the affected scope to the applicable gate and retains the previous draft, critique and approval receipt in the work record. Caption or text-package changes require a new draft digest, an independent review, and fresh human approval.

A weekly `copy_amendment` allows changes to caption wording and disclosure, along with the corresponding Instagram character count and revision note. Keep the topic, source revision, fact references, CTA and image brief. The approved caption and decision remain in the transcript. [Weekly scheduling and artwork rules](7-Day-Posts/Local-Records.md#caption-amendments)

The runner trusts the supplied actor list and evidence IDs as input from an authorized operator. A digest binds a decision to the exact submitted draft. It does not authenticate a person or establish that a cited source is live or correct.

## Offline verification

Run the local suite and generate the two example work records from the saved Phase 03 and Phase 04 evidence:

```sh
python3 -B 06-Quality/Test-Cases/Content-Workflow/verify.py
```

The ignored test directory contains the dog and weekly transcripts and their validation record. Both transcripts use simulated approvals. A live rollout still requires validated source access and authorized operators under the Research and Foundation rollout gates.
