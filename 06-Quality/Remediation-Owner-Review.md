# December 14–15 remediation for owner review

David Cristinzio approved the reviewed changes on December 15, 2026. All scheduling, upload and handoff tests used offline evidence and simulated provider responses. The audit read the five saved runs and verified that all 92 inspected source files had the same hashes after testing.

The five runs have **22 verified historical schedule readbacks** across Facebook and Instagram. Four dog stories have a verified primary Drive receipt and originating Slack reply. Wallace also has a verified website Slack receipt. David confirmed on December 15 that the shared Drive package serves both alumni Slack destinations. Eventual publication is unverified for all 22 operations in this evidence set.

## Owner approval

David Cristinzio’s decision on December 15, 2026 was “approve all updates.” It covers the eight remediation changes reviewed below and the confirmed alumni routing. The approved scope is the set of 30 changed implementation, test, and policy files relative to Git `6ab1e47`. The SHA-256 of the sorted file-to-SHA-256 map is `700b9d1971d4bdff4fa6c65270cf7cdc3e379b1d1555726f0f0c65c74611cd4e`. This review record is stored alongside that scope.

Release has a separate approval step. On the next authorized weekly and dog-story runs, collect provider receipts and final image delivery evidence before marking the changes verified in live use.

## 1. Live evidence and Workflow Learning

