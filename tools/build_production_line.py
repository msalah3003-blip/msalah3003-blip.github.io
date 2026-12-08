#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Publish the publishing line's own numbers to data/production-line.json.

One owner per file: empire-app/status/stages.json belongs to the app line's builder
and this line never writes it. This script writes only our own file, which the app
line reads.

Usage: python3 tools/build_production_line.py
Reads:  data/posts/today.json (articles published today, written by build_today_posts.py)
        https://msalah3003-blip.github.io/data/trends/latest.json (candidate queue)
Writes: data/production-line.json
"""
import json, os, sys, datetime, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "data", "production-line.json")
TODAY = os.path.join(ROOT, "data", "posts", "today.json")
TRENDS = "https://msalah3003-blip.github.io/data/trends/latest.json"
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


def read_queue():
    try:
        req = urllib.request.Request(TRENDS + "?cb=%d" % int(datetime.datetime.now().timestamp()), headers=UA)
        with urllib.request.urlopen(req, timeout=25) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
        items = d.get("handoff", {}).get("publishing_line", [])
        return len(items), d.get("generated_at"), None
    except Exception as e:
        return None, None, str(e)


def main():
    today_doc, posts = read_today()
    queue_n, trends_at, trends_err = read_queue()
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
            "source": TRENDS,
            "source_generated_at": trends_at,
            "error": trends_err,
        },
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    print("wrote %s: %d articles today, %s candidates" % (OUT, len(posts), queue_n))


if __name__ == "__main__":
    main()
