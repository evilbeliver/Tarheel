# Tarheel-AI

**Version 1.0 · December 8, 2026**

Tarheel-AI helps [Tarheel Weimaraner Rescue](https://www.tarheelweimrescue.org/) prepare, approve, schedule, and verify Facebook and Instagram posts. It supports a Weekly Posting Plan for Slack requests, a seven-day content workflow, and individual dog stories. Content work records tie the exact captions, media, approvals, and publishing receipts to the original request so an operator can resume where the work stopped.

**Start each week with the [Weekly Posting Plan](#run-the-weekly-posting-plan).** Use the reviewed calendar to decide which dog posts to prepare and when to aim to post them. The standing **9:30 AM Eastern** Daily Posts follow the separate seven-day content workflow.

## Run the Weekly Posting Plan

At the start of each week, ask an authorized operator to run this read-only Slack review before preparing the week’s dog posts. Give the start and end dates and share links to any older open requests you already know about.

> Run the Weekly Posting Plan for December 14–20, 2026 Eastern. Check tagged dog-post requests. Return the requested slots with Slack links, timing conflicts, unresolved requests, and any search coverage gaps.

1. Search authorized Slack channels for verified mentions of the owner. Start the scan seven days before the plan starts and continue through the scan time. Include known older open requests and report any gaps in channel access or search coverage.
2. Read each matching message and its thread. Use the latest clear timing direction from an authorized source, convert it to Eastern time, and keep ambiguous requests as questions.
3. Return the requested slots in chronological order, with one question per overlap and a separate list of unresolved times. Review the calendar to decide which dog posts to prepare and which times to pursue. Verify availability in Metricool and obtain authorization for each exact schedule during publishing preflight.

To compare already-verified requests locally, save them in `requests.json` and run this command from the repository root.

```sh
python3 -B 04-Workflows/weekly_posting_plan.py < requests.json
```

Set `week_start` to the first Eastern date (`YYYY-MM-DD`). Give each request an `id` formed from its Slack channel ID and original message timestamp, a `story` label, and its Slack permalink as `source`. Add the Eastern `date` and 24-hour `time` (`HH:MM`), or a `question` if the timing is unresolved. The checker compares exact Eastern minutes and returns JSON with `slots` and `questions`. [Workflow and sample input](04-Workflows/Weekly-Posting-Plan/WORKFLOW.md)

## Request a post

Share the request with an authorized Tarheel operator. Volunteers can request and review posts directly with the operator.

| Request | What to provide | What comes back for review |
|---|---|---|
| **Weekly Posting Plan** | Seven inclusive dates in Eastern time and any known older open Slack requests for that week. | A dog-post calendar from verified Slack requests that explicitly tag the owner, with source links, overlap questions, unresolved timing, and search coverage. |
| **Daily Posts (seven-day content plan)** | Inclusive dates in Eastern time, any campaign dates to reserve, and the objective if you have one. | Seven date rows with proposed topics, holds, or reservations. After topic approval, review separate Facebook and Instagram captions and one square image per approved date. The standing slot is **9:30 AM Eastern**. |
| **Dog story or update** | The original Slack thread, the dog's name, the kind of update, and any newer source confirming status. Point to authentic photos or a supplied clip and identify any use restrictions. | Separate Facebook and Instagram captions and an authentic photo, collage, or supplied clip. An authorized handoff links to the approved captions and media in the original Slack thread. |

> Please prepare seven days of posts for [date range]. Leave [date] open for our campaign and bring the topics back for approval.

> Please prepare a foster update for [dog] using [Slack thread link]. The latest update and photos approved for use are in the thread. Bring the drafts back for review.

Keep private details in the authorized source thread or work record. Adoption-ready captions need a verified link to the dog's specific full bio or adoption page. [Seven-day content workflow](04-Workflows/7-Day-Posts/WORKFLOW.md) · [Dog-story workflow](04-Workflows/Dog-Stories/WORKFLOW.md)

## Architecture

```mermaid
flowchart TD
    SlackPlan["Start of week"] --> SlackReview["Weekly Posting Plan for dog-post requests and timing"]
    SlackReview --> DogReview["Review the dog-post calendar and decide what to prepare"]
    DogReview --> Source
    Weekly["Daily Posts at 9:30 AM Eastern"] --> Topics["Weekly research and human topic approval"]
    Dog["Dog story request and original Slack thread"] --> Source["Verify dog, source, status and permissions"]
    Topics --> Draft
    Source --> Draft

    subgraph Prep["Content, Image and Publishing workflows"]
        Draft["Draft Facebook and Instagram captions"] --> Critique["Copy critique and human approval"]
        Critique --> Media["Prepare weekly art or authentic dog media"]
        Media --> Review["Media review and human approval"]
        Review --> Schedule["Preflight and exact scheduling authorization"]
    end

    Rules["Foundation rules, role guides, skills and evaluators"] -. guide .-> Prep

    subgraph Live["Authorized operator and connected tools"]
        Metricool["Schedule through Metricool"] --> Verify["Verify Facebook and Instagram independently"]
        Verify -->|Dog story and Drive authorization| Drive["Google Drive story record and approved media"]
        Drive -->|Verified access and Slack authorization| Slack["One two-link reply in the original Slack thread"]
    end

    Schedule --> Metricool
    Checkpoint[("Local work record and archived checkpoints")]
    Critique -. copy and approval evidence .-> Checkpoint
    Schedule -. media and scheduling evidence .-> Checkpoint
    Verify -. platform receipts .-> Checkpoint
    Drive -. file and access evidence .-> Checkpoint
    Slack -. thread readback and permalink .-> Checkpoint
    Checkpoint --> Resume["Weekly and dog-story coordinators replay records and report next actions"]
    Checkpoint -. opt-in review .-> Learning["Workflow Learning Agent records incidents and proposes fixes"]
    Learning --> Owner["Owner reviews proposals"]
```

The role guides define who prepares and reviews each artifact. The Python coordinators validate supplied evidence, save local checkpoints, and report the next eligible step. Their `offline_mock` mode replays simulated receipts. Authorized operators use the connected Slack, Metricool, and Google Drive tools for real actions and verify the results in those services. [Orchestration](04-Workflows/Shared/Orchestration.md) · [State and evidence](04-Workflows/Shared/State-Management.md)

## Approve, schedule, and verify

1. **Confirm the scope.** For a weekly run, approve each proposed topic before drafting. For a dog story, verify the dog's identity, current status, source, and media permissions.
2. **Approve the copy.** Critique checks each caption for accuracy, voice, and platform requirements. The authorized operator can perform the checks for both workflows. David Cristinzio is the sole human reviewer and approves the exact passing revisions.
3. **Approve the media.** Weekly posts use one square image per approved date. Dog stories use authorized, authentic media. Apply the supplied Tarheel logo to stills and keep each dog's full head visible. Review and approve the exact image or clip separately from the captions.
4. **Authorize and verify scheduling.** Check the brand, accounts, Eastern slot, duplicates, approved copy and media, and platform disclosure settings. Authorize the exact operations, then use the established Metricool method. Verify Facebook and Instagram separately, and check publication history for evidence that a scheduled post went live.
5. **Complete dog-story handoffs.** Obtain separate Drive and Slack authorization. Verify that reviewers can open the Drive story record and approved media. The story record holds full captions, Eastern schedule details, planner links, and platform status. Send one reply with the two labeled links in the original Slack thread with broadcast disabled. Read back exactly one matching reply and record its permalink. For alumni, separately authorize and verify one top-level message with the same two links in `#website-alum` for the website team.

After a timeout or interruption, check for the original operation in the affected service before retrying. Keep verified results and prior approvals, and reopen only approvals affected by an actual change. [Approval gates](04-Workflows/Shared/Approval-Gates.md) · [Failure recovery](04-Workflows/Shared/Failure-Recovery.md) · [Slack handoff](01-Foundation/Social-Media-Rules.md#slack-review-handoff)

## Run or resume a local work record

Use Python 3.9 or newer on macOS or Linux. Look up an existing record inside an authorized directory using its exact weekly date range or original Slack parent permalink. Add `--create` for a new record.

```sh
python3 -B 04-Workflows/work_records.py find-week /path/to/work-records 2026-12-14 2026-12-20
python3 -B 04-Workflows/work_records.py find-story /path/to/work-records 'https://workspace.slack.com/archives/CHANNEL/pPARENT'
```

In the returned directory, supply the evidence files and a `paths.json` map with the manifest's keys. Use work-record-relative file paths in place of `{ "path", "sha256" }` references, including the values in `media` and `publishing`. The generator hashes the supplied bytes and writes a new manifest. Use `weekly` or `dog_story` for the workflow. The record guides describe the required inputs and fields. [Weekly records](04-Workflows/7-Day-Posts/Local-Records.md) · [Dog-story records](04-Workflows/Dog-Stories/Local-Records.md)

```sh
python3 -B 04-Workflows/work_records.py manifest /path/to/week weekly paths.json --output manifest-1.json
```

Create the first checkpoint with the command for your workflow.

```sh
python3 -B 04-Workflows/weekly_workflow.py /path/to/week manifest-1.json --expect-revision 0
python3 -B 04-Workflows/dog_story_workflow.py /path/to/story manifest-1.json --expect-revision 0
```

To review or resume, run the coordinator with just the work directory. Read `next_actions` for the affected date, platform, or handoff. To checkpoint new evidence, supply the new manifest and the current revision reported by the coordinator. Older checkpoints replay under their saved schema version and keep their archived bytes. New checkpoints use `1.1` for weekly work and `1.0` for dog stories.

```sh
python3 -B 04-Workflows/weekly_workflow.py /path/to/week
python3 -B 04-Workflows/dog_story_workflow.py /path/to/story
python3 -B 04-Workflows/dog_story_workflow.py /path/to/story --media-only
python3 -B 04-Workflows/dog_story_workflow.py /path/to/story --approved-copy facebook
```

Use `--approved-copy instagram` for the Instagram caption and receipt. Keep credentials, private source evidence, and media in authorized storage. See the [backup and restore procedure](04-Workflows/Shared/State-Management.md#backup-and-restore) for saved work records.

## Review a run for improvements

Use a saved dog-story or weekly work record to review failures, corrections, and recoveries. Replay a record and list the resulting incidents and proposals with these commands.

```sh
python3 -B 04-Workflows/workflow_learning.py review /path/to/work-record
python3 -B 04-Workflows/workflow_learning.py list
```

The queue defaults to `06-Quality/Incidents/workflow-learning/`, a Git-ignored local directory. It stores summaries and evidence references. Keep private captions, Slack content, and media in the authorized work record.

To review automatically when a checkpoint is saved or resumed, add `--learning-queue /path/to/private-queue` to either coordinator. Review defaults to replay evidence. For an authorized real run, use `review /path/to/work-record --kind recorded` or add `--learning-evidence recorded` to the coordinator.

The owner can approve a proposal, request a revision, keep it as a one-off, or dismiss it. Approval enables `task PROPOSAL_ID` to generate an implementation prompt for VS Code. Implementation and release require separate authorization. Record passing tests and check a subsequent run before marking a fix verified. [Workflow Learning Agent](02-Agents/Workflow-Learning-Agent.md) · [Queue and review commands](04-Workflows/Shared/Workflow-Learning.md)

## Local testing and artifacts

Run the core regression suite from a fresh clone with Python 3.9 or newer. It uses synthetic evidence and requires no connector credentials.

```sh
python3 -B -m unittest discover -s tests -v
```

Generated media in `generated_images/`, incident records in `06-Quality/Incidents/`, and extended local test inputs and rehearsal results are stored in ignored local paths.

## Project guide

Start with the [master agent instructions](AGENTS.md) and the four Foundation rules before running a workflow. Use the role guides, skills, and evaluators at the stage where they apply.

| Area | Where to look |
|---|---|
| Foundation rules | [Brand voice](01-Foundation/Brand-Voice.md) · [Social media](01-Foundation/Social-Media-Rules.md) · [Images](01-Foundation/Image-Rules.md) · [Approvals](01-Foundation/Approval-Rules.md) |
| Request and planning workflows | [Weekly Posting Plan](04-Workflows/Weekly-Posting-Plan/WORKFLOW.md) · [Seven-day content workflow](04-Workflows/7-Day-Posts/WORKFLOW.md) · [Dog-story workflow](04-Workflows/Dog-Stories/WORKFLOW.md) |
| Role and task guidance | [Agents](02-Agents/) · [Skills](03-Skills/) · [Evaluators](06-Quality/Evaluators/) |
| Record and validation tools | [Content](04-Workflows/Content-Workflow.md) · [Image](04-Workflows/Image-Workflow.md) · [Publishing](04-Workflows/Publishing-Workflow.md) |
| Editorial and visual references | [Storytelling patterns](05-Knowledge/Storytelling-Patterns.md) · [Dog-story collage guide](05-Knowledge/Brand/Dog-Story-Collage.md) · [Tarheel logo](05-Knowledge/Brand/TWR_2.png) |
