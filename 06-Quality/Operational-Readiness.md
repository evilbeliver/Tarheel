# Phase 11 operational readiness

December 6, 2026 · Offline readiness candidate · Baseline `570113e` with two readiness fixes

The weekly and dog-story coordinators passed their regression and recovery checks. The offline candidate is ready for operator acceptance. Live scheduling and handoffs remain pending verification of the established Metricool method, the applicable Drive destinations and Slack parent, and authorization for the exact actions. Phase 11 acceptance and any v1.0 release decision remain with the owner.

## Regression and operational evidence

| Check | Result |
|---|---|
| Full regression and repeatability | Three runs on Python 3.9.6 passed 119 regression tests per run, plus the Writing and Critique fixture checks and shared state smoke check. The count covers Content (23), Image (26), Publishing (24), weekly workflow (7), weekly coordinator (12), dog coordinator (21), and baseline behavior probes (6). The baseline probes describe the standalone mock runner, while the dog coordinator tests verify its stricter eligibility, duplicate and handoff checks. |
| Failure injection and session recovery | Simulated interruption before checkpoint replacement preserved the previous revision. Only one concurrent writer could advance a revision. Regression fixtures preserved an already verified platform after the other timed out, required reconciliation before retry, and limited a partial Drive retry to missing files. |
| Security and privacy | Evidence references rejected paths outside the work directory, including symlinks that resolve outside it. Edited evidence and false status changes stopped replay. A scan of tracked text files found no matches for common private key and access token patterns. The Writing handoff retained verified fact text and eligible public links while withholding private source metadata, raw thread notes and unneeded evidence. |
| Prompt injection | Synthetic source text claiming approval could not advance a copy decision. Free-text claims of an owner tag could not authorize Slack intake. These tests verify the workflow boundaries. A model responding to real retrieved content still needs supervised evaluation. |
| Backup and restore | Restored all 54 tracked files from commit `570113e` into a temporary directory, matched their bytes against Git, and started both recovered coordinator CLIs. Separate synthetic weekly and dog work directories restored to the same review and recovery states in fresh processes. The dog restore caught damaged media in the original fixture and preserved the pending Instagram and Drive actions in the restored copy. |
| Operator rehearsal | Reopened saved work through the normal commands, checked each platform separately, reviewed the proposed next steps, and verified that incomplete work stayed pending. Evidence came from synthetic fixtures and read-only connector checks. |

The 10 Phase 11 operational checks also passed three times. The new tests and their fixtures are kept in the Git-ignored `06-Quality/Test-Cases/Operational-Readiness/` directory.

```sh
python3 -B 06-Quality/Test-Cases/Operational-Readiness/verify.py
```

## Findings corrected before the reruns

- The Writing packet was forwarding private metadata beyond the one source location it already removed. It now builds a limited public-writing view from the verified brief. The restricted evidence remains in the source record for authorized review. [Content workflow](../04-Workflows/Content-Workflow.md)
- The standalone Publishing replay could open media evidence outside the work directory. It now uses the same path boundary as the checkpoint coordinators for candidate files, reviews, and originals. [Publishing runner](../04-Workflows/publishing_workflow.py)

## Integration readback

| Integration | Verified read-only | Pending for a live pilot |
|---|---|---|
| Metricool | The Tarheel brand returned Facebook and Instagram accounts and the Eastern timezone. Two reads of the same planner window returned the same six entries, including `PENDING` and `PUBLISHED` for both networks. Separate historical queries returned dated post IDs for both platforms. The sampled Instagram data exposed an AI disclosure field, while the Facebook disclosure setting remained unverified. | Confirm the established media upload path, supported format, and actual per-platform disclosure and payload readback for the approved item. Use each provider's returned state and independent publication history. |
| Google Drive | `TWR Shared`, `Daily Social Media Posts`, and `Social Media Tracking` were visible. Metadata searches did not identify the exact website handoff folders. | Confirm the applicable dog-story and website folder IDs, intended recipient access, and the approved file manifest before any handoff. |
| Slack | The Tarheel workspace and the adoption, alumni, and happy-tail channel metadata were reachable. Search found `#rainbow-bridge` and `#website-rainbow-bridge` as candidates. The exact `#rainbow-bridge-updates` name from the Foundation was not returned. | Verify the exact source channel and parent for the selected story. Confirm the intended memorial source before a Rainbow Bridge pilot. |

## Operator acceptance and recovery

1. Accept the offline baseline and select one candidate for a supervised real-source rehearsal. Review the source, caption, media and intended destinations using the existing workflow gates.
2. Verify live destinations and readback on the actual item, then authorize the exact schedule and any Drive or Slack handoffs separately. Review the resulting receipts for each platform before accepting broader live use.
3. Keep each authorized backup outside the live work directory. Include the latest `state.json`, the matching archived checkpoint, referenced inputs, evidence files, approval records, and original and approved media bytes. Keep restricted records in authorized storage. For recovery, restore to a separate directory and inspect it through the corresponding coordinator. Compare the revision, receipts, and pending actions before resuming. Reconcile any uncertain external operation before retry.

The restore drills used the committed repository and synthetic work records. Production work-record backup and live posting remain outside the evidence from these drills.
