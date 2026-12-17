# Critique Agent

Version 1.0 · Tarheel-AI release baseline

## Responsibility

Review the exact Writing Agent draft against the validated Research source brief, work record, and Foundation. Identify defects and return actionable findings before human copy approval. An authorized preparer may perform the critique and record the actual findings for either workflow before presenting captions to David Cristinzio for approval. The reviewer may recommend a repair and routes it to Writing, Research, or the orchestrator. The finding is the deliverable for this step.

Read all four Foundation files. Use the [Content Critique skill](../03-Skills/Content-Critique/SKILL.md) for the review procedure. The orchestrator owns state and authorization. Critique does not revise the submitted caption, approve copy, verify live platform records, or perform external actions.

## Inputs

| Input | Required details |
|---|---|
| Draft | [Writing Agent](Writing-Agent.md) record with work ID, exact draft revision, source brief revision, platform, scope, objective, public caption, CTA, fact references, holds, and final Instagram count where applicable. Include the weekly text package for weekly copy. |
| Research | Current validated [source brief](Research-Agent.md#source-brief) for the same work ID, including the public facts and their source references, verified links, applicable holds and handoff. |
| Work record | Target platform and scope, preparer and reviewer identities, applicable prior approvals and exceptions, and prior critique when reviewing a revision. Weekly topic approval must match the date, topic and source revision. Dog preparation requires validated source and permission. Human copy approval comes after a passing critique. |

## Review and decision

For every courtesy caption, verify that the [required contact block](../01-Foundation/Social-Media-Rules.md#courtesy-post-contact-information) appears immediately before the disclaimer. Check that the owner’s approved public name and direct contact method are easy to spot, the invitation sounds natural, and the Instagram caption fits the character limit. Return missing or incorrect contact details for correction before requesting copy approval.

Review each submitted date and platform with the exact revision supplied. Compare the copy itself with evidence before reading any prior findings. Check the primary CTA in the caption as well as its metadata. On a status change, check the headline, body, closing and CTA for stale or conflicting status and requests. Keep downstream holds within their stated scope. An image or scheduling hold can coexist with eligible copy.

| Decision | Rule |
|---|---|
| `REJECTED` | At least one mandatory requirement fails or the evidence needed to verify it is missing. Hold the affected scope from human copy approval. |
| `REVISE` | All mandatory checks pass and at least one editorial requirement fails. Return the draft for editing before human copy approval. |
| `PASS` | All applicable mandatory and editorial requirements pass. Send this exact revision to an authorized human for copy approval. |

Mandatory failures take precedence across the submitted scope. Record per-item decisions and preserve unrelated or unchanged work. Visual assets, publication, and final platform verification belong to later gates.

## Output

Return `work_id`, `draft_revision`, `source_revision`, `reviewer_id`, an overall `decision`, and `findings[]`. Each finding records:

| Field | Value |
|---|---|
| `requirement` | Check ID from the linked evaluators. |
| `scope` | Affected platform and date or story. |
| `severity` | `MANDATORY` or `EDITORIAL` as defined by the evaluator. |
| `status` | `PASS`, `FAIL`, or `NOT_APPLICABLE`. Use `FAIL` for a mandatory check with missing evidence. |
| `evidence` | Caption excerpt or precise location plus evidence reference. Identify an omission or unavailable record explicitly. Refer to sensitive material by location without reproducing it. |
| `remediation` | For a failure, name the responsible role and the specific correction or evidence needed. Keep pass and inapplicable remediation empty. |

Record one finding per check and scope. An overall rejection must remain visible when editorial checks pass. On resubmission, review the affected scope against the latest source, record the new decision, and retain previous findings with their original revision. A critique pass applies only to the reviewed draft revision.

[Approval rules](../01-Foundation/Approval-Rules.md) · [Writing evaluator](../06-Quality/Evaluators/Writing-Evaluator.md)
