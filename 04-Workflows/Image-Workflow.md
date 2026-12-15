# Image workflow

Version 1.0 · Initial offline baseline accepted by David Cristinzio on December 6, 2026

The owner accepted the offline Phase 06 baseline at Git commit `1519c7e`. Before live scheduling or publishing, complete a branded weekly sample review under the current rules and validate the authentic dog photo and supplied-clip paths with authorized originals. Approval for a particular image or clip still binds to the exact media and copy scope.

The Image Workflow reads a [Content Workflow](Content-Workflow.md) record and ends at separately approved media assets. It preserves the approved captions and copy receipts. The [Image Agent](../02-Agents/Image-Agent.md) and [Image Preparation skill](../03-Skills/Image-Preparation/SKILL.md) handle generation, selection, and approved edits. The local runner checks the handoff, asset file, and review record.

## Request a handoff

```sh
python3 -B 04-Workflows/image_workflow.py path/to/content-record.json post
```

`post` is the subject ID. The runner requires current copy approval for all intended platforms. Conflicting approved weekly prompts hold that date while the owner resolves the brief. A dog story needs accessible, authorized photos or a supplied clip that covers its dog IDs. Record these fields on Research `photo_references[]` and, when a clip is supplied, `video_references[]`:

| Field | Use |
|---|---|
| `asset_id`, `sha256` | Stable original identifier and digest of the original file. |
| `dog_ids[]`, `source_ids[]` | Exact dog identities pictured and supporting Research source IDs. |
| `authentic`, `accessible`, `authorized_use` | Explicit Research findings required for selection. |
| `allowed_edits[]` | For photos, allowed non-generative operations, currently `crop` and `resize`. Empty permits selecting the original unchanged. |

For dog stories, the handoff marks a collage as preferred when at least two distinct usable photos cover the requested dogs. Choose a single photo if only one works well, including when two photos show essentially the same moment. The normal image review and approval cover the final layout. The default handoff selects stills when eligible photos exist and falls back to an eligible supplied clip. Request `--media video` to review a clip alongside or in place of the still.

## Prepare and verify one candidate

Use the image skill with a ready request. Weekly artwork uses a single square generation. Frame every dog's full head, ears, and muzzle. Apply the supplied TWR mark as a small, legible layout layer after generation or authorized photo edits. For a dog photo, preserve the original and use a non-generative utility only for the allowed edits. On macOS these commands illustrate a center crop and a proportional resize written to separate files. Use only the recorded approved operations and dimensions.

```sh
sips --cropToHeightWidth 600 800 original.jpg --out candidate-crop.jpg
sips --resampleWidth 720 candidate-crop.jpg --out candidate-resized.jpg
```

Submit one local PNG or JPEG candidate. The record has a `candidate` object with `asset_id`, `revision`, `request_digest`, `preparer`, `origin`, `layout`, `sha256`, `width`, `height`, `photo_uses[]`, `branding`, and `disclosure`. For each original, supply its `original_id`, `sha256`, and applied `operations[]`. Leave `photo_uses` empty for weekly generated artwork. The `branding` object records the request's `logo_sha256` and `method: "overlay"`, or `"original_mark"` on an unchanged authorized photo already bearing the mark. Disclosure records the truthful origin and `platform_preflight: "pending"`.

When using the [optional dog-story collage guide](../05-Knowledge/Brand/Dog-Story-Collage.md), set `candidate.layout_reference` to `dog-story-collage-v1`. Use a square collage and list the lead original first in `photo_uses`. The existing candidate digest binds the layout reference and original order to the review and human approval. The reviewer checks the rendered composition and any headline against the source story.