- **Evidence.** The five operator runs used individual receipts and had no coordinator checkpoint. The original Learning command required a checkpoint and rejected the Solo and Wallace reviews.
- **Change.** `recorded_evidence.py` verifies files against the supplied inventory and checks the saved caption and media bytes against the approved scheduling scope. `workflow_learning.py` uses the existing queue, grouping, owner decision and proposal digest checks. `learning_evidence.py` supplies bounded incident descriptions. New checkpointed runs use the existing learning hook. An operator can append a recovery receipt linked to the original incident. See [recorded intake](../04-Workflows/Shared/Workflow-Learning.md#review-operator-receipts-from-a-historical-live-run).
- **Replay.** All five imports succeeded on three passes in a temporary queue. Four connector DNS occurrences grouped into one proposal. The records supported one Swift cache incident, one render disconnect, one weekly preview defect, two story-specific missing-bio exceptions, one Docs quota recovery, one website Slack routing signal and one unresolved website Drive destination. The queue stayed at revision 5 on re-ingest. Tampered bytes, unrelated work IDs and an unapproved VS Code task were rejected. Restarted capture preserved the original incident ID and attached the recovery once.
- **Remaining evidence.** The remediation narrative also describes Wallace’s Swift cache failure. The digest inventory lacks a saved failure receipt for that occurrence. The importer therefore counts the one cache incident it can substantiate. Live capture depends on the operator saving provider evidence at each boundary. The next authorized runs are needed to verify that practice and measure recurrence.

## 2. State and approval continuity

- **Evidence.** Solo stores captions under `captions`, Ghost under `copy`, and Chaos and Wallace use top-level fields. Some draft and handoff snapshots retain intermediate states. Wallace’s scheduling intent lacks an operation digest, and several approval receipts record a day without an exact time.
- **Change.** The read-only projection in `recorded_evidence.py` uses the approvals, intent and readbacks for each operation. It exposes approval time precision and any legacy digest gaps. Current runs keep the existing `WorkRecord` state and append-only publishing transcripts. Facebook, Instagram, the originating thread, and the alumni website channel retain distinct scopes. See [state management](../04-Workflows/Shared/State-Management.md#historical-operator-records).
- **Replay.** The five projections recovered all 22 planner results. A replay with one missing platform readback preserved the verified sibling and both unchanged copy approvals. Missing image approval, different media bytes, and duplicate provider IDs failed their respective checks. Weekly and dog coordinator restart suites verified partial recovery and approval continuity.
- **Remaining evidence.** The historical projection supports review. New submission and retry decisions require the original scoped authorization and actual provider reconciliation. Day-only approvals cannot establish within-day ordering.

## 3. Slack originals and deterministic rendering

- **Evidence.** The four dog records report connector DNS failures. Native Slack recovered the exact originals for Solo, Ghost and Wallace. Chaos recovered three previously verified originals. Seven other Chaos attachments had no successful retrieval. Solo’s render completed before the session reconnected.
- **Change.** `dog_story_rules.py` validates reuse of a previously verified local original against the same Slack message, file ID, SHA-256 and permission. The existing Image runner in `image_workflow.py` inspects a digest-bound render intent, selects a writable toolchain-specific Swift cache and locates any existing intent-specific output before a retry. The operator workflow records one DNS failure per affected batch and retains per-asset dispositions. See [Slack originals](../04-Workflows/Dog-Stories/Local-Records.md#slack-originals) and [render recovery](../04-Workflows/Image-Workflow.md#deterministic-still-recovery).
- **Replay.** The extended dog, Rambo and River Cash fixtures exercised signed-in recovery, expired access, unavailable photos and preserved copy approvals. Added cases covered local permission loss, changed source bytes, a denied cache path, cache reuse, restart before and after finding output, and corrupt output. The second inspection returned the same candidate reference.
- **Remaining evidence.** The rendering test used synthetic files and exercised local reconciliation. Live authentication, full image decoding, visual identity, heads and branding still require the existing operator checks. Connector DNS and workspace disconnect causes remain unverified.

## 4. Final branded image review

- **Evidence.** The weekly generator displayed previews before the branded derivatives were delivered. The seven subsequent approvals reference the final hashes and Library artifacts.
- **Change.** The weekly Image review checks the final delivery’s date, artifact ID, digest and time and binds the owner approval to that delivery. The candidate carries its distinct base digest. The weekly workflow describes separate final deliveries and labels generator previews. Legacy reviewed media continues through its saved evidence contract. See [final weekly delivery](../04-Workflows/Image-Workflow.md#final-weekly-delivery) and the [seven-day workflow](../04-Workflows/7-Day-Posts/WORKFLOW.md).
- **Replay.** The new cases rejected a generator preview, a base digest, a wrong date, missing delivery and a mismatched approval. One extended run supplied seven synthetic final delivery receipts and verified 14 simulated planner results at 9:30 AM Eastern.
- **Remaining evidence.** The operator supplies the Library or equivalent delivery receipt and checks that the owner saw the exact final file. The replay validates that receipt. Live display, delivery interruption and Library behavior need a later authorized run to verify.

## 5. Adoption bio, classification and duplicate history

- **Evidence.** Ghost and Chaos each needed a one-time general-link exception. Wallace’s dated adoption record supported an alumni story without an adoption CTA. Ghost’s prior December 9 posts supported review of a distinct angle. Chaos’s saved evidence leaves published-history coverage unresolved. Wallace’s same-day check gives limited coverage.
- **Change.** `content_workflow.py` and `dog_story_rules.py` share the distinct same-dog bio check. The existing classification and adoption CTA rules remain the gates for writing. Structured per-platform history records can document provider, time range and blind spots. An owner decision for a new angle binds the verified earlier match IDs to the exact dog, work and platform. See [recovery and coverage](../04-Workflows/Dog-Stories/Local-Records.md#recovery-and-coverage-for-new-records).
- **Replay.** The added cases held the wrong-dog bio, a shared bio disguised with a tracking parameter, unresolved history coverage and a fresh-angle decision for another dog. Existing cases exercised missing bio, prefix 2a, conflicting or changed status, and per-platform scheduling holds.
- **Owner decision.** The default same-dog bio requirement applies. The December exceptions are retained as individual observations. Any future policy for a missing bio needs its own decision. Provider history outside the recorded ranges remains unverified.

## 6. Google Drive verification and recovery

- **Evidence.** Wallace’s Docs write succeeded. Docs verification hit HTTP 429. Drive text export verified the existing document after transport formatting was normalized. The record also reports verified media and domain permissions.
- **Change.** `publishing_workflow.py` provides a bounded, read-only Docs retry and same-file Drive export check. The saved file ID and revision, expected and observed hashes, methods and statuses are retained. The verifier allows a UTF-8 BOM, CRLF and empty paragraph separators. A declared document verification binds to the exact handoff file, revision and expected digest. The existing Drive attempt state treats known but unverified files as unresolved. See [document readback recovery](../04-Workflows/Publishing-Workflow.md#document-readback-recovery).
- **Replay.** The helper retried a 429 once, fell back to the existing ID, and passed the expected formatting variants. Changed URLs, missing content, changed nonempty whitespace, stale revision, failed fallback and missing access stayed unverified. Existing recovery fixtures exercised pending intent, ambiguous result and scoped retry.
- **Remaining evidence.** The live operator provides the provider’s known file ID, version and text readback. A quota recovery establishes this file’s result. It provides no evidence about future quota availability.

## 7. Alumni website handoff

- **Evidence.** Wallace’s originating reply and website channel message have distinct receipts. The owner supplied a Slack destination for the website team, while a separate Drive folder was unresolved. The website Slack receipt confirms a single exact match and lacks the full readback text stored for the originating reply.
- **Change.** `dog_story_workflow.py` uses only `dog_records` for new alumni Drive handoffs. `alumni_handoff.py` plans the separately authorized website Slack message from the shared package. `publishing_workflow.py` uses the existing two-link payload and scoped retry machinery. Earlier checkpoints retain their archived receipts. See the [operator reference](../04-Workflows/Shared/Operator-Reference.md).
- **Replay.** The original receipts project one verified thread reply and one verified website channel message. Offline replay held multiple matches, required verified zero matches before a retry, and reused one exact existing message after timeout. Access checks, altered text and broadcast checks remain part of handoff verification.
- **Owner decision, December 15.** Use the shared Drive package for one reply under the original request and one separate top-level message in `#website-alum` so the website team can add the update. Both use the same two verified links and have separate authorization and readback. This completes the routing decision. Wallace’s original evidence remains the historical record of both Slack messages and the Drive package.

- **Routing follow-up verification.** All 51 core tests, 27 dog-story coordinator tests, five River Cash scenarios and the Learning replay passed. Two archived alumni checkpoints replayed with both Slack results intact. Wallace’s saved receipts confirmed the shared Drive package and both Slack messages. All 43 indexed December 14–15 evidence files matched their saved hashes.

## 8. Operational reporting

- **Evidence.** A pending planner receipt confirms scheduling. Published status needs a separate readback. Historic media verification matched provider references against the intended upload, alongside the digest match of the approved local file. The audit inventory contains no Weekly Posting Plan reference.
- **Change.** Weekly and dog coordinator reports distinguish planner, publication and replay media coverage. The recorded projection shows the available disclosure fields by platform and the provider media match separately. Dog intake can carry a digest-bound read-only plan reference or report that it is unavailable. The weekly output schema declares the added report field. See the [Weekly Posting Plan](../04-Workflows/Weekly-Posting-Plan/WORKFLOW.md) and [weekly output schema](../04-Workflows/7-Day-Posts/Output-Schema.json).
- **Replay.** The recorded import showed 22 scheduled and 22 publication-unverified operations. Weekly replay preserved 9:30 AM Eastern. The coordinator fixtures separately verified publication evidence, partial status and independent platform disclosure. The plan test distinguished an intact reference, a missing reference and modified evidence.
- **Remaining evidence.** The distinct Facebook AI flag was unavailable for the historic dog posts. The historic provider media reference does not establish remote byte identity. The missing plan reference leaves the planning record unavailable for this audit.

## Test record

| Offline command or fixture | Actual result |
|---|---|
| `python3 -B -m unittest discover -s tests -q` | 49 passed on each of three consecutive runs. The initial tracked baseline was 34 passing. |
| `workflow_learning.py review ... --kind recorded --inventory ...` | Five saved records imported three times into one temporary queue. 22 schedule matches, seven proposals awaiting review, two one-off bio signals and 92 unchanged source files. |
| Weekly and dog coordinator `verify_coordinator.py` | 18 weekly and 27 dog tests passed. The additional weekly run with seven added delivery receipts verified 14 mock schedules. |
| Publishing `verify.py` and `verify_disclosure.py` | 24 publishing tests and nine disclosure tests passed. |
| Operational Readiness, weekly end-to-end and dog baseline `verify*.py` | 10 readiness, seven weekly and six dog tests passed. The orchestration smoke check also passed. |
| River Cash, Rambo, Learning and local Slack handoff | Five River Cash, one Rambo, one Learning and seven local handoff tests passed. |
| Writing, Critique and the December 8 writing/disclosure replay | Three writing shots, two critique sets and the isolated December 8 replay passed. |
| Extended Content and Image `verify.py` | Content passed 19 of 23. Image passed 25 of 26. An isolated copy of Git `HEAD` reproduced the same five failures in tests whose expectations require independent critique or previous error-message wording. These fixture differences remain open. |
