"""Compare requested Eastern posting slots. Reads JSON from stdin."""
import json
import re
import sys
from collections import defaultdict
from datetime import date, time, timedelta


def compare_requests(week_start, requests):
    start = date.fromisoformat(week_start)
    end = start + timedelta(days=6)
    slots = defaultdict(dict)
    questions = []
    for request in requests:
        request_id = request["id"]
        row = {"id": request_id, "story": request["story"], "source": request["source"]}
        if request.get("question"):
            questions.append({**row, "question": request["question"]})
            continue

        day = date.fromisoformat(request["date"])
        clock = request["time"]
        if not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", clock):
            raise ValueError("Requested time must use 24-hour HH:MM.")
        if start <= day <= end:
            slots[day, time.fromisoformat(clock)][request_id] = row

    calendar = []
    for (day, clock), group in sorted(slots.items()):
        entries = [group[key] for key in sorted(group)]
        slot = {"date": day.isoformat(), "time": clock.isoformat(timespec="minutes"),
                "requests": entries}
        if len(entries) > 1:
            slot["question"] = "Which post should keep this slot, and when should the others go?"
        calendar.append(slot)
    return {
        "week_start": start.isoformat(),
        "week_end": end.isoformat(),
        "timezone": "America/New_York",
        "slots": calendar,
        "questions": sorted(questions, key=lambda row: (row["id"], row["question"])),
    }


def posting_plan_evidence(work, intake):
    """Report the optional digest-bound read-only plan supplied at dog intake."""
    if not (reference := intake.get("posting_plan_ref")):
        return {"status": "unavailable"}
    try:
        plan = work.read(reference)
        start, end = (date.fromisoformat(plan[key]) for key in ("week_start", "week_end"))
    except (OSError, ValueError, KeyError, TypeError):
        return {"status": "unverified", "reason": "The supplied posting plan reference could not be verified."}
    if (end - start).days != 6 or plan.get("timezone") != "America/New_York":
        return {"status": "unverified", "reason": "The posting plan needs seven Eastern dates."}
    return {"status": "referenced", "reference": reference,
            "week_start": start.isoformat(), "week_end": end.isoformat()}


if __name__ == "__main__":
    try:
        plan = compare_requests(**json.load(sys.stdin))
    except (KeyError, TypeError, ValueError) as error:
        sys.exit(f"Invalid planning input: {error}")
    print(json.dumps(plan, indent=2))