For the approved Blue three-photo arrangement, choose `dog.collage_reference: "blue-christmas-wish-v1"` in Research before rendering and match it in `candidate.layout_reference`. List the three originals in left, top-right, and bottom-right order. Review the actual panel geometry, full heads, type, and logo before approving the candidate. [Blue’s Christmas Wish](../05-Knowledge/Brand/Dog-Story-Collage.md#blues-christmas-wish)

For one strong authentic photo, choose `dog.single_photo_reference: "dog-story-single-photo-v1"` before rendering. Bind the chosen template to the candidate and review using `layout_reference`. [Single-photo template](../05-Knowledge/Brand/Dog-Story-Single-Photo.md)

Publishing uses the approved origin and file digest to bind the [Foundation disclosure decision](../01-Foundation/Social-Media-Rules.md#media-disclosure) to the exact payload. Retain original references and the non-generative edit record for authentic media.

```sh
python3 -B 04-Workflows/image_workflow.py path/to/content-record.json post \
  --image-record path/to/image-record.json --asset candidate.jpg \
  --original original-id original.jpg
```

Omit `--original` for generated artwork. Repeat it for each dog original. The runner checks the bytes and raster header. Use the [Image evaluator](../06-Quality/Evaluators/Image-Quality.md) to separately inspect the visible image and verify it against the source.

For a clip, record a separate candidate with `layout: "video"`, `origin: "authentic_video"`, the matching `video_source_id`, and the file digest of the unchanged supplied clip. Pass the selected file via `--asset` with `--media video` and `--media-record`. The runner binds the bytes to the authorized original. A reviewer plays the full clip with sound and checks privacy, visibility, story fit, and playback. The still and clip have separate receipts. The publishing workflow is responsible for platform media compatibility.

## Review and approval

- A `review` includes the reviewer `actor` from the trusted critique roster, `at`, the `candidate_digest` returned by the runner, and all eight `findings`. The authorized preparer may perform this check for either workflow. For stills, reviewers check actual logo placement and full-head visibility in the rendered candidate. For unchanged supplied clips, mark the branding check `NOT_APPLICABLE` with an explanation. A failure or unverified finding has evidence and a specific remediation.
- After a passing review, an authorized human other than the preparer may supply `approval` with `decision: "approved"`, `actor`, `at`, `candidate_digest`, `request_digest`, and `evidence_id`. The actor lists and receipts come from the authorized work record.
- Keep old candidate records and files with their original revisions. The runner rechecks against current copy approvals and source permissions. Replacing bytes or changing an approved brief invalidates the prior binding. A new unrelated photo leaves the selected original's binding intact.

Offline tests use synthetic permissions, approvals, and byte fixtures. The generated weekly sample is a separate image-generation smoke test under `06-Quality/Test-Cases/Image-Workflow/`. The runner performs no service calls and records no final platform disclosure result.

## Final weekly delivery

After operator review, deliver the final branded asset for each date as a separate item. Record the generator base hash as `candidate.base_sha256` and the final delivery as `review.delivery` with `id`, `kind: "final_branded"`, `date`, `sha256`, `asset_id` and `at`. Use the Library file ID or an equivalent verified delivery ID for `asset_id`. Bind `approval.delivery_id` to the delivery receipt and keep the candidate-digest approval. Label automatically displayed generator outputs as previews. If presentation is interrupted, reopen the existing final asset by digest and verify the saved delivery before presenting it again.

## Deterministic still recovery

In the existing Image runner, use `--render-intent` with the work-relative JSON filename and `--module-cache-root` with an existing writable directory. The intent records the current `request_digest`, selected `layout_reference`, supplied `logo_sha256`, ordered `originals` with each `asset_id` and `file` digest reference, the `renderer` digest reference, and the Swift version and SDK identity under `toolchain`.

The runner verifies the chosen original files and renderer and reports the intent-specific output path and reusable Swift module cache. Pass the returned cache to the existing Swift renderer using `-module-cache-path`. Direct the renderer to the returned output and commit the completed JPEG atomically. After an interruption, reopen the intent. If a candidate exists, verify and visually review it, including all heads and branding, before using its digest. If the output is absent, check the prior process and transport result before running again. Hold a corrupt output for inspection. Retain any approved copy and separate candidate approvals.
