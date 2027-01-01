#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""caption_audit.py — does every caption describe its own photograph?

The bug: captions were built from the story's label («صورة توضيحية لمدارس مصر»), not from the
picture's subject. This walks every record, reads the Commons file page the image actually came
from, and classifies the caption:

    ok         caption is built from the image's own title/credit
    label      caption was built from the story label, not the picture  -> must be rewritten
    mismatch   the image does not carry any of the story's core subject terms
    no-source  the record carries no Commons source page to check against

    python3 tools/caption_audit.py --source local [--fix]
    python3 tools/caption_audit.py --source repo  [--fix]
"""
import argparse
import glob
import json
import os
import re
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import images as desk  # noqa: E402

REPO_RAW = "https://raw.githubusercontent.com/msalah3003-blip/msalah3003-blip.github.io/main/ala-ras-build/editorial/"
UA = {"User-Agent": desk.UA}
CACHE = "/tmp/caption-audit-cache"


def commons_meta(page_url):
    """(title, description, artist, licence, date) for a Commons file page."""
    os.makedirs(CACHE, exist_ok=True)
    key = os.path.join(CACHE, re.sub(r"\W+", "_", page_url)[-120:] + ".json")
    if os.path.exists(key):
        return json.load(open(key, encoding="utf-8"))
    name = urllib.parse.unquote(page_url.rsplit("/", 1)[-1]).replace("_", " ")
    q = {"action": "query", "titles": name, "prop": "imageinfo|categories",
         "iiprop": "extmetadata", "cllimit": 30, "format": "json"}
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(q)
    out = {"title": name, "description": "", "artist": "", "license": "", "date": "", "categories": []}
    try:
        d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))
        for p in (d.get("query", {}).get("pages") or {}).values():
            out["title"] = p.get("title") or name
            md = ((p.get("imageinfo") or [{}])[0].get("extmetadata") or {})
            out["description"] = desk.clean(md.get("ImageDescription", {}).get("value", ""))
            out["artist"] = desk.clean(md.get("Artist", {}).get("value", ""))
            out["license"] = desk.clean(md.get("LicenseShortName", {}).get("value", ""))
            out["date"] = desk.clean(md.get("DateTimeOriginal", {}).get("value", ""))
            out["categories"] = [c.get("title", "") for c in (p.get("categories") or [])]
    except Exception as e:  # noqa: BLE001
        out["error"] = str(e)[:60]
    json.dump(out, open(key, "w", encoding="utf-8"), ensure_ascii=False)
    return out


def records(source):
    if source == "local":
        for p in sorted(glob.glob(os.path.join(ROOT, "src", "editorial", "*.json"))):
            yield p, json.load(open(p, encoding="utf-8"))
    else:
        import urllib.request as u
        listing = "https://api.github.com/repos/msalah3003-blip/msalah3003-blip.github.io/contents/ala-ras-build/editorial"
        names = [x["name"] for x in json.load(u.urlopen(urllib.request.Request(listing, headers=UA), timeout=30))]
        for n in sorted(names):
            try:
                rec = json.load(u.urlopen(urllib.request.Request(REPO_RAW + n, headers=UA), timeout=30))
            except Exception:  # noqa: BLE001
                continue
            yield n, rec


def classify(rec):
    img = rec.get("image") or {}
    cap = (img.get("credit") or "").strip()
    page = (img.get("source_page") or "").strip()
    must = [m.lower() for m in (rec.get("img_subject_must") or [])]
    if not page:
        return "no-source", cap, "", ""
    meta = commons_meta(page)
    blob = (meta.get("title", "") + " " + meta.get("description", "")).lower()
    if cap.startswith("صورة توضيحية") or "صورة توضيحية لـ" in cap:
        verdict = "label"
    elif not cap:
        verdict = "no-caption"
    elif must and not any(m in blob for m in must):
        verdict = "mismatch"
    else:
        verdict = "ok"
    return verdict, cap, meta.get("title", ""), meta.get("description", "")


def caption_for(meta):
    cand = {"title": meta.get("title", ""), "artist": meta.get("artist", ""),
            "license": meta.get("license", ""), "date": meta.get("date", ""), "categories": []}
    cap, alt = desk.caption_from(cand)
    return cap, alt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="local", choices=("local", "repo"))
    ap.add_argument("--fix", action="store_true")
    args = ap.parse_args()
    rows = []
    for path, rec in records(args.source):
        verdict, cap, title, desc = classify(rec)
        rows.append((rec.get("slug"), verdict, cap, title))
        if args.fix and args.source == "local" and verdict in ("label", "mismatch", "no-caption"):
            page = (rec.get("image") or {}).get("source_page") or ""
            if page:
                meta = commons_meta(page)
                new_cap, new_alt = caption_for(meta)
                if new_cap:
                    rec["image"]["credit"] = new_cap
                    rec["image"]["alt"] = new_alt or rec["image"].get("alt", "")
                    json.dump(rec, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                    print("  fixed %-46s -> %s" % (rec.get("slug"), new_cap[:70]))
    print()
    for slug, verdict, cap, title in rows:
        print("%-11s %-46s %s" % (verdict, slug[:46], (title or cap)[:64]))
    counts = {}
    for _, v, _, _ in rows:
        counts[v] = counts.get(v, 0) + 1
    print("\n" + " · ".join("%s=%d" % kv for kv in sorted(counts.items())) + "  (n=%d)" % len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
