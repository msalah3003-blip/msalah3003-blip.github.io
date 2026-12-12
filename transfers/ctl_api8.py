"""Phone control app API part 8. NEW file: backend/app/ctl_api8.py. Needs ctl_api2 and ctl_api3 (already installed).
 - GET  /api/ctl/health                 read: services up/down + quota counters + disk/RAM. Read-only, short timeouts, no secrets, no URLs in output.
 - GET  /api/ctl/comments               read: comments joined to platform; ?state=unanswered|answered|all &platform=youtube
 - POST /api/ctl/comments/outcome       write (admin/editor + CSRF): idempotent upsert keyed by platform+thread id. Records the reply that actually went out with its time, or a deliberate skip with a one-line reason. One row per thread.
 - GET  /api/ctl/comments/history       read: that record, replied and skipped together, newest first.
 - POST /api/ctl/comments/{id}/reply    write (admin/editor + CSRF): STORES the reply text in comments.reply_draft and sets status='reply_queued'.
                                        It posts NOTHING to any platform (no YouTube reply scope is installed). posted=false in the answer.
 - enrich_payouts(rows)                 adds account_label, status, last_payout_at, payments_url to each /payouts row (called from ctl_api7 by a 4-line patch).
No deletes. No secrets. No money movement."""
import os, datetime, urllib.request, urllib.error, json
from typing import Optional
from fastapi import APIRouter, Header, HTTPException, Depends
from pydantic import BaseModel
from .ctl_api2 import _q, _guard, cols, first, redact, READ
from .ctl_api3 import WRITE

router = APIRouter(prefix="/api/ctl")

