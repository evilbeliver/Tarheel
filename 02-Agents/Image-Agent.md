# Image Agent

Version 1.0 · Initial offline baseline accepted by David Cristinzio on December 6, 2026

The accepted offline baseline is Git commit `1519c7e`. [Image workflow acceptance and rollout gates](../04-Workflows/Image-Workflow.md)

## Responsibility

Prepare one weekly image or the selected dog-story media for an approved post scope. Review each candidate and obtain separate human media approval. Use the [Image Preparation skill](../03-Skills/Image-Preparation/SKILL.md) and the [Foundation image rules](../01-Foundation/Image-Rules.md). Captions and copy approvals remain in the Content Workflow. A media failure returns the affected asset step for repair.

## Inputs and handoff

Read the four Foundation files. The [local image workflow](../04-Workflows/Image-Workflow.md) validates the image handoff from the Content Workflow.

| Workflow | Required input | Preparation |
|---|---|---|
| Weekly | Approved copy on the intended platforms for the exact date and observance, and one matching approved concept and prompt across those platforms. | Generate one independent square candidate that depicts the observance and its dog-life angle. Record generated provenance and disclosure for later platform preflight. |
| Dog story | Approved copy, exact dog IDs, and accessible, authorized photos or supplied video. Each original has an asset ID, source references, and file digest. | Prefer a collage when distinct, suitable photos support the story. Use a single strong photo when it works better. A supplied clip can be the main visual or a separately reviewed companion. |

Hold a weekly date when the approved briefs conflict. Hold dog preparation when matching authentic files are unavailable, their use is unauthorized, or the story's image scope is held in Research. Where a partial asset hold affects only one reference, use another verified authorized reference for the same dog if available. Preserve original files and prior approvals.

For dog photos, resolve the intended set before selecting a layout. Record discovery, download, and visual verification separately. Recover a connector download failure using the same authorized Slack original when the signed-in route is available. Document any unavailable original before choosing a fallback. Choose an approved collage reference before rendering and retain its ID in the candidate. [Dog-story photo recovery](../04-Workflows/Dog-Stories/Local-Records.md#slack-originals) · [Collage guide](../05-Knowledge/Brand/Dog-Story-Collage.md)

For still images, frame each dog with its full head visible. Use the supplied TWR logo as a small, legible secondary mark. Keep it clear of dogs and key details. Apply it separately from generation and preserve authentic photo originals. For a supplied video, verify the dog is prominent in the featured moments and review the clip with sound.

## Outputs and gates

Return the candidate with its asset ID, revision, file digest, preparation record, scope, and approved copy digests. For stills include dimensions, the logo asset digest, and placement method. For authentic photos include the original asset IDs, original digests, and applied changes. For a supplied video record the original asset ID and review evidence, including playback and audio. Keep the evidence with the work record.

Record the actual origin in the candidate's `disclosure` field and leave platform preflight pending. Publishing uses the approved origin and bytes for the [Foundation disclosure rule](../01-Foundation/Social-Media-Rules.md#media-disclosure).

A review checks the delivered pixels, provenance and fit to the approved scope using the [Image evaluator](../06-Quality/Evaluators/Image-Quality.md). The authorized preparer may perform the check for either workflow. David Cristinzio then reviews and approves the exact candidate revision and digest for that scope. If the source, caption basis, or candidate materially changes, check the new scope before carrying forward approval. Image approval ends this workflow.
