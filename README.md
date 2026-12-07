# Tarheel-AI

Tarheel-AI helps [Tarheel Weimaraner Rescue](https://www.tarheelweimrescue.org/) prepare Facebook and Instagram posts about dogs, fostering, adoption, fundraising, and rescue life. It gives volunteers a repeatable way to turn verified information into drafts and gives reviewers a clear record of which words and images they approved.

The workflow is designed to save time on research, writing, and follow-up. It keeps the dog's story tied to the source, identifies missing facts or permissions before they cause problems, and helps recover from a partial scheduling failure without recreating approved work or duplicating a successful post.

## Request a post

Share the request with the authorized Tarheel operator and include the source information they need. Volunteers can request and review content without running the scripts.

| What you need | What to include |
|---|---|
| **A week of posts** | The seven-day date range in Eastern time, any campaign or date to leave open, and the goal if you have one. The approved weekly slot is **9:30 AM Eastern**. |
| **A dog story or update** | The original Slack thread link, the dog's name, the type of update, and any newer source that confirms current status. Point to authentic photos or a supplied clip and note any permission or privacy limits. |

**Weekly request example**

> Please prepare seven days of Facebook and Instagram posts for [date range]. Leave [date] open for our campaign. Bring the topics back for approval before drafting.

**Dog-story request example**

> Please prepare a foster update for [dog] using [Slack thread link]. The latest update is in that thread, along with photos permitted for this story. Bring the drafts back for review.

Keep private details in the authorized source thread or work record. Use verified public links in captions. Adoption-ready posts need a verified link to that dog's specific full bio or adoption page.

## Review, approve, and verify

1. **Confirm the facts.** Review weekly dates and proposed topics before drafting. For a dog story, confirm identity, current status, and permission to use the material.
2. **Review the copy.** Facebook and Instagram get separate captions. An independent critique checks the facts, tone, and platform requirements. An authorized person reviews and approves the exact caption revisions.
3. **Review the media.** Media follows copy approval. Weekly posts use one square graphic per approved date. Dog stories use authentic photos or an authorized supplied video. Prefer a collage when several distinct photos work well together, or use one strong photo. Keep every dog's full head visible in stills and place the TWR logo where it stays legible and secondary. After image review, approve the exact final image or clip separately.
4. **Authorize the schedule.** Confirm the exact platforms, time, captions, and media. Use Tarheel's established Metricool upload and scheduling handoff. Verify Facebook and Instagram separately. A verified schedule means the post is queued. Check the published records to confirm it went live. Dog stories also use verified Drive links and a reply in the originating Slack thread when the handoff is authorized.

If you request a material change after approval, review the affected revision again. When one platform fails, verify its actual state before retrying and keep the other platform's success. See the [approval rules](01-Foundation/Approval-Rules.md).

## What is available today

The repository contains the agents' instructions, writing and image skills, review criteria, and local runners for saved content and media records. The weekly and dog-story coordinators save evidence and show the next approval or recovery step when an operator reopens a work record. The publishing runner checks readiness and replays simulated scheduling and handoff results.

David Cristinzio accepted the Phase 10 Dog Story Workflow v0.1 offline baseline on December 6, 2026. It covers Slack intake evidence, review and approval, saved-state recovery, and simulated Metricool, Drive, and Slack operations. [Dog Story Workflow](04-Workflows/Dog-Stories/WORKFLOW.md) · [Acceptance record](04-Workflows/Dog-Stories/Acceptance.md)

Phase 11 documents the offline readiness results, backup restore drills, and remaining live pilot checks. [Operational readiness report](06-Quality/Operational-Readiness.md)

Use Tarheel's existing authorized process for live publishing. The local runners help check and replay the records that an operator supplies. Live rollout depends on verified media and disclosure controls, exact Drive destinations, and authorization for the specific posting or handoff.

## For workflow operators

From the repository root, use Python 3.9 or newer and a saved work record or an approved local test fixture. These commands check the supplied records and print their status or next handoff.

| Task | Open |
|---|---|
| Check Research, Writing, Critique, and copy approval | [Content Workflow](04-Workflows/Content-Workflow.md) |
| Check the image handoff, candidate, and media approval | [Image Workflow](04-Workflows/Image-Workflow.md) |
| Validate an offline publishing record or replay mock receipts | [Publishing Workflow](04-Workflows/Publishing-Workflow.md) |
| Review a weekly holiday plan or resume a saved week | [7-Day Tarheel Post Workflow](04-Workflows/7-Day-Posts/WORKFLOW.md) |
| Review or resume a Slack-driven dog story | [Dog Story Workflow](04-Workflows/Dog-Stories/WORKFLOW.md) |
| Review the restart and recovery design | [Orchestration design](04-Workflows/Shared/Orchestration.md) |

This command shows the current status of a saved copy record.

```sh
python3 -B 04-Workflows/content_workflow.py path/to/content-record.json
```

Keep credentials, private rescue records, and unapproved media in authorized storage. Local test inputs, runners, and results are [ignored by Git](.gitignore). Use a saved local fixture or an authorized work record if you are working from a fresh checkout.

## Project rules and library

Before operating a workflow, start with the [master agent instructions](AGENTS.md), then read the four Foundation files in order. They are the source of truth for Tarheel's workflow rules.

1. [Brand Voice](01-Foundation/Brand-Voice.md)
2. [Social Media Rules](01-Foundation/Social-Media-Rules.md)
3. [Image Rules](01-Foundation/Image-Rules.md)
4. [Approval Rules](01-Foundation/Approval-Rules.md)

Reusable [agents](02-Agents/) define responsibilities. [Skills](03-Skills/) give practical instructions for preparing and reviewing posts. [Evaluators](06-Quality/Evaluators/) define the checks, and the [Tarheel logo](05-Knowledge/Brand/TWR_2.png) is the supplied artwork for approved image layouts.

The approved Foundation dates to December 6, 2026. Use Git to record approved changes with their reason, reviewer, and regression evidence. Keep approved examples separate from the rules.
