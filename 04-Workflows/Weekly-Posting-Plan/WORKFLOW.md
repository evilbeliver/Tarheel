# Weekly Slack posting plan

Run this as the first step each week for seven inclusive dates in Eastern time. Compare requested dog-post times across Slack channels and return the calendar and conflict questions for review before choosing which stories to prepare and which slots to pursue. The standing 9:30 AM Eastern Daily Posts follow their own [seven-day content workflow](../7-Day-Posts/WORKFLOW.md).

1. Search authorized Tarheel Slack channels for explicit mentions of the owner. Use the member designated in the [dog-story intake rules](../../AGENTS.md#routing) and resolve the stable member ID using the workspace directory. With the public Slack connector, put `<@USER_ID>` in the lexical keywords field and the date bounds in filters. Start the scan seven days before the plan starts and include messages through the scan time. Include older open requests already known to the operator. Follow result pages through completion. Report the scan bounds and any channel, paging, or older-request coverage gaps. Use authorized private-channel access where available and within scope.
2. Verify the actual mention and dog-post request in the matching message. Read the parent and replies, following pagination. Ignore feedback, status acknowledgments, and unrelated tags. Record the latest clear timing direction from an authorized source. Ask about unresolved dates, times, or competing directions. Use Eastern dates, interpreting relative wording from the original message's Eastern timestamp and converting explicitly stated time zones. Ask when a relative day, AM/PM, or Eastern clock time is ambiguous. Keep separate slots if the source explicitly requests a second occurrence.
3. Pass the verified requests to the local checker below. Report each dated ask in chronological order with its Slack link. For overlaps, present one question per slot listing the competing stories. Show unresolved asks and the search coverage alongside the calendar. A clear result means the retrieved requests do not overlap. Planner availability is a separate check in the existing publishing workflow.

## Local checker

Run `python3 04-Workflows/weekly_posting_plan.py < requests.json` from the repo root. Supply only minimal planning evidence. This is an example with made-up requests.

```json
{
  "week_start": "2026-12-14",
  "requests": [
    {"id": "C1:100.000001", "story": "Foster update", "source": "https://example.com/foster", "date": "2026-12-15", "time": "18:30"},
    {"id": "C2:200.000001", "story": "Alumni update", "source": "https://example.com/alumni", "date": "2026-12-15", "time": "18:30"},
    {"id": "C3:300.000001", "story": "Adoption update", "source": "https://example.com/adoption", "question": "What time on Saturday?"}
  ]
}
```

Use the channel ID and original request timestamp as the stable ID. Resolve corrections and repeated mentions for the same request before passing rows to the checker. Keep distinct requests in the same thread under their own request IDs. Report separate occurrences of one request as separate rows with the same ID and distinct slots. The checker reads stdin and writes JSON to stdout. It compares exact Eastern minutes across distinct requests and includes timing questions separately. Planning produces a review report only. Use the established workflows for authorized preparation and posting.

When available, save the reviewed plan with the corresponding dog-story intake as `posting_plan_ref`. The dog-story report shows whether that evidence was supplied and verified. A plan reference records the planning context. Copy approval and scheduling authorization use their own receipts.
