# Social media operating rules

Version 1.0 · Tarheel-AI release baseline

## Platform standards
Create complete, platform-specific Facebook and Instagram captions. Use 3–5 relevant hashtags per platform (weekly guidelines v2), including #TarheelWeimaranerRescue and a relevant rescue/topic tag. Avoid unrelated trends and #fyp, #viral, #explorepage. Embed hashtags in final copy, not a separate bank. Instagram maximum 2,200 characters including spaces, line breaks, emojis and hashtags; provide final count. Use one primary CTA, verified URLs and approved facts. Applying these hashtag/count conventions to all dog posts is a proposed shared default; retain any approved dog-specific exceptions.

## Weekly seven-day workflow (preserve existing process)
1. Propose seven daily observances for the requested date range, with date, holiday, objective and angle; verify observances and dates. Obtain topic approval. Honor explicit exceptions (e.g., a separately planned campaign/day).
2. Produce full FB/IG captions for each approved day with metadata, hashtags, final IG count, image concept and full image prompt. Apply the [media disclosure rules](#media-disclosure) before written copy approval. Obtain copy approval before generating images.
3. Produce exactly one independent square image per approved day; obtain image approval. Match image to observance and post, not generic imagery.
4. Schedule approved posts at 9:30 AM Eastern in Metricool using correct brand and date. Verify each platform and each day; report exceptions, not blanket success. Do not overwrite unrelated campaign content.

## Dog-story intake and research
Use the supplied Slack channel/thread or explicit @David Cristinzio request for monitored intake. Capture stable channel ID, source permalink/thread, channel prefix, dog identity, dates, status, source facts and references to authentic photos and any supplied videos. Review thread updates and relevant history. Cross-check adoption/alumni/happy-tail channels where appropriate (`#adoptions-updates`, `#website-alum`, `#website-happy-tails`); monitor `#rainbow-bridge-updates` for verified authorized remembrances only. Channel prefixes are indicative, not conclusive evidence. Deduplicate against actual FB and IG schedules/publications independently. Keep revisions in the same thread and record. A 3→5 transition was specified as a one-time queue trigger in the rebuild plan; test and confirm implementation before enabling. Queueing never authorizes publishing.

## Scheduling policy — recovered baseline
All times Eastern (America/New_York; observe daylight saving). Slots express priority, not entitlement or automatic authorization. Check existing schedule and campaign conflicts before assignment.

| Prefix / type | Meaning / rule | Preferred slot |
|---|---|---|
| 2a | Unsigned release; block posting | None |
| 2 | Release/transport; foster-related priority | First priority 3:30 PM |
| 3 | Adoption-ready; verified dog-specific full-bio/adoption link mandatory | Second priority 3:30 PM; then 6:30 PM |
| 4 | Medical/hospice | Default 6:30 PM |
| 5 | Adopted | Open 6:30 PM; week rollover if needed |
| 6 | Courtesy only | Evening; four-week repost rule noted in rebuild |
| 7 | Meaning not recovered; rule pending confirmation | Proposed Saturday 6:30 PM, not enabled |
| Alumni | Prefix public dog name with “Alum”; no adoption CTA | Evening |
| Rainbow Bridge | Verified and authorized remembrance | Default 6:30 PM |
| Overflow | Only when appropriate and approved | 12:30 PM |

Foster updates have primary 3:30 priority, overflow at 6:30; remaining evening slots accommodate medical/hospice/courtesy/alumni. No automatic repost or rollover without checking status, permission and existing posts. Four-week courtesy repost details (anchor, eligibility and approval) need confirmation before automation. Never use a blocked prefix or guess from a channel name.

## Media disclosure

| Workflow | Facebook | Instagram |
|---|---|---|
| Weekly with generated imagery | AI disclosure is approved. When using Metricool's caption disclosure route, put the exact sentence “Image generated with AI.” on the final line of the draft before copy approval. Verify that line in the planner caption readback. | Carry generated provenance into the approved publishing payload, enable the AI-generated media flag, and verify it is on in the planner readback. |
| Real dog story | Use authorized authentic photos or clips. Keep the controllable AI-generated media flag off and verify it where exposed. | Use authorized authentic photos or clips. Keep the controllable AI-generated media flag off and verify it where exposed. |

Standard crops, collages, resizing, and logo overlays preserve authentic media provenance, as does AI-assisted caption drafting. Verify the configured disclosure route against each platform and keep the actual planner evidence. Record a setting that cannot be read as `unverified`. If a platform applies its own label or requires disclosure, record the observed state and use the [existing verification and escalation rules](Approval-Rules.md#preflight-and-verification). Comply with required disclosure.

Bind the disclosure decision to the exact approved caption and media in the publishing payload. If applying disclosure changes an approved caption or image, return the affected scope through the [existing reapproval rules](Approval-Rules.md#human-gates) and renew authorization for the changed scheduling payload.

## Courtesy post contact information

Every courtesy post needs a standalone contact block immediately before the courtesy disclaimer in both the Facebook and Instagram captions. Use this layout, adapted from Coco’s approved post.

```text
WANT TO GET TO KNOW [DOG NAME]? 🐾

Email [dog name]’s owner, [approved public name]
[approved public email address]

[Warm invitation to introduce yourself, ask about the dog, or discuss meeting.]
```

Use the owner’s approved public contact method even when it differs from email. Put the owner’s name and contact details on their own lines directly below the heading, followed by the invitation. Direct inquiries to the owner and retain the applicable courtesy disclaimer. Confirm the public contact details with Research if they are missing or unclear.

## Publishing and handoff
Preserve Tarheel's established Metricool upload method. Confirm brand, platform, date, time, approved copy, media, and disclosure before submission. Verify both platforms independently and retain IDs and receipts. Record scheduled and published results separately.

For dog stories, keep the full approved captions, scheduled Eastern times, verified Metricool planner links, and actual platform status in the Google Drive story record. Keep approved media in Drive and verify that the intended Tarheel reviewers can open both the story record and the approved media. Rainbow Bridge copy and graphic also go to the Website Rainbow Bridge folder. Adopted copy and graphic also go to the Website Happy Tails folder. For alumni, use the shared Drive story record and approved media for both Slack destinations. Reflect authorized partial status in the Drive story record and completion report.

### Slack review handoff
```markdown
[Approved Facebook and Instagram captions](verified Google Drive story record URL)
[Approved image, collage, or clip](verified Google Drive approved media URL)
```

With separate handoff authorization, send those two labeled links as the entire Slack message. Use the verified original request's timestamp as `thread_ts` and set `reply_broadcast: false` or use a confirmed false default. Read the original thread back and confirm exactly one matching reply containing both links. Record its permalink. After a timeout, check the thread before any retry and record an existing match as the original result. Report Slack separately from the schedule and identify any blocker while Slack is pending. Retain historical handoff records in their original formats.

For alumni, the two Slack destinations are the original request thread and a separate top-level message in `#website-alum` (`C0BF2LPAPHR`). Send the same two verified shared Drive links in both messages so the website team can pick up the update. Verify reviewer access, authorize each exact message and record each permalink separately. The shared Drive package fulfills the Drive requirement. David Cristinzio confirmed this routing on December 15, 2026.

## Open confirmation items
Exact Drive folder hierarchy and filenames; meaning and activation of prefix 7; precise courtesy repost timing; precise transition-trigger mechanics; approved reviewer roster; live Metricool upload/verification contract and brand IDs. These were not fully recoverable from the historical summaries. Preserve existing working configuration and do not invent missing details. Confirm during the relevant workflow phase before live execution.
