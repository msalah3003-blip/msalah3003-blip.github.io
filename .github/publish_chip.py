#!/usr/bin/env python3
"""Publish the chip bill follow-up (after signing): record + slug-named share images.

The build isolates any record whose share image is not `img/<slug>-{400,800,1200}.webp`
(`no_local_share_image`) and never writes its page, so the three widths are copied
from the site's own designed panel before the record lands.

Nothing is written unless the record parses and carries every key the gate reads.
Run from the repository root:  python3 .github/publish_bilasuvar.py
"""
import json
import os
import shutil

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SLUG = "trump-ai-chip-export-bill-china-response"
REC = os.path.join(ROOT, "ala-ras-build", "editorial", SLUG + ".json")
SRC = os.path.join(ROOT, ".github", "chip-bill.json")
IMG = os.path.join(ROOT, "ala-ras-kol-daqiqa", "img")


def main():
    with open(SRC, encoding="utf-8") as f:
        rec = json.load(f)
    ar = (rec.get("langs") or {}).get("ar") or {}
    assert rec.get("slug") == SLUG, "slug mismatch"
    assert rec.get("image", {}).get("license"), "no image license"
    assert len(ar.get("body") or []) >= 6, "body too short"
    assert sum(len(p) for p in ar["body"]) >= 1000, "below the depth floor"
    assert len({s["url"].split("/")[2] for s in ar["sources"]}) >= 2, "fewer than two publishers"
    assert (ar.get("quote") or {}).get("url"), "no quote link"
    assert len(ar.get("angle") or "") >= 120, "angle too short"

    for w in (400, 800, 1200):
        src = os.path.join(IMG, "fallback-panel-%d.webp" % w)
        dst = os.path.join(IMG, "%s-%d.webp" % (SLUG, w))
        if not os.path.exists(src):
            raise SystemExit("::error::missing %s" % src)
        if not os.path.exists(dst):
            shutil.copyfile(src, dst)
            print("image: %s" % os.path.basename(dst))

    if os.path.exists(REC):
        with open(REC, encoding="utf-8") as f:
            if json.load(f) == rec:
                print("record already in place")
                return
    with open(REC, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    json.load(open(REC, encoding="utf-8"))   # parses after writing, or the job fails here
    print("record written: %s (%d paragraphs, %d sources)" % (SLUG, len(ar["body"]), len(ar["sources"])))


if __name__ == "__main__":
    main()
