#!/usr/bin/env python3
"""Ad check for every GitHub page in this repo.

Rules it enforces (main, 2026-12-26 06:39 — AdSense is Blogger only):
  1. no page on GitHub may carry AdSense — no /assets/adsense.js, no adsbygoogle;
  2. every site folder that serves an index.html must carry a third-party unit
     (Adsterra atOptions / Monetag nap5k), except the folders listed in SKIP.

Usage:  python3 tools/check_ads.py        (exit 0 clean, exit 1 problems)
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {"ala-ras-kol-daqiqa", "empire-app", "coordination", "sections", "thiqa",
        "ala-ras-build", "data", "results", "transfers", "sitemaps", "assets", "og", "go", "ci", ".github", "."}

ADSENSE = re.compile(r"assets/adsense\.js|adsbygoogle", re.I)
THIRD = re.compile(r"atOptions|nap5k\.com|bauval\.org")

adsense_pages = []
site_pages = {}
for base, dirs, files in os.walk(ROOT):
    if ".git" in base.split(os.sep):
        continue
    rel_base = os.path.relpath(base, ROOT)
    top = rel_base.split(os.sep)[0]
    for name in files:
        if not name.endswith(".html"):
            continue
        p = os.path.join(base, name)
        try:
            text = open(p, encoding="utf-8", errors="replace").read()
        except Exception:
            continue
        rel = os.path.relpath(p, ROOT)
        if ADSENSE.search(text):
            adsense_pages.append(rel)
        if top not in SKIP:
            site_pages.setdefault(top, [0, 0])
            site_pages[top][0] += 1
            if THIRD.search(text):
                site_pages[top][1] += 1

bad_sites = sorted(s for s, (total, with_ad) in site_pages.items() if with_ad == 0 and total > 0)
print("pages carrying AdSense:", len(adsense_pages))
for p in adsense_pages[:25]:
    print("   AdSense:", p)
print("site folders checked:", len(site_pages))
print("site folders with no third-party unit:", len(bad_sites))
for s in bad_sites[:25]:
    print("   no ad:", s, "(%d pages)" % site_pages[s][0])

if adsense_pages or bad_sites:
    sys.exit(1)
print("OK: no AdSense on any GitHub page, every site folder carries an ad unit")
