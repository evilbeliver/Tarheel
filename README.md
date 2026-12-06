# Tarheel Social Media AI — Foundation

Version: 0.1 | Baseline: 2026-12-06 | Status: proposed for owner review

## Purpose
Build a repeatable, trustworthy social media process for Tarheel Weimaraner Rescue (TWR), supporting rescue awareness, adoption, fostering, fundraising and community engagement. Website: https://www.tarheelweimrescue.org/.

Two workflows share one foundation: weekly seven-day daily posts (9:30 AM Eastern) and dog-specific stories sourced from Slack. Preserve the established working publishing process; introduce changes through isolated dry-run tests before live use.

## Read order
1. `AGENTS.md` — routing, shared responsibilities and execution contract.
2. `01-Foundation/Brand-Voice.md` — editorial identity.
3. `01-Foundation/Social-Media-Rules.md` — platform, intake, scheduling and handoff rules.
4. `01-Foundation/Image-Rules.md` — distinct weekly and dog-photo policies.
5. `01-Foundation/Approval-Rules.md` — review, state, verification and recovery.

## Architecture
Future folders: `02-Agents`, `03-Skills`, `04-Workflows`, `05-Knowledge`, `06-Quality`, `07-Workspace`, `08-Archive`. This delivery creates only the foundation, not executable agents or integrations. Markdown is model-independent; an orchestrator must load instructions and provide authorized tools. Local models do not inherently have Slack, Drive or Metricool access.

## Baseline and change control
This baseline consolidates prior Tarheel work, the November 20 rebuild discussion, the social media guidelines v2 and the October Slack-to-social baseline as recovered in summarized form, plus recent workflow feedback. It is not a verbatim export of every historical instruction. Established rules are stated as requirements; proposed implementation details are marked proposed. Unresolved items are listed in Social-Media-Rules. Owner review is required before adopting this baseline. Do not silently replace existing working integrations or treat this document as authorization to publish.

Use Git for instructions and version history (proposed). Keep credentials, private rescue records and unapproved images out of public repositories. Record rule changes with date, reason, reviewer and regression evidence. Keep approved examples separately from rules.
