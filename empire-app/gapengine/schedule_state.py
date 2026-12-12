#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Is the scheduled scan stalled right now?

A stored JSON file cannot turn its own status from ok to late while the job is
stopped: whatever it says was true when it was written. So this module keeps two
things apart:

  * schedule_state(...)  what the writer knows at the moment it writes: when the
    scan last succeeded, which slot that run covers, when the next run is due,
    and which runs actually came from the cron rather than from a push.
  * evaluate(payload, now)  what a reader works out later, without any write in
    between, by comparing the current time to expected_next_at + grace.

A push that runs the scan covers the work of the next slot; it does not prove the
cron fired. Those are two different facts and they are stored separately.
"""

from datetime import datetime, timedelta, timezone

# The workflow's schedule, kept next to the code so the two cannot drift silently:
#   cron: "7 */3 * * *"  ->  minute 7, every third hour
CADENCE_MINUTES = 180
SLOT_MINUTE = 7
SLOT_HOURS = (0, 3, 6, 9, 12, 15, 18, 21)
GRACE_MINUTES = 45


def _utc(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _stamp(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ") if dt else None


def next_slot(after):
    """The first cron slot strictly after `after`."""
    t = _utc(after)
    for day in range(0, 3):
        base = t.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=day)
        for hour in SLOT_HOURS:
            slot = base.replace(hour=hour, minute=SLOT_MINUTE)
            if slot > t:
                return slot
    return None


def schedule_state(run_times, now=None, cron_times=(), grace_minutes=GRACE_MINUTES):
    """What the writer can honestly record at the moment it writes.

    run_times:  every completed run, whatever started it.
    cron_times: only the runs the schedule itself started.
    """
    now = _utc(now or datetime.now(timezone.utc))
    times = sorted(_utc(t) for t in run_times if t)
    cron = sorted(_utc(t) for t in cron_times if t)

    state = {
        "evaluated_at": _stamp(now),
        "cadence_minutes": CADENCE_MINUTES,
        "grace_minutes": grace_minutes,
        "last_success_at": None,
        "covered_through": None,
        "expected_next_at": None,
        "minutes_late_at_write": None,
        "missed_slots_at_write": None,
        "status_at_write": "unknown",
        "cron": {"runs_seen": len(cron), "last_cron_run_at": _stamp(cron[-1]) if cron else None,
                 "proven": bool(cron)},
        "reader_rule_ar": "الملف ده صورة وقت الكتابة. القارئ يقارن الوقت الحالي بـexpected_next_at + grace_minutes. لو عدّى، التشغيل متأخر دلوقتي حتى لو status_at_write مكتوب ok.",
    }
    if not times:
        return state

    last = times[-1]
    # A run that lands within the grace before a slot has already done that
    # slot's work, so that slot is covered and the following one is next.
    covered = next_slot(last)
    while covered is not None and (covered - last) <= timedelta(minutes=grace_minutes):
        covered = next_slot(covered)
    expected = covered

    state["last_success_at"] = _stamp(last)
    state["covered_through"] = _stamp(next_slot(last)) if next_slot(last) else None
    if expected is None:
        return state

    state["expected_next_at"] = _stamp(expected)
    minutes_late = int((now - expected).total_seconds() // 60)
    state["minutes_late_at_write"] = max(0, minutes_late)
    state["missed_slots_at_write"] = _missed(expected, now, grace_minutes)
    state["status_at_write"] = "late" if minutes_late > grace_minutes else "ok"
    return state


def _missed(expected, now, grace_minutes):
    missed, slot = 0, expected
    while slot is not None and slot + timedelta(minutes=grace_minutes) < now:
        missed += 1
        slot = next_slot(slot)
    return missed


def evaluate(payload, now=None):
    """What a reader concludes later, with no write in between."""
    now = _utc(now or datetime.now(timezone.utc))
    expected = _utc((payload or {}).get("expected_next_at"))
    grace = int((payload or {}).get("grace_minutes") or GRACE_MINUTES)
    out = {"read_at": _stamp(now), "deadline": None, "minutes_late": None,
           "missed_slots": None, "status": "unknown"}
    if expected is None:
        return out
    deadline = expected + timedelta(minutes=grace)
    out["deadline"] = _stamp(deadline)
    out["minutes_late"] = max(0, int((now - expected).total_seconds() // 60))
    out["missed_slots"] = _missed(expected, now, grace)
    out["status"] = "late" if now > deadline else "ok"
    return out
