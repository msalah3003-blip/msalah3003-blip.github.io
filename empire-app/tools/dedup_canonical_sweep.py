#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Apply the generator's own canonical rule to pages that were built before it existed.

2027-01-02 16:42 (main): the rule «canonical points at another page -> noindex,follow» has been in
trends-pages.py since 2026-12-31, but it only runs on the rows a build touches. Four pages on the
tree were built before it and still answer index,follow while their canonical points elsewhere:

  trends/aswan-water-collectors-jobs-jan-2027              -> self          (the original)
  trends/trend-aswan-water-collectors-jobs-jan-2027        -> aswan-...     (duplicate, indexable)
  trends/minya-children-heart-committee-returns-weekly     -> minya-...-87-health-units
  trends/trend-minya-children-heart-committee-returns-weekly -> minya-...-87-health-units
  trends/عودة-لجنة-فحص-قلب-الأطفال-بالمنيا-...            -> minya-...-87-health-units

The original is the page whose canonical is itself; everything that points at it is a duplicate.
Nothing is deleted and no sitemap is written: a page stays at 200, only its robots line changes, and
running this twice changes nothing the second time.

Usage: python3 empire-app/tools/dedup_canonical_sweep.py [--dry] [--site ala-ras-kol-daqiqa]
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CANON = re.compile(r'(?is)<link rel="canonical" href="([^"]*)"')
ROBOTS = re.compile(r'(?is)<meta name="robots" content="([^"]*)"\s*/?>')
NOINDEX = ('<meta name="robots" content="noindex,follow,max-image-preview:large,max-snippet:-1,'
           'max-video-preview:-1">')  # whole tag: ROBOTS captures the closing `>`


def pages(site):
    base = os.path.join(ROOT, site, "trends")
    for name in sorted(os.listdir(base)):
        f = os.path.join(base, name, "index.html")
        if os.path.isfile(f):
            yield name, f


def sweep(site, dry=False):
    changed, already, clean = [], [], []
    for name, path in pages(site):
        html = open(path, encoding="utf-8", errors="replace").read()
        canon = CANON.search(html)
        robots = ROBOTS.search(html)
        if not canon or not robots:
            continue
        self_url = "https://msalah3003-blip.github.io/%s/trends/%s/" % (site, name)
        if canon.group(1).rstrip("/") == self_url.rstrip("/"):
            clean.append(name)
            continue
        if "noindex" in robots.group(1):
            already.append(name)
            continue
        if not dry:
            html = html.replace(robots.group(0), NOINDEX, 1)
            open(path, "w", encoding="utf-8").write(html)
        changed.append((name, canon.group(1)))
    return changed, already, clean


def main():
    site = "ala-ras-kol-daqiqa"
    if "--site" in sys.argv:
        site = sys.argv[sys.argv.index("--site") + 1]
    dry = "--dry" in sys.argv
    changed, already, clean = sweep(site, dry)
    print("dedup-canonical%s: %d changed · %d already noindex · %d self-canonical"
          % (" (dry)" if dry else "", len(changed), len(already), len(clean)))
    for name, canon in changed:
        print("  %s -> %s" % (name, canon))
    return 0


if __name__ == "__main__":
    sys.exit(main())