# ---------------------------------------------------------------- health
def _http(url, timeout=2.0):
    """HTTP status code, or None when nothing answered."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "empire-health"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return None

def _svc(name, url):
    if not url:
        return {"name": name, "status": "unknown", "detail": "not configured"}
    code = _http(url)
    if code is None:
        return {"name": name, "status": "down", "detail": "no answer"}
    if 200 <= code < 400:
        return {"name": name, "status": "ok", "detail": "http %d" % code}
    return {"name": name, "status": "reachable", "detail": "http %d" % code}

def _gemini():
    out = {"used": None, "limit": None, "exhausted": None, "note": "not measured: counter file not visible to the backend"}
    cap = os.environ.get("GEMINI_DAILY_IMAGE_BUDGET", "")
    if cap.isdigit() and int(cap) > 0:
        out["limit"] = int(cap)
    for p in (os.environ.get("GEMINI_BUDGET_FILE", ""), "/app/data/gemini_budget.json"):
        if p and os.path.isfile(p):
            try:
                d = json.load(open(p, encoding="utf-8"))
                out["used"] = d.get("used")
                out["exhausted"] = d.get("exhausted")
                out["note"] = "worker image budget file"
            except Exception:
                out["note"] = "budget file unreadable"
            break
    return out

def _yt_upload():
    out = {"used": None, "limit": 100,
           "note": "uploads recorded today (Pacific day). limit 100 videos.insert/day is the DEFAULT per Google docs (developers.google.com/youtube/v3/determine_quota_cost); this project's real quota is not verified"}
    try:
        from zoneinfo import ZoneInfo
        now = datetime.datetime.now(ZoneInfo("America/Los_Angeles"))
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        code = first("platforms", ("code", "slug", "name"))
        if cols("publications") and code:
            r = _q("select count(*) n from public.publications p join public.platforms pl on pl.id=p.platform_id "
                   "where lower(pl.%s)='youtube' and p.published_at >= %%s" % code, (start,))
            out["used"] = int(r[0]["n"])
    except Exception:
        out["note"] += "; count failed"
    return out

def _disk_pct():
    import shutil
    for p in (os.environ.get("DATA_DIR", ""), "/app/data", "/"):
        if p and os.path.isdir(p):
            u = shutil.disk_usage(p)
            return round(100.0 * u.used / u.total, 1)
    return None

def _ram_pct():
    try:
        m = {}
        for ln in open("/proc/meminfo"):
            k, v = ln.split(":", 1)
            m[k] = int(v.strip().split()[0])
        return round(100.0 * (m["MemTotal"] - m["MemAvailable"]) / m["MemTotal"], 1)
    except Exception:
        return None

@router.get("/health")
def health(x_requested_with: str = Header(""), session=Depends(READ)):
    _guard(x_requested_with)
    e = os.environ
    services = [{"name": "backend", "status": "ok", "detail": "answering"}]
    try:
        _q("select 1")
        services.append({"name": "database", "status": "ok", "detail": "select 1"})
    except Exception:
        services.append({"name": "database", "status": "down", "detail": "query failed"})
    n8n = e.get("N8N_INTERNAL_URL", "").rstrip("/")
    wk = e.get("WORKER_URL", "").rstrip("/")
    ai = e.get("LOCAL_AI_URL", "").rstrip("/")
    services.append(_svc("n8n", n8n + "/healthz" if n8n else ""))
    services.append(_svc("worker", wk + "/health" if wk else ""))
    services.append(_svc("local_ai", ai if ai else ""))
    return {"as_of": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "services": services,
            "quotas": {"gemini": _gemini(), "youtube_upload": _yt_upload(),
                       "disk_pct": {"value": _disk_pct(), "max": 100},
                       "ram_pct": {"value": _ram_pct(), "max": 100, "note": "container view of the Docker VM memory"}}}

# -------------------------------------------------------------- comments
CLOSED = ("reply_queued", "replied", "answered", "ignored", "spam")

@router.get("/comments")
def comments(state: str = "unanswered", platform: str = "", limit: int = 100,
             x_requested_with: str = Header(""), session=Depends(READ)):
    _guard(x_requested_with)
    if state not in ("unanswered", "answered", "all"):
        raise HTTPException(400, "bad state")
    if not cols("comments"):
        return {"items": [], "note": "comments table missing"}
    limit = max(1, min(int(limit), 200))
    pcode = first("platforms", ("code", "slug", "name"))
    plat_sql = "pl.%s" % pcode if pcode and cols("publications") else "null"
    join = ("left join public.publications p on p.id=c.publication_id left join public.platforms pl on pl.id=p.platform_id"
            if plat_sql != "null" else "")
    where, args = [], []
    if state == "unanswered":
        where.append("(c.status is null or c.status not in %s)" % ("(" + ",".join(["%s"] * len(CLOSED)) + ")"))
        args += list(CLOSED)
    elif state == "answered":
        where.append("c.status in %s" % ("(" + ",".join(["%s"] * len(CLOSED)) + ")"))
        args += list(CLOSED)
    if platform:
        if plat_sql == "null":
            return {"items": [], "note": "platform join unavailable"}
        where.append("lower(%s)=%%s" % plat_sql)
        args.append(platform.strip().lower())
    sql = ("select c.id, c.publication_id, c.external_id, c.author, c.body, c.sentiment, c.reply_draft, c.status, "
           "c.created_at, c.channel_id, %s as platform from public.comments c %s %s order by c.created_at desc limit %%s"
           % (plat_sql, join, ("where " + " and ".join(where)) if where else ""))
    args.append(limit)
    try:
        rows = _q(sql, tuple(args))
    except Exception as ex:
        raise HTTPException(502, redact(str(ex), 200))
    items = []
    for r in rows:
        items.append({"id": r["id"], "platform": r.get("platform"), "publication_id": r.get("publication_id"),
                      "channel_id": r.get("channel_id"), "author": redact(r.get("author") or "", 120),
                      "text": redact(r.get("body") or "", 600), "sentiment": r.get("sentiment"),
                      "suggested_reply": redact(r.get("reply_draft") or "", 600) or None,
                      "status": r.get("status"), "created_at": r.get("created_at")})
    return {"items": items, "state": state, "count": len(items)}

class Reply(BaseModel):
    text: str

@router.post("/comments/{cid}/reply")
def reply(cid: int, body: Reply, x_requested_with: str = Header(""), session=Depends(WRITE)):
    _guard(x_requested_with)
    t = (body.text or "").strip()
    if not t or len(t) > 1000:
        raise HTTPException(400, "reply text must be 1..1000 characters")
    if not cols("comments"):
        raise HTTPException(503, "comments table not created yet")
    try:
        r = _q("update public.comments set reply_draft=%s, status='reply_queued' where id=%s returning id", (t, cid))
    except Exception as ex:
        raise HTTPException(502, redact(str(ex), 200))
    if not r:
        raise HTTPException(404, "comment not found")
    return {"ok": True, "id": cid, "queued": True, "posted": False,
            "note": "stored only; nothing was sent to the platform"}

# --------------------------------------------- comments record (12 Dec 18:30)
# The reply endpoint above can only queue a draft: posted=false, and there was no place to record
# what actually went out or why a thread was left alone. The unanswered filter then dropped every
# ignored and replied row, so the app showed an empty list whether forty threads were answered or
# none. These two routes are the record: one row per thread, keyed by the platform's own thread id,
# written idempotently, and readable as history instead of a queue.
OUTCOME_TABLE = "public.comment_outcomes"

def _ensure_outcomes():
    """Create the record table once. Idempotent, no deletes, no drops, no data movement."""
    _q("""create table if not exists public.comment_outcomes (
             id serial primary key,
             platform text not null default 'youtube',
             thread_id text not null,
             state text not null,
             reply_text text,
             replied_at timestamptz,
             reason text,
             actor text,
             created_at timestamptz not null default now(),
             updated_at timestamptz not null default now(),
             unique (platform, thread_id))""", ())

class Outcome(BaseModel):
    # The comments desk hands over its own field names (external_thread_id / decision / reason_code),
    # so the write path accepts those as well as ours: a handoff schema is not an API contract, and
    # making the caller translate it is how fields get dropped on the floor.
    thread_id: Optional[str] = None
    external_thread_id: Optional[str] = None
    platform: str = "youtube"
    state: Optional[str] = None
    decision: Optional[str] = None
    reply_text: Optional[str] = None
    replied_at: Optional[str] = None
    reason: Optional[str] = None
    reason_code: Optional[str] = None
    actor: Optional[str] = None

def _resolve(body):
    """One accepted shape in, one stored shape out. Raises 400 on anything ambiguous."""
    tid = (body.thread_id or body.external_thread_id or "").strip()
    if not tid or len(tid) > 128:
        raise HTTPException(400, "thread id is required (thread_id or external_thread_id), 1..128 characters")
    raw = (body.state or body.decision or "").strip().lower()
    st = {"replied": "replied", "answered": "replied",
          "skipped": "skipped", "left": "skipped", "left_unanswered": "skipped"}.get(raw)
    if not st:
        raise HTTPException(400, "state must be replied or skipped (decision: replied|left_unanswered)")
    reason = (body.reason or body.reason_code or "").strip()
    return tid, st, reason

class OutcomeBulk(BaseModel):
    items: list

@router.post("/comments/outcome")
def comment_outcome(body: Outcome, x_requested_with: str = Header(""), session=Depends(WRITE)):
    """Record what happened to one thread. Same thread twice = one row, latest decision wins."""
    _guard(x_requested_with)
    tid, st, reason_in = _resolve(body)
    plat = (body.platform or "youtube").strip().lower()[:32]
    text = (body.reply_text or "").strip()
    reason = reason_in
    if st == "replied" and not (1 <= len(text) <= 1000):
        raise HTTPException(400, "replied needs reply_text of 1..1000 characters")
    if st == "skipped" and not (1 <= len(reason) <= 200):
        raise HTTPException(400, "skipped needs a one-line reason of 1..200 characters")
    actor = (body.actor or "").strip()[:80] or None
    try:
        _ensure_outcomes()
        r = _q("""insert into public.comment_outcomes
                    (platform, thread_id, state, reply_text, replied_at, reason, actor)
                  values (%s, %s, %s, %s, coalesce(nullif(%s, '')::timestamptz, now()), %s, %s)
                  on conflict (platform, thread_id) do update set
                    state = excluded.state,
                    reply_text = excluded.reply_text,
                    replied_at = excluded.replied_at,
                    reason = excluded.reason,
                    actor = excluded.actor,
                    updated_at = now()
                  returning id, platform, thread_id, state, reply_text, replied_at, reason, actor, updated_at""",
               (plat, tid, st, text or None, body.replied_at or "", reason or None, actor))
    except HTTPException:
        raise
    except Exception as ex:
        raise HTTPException(502, redact(str(ex), 200))
    if not r:
        raise HTTPException(502, "outcome was not stored")
    row = r[0]
    return {"ok": True, "record": {k: (str(v) if hasattr(v, "isoformat") else v) for k, v in dict(row).items()},
            "note": "recorded only; this route does not post to the platform"}

@router.post("/comments/outcome/bulk")
def comment_outcome_bulk(body: OutcomeBulk, x_requested_with: str = Header(""), session=Depends(WRITE)):
    """Load a handoff batch. Same upsert per thread, so replaying the file changes nothing."""
    _guard(x_requested_with)
    if not isinstance(body.items, list) or not body.items:
        raise HTTPException(400, "items must be a non-empty list")
    if len(body.items) > 500:
        raise HTTPException(400, "at most 500 items per call")
    stored, skipped = [], []
    for raw in body.items:
        try:
            o = Outcome(**raw) if isinstance(raw, dict) else None
            if o is None:
                skipped.append({"item": raw, "why": "not an object"})
                continue
            stored.append(comment_outcome(o, x_requested_with, session))
        except HTTPException as ex:
            skipped.append({"thread": raw.get("external_thread_id") or raw.get("thread_id"),
                            "why": str(ex.detail)})
    return {"ok": True, "stored": len(stored), "skipped": skipped,
            "note": "idempotent: re-running this batch updates the same rows"}

@router.get("/comments/history")
def comments_history(state: str = "all", platform: str = "", limit: int = 100,
                     x_requested_with: str = Header(""), session=Depends(READ)):
    """The record: replies that went out, and threads deliberately left alone with their reason."""
    _guard(x_requested_with)
    if state not in ("all", "replied", "skipped"):
        raise HTTPException(400, "bad state")
    if not cols("comment_outcomes"):
        return {"items": [], "state": state, "count": 0,
                "note": "comment_outcomes table not created yet; post one outcome first"}
    limit = max(1, min(int(limit), 200))
    plat = (platform or "").strip().lower()
    where, args = [], []
    if state != "all":
        where.append("o.state = %s")
        args.append(state)
    if plat:
        where.append("lower(o.platform) = %s")
        args.append(plat)
    has_comments = cols("comments")
    join = "left join public.comments c on c.external_id = o.thread_id" if has_comments else ""
    cols_sql = ("c.author, c.body" if has_comments else "null as author, null as body")
    sql = ("select o.id, o.platform, o.thread_id, o.state, o.reply_text, o.replied_at, o.reason, o.actor, "
           "o.created_at, o.updated_at, %s from public.comment_outcomes o %s %s "
           "order by coalesce(o.replied_at, o.updated_at) desc limit %%s" % (cols_sql, join,
           ("where " + " and ".join(where)) if where else ""))
    args.append(limit)
    try:
        rows = _q(sql, tuple(args))
    except Exception as ex:
        raise HTTPException(502, redact(str(ex), 200))
    items = []
    for r in rows:
        items.append({"id": r["id"], "platform": r.get("platform"), "thread_id": r.get("thread_id"),
                      "state": r.get("state"), "author": redact(r.get("author") or "", 120) or None,
                      "text": redact(r.get("body") or "", 600) or None,
                      "reply_text": redact(r.get("reply_text") or "", 1000) or None,
                      "reason": redact(r.get("reason") or "", 200) or None,
                      "actor": r.get("actor"),
                      "replied_at": str(r["replied_at"]) if r.get("replied_at") else None,
                      "updated_at": str(r["updated_at"]) if r.get("updated_at") else None})
    return {"items": items, "state": state, "count": len(items),
            "note": "سجل مش طابور: الرد اللي خرج فعلًا، والقرار المتعمد بترك البند وسببه"}

# ------------------------------------------------------- payouts fields
# Only URLs verified by opening the page. Others stay None until verified.
PAYMENT_URLS = {"youtube": "https://support.google.com/adsense/answer/12496700?hl=en"}

def _acct_labels():
    out = {}
    t = "account_connections"
    if not cols(t):
        return out
    pc = first(t, ("provider", "provider_code", "platform"))
    nc = first(t, ("account_name", "name", "display_name"))
    if not pc or not nc:
        return out
    try:
        for r in _q("select %s p, %s n from public.%s order by 1" % (pc, nc, t)):
            out.setdefault(str(r["p"]).lower(), str(r["n"]))
    except Exception:
        pass
    return out

def _last_payouts():
    out = {}
    if cols("earnings_entries") and "source" in cols("earnings_entries"):
        try:
            for r in _q("select platform_code p, max(period_end) d from public.earnings_entries "
                        "where not voided and source ilike 'payout%' group by 1"):
                out[str(r["p"])] = r["d"].isoformat() if r["d"] else None
        except Exception:
            pass
    return out

def enrich_payouts(rows):
    labels, last = _acct_labels(), _last_payouts()
    for r in rows:
        p = r.get("platform")
        earned = any(v > 0 for v in (r.get("totals") or {}).values())
        r["account_label"] = labels.get(p)
        r["status"] = "active" if earned else "not_eligible"   # pending_review needs real application data, none exists yet
        r["last_payout_at"] = last.get(p)
        r["payments_url"] = PAYMENT_URLS.get(p)
    return rows
