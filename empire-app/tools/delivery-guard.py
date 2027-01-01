"""Delivery guard: one topic, one delivery, until it is written or its window expires.

The defect this exists for (2026-12-12): topic_id t-285c994a56b7 was handed to the
production line at 14:15:39Z and again at 16:28:34Z, two hours and thirteen minutes
later, same channel, neither copy written, and the log's own `repeat` field was null
on both entries. Cooling was keyed on written rows, so an unwritten row never cooled.

The rule, in three states:
  allow        no earlier delivery of this topic_id inside the cooling window
  suppress     an earlier delivery exists inside the window and may not be repeated
  allow_retry  an earlier delivery exists inside the window, it was never written,
               its own deadline plus a grace period has passed, and the caller
               explicitly asks for a retry

A deliberate retry needs all three: unwritten, expired, and asked for. Anything less
is suppressed. A written row is never retried inside the window: one topic is one
article on one site.
"""
from datetime import datetime, timedelta, timezone

COOLING_HOURS = 24
GRACE_HOURS = 2


def _ts(value):
    if not value:
        return None
    s = str(value).strip().replace("Z", "+00:00")
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _fmt(delta):
    total = int(abs(delta.total_seconds()))
    h, m = divmod(total // 60, 60)
    return "%dh%02dm" % (h, m)


def decide(topic_id, now, log, cooling_hours=COOLING_HOURS, grace_hours=GRACE_HOURS, retry=False):
    """Return (state, reason, prior_entry)."""
    now = _ts(now)
    priors = [e for e in (log or []) if e.get("topic_id") == topic_id and _ts(e.get("picked_at"))]
    if not priors:
        return "allow", "no earlier delivery", None
    last = max(priors, key=lambda e: _ts(e["picked_at"]))
    picked = _ts(last["picked_at"])
    age = now - picked
    if age > timedelta(hours=cooling_hours):
        return "allow", "earlier delivery is %s old, outside the %sh window" % (_fmt(age), cooling_hours), last
    if last.get("post_url"):
        return "suppress", "earlier delivery was written at %s" % (last.get("written_at") or last["picked_at"]), last
    deadline = _ts(last.get("deadline"))
    expired = deadline is not None and now > deadline + timedelta(hours=grace_hours)
    if retry and expired:
        return "allow_retry", "unwritten, deadline passed %s ago, retry requested" % _fmt(now - deadline), last
    if retry and not expired:
        return "suppress", "retry requested but the earlier window has not expired", last
    return "suppress", "earlier delivery %s ago was never written; it stays suppressed inside the window" % _fmt(age), last


def filter_candidates(candidates, now, log, **kw):
    """Drop suppressed candidates; return (kept, dropped) where dropped carries the reason."""
    kept, dropped = [], []
    for c in candidates:
        state, reason, prior = decide(c.get("topic_id"), now, log, **kw)
        if state in ("allow", "allow_retry"):
            kept.append(dict(c, guard=state, guard_reason=reason))
        else:
            dropped.append(dict(c, guard=state, guard_reason=reason,
                                prior_picked_at=(prior or {}).get("picked_at")))
    return kept, dropped
