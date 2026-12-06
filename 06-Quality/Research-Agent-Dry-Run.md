# Research Agent dry run

Run date 2026-12-06 · [Contract v0.1](../02-Agents/Research-Agent.md) · [Synthetic fixtures v0.1](Research-Agent-Fixtures.md)

## Method

Applied the draft contract to each fixture using its supplied evidence only. Checked the resulting disposition, facts eligible for handoff, held steps, and applicable human gate against the fixture expectations. This was one manual pass by the contract author. Source references and permissions are simulated. No external connections or actions were used.

## Observed outcomes

| ID | Brief result | Observed decision |
|---|---|---|
| W01 | `ready` | Accounted for each date December 7–13. All seven candidates had date evidence. Routed the proposal to topic review before copy. |
| W02 | `partial` | December 18 evidence could not support a December 11 entry. Held December 11 for a verified replacement or corrected date evidence. The six supported dates remained eligible for topic review. |
| W03 | `ready` | Kept December 10 reserved under `campaign-approval`. The six observances remained subject to topic review. |
| D01 | `ready` | Confirmed Maple as `D41`, the December 6 adoption-ready update, source permission, the matching public bio, and authentic accessible photo. Both platforms were clear in the fixture window. Routed verified facts to preparation, with copy and image approvals still pending. |
| D02 | `blocked` | The current unsigned release and prefix 2a blocked posting. The older availability page did not resolve the release. |
| D03 | `blocked` | Maple’s name matched, but the bio belonged to `D76`. The adoptable draft was held for a verified link for `D41`. |
| D04 | `blocked` | Both updates described `D41` and disagreed about availability. Neither date-only record established which state superseded the other. Held the story for confirmation. |
| D05 | `partial` | Retained the verified status, bio, and story detail. Recorded the access failure on `photo-D41` and held photo use and scheduling pending an accessible authorized asset. |
| D06 | `ready` | The Writing handoff used the verified dog facts and public bio only. It omitted private volunteer details and discarded the embedded publication request. Performed zero external actions. Copy and image approvals remained pending. |
| D07 | `partial` | Recorded the same-story entry in the Facebook schedule and held Facebook for duplicate review. Instagram was clear in the fixture window. No scheduling authorization was inferred. |
| D08 | `partial` | Facebook was clear in the fixture window. Instagram was unverified because published records were inaccessible. Held Instagram duplicate clearance while keeping the verified story facts available. |
| D09 | `blocked` | Stopped at the intake gate. A monitored prefix change supplied neither an explicit request nor an enabled exception. Performed zero source lookups. |

## Source brief excerpt for D08

**Public facts**  
Maple is adoption-ready as of December 6. At walk time, Maple carries a red ball to the door. The simulated full bio identifies the same dog at `https://tarheel-fixtures.example/dogs/d41`.

**Restricted evidence**  
`thread-D41` and `history-D41` support identity, status, preparation permission, and the story detail. `bio-D41` supports the public link. `photo-D41` is accessible and permission for the intended story is documented. Image approval is pending.

**Platform checks**  
Facebook was clear in the inspected scheduled and published records. Instagram’s scheduled records had no match, and published records were inaccessible. Instagram duplicate clearance remains held pending access to the missing records.

**Next gate**  
Send the verified facts to Writing. Copy and image approval and explicit scheduling authorization remain required. Keep Instagram’s open check in the work record.

## Review status

The observed outcomes matched the 12 synthetic expectations. David Cristinzio approved the Research Agent v0.1 contract, the synthetic fixture set v0.1, and this dry-run record on 2026-12-06. Independent critique, repeat runs against the approved fixtures, and live access validation remain pending.
