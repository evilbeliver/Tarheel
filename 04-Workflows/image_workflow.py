"""Inspect a Phase 06 media handoff and validate a local candidate and its review."""

import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import sys
from tempfile import NamedTemporaryFile

from content_workflow import content_digest, replay, require, timestamp


MEDIA_STEPS = {"asset", "media", "media_preparation"}
IMAGE_STEPS = MEDIA_STEPS | {"image", "image_preparation", "image_selection", "photo_use"}
VIDEO_STEPS = MEDIA_STEPS | {"video", "video_preparation", "video_selection", "video_use"}
CHECKS = {"association", "provenance", "composition", "branding", "head_visibility",
          "privacy", "visual_integrity", "disclosure"}
PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOGO_PATH = Path("05-Knowledge/Brand/TWR_2.png")
DOG_COLLAGE_REFERENCE = "dog-story-collage-v1"
BLUE_COLLAGE_REFERENCE = "blue-christmas-wish-v1"
SINGLE_PHOTO_REFERENCE = "dog-story-single-photo-v1"
DIGEST = re.compile(r"[0-9a-f]{64}")
JPEG_DIMENSION_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                          0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def held(request, reason):
    return {**request, "stage": "held", "reason": reason}


def holds_for(brief, request, known_ids, steps):
    relevant = []
    for finding in brief["findings"]:
        if finding["held_step"] not in steps:
            continue
        scope = finding["scope"]
        if isinstance(scope, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", scope):
            if request["scope"].get("date") != scope:
                continue
        relevant.append(scope)
    blocked = any(not isinstance(scope, str) or scope not in known_ids for scope in relevant)
    return blocked, relevant


def eligible_sources(refs, dog_ids, source_ids, holds):
    eligible = []
    for ref in refs:
        pictured = set(ref.get("dog_ids", []))
        if (ref.get("asset_id") and ref["asset_id"] not in holds and pictured and pictured <= dog_ids
                and all(ref.get(key) is True for key in ("authentic", "accessible", "authorized_use"))
                and DIGEST.fullmatch(ref.get("sha256") or "")
                and ref.get("source_ids") and set(ref["source_ids"]) <= source_ids):
            eligible.append({
                "asset_id": ref["asset_id"], "sha256": ref["sha256"], "dog_ids": sorted(pictured),
                "source_ids": sorted(ref["source_ids"]),
            })
    return eligible


def weekly_request(request, brief, approvals):
    blocked, _ = holds_for(brief, request, set(), IMAGE_STEPS)
    if blocked:
        return held(request, "Research holds image preparation for this scope.")
    briefs = {(draft["weekly_copy_package"]["image_concept"], draft["weekly_copy_package"]["image_prompt"])
              for draft in (record["draft"] for record in approvals.values())}
    if len(briefs) != 1:
        return held(request, "Approved platform copy contains conflicting image briefs for this date.")
    concept, prompt = next(iter(briefs))
    request = {**request, "image_concept": concept, "image_prompt": prompt, "layout": "single", "origin": "generated",
               "copy_digests": {platform: record["digest"] for platform, record in approvals.items()},
               "latest_copy_approval_at": max((record["approval"]["at"] for record in approvals.values()),
                                              key=datetime.fromisoformat),
               "brand_logo": {"path": LOGO_PATH.as_posix(), "sha256": file_digest(PROJECT_ROOT / LOGO_PATH)}}
    return {**request, "request_digest": content_digest(request), "stage": "prepare_image"}


def build_request(workflow, subject_id, media=None, *, available_originals=None):
    status = workflow.status()["subjects"][subject_id]
    request = {"work_id": workflow.work_id, "subject": subject_id, "workflow": workflow.workflow,
               "scope": status["scope"], "platforms": sorted(status["items"])}
    if workflow.workflow == "weekly" and media == "video":
        return held(request, "Weekly artwork uses the approved individual image brief.")
    pending = [item for item in status["items"].values() if item["stage"] != "approved"]
    if pending:
        if workflow.workflow == "weekly" and all(item.get("amendment_pending") for item in pending):
            request["pending_copy_amendment"] = True
        return held(request, "All intended platform captions need current copy approval.")
    approvals = {platform: item["approved_copy"] for platform, item in status["items"].items()}
    brief = workflow.current_research(subject_id)
    if workflow.workflow == "weekly":
        return weekly_request(request, brief, approvals)

    request["copy_digests"] = {platform: record["digest"] for platform, record in approvals.items()}
    request["latest_copy_approval_at"] = max((record["approval"]["at"] for record in approvals.values()),
                                             key=datetime.fromisoformat)
    dog_ids = set(request["scope"]["dog_ids"])
    source_ids = {source["id"] for source in brief["sources"]}
    photo_refs = brief["dog"].get("photo_references", [])
    video_refs = brief["dog"].get("video_references", [])
    ids = [ref["asset_id"] for ref in photo_refs + video_refs if "asset_id" in ref]
    require(len(ids) == len(set(ids)), "Research media asset IDs must be unique")
    image_blocked, photo_holds = holds_for(brief, request, set(ids), IMAGE_STEPS)
    video_blocked, video_holds = holds_for(brief, request, set(ids), VIDEO_STEPS)
    slack = brief.get("slack_evidence", {})
    if "story_source_ids" in slack:
        photo_sources = set(slack.get("photo_source_ids", []))
        photo_holds.extend(photo["asset_id"] for photo in photo_refs if not set(photo.get("source_ids", [])) & photo_sources)
    if available_originals is not None:
        missing = set(ids) - available_originals
        photo_holds += sorted(missing)
        video_holds += sorted(missing)
    dog = brief["dog"]
    if media != "video" and "selected_photo_ids" in dog:
        selection = dog["selected_photo_ids"]
        by_id = {photo["asset_id"]: photo for photo in photo_refs}
        require(isinstance(selection, list) and selection and len(set(selection)) == len(selection)
                and set(selection) <= by_id.keys(), "selected photo IDs must identify distinct Research originals")
        photo_refs = []
        unresolved = []
        for asset in selection:
            photo = by_id[asset]
            retrieval = photo.get("retrieval", {})
            stage = retrieval.get("stage")
            if stage == "unavailable" and retrieval.get("reason"):
                continue
            if (stage == "visually_verified" and retrieval.get("evidence_id")
                    and all(photo.get(key) is True for key in ("accessible", "authentic", "authorized_use"))
                    and DIGEST.fullmatch(photo.get("sha256") or "") and asset not in photo_holds
                    and (available_originals is None or asset in available_originals)):
                photo_refs.append(photo)
            else:
                unresolved.append(asset)
        if unresolved:
            return held(request, f"Resolve the selected originals before choosing a layout: {', '.join(unresolved)}.")
    eligible = eligible_sources(photo_refs, dog_ids, source_ids, photo_holds) if not image_blocked else []
    by_id = {photo["asset_id"]: photo for photo in eligible}
    for photo in photo_refs:
        asset = by_id.get(photo.get("asset_id"))
        if asset:
            asset["allowed_edits"] = sorted(set(photo.get("allowed_edits", [])) & {"crop", "resize"})
    covers_story = [photo for photo in eligible if set(photo["dog_ids"]) == dog_ids]
    union = {dog for photo in eligible for dog in photo["dog_ids"]}
    distinct = {}
    for photo in eligible:
        digest = photo["sha256"]
        pictured = set(photo["dog_ids"])
        require(digest not in distinct or distinct[digest] == pictured,
                "duplicate photo bytes have conflicting dog identities")
        distinct[digest] = pictured
    collage_preferred = len(distinct) > 1 and dog_ids <= union
    videos = [
        video for video in eligible_sources(video_refs, dog_ids, source_ids, video_holds)
        if set(video["dog_ids"]) == dog_ids
    ] if not video_blocked else []
    if media == "video" or (media is None and not covers_story and not collage_preferred and videos):
        if not videos:
            return held(request, "No accessible, authorized supplied video covers the verified dog IDs.")
        request.update(origin="authentic_video", layout="video")
        request["request_digest"] = content_digest(request)
        return {**request, "eligible_videos": videos, "stage": "prepare_video"}
    if not covers_story and not collage_preferred:
        return held(request, "No accessible, authorized photo selection covers the verified dog IDs.")
    request["origin"] = "authentic_photo"
    if reference := dog.get("single_photo_reference"):
        require(reference == SINGLE_PHOTO_REFERENCE and not dog.get("collage_reference"),
                "select one recognized Tarheel layout reference")
        if not covers_story or collage_preferred:
            return held(request, "Select one authorized photo that covers the story for the single-photo template.")
        request["layout_reference"] = reference
    if reference := dog.get("collage_reference"):
        require(reference in {DOG_COLLAGE_REFERENCE, BLUE_COLLAGE_REFERENCE}, "unknown Tarheel collage reference")
        if not collage_preferred or (reference == BLUE_COLLAGE_REFERENCE and len(distinct) != 3):
            return held(request, "Recheck the selected photos or choose a suitable approved layout reference.")
        request["layout_reference"] = reference
    request["brand_logo"] = {"path": LOGO_PATH.as_posix(), "sha256": file_digest(PROJECT_ROOT / LOGO_PATH)}
    request["request_digest"] = content_digest(request)
    return {**request, "layout": "collage_preferred" if collage_preferred else "single",
            "eligible_photos": eligible if collage_preferred else covers_story,
            "eligible_videos": videos, "stage": "prepare_image"}


def file_digest(path):
    digest = sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def image_dimensions(path):
    with path.open("rb") as file:
        header = file.read(24)
        if len(header) == 24 and header[:16] == b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
            return struct.unpack(">II", header[16:24])
        require(header.startswith(b"\xff\xd8"), "candidate must be a PNG or JPEG")
        file.seek(2)
        while file.read(1) == b"\xff":
            marker = file.read(1)
            while marker == b"\xff":
                marker = file.read(1)
            require(marker and marker not in {b"\xda", b"\xd9"}, "JPEG has no supported dimension marker")
            size = file.read(2)
            require(len(size) == 2, "JPEG segment is truncated")
            length = int.from_bytes(size, "big")
            require(length >= 2, "JPEG segment length is invalid")
            if marker[0] in JPEG_DIMENSION_MARKERS:
                dimensions = file.read(5)
                require(length >= 7 and len(dimensions) == 5, "JPEG dimension segment is truncated")
                height, width = struct.unpack(">HH", dimensions[1:])
                return width, height
            file.seek(length - 2, 1)
    require(False, "JPEG has no supported dimension marker")


def render_recovery(request, work, intent, cache_root):
    """Resolve one local Swift render intent without running or overwriting a renderer."""
    require(request["stage"] == "prepare_image" and request["origin"] == "authentic_photo"
            and intent["request_digest"] == request["request_digest"],
            "render intent requires the current authorized still-image request")
    require(intent["layout_reference"] == request.get("layout_reference")
            and intent["logo_sha256"] == request["brand_logo"]["sha256"],
            "render intent differs from the selected layout or logo")
    eligible = {row["asset_id"]: row for row in request["eligible_photos"]}
    ids = [row["asset_id"] for row in intent["originals"]]
    require(ids and len(ids) == len(set(ids)) and set(ids) <= eligible.keys(), "render originals are missing or ineligible")
    for row in intent["originals"]:
        ref = row["file"]
        require(ref["sha256"] == eligible[row["asset_id"]]["sha256"], "render original digest differs")
        work.bytes(ref)
        image_dimensions(work.evidence_path(ref))
    work.bytes(intent["renderer"])
    digest = content_digest(intent)
    output = work.path(f"renders/{digest}/candidate.jpg")
    if output.exists():
        require(image_dimensions(output) == (1080, 1080) and output.read_bytes().endswith(b"\xff\xd9"),
                "recovered render is invalid; inspect the recorded output before retrying")
        return {"status": "review_existing", "intent_digest": digest,
                "candidate": work.reference(output.relative_to(work.root).as_posix())}

    # The operator supplies the Swift version and SDK identity. Cache reuse is
    # independent of the story and a cache failure cannot change render scope.
    require(intent.get("toolchain"), "record the Swift version and SDK used by the renderer")
    cache = cache_root / f"tarheel-swift-{content_digest(intent['toolchain'])[:16]}"
    cache.mkdir(mode=0o700, exist_ok=True)
    require(not cache.is_symlink(), "Swift module cache must be a local writable directory")
    with NamedTemporaryFile(dir=cache):
        pass
    return {"status": "inspect_attempt_before_render", "intent_digest": digest,
            "output": str(output), "module_cache": str(cache)}


def check_delivery(request, candidate, review, approval):
    delivery = review.get("delivery")
    if delivery is None and not (approval or {}).get("delivery_id") and not candidate.get("base_sha256"):
        return  # Existing review records predate display receipts.
    require(request["origin"] == "generated" and delivery and delivery.get("id")
            and delivery.get("kind") == "final_branded" and delivery.get("date") == request["scope"]["date"]
            and delivery.get("sha256") == candidate["sha256"] and delivery.get("asset_id")
            and DIGEST.fullmatch(candidate.get("base_sha256") or "") and candidate["base_sha256"] != candidate["sha256"],
            "weekly review needs the delivered final branded derivative for this date")
    timestamp(delivery["at"])
    require(datetime.fromisoformat(delivery["at"]) >= datetime.fromisoformat(review["at"]),
            "weekly final delivery must follow operator review")
    if approval:
        require(approval.get("delivery_id") == delivery["id"]
                and datetime.fromisoformat(approval["at"]) >= datetime.fromisoformat(delivery["at"]),
                "weekly image approval must bind to the delivered final branded derivative")



def check_candidate(request, candidate, asset_path, originals):
    require(request["stage"] in {"prepare_image", "prepare_video"}, request.get("reason", "Media handoff is held."))
    require(candidate["request_digest"] == request["request_digest"], "candidate belongs to another media request")
    require(type(candidate["revision"]) is int and candidate["revision"] > 0 and candidate["asset_id"]
            and candidate["preparer"], "candidate needs an asset ID, revision and preparer")
    require(candidate["origin"] == request["origin"], "candidate provenance conflicts with the image workflow")
    require(candidate["sha256"] == file_digest(asset_path), "candidate bytes differ from the recorded digest")
    require(candidate["disclosure"] == {"origin": request["origin"], "platform_preflight": "pending"},
            "record the truthful media origin and leave platform disclosure verification pending")
    if request["origin"] == "authentic_video":
        source = next((video for video in request["eligible_videos"]
                       if video["asset_id"] == candidate["video_source_id"]), None)
        require(source and candidate["sha256"] == source["sha256"] and candidate["layout"] == "video"
                and not any(candidate.get(key) for key in ("operations", "photo_uses", "branding"))
                and "layout_reference" not in candidate,
                "video candidate must be an unchanged authorized supplied clip")
        return

    width, height = image_dimensions(asset_path)
    require(width > 0 and height > 0 and (width, height) == (candidate["width"], candidate["height"]),
            "candidate dimensions differ from the local file")
    branding = candidate.get("branding")
    require(isinstance(branding, dict) and branding.get("logo_sha256") == request["brand_logo"]["sha256"],
            "candidate must record the approved TWR logo asset digest")
    method = branding.get("method")
    require(method == "overlay" or (method == "original_mark" and request["origin"] == "authentic_photo"),
            "apply the supplied logo as an overlay or select an authorized photo with the original mark")
    photo_uses = candidate["photo_uses"]
    layout = candidate["layout"]
    require(layout == "single" or (layout == "collage" and request["layout"] == "collage_preferred"),
            "candidate layout is outside the authorized scope")
    if request["origin"] == "generated":
        require(width == height and not photo_uses, "weekly candidate must be square with generated provenance")
        require("layout_reference" not in candidate, "weekly artwork cannot use a dog-story collage reference")
        return
    reference = candidate.get("layout_reference")
    if "layout_reference" in request:
        require(reference == request["layout_reference"], "candidate must use the layout reference chosen before rendering")
    if reference == SINGLE_PHOTO_REFERENCE:
        require(request.get("layout_reference") == reference and layout == "single" and width == height,
                "the single-photo template must be selected before rendering a square single image")
        require(method == "overlay" and branding.get("placement") == "lower_left",
                "the single-photo template requires the supplied logo in the lower-left")
    elif "layout_reference" in candidate:
        require(reference in {DOG_COLLAGE_REFERENCE, BLUE_COLLAGE_REFERENCE} and layout == "collage" and width == height,
                "the dog-story collage reference requires a recognized square collage layout")

    eligible = {photo["asset_id"]: photo for photo in request["eligible_photos"]}
    ids = [use["original_id"] for use in photo_uses]
    if reference == BLUE_COLLAGE_REFERENCE:
        require(len(ids) == 3 and request.get("layout_reference") == reference,
                "Blue's reference needs three ordered originals and must be selected before rendering")
    minimum = 1 if layout == "single" else 2
    require(len(ids) >= minimum and (layout == "collage" or len(ids) == 1)
            and len(ids) == len(set(ids)), "layout requires the correct number of distinct originals")
    require(set(ids) <= eligible.keys(), "candidate uses an ineligible original photo")
    require(len(ids) == len({eligible[asset_id]["sha256"] for asset_id in ids}),
            "collage must use distinct photo content")
    require({dog for asset_id in ids for dog in eligible[asset_id]["dog_ids"]} == set(request["scope"]["dog_ids"]),
            "selected originals do not cover the requested dogs")
    for use in photo_uses:
        original_id = use["original_id"]
        photo = eligible[original_id]
        path = originals.get(original_id)
        require(path is not None and use["sha256"] == photo["sha256"] == file_digest(path),
                "original photo is missing or its bytes differ")
        operations = use["operations"]
        require(isinstance(operations, list) and set(operations) <= set(photo["allowed_edits"]),
                "unsupported or unauthorized operation on the original photo")
        if method == "overlay":
            require(candidate["asset_id"] not in ids and asset_path.resolve() != path.resolve()
                    and candidate["sha256"] != photo["sha256"],
                    "a branded derivative must have separate bytes and preserve the original")
        else:
            require(layout == "single" and not operations and candidate["sha256"] == photo["sha256"],
                    "an original mark is only valid on an unchanged single source photo")


def prior_weekly_request(workflow, request, record):
    subject = request["subject"]
    baseline_request = {key: request[key] for key in ("work_id", "subject", "workflow", "scope", "platforms")}
    for baseline in reversed(workflow.subjects[subject].get("weekly_image_baselines", [])):
        if datetime.fromisoformat(record["approval"]["at"]) > datetime.fromisoformat(baseline["until"]):
            continue
        prior = weekly_request(baseline_request, workflow.current_research(subject), baseline["approvals"])
        if prior.get("request_digest") == record["candidate"]["request_digest"]:
            return prior
    return request


def evaluate(workflow, request, record, asset, originals):
    candidate = record["candidate"]
    if (request["workflow"] == "weekly" and (request["stage"] == "prepare_image" or request.get("pending_copy_amendment"))
            and record.get("approval")
            and request.get("request_digest") != candidate["request_digest"]):
        request = prior_weekly_request(workflow, request, record)
    check_candidate(request, candidate, asset, originals)
    digest = content_digest(candidate)
    medium = "video" if request["origin"] == "authentic_video" else "image"
    result = {"request": request, "candidate": candidate, "candidate_digest": digest, "stage": f"{medium}_review"}
    review = record.get("review")
    approval = record.get("approval")
    require(review or not approval, f"{medium} approval requires a passing review")
    if not review:
        return result
    require(review["actor"] in workflow.roles["critique"], f"{medium} review requires an authorized reviewer")
    require(review["candidate_digest"] == digest, f"{medium} review must bind to the exact candidate record")
    if request.get("layout_reference") == SINGLE_PHOTO_REFERENCE:
        require(review.get("layout_reference") == SINGLE_PHOTO_REFERENCE,
                "image review must identify the selected single-photo template")
    timestamp(review["at"])
    require(datetime.fromisoformat(review["at"]) >= datetime.fromisoformat(request["latest_copy_approval_at"]),
            f"{medium} review predates required copy approval")
    require(review["findings"].keys() == CHECKS, f"{medium} review must address all rubric checks")
    for check, finding in review["findings"].items():
        if medium == "video" and check == "branding":
            require(finding["status"] == "NOT_APPLICABLE" and finding["evidence"],
                    "branding check must document that the supplied video was kept unchanged")
            continue
        require(finding["status"] in {"PASS", "FAIL", "UNVERIFIED"} and finding["evidence"],
                f"{medium} review must provide a status and evidence for each check")
        if finding["status"] != "PASS":
            require(finding.get("remediation"), f"failed or unverified {medium} check needs remediation")
    passed = all(row["status"] in {"PASS", "NOT_APPLICABLE"} for row in review["findings"].values())
    check_delivery(request, candidate, review, approval)
    require(passed or not approval, f"failed or unverified {medium} review blocks {medium} approval")
    result.update(review=review, stage=f"{medium}_approval" if passed else f"{medium}_held")
    if not approval:
        return result
    require(approval["actor"] in workflow.roles["human"] and approval["actor"] != candidate["preparer"]
            and approval["decision"] == "approved" and approval["evidence_id"],
            f"{medium} approval requires an explicit authorized human decision separate from the preparer")
    require(approval["candidate_digest"] == digest and approval["request_digest"] == request["request_digest"],
            f"{medium} approval must bind to the exact candidate and copy scope")
    timestamp(approval["at"])
    require(datetime.fromisoformat(approval["at"]) >= datetime.fromisoformat(review["at"]),
            f"{medium} approval predates its review")
    return {**result, "approval": approval, "stage": f"{medium}_approved"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("content_record", type=Path)
    parser.add_argument("subject")
    parser.add_argument("--media", choices=("image", "video"), help="select stills or a supplied clip")
    parser.add_argument("--media-record", "--image-record", dest="media_record", type=Path)
    parser.add_argument("--asset", type=Path)
    parser.add_argument("--original", nargs=2, action="append", default=[], metavar=("ID", "PATH"))
    parser.add_argument("--render-intent", help="inspect a work-relative deterministic render intent")
    parser.add_argument("--module-cache-root", type=Path, help="existing writable cache root")
    args = parser.parse_args()
    try:
        workflow = replay(read_json(args.content_record))
        result = build_request(workflow, args.subject, args.media)
        if args.render_intent:
            from workflow_state import WorkRecord
            require(args.module_cache_root and not args.media_record, "render inspection needs a cache root and a separate candidate review")
            work = WorkRecord(args.content_record.parent)
            result = render_recovery(result, work, read_json(work.path(args.render_intent)), args.module_cache_root)
        if args.media_record:
            require(args.asset is not None, "candidate validation requires the actual local asset")
            originals = {asset_id: Path(path) for asset_id, path in args.original}
            result = evaluate(workflow, result, read_json(args.media_record), args.asset, originals)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (AttributeError, OSError, KeyError, IndexError, TypeError, ValueError) as exc:
        print(f"Media record rejected: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
