#!/usr/bin/env python3
"""The homepage was regenerated 8 times in half an hour and one of those runs
published an index.html built from a tree that did not yet contain a record
committed seconds earlier: the article stayed 200, but it vanished from the
homepage and from the section page.

This guard runs on every push that touches `ala-ras-kol-daqiqa/index.html`. It
reads the newest editorial records and checks each one is linked from the
homepage. If one is missing it fails loudly, and the workflow re-dispatches the
build so the page is regenerated from the current `origin/main` instead of
waiting for someone to notice.

Run from the repository root:  python3 .github/index_guard.py
Exit 1 (with ::error) when a recent record is missing from the homepage.
"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ED = os.path.join(ROOT, "ala-ras-build", "editorial")
INDEX = os.path.join(ROOT, "ala-ras-kol-daqiqa", "index.html")
REJECTED = os.path.join(ROOT, "ala-ras-build", "data", "rejected.json")
N = 5


def rejected_slugs():
    """Records the pipeline dropped at the gate, with the reason written down.

    29 Dec (#1652): two published records (fake-citations-27-papers,
    dripwriter-fake-edit-history) were dropped as body_source_unreachable:body_partial,
    their pages 404, and the guard kept failing on them and dispatching rebuilds that
    could not bring them back. A record that is logged as dropped is not a homepage gap.
    """
    try:
        with open(REJECTED, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return set()
    rows = data.get("rows") if isinstance(data, dict) else data
    return {r.get("slug") for r in (rows or []) if isinstance(r, dict) and r.get("slug")}


def main():
    recs = []
    for name in os.listdir(ED):
        if not name.endswith(".json"):
            continue
        path = os.path.join(ED, name)
        try:
            with open(path, encoding="utf-8") as f:
                rec = json.load(f)
        except (OSError, ValueError):
            continue
        # one file in editorial/ holds a list of records, not a single object
        items = rec if isinstance(rec, list) else [rec]
        for item in items:
            if not isinstance(item, dict):
                continue
            if not (item.get("langs") or {}).get("ar"):
                continue
            recs.append((item.get("published_at") or "", item.get("slug") or name[:-5]))
    recs.sort(reverse=True)
    newest = recs[:N]

    with open(INDEX, encoding="utf-8") as f:
        html = f.read()

    rejected = rejected_slugs()
    missing = [slug for _, slug in newest if slug and slug not in html and slug not in rejected]
    logged = [slug for _, slug in newest if slug and slug not in html and slug in rejected]
    print("newest %d records: %s" % (len(newest), ", ".join(s for _, s in newest)))
    if logged:
        print("dropped at the gate, logged in rejected.json (not a homepage gap): %s" % ", ".join(logged))
    if missing:
        for slug in missing:
            print("::error::سجل منشور ومش ظاهر على الرئيسية: %s" % slug)
        sys.exit(1)
    print("all of them are linked from index.html")


if __name__ == "__main__":
    main()
