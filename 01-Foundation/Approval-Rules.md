# Approval, verification and recovery rules

Version: 1.0 | First official version

## Human gates
Weekly: topic approval → copy approval → image approval → authorized scheduling. Dog: source validation → copy approval → image approval → authorized scheduling. David Cristinzio is the sole human reviewer for both live workflows. The authorized preparer can perform the copy and media quality checks before presenting each artifact to David for approval. Verify his approval authority against the live work record. An explicit owner instruction to schedule approved content is authorization within that scope. A bare approval applies to the artifact currently presented, not future revisions or unrelated posts. No automatic live execution from a queue trigger. Material changes to facts, captions, image, target, schedule or other approved parameters require renewed approval of affected scope. Unchanged artifacts retain their approval. Keep revisions in the same thread/work record. Do not reinterpret feedback as approval.

## State and evidence
Drafted, approved, scheduled and published are distinct. Record source, exact content/image revision, reviewer, approval scope/time, target brand/platform and requested Eastern date/time. Proposed machine-readable state: `research`, `copy`, `copy_approval`, `image`, `image_approval`, `metricool_fb`, `metricool_ig`, `drive`, `slack_handoff`; values such as `pending`, `in_progress`, `passed`, `failed`, `verified`, `not_applicable` as appropriate. Do not initialize real approvals to true. State must reflect actual evidence, not model assumptions.

## Preflight and verification
Before external action validate permissions, approval, correct dog/holiday, verified links, privacy, platform limit, images, schedule conflicts, brand and duplicate status. Block any failed mandatory check. Independently verify FB and IG schedules/publication against actual system records. Record returned post IDs, status, date/time and any relevant settings. Verify Drive links and Slack handoff where required. Do not mark completion from a successful API request alone if the expected result is not confirmed. Report actual status per platform and step.

## Failure recovery
Preserve approved captions/images and completed steps. Check whether a failed or timed-out operation actually succeeded before retrying; do not duplicate posts. Retry only the missing action using the established method, with the same approved payload. If one platform succeeded, do not blindly resubmit both. If asset access fails, report missing asset and retain completed work. Do not silently change scheduling, images, tools or integration strategy. Do not claim published, scheduled, uploaded or handed off without evidence. Resume from durable state; report blockers and actual partial completion. No unnecessary regeneration of approved content.

## Testing and rollout
Dry-run every new agent, skill or workflow before live actions. Use known approved examples and negative tests (2a block, missing bio link, wrong image/date, privacy issue, duplicate, missing approval, partial platform failure). Test repeated runs for compliance; subjective writing can vary. Proposed: version evaluator rubrics and fixtures, capture results and compare regressions before promoting changes. Preserve the established weekly workflow and proven publishing behavior until replacement is tested and approved. Never use real public posting as the first test.
