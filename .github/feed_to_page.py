#!/usr/bin/env python3
"""feed -> page: pick the trend items that are ready to become pages.

The feed produces ~47 items every 25 minutes and only one of them has a page.
This is the selection half of the conversion: it decides, from the feed alone,
which items earn a page, and it carries `topic_id` so the time from "story seen"
to "page live" is measured from the first moment instead of guessed.

It writes a work list; it does not write pages. A page still needs a body of at
least DEPTH_FLOOR characters, a verbatim quote with lead and meaning, two
independent publisher domains and a licensed image, so the writing step is a
separate, gated job.

Run:  python3 .github/feed_to_page.py [--limit N] [--out FILE]
"""
import argparse
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FEED = os.path.join(ROOT, "data", "trends", "latest.json")

# The feed carries its own field vocabulary; the site publishes eight English keys.
FIELD_MAP = {
    "ai": "tech", "tech": "tech", "cars": "tech",
    "money": "money", "business": "money",
    "space": "science", "nature": "science", "weather": "science", "health": "egypt",
    "world": "world", "egypt": "egypt", "sport": "sport",
    "culture": "culture", "travel": "culture", "faith": "faith",
}
SITE_FIELDS = {"world", "egypt", "tech", "sport", "money", "science", "culture", "faith"}

# Crime blotter: a report of an arrest answers no question a reader has, so it earns no page.
# main 2026-12-25: «الخبر اللي مش بيجاوب سؤال، مش بيجيب زائر»
SKIP_TITLE_MARKERS = ("ضبط ", "ضبط مندوب", "إتاوة")


def pick(items, limit=None):
    """An item earns a page when the feed says it is ready and nothing blocks it."""
    out = []
    for it in items:
        if it.get("why_not") != "ready":
            continue
        if it.get("page_exists"):
            continue
        if (it.get("outlet_count") or 0) < 2:
            continue
        if it.get("freshness") not in (None, "new"):
            continue
        field = FIELD_MAP.get(it.get("field") or "")
        if field not in SITE_FIELDS:
            continue
        if not it.get("topic_id"):
            continue
        title = it.get("title_ar") or it.get("title") or ""
        if any(mark in title for mark in SKIP_TITLE_MARKERS):
            continue
        out.append({
            "topic_id": it["topic_id"],
            "slug": it.get("slug"),
            "title_ar": it.get("title_ar") or it.get("title"),
            "field_feed": it.get("field"),
            "field": field,
            "angle_ar": it.get("angle_ar"),
            "outlets": it.get("outlets") or [],
            "outlet_count": it.get("outlet_count"),
            "source_url": it.get("source_url"),
            "published_at": it.get("published_at"),
            "first_published": it.get("first_published"),
            "freshness": it.get("freshness"),
            "candidate_rank": it.get("candidate_rank"),
            "score": it.get("score"),
        })
    out.sort(key=lambda x: (x.get("candidate_rank") is None, x.get("candidate_rank") or 999))
    return out[:limit] if limit else out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    with open(FEED, encoding="utf-8") as f:
        feed = json.load(f)
    items = feed.get("items") or []
    picked = pick(items, args.limit or None)

    dropped = {}
    for it in items:
        key = it.get("why_not") or "?"
        dropped[key] = dropped.get(key, 0) + 1

    print("feed %s · %d items · %d ready to convert" % (feed.get("generated_at"), len(items), len(picked)))
    print("why_not across the feed: %s" % json.dumps(dropped, ensure_ascii=False))
    for p in picked:
        print("  r%-4s %-8s->%-8s out=%-2d %s" % (
            p.get("candidate_rank"), p["field_feed"], p["field"], p["outlet_count"],
            (p["title_ar"] or "")[:60]))

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump({"generated_at": feed.get("generated_at"), "items": picked},
                      f, ensure_ascii=False, indent=1)
        print("wrote %s" % args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
