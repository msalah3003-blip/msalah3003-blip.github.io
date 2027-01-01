#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""How much the estate actually published in the last day and week.

Reads the public feeds only: the newest 50 posts of each Blogger blog and the
newest uploads of each YouTube channel. A number here can fall as well as rise,
which is what makes it a measurement rather than a status line.
"""

import json
import pathlib
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HERE = pathlib.Path(__file__).resolve().parent
UA = "gapscan/1 (+https://msalah3003-blip.github.io)"


def _get(url, timeout=25):
    try:
        with urlopen(Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
            return r.getcode(), r.read().decode("utf-8", "replace")
    except HTTPError as e:
        return e.code, ""
    except Exception:
        return 0, ""


def _stamp(value):
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(timezone.utc)
    except Exception:
        return None


def _slugs():
    try:
        return json.loads((HERE / "blogs.json").read_text(encoding="utf-8")).get("blogs") or []
    except Exception:
        return []


def _blog(slug, day, week):
    code, text = _get("https://%s.blogspot.com/feeds/posts/default?alt=json&max-results=50" % slug)
    if code != 200:
        return {"name": slug, "read": False, "d24": None, "d7": None, "last": None}
    # Count entries, never the feed's own published stamp: the feed carries one
    # too, and counting it adds a phantom post to every blog that published.
    stamps = []
    try:
        feed = json.loads(text).get("feed", {})
        for entry in feed.get("entry") or []:
            t = _stamp(((entry.get("published") or {}).get("$t")))
            if t:
                stamps.append(t)
    except Exception:
        stamps = []
    updated = None
    try:
        updated = _stamp(((json.loads(text).get("feed") or {}).get("updated") or {}).get("$t"))
    except Exception:
        updated = None
    days = {t.date() for t in stamps if t >= week}
    return {"name": slug, "read": True,
            "d24": sum(1 for t in stamps if t >= day),
            "d7": sum(1 for t in stamps if t >= week),
            "days7": len(days),
            "feed_updated": updated.strftime("%Y-%m-%dT%H:%M:%SZ") if updated else None,
            "last": max(stamps).strftime("%Y-%m-%dT%H:%M:%SZ") if stamps else None}


def _channel(row, day, week):
    code, text = _get("https://www.youtube.com/feeds/videos.xml?channel_id=" + row["id"])
    if code != 200:
        return None
    # Per <entry> only: the feed has its own <published> that is not an upload.
    stamps = []
    for block in re.findall(r"<entry>(.*?)</entry>", text, re.S):
        m = re.search(r"<published>([^<]+)</published>", block)
        t = _stamp(m.group(1)) if m else None
        if t:
            stamps.append(t)
    return {"name": row["name"], "d24": sum(1 for t in stamps if t >= day),
            "d7": sum(1 for t in stamps if t >= week)}


def _signals(blogs):
    """What an outside reader can actually see about a quiet blog, and what it cannot.

    A feed whose update stamp runs ahead of its newest post is a lead that
    something touched the blog. It is not a cause: only the publishing line's own
    log can say whether anything was attempted.
    """
    out = []
    now = datetime.now(timezone.utc)
    for b in blogs:
        if not (b.get("read") and b.get("last")):
            continue
        last = _stamp(b["last"])
        if not last or (now - last) < timedelta(hours=24):
            continue
        upd = _stamp(b.get("feed_updated")) if b.get("feed_updated") else None
        out.append({
            "blog": b["name"],
            "last_post": b["last"],
            "quiet_hours": round((now - last).total_seconds() / 3600.0, 1),
            "feed_updated": b.get("feed_updated"),
            "stamp_ahead_hours": round((upd - last).total_seconds() / 3600.0, 1) if upd else None,
            "stamp_usable": bool(upd) and abs((now - upd).total_seconds()) > 300,
            "reading": "lead",
            "cause": "unknown — مقاسة من برّه بس؛ السبب محتاج لوج خط النشر",
        })
    return out


def _floors(blogs):
    """Blogs that must publish at least N posts on each of the next D days."""
    try:
        cfg = json.loads((HERE / "floors.json").read_text(encoding="utf-8")).get("floors") or {}
    except Exception:
        return []
    seen = {b["name"]: b for b in blogs}
    out = []
    for name, rule in cfg.items():
        row = seen.get(name) or {}
        days = row.get("days7") or 0
        need = int(rule.get("days_required") or 7)
        out.append({"blog": name, "min_per_day": int(rule.get("min_per_day") or 1),
                    "days_with_posts_7d": days, "days_required": need,
                    "status": "met" if days >= need else "short %d of %d" % (days, need),
                    "last_post": row.get("last")})
    return out


def production_velocity(channels):
    """channels: [{'id','name'}...] from the published channel stats."""
    now = datetime.now(timezone.utc)
    day, week = now - timedelta(hours=24), now - timedelta(days=7)

    blogs = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for row in pool.map(lambda s: _blog(s, day, week), _slugs()):
            blogs.append(row)

    chans = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for row in pool.map(lambda c: _channel(c, day, week),
                            [c for c in (channels or []) if str(c.get("id", "")).startswith("UC")]):
            if row:
                chans.append(row)

    quiet_blogs = [b["name"] for b in blogs
                   if b["read"] and b["last"] and _stamp(b["last"]) and _stamp(b["last"]) < day]
    return {
        "measured_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "articles_24h": sum(b["d24"] or 0 for b in blogs),
        "articles_7d": sum(b["d7"] or 0 for b in blogs),
        "videos_24h": sum(c["d24"] for c in chans),
        "videos_7d": sum(c["d7"] for c in chans),
        "blogs_read": sum(1 for b in blogs if b["read"]),
        "blogs_total": len(blogs),
        "channels_read": len(chans),
        "blogs_quiet_24h": quiet_blogs,
        "channels_quiet_24h": [c["name"] for c in chans if c["d24"] == 0],
        "by_blog": sorted(blogs, key=lambda b: -(b["d24"] or 0)),
        "floors": _floors(blogs),
        "quiet_signals": _signals(blogs),
        "by_channel": sorted(chans, key=lambda c: -c["d24"]),
        "how_ar": "من الفيدات العامة نفسها: أحدث 50 مقال لكل مدونة وأحدث 15 رفع لكل قناة. الرقم ده ينفع ينزل زي ما يطلع.",
    }
