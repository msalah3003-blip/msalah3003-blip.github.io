#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pages_map.py - which feed stories already have a page on the site, written to data/trends/pages.json.

Why this file exists at all. `page_exists` is computed by trends-publish.py while it builds the feed,
and for two days it reported zero: by_url needs the same canonical article URL, but one story is
carried by many outlets, so the same story never meets itself; by_title needs the same normalised
title, and the site rewrites the headline; and the instance route read inst["url"], a field the engine
never writes. Measured on 26 Dec against 43 rows and 61 records: four rows were the same story as a
live page and all four came back as candidates.

The fix was added to trends-publish.py and deleted twice by commits from a working copy that predated
it. This script is the version that does not live in that file, so it cannot be deleted by accident:
it reads the published feed and the site as they are, and writes one additive file nobody else writes.

It is a map, not a source of truth. Once trends-publish.py computes page_exists itself, this file is
redundant - it is kept until then so the number stops being wrong in the meantime, and its `note`
field says so for whoever reads it next.

Usage: python3 empire-app/tools/pages_map.py [--root .] [--out data/trends/pages.json]
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

STOP = set("""من في على إلى عن مع بعد قبل بين عند لدى هذا هذه ذلك تلك التي الذي الذين ما لا لم لن
هل قد كان كانت يكون أن إن أو ثم كما كل بعض غير حيث هو هي هم بل لكن حتى منذ خلال ضد نحو دون سوى
إلا أي كيف متى أين هناك هنا اليوم أمس غدا الآن مليون مليار ألف دولار جنيه""".split())

PREFIXES = ("وال", "بال", "كال", "فال", "ال")


def canon_url(u):
    u = str(u or "").strip()
    u = re.sub(r"^https?://", "", u, flags=re.I)
    u = re.sub(r"^www\.", "", u, flags=re.I)
    return u.split("#")[0].split("?")[0].rstrip("/").lower()


def norm_title(s):
    t = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", str(s or ""))
    t = re.sub(r"[^\w\u0600-\u06FF]+", " ", t)
    return " ".join(t.split()).lower()


def story_tokens(s):
    out = set()
    for t in norm_title(s).split():
        if len(t) < 3 or t in STOP:
            continue
        for pre in PREFIXES:
            if t.startswith(pre) and len(t) - len(pre) >= 3:
                t = t[len(pre):]
                break
        if len(t) >= 3 and t not in STOP:
            out.add(t)
    return out


def story_page(toks, by_tokens, df):
    """The record this headline is the same story as, when one record clearly wins."""
    if not toks:
        return None
    scored = sorted(((sum(1.0 / df[t] for t in toks & rec), len(toks & rec), slug)
                     for rec, slug in by_tokens), reverse=True)
    if not scored:
        return None
    evidence, shared, slug = scored[0]
    second = scored[1][0] if len(scored) > 1 else 0.0
    if shared < 2 or evidence < 2.5 or evidence <= second:
        return None
    return slug


def site_index(root):
    site = os.path.join(root, "ala-ras-kol-daqiqa")
    edir = os.path.join(root, "ala-ras-build", "editorial")
    have = set()
    if os.path.isdir(site):
        for n in os.listdir(site):
            if os.path.isfile(os.path.join(site, n, "index.html")):
                have.add(n)
    by_url, by_title, by_tokens = {}, {}, []
    names = []
    if os.path.isdir(edir):
        names = sorted(f for f in os.listdir(edir) if f.endswith(".json") and not f.startswith("_"))
    for fn in names:
        slug = fn[:-5]
        if slug not in have:
            continue
        try:
            rec = json.load(open(os.path.join(edir, fn), encoding="utf-8"))
        except Exception:
            continue
        for lang in (rec.get("langs") or {}).values():
            for s in ((lang or {}).get("sources") or []):
                u = canon_url((s or {}).get("url"))
                if u:
                    by_url.setdefault(u, slug)
            u = canon_url(((lang or {}).get("quote") or {}).get("url"))
            if u:
                by_url.setdefault(u, slug)
        titles = (rec.get("title"), ((rec.get("langs") or {}).get("ar") or {}).get("title"))
        for t in titles:
            k = norm_title(t)
            if k:
                by_title.setdefault(k, slug)
        toks = set()
        for t in titles:
            toks |= story_tokens(t)
        if toks:
            by_tokens.append((toks, slug))
    df = {}
    for toks, _ in by_tokens:
        for t in toks:
            df[t] = df.get(t, 0) + 1
    return have, by_url, by_title, by_tokens, df


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--out", default="data/trends/pages.json")
    a = ap.parse_args(argv)
    feed_path = os.path.join(a.root, "data", "trends", "latest.json")
    try:
        feed = json.load(open(feed_path, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print("pages_map: cannot read %s (%s) - nothing written" % (feed_path, e))
        return 1
    items = feed.get("items") or []
    if not items:
        print("pages_map: the feed has no items, so there is nothing to map - refusing to write a "
              "file that would say every story has no page")
        return 1
    have, by_url, by_title, by_tokens, df = site_index(a.root)
    topics = {}
    found = []
    for it in items:
        page = by_url.get(canon_url(it.get("source_url"))) if it.get("source_url") else None
        how = "url"
        if not page:
            for inst in it.get("story_instances") or []:
                if isinstance(inst, dict):
                    u = canon_url(inst.get("url") or inst.get("source_url"))
                    page = by_url.get(u) if u else None
                    if page:
                        how = "instance_url"
                        break
                    page = story_page(story_tokens(inst.get("title_ar") or inst.get("title")),
                                      by_tokens, df)
                    if page:
                        how = "instance_title"
                        break
                else:
                    page = by_url.get(canon_url(inst))
                    if page:
                        how = "instance_url"
                        break
        if not page:
            page = by_title.get(norm_title(it.get("title_ar") or it.get("title")))
            if page:
                how = "title"
        if not page:
            page = story_page(story_tokens(it.get("title_ar") or it.get("title")), by_tokens, df)
            if page:
                how = "story_tokens"
        key = it.get("topic_id") or canon_url(it.get("source_url")) or it.get("slug")
        if not key:
            continue
        topics[key] = {"page_exists": bool(page),
                       "page_slug": page,
                       "page_url": ("https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/%s/" % page)
                       if page else None,
                       "matched_by": how if page else None}
        if page:
            found.append((page, how, (it.get("title_ar") or it.get("title") or "")[:80]))
    out = {
        "note": ("Computed by .github/workflows/trends-pages.yml from data/trends/latest.json and the "
                 "site itself (ala-ras-kol-daqiqa pages + ala-ras-build/editorial records). Additive "
                 "and read-only for everyone else: no other file is written. It is REDUNDANT once "
                 "trends-publish.py computes page_exists itself - at that point this file can be "
                 "deleted, and it is not the source of truth for publishing, only a corrected view."),
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "feed_generated_at": feed.get("generated_at"),
        "items": len(items),
        "site_pages": len(have),
        "records": len(by_tokens),
        "on_site": len(found),
        "candidates": len(items) - len(found),
        "topics": topics,
    }
    os.makedirs(os.path.dirname(os.path.join(a.root, a.out)) or ".", exist_ok=True)
    with open(os.path.join(a.root, a.out), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("pages_map: %d of %d feed rows have a page (site_pages=%d, records=%d)"
          % (out["on_site"], out["items"], out["site_pages"], out["records"]))
    for slug, how, title in found:
        print("  [%s] %-45s %s" % (how, slug, title))
    return 0


if __name__ == "__main__":
    sys.exit(main())
