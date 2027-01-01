#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Publish the publishing line's own numbers to data/production-line.json.

One owner per file: empire-app/status/stages.json belongs to the app line's builder
and this line never writes it. This script writes only our own file, which the app
line reads.

Usage: python3 tools/build_production_line.py
Reads:  data/posts/today.json (articles published today, written by build_today_posts.py)
        https://msalah3003-blip.github.io/data/trends/latest-full.json (candidate queue)
        https://msalah3003-blip.github.io/data/trends/latest.json (fallback, thin feed)
Writes: data/production-line.json
"""
import json, os, sys, datetime, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "data", "production-line.json")
TODAY = os.path.join(ROOT, "data", "posts", "today.json")
TRENDS_FULL = "https://msalah3003-blip.github.io/data/trends/latest-full.json"
TRENDS_THIN = "https://msalah3003-blip.github.io/data/trends/latest.json"
FLOOR_PER_FIRE = 2
UA = {"User-Agent": "Mozilla/5.0 (compatible; publishing-line/1.0)"}


def iso_now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_today():
    try:
        with open(TODAY, encoding="utf-8") as f:
            d = json.load(f)
        posts = d.get("posts", [])
        return d, posts
    except Exception as e:
        return {}, []


def _fetch(url):
    req = urllib.request.Request(url + "?cb=%d" % int(datetime.datetime.now().timestamp()), headers=UA)
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def read_queue():
    """The queue is handoff.publishing_line of the engine payload, not of the thin feed.

    2026-12-25: latest.json was cut down to a thin feed (a90b2eb6) and keeps only
    handoff.new_sites_line. This reader was still pointed at it, so every fire read
    zero candidates while 15 rows sat in latest-full.json. The consumer follows the
    payload now: latest-full.json first, latest.json only as a fallback when the full
    file is missing or late.
    """
    notes = []
    for url in (TRENDS_FULL, TRENDS_THIN):
        name = url.rsplit("/", 1)[-1]
        try:
            d = _fetch(url)
        except Exception as e:  # noqa: BLE001
            notes.append("%s: %s" % (name, e))
            continue
        handoff = d.get("handoff") or {}
        if "publishing_line" not in handoff:
            notes.append("%s: no handoff.publishing_line" % name)
            continue
        items = handoff.get("publishing_line") or []
        return len(items), d.get("generated_at"), url, ("; ".join(notes) or None)
    return None, None, None, "; ".join(notes) or "no trend feed could be read"


def queue_error(queue_n, published, fetch_err, src, src_at):
    """A queue that reads zero while the floor is unmet is a failure, not a quiet day.

    2026-12-25: candidate_topics fell 15 -> 0 in one fire because the feed had been
    thinned, the error field stayed null, and nothing anywhere said so. An empty queue
    below the floor now names itself here instead of passing as healthy.
    """
    if queue_n and queue_n > 0:
        return None
    if published >= FLOOR_PER_FIRE:
        return None
    if queue_n == 0:
        why = "candidate_topics=0 from %s (feed generated_at %s)" % (src or "no feed", src_at)
    else:
        why = "the trend feed could not be read (%s)" % (fetch_err or "no reason recorded")
    return "floor not met: %d published today, %d needed; %s" % (published, FLOOR_PER_FIRE, why)


def main():
    today_doc, posts = read_today()
    queue_n, trends_at, trends_src, fetch_note = read_queue()
    by_blog = {}
    for p in posts:
        b = p.get("blog") or p.get("blog_name") or "unknown"
        by_blog[b] = by_blog.get(b, 0) + 1
    doc = {
        "schema": "production-line/1",
        "generated_by": "tools/build_production_line.py (publishing line)",
        "generated_at": iso_now(),
        "owner": "publishing line",
        "floor": {
            "articles_per_fire": FLOOR_PER_FIRE,
            "rule": "two articles live every fire, round the clock; bodies written but nothing published does not count",
        },
        "articles": {
            "published_today": len(posts),
            "by_blog": by_blog,
            "items": [
                {
                    "title": p.get("title"),
                    "url": p.get("url"),
                    "blog": p.get("blog") or p.get("blog_name"),
                    "published_at": p.get("published_at") or p.get("date"),
                }
                for p in posts
            ],
            "source": "data/posts/today.json",
            "source_generated_at": today_doc.get("generated_at"),
        },
        "queue": {
            "candidate_topics": queue_n,
            "source": trends_src or TRENDS_FULL,
            "source_generated_at": trends_at,
            "error": queue_error(queue_n, len(posts), fetch_note, trends_src, trends_at),
            "note": fetch_note,
            "floor_met": len(posts) >= FLOOR_PER_FIRE,
        },
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    print("wrote %s: %d articles today, %s candidates from %s" % (OUT, len(posts), queue_n, trends_src))


if __name__ == "__main__":
    main()
