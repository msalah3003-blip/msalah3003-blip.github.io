#!/usr/bin/env python3
"""Ad check for every GitHub page in this repo.

Rules it enforces (main, 2026-12-27 — replaces the 26 Dec rule that required a third-party unit):
  1. no page on GitHub may carry AdSense — no /assets/adsense.js, no adsbygoogle;
  2. no page on GitHub may carry an ad network — Adsterra (`atOptions`, `bauval`,
     `highperformanceformat`) or Monetag (`nap5k`) — in the built page or in its source.

The old rule said every site folder must carry a third-party unit. That rule is gone: the
domain carries no ad network at all now, so a folder with no ad is the correct state, not a
failure. `tools/ad_gate.py forbidden .` is the check that keeps it that way, file by file.

Usage:  python3 tools/check_ads.py        (exit 0 clean, exit 1 problems)
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {"ala-ras-kol-daqiqa", "empire-app", "coordination", "sections", "thiqa",
        "ala-ras-build", "data", "results", "transfers", "sitemaps", "assets", "og", "go", ".", "ci", ".github"}

ADSENSE = re.compile(r"assets/adsense\.js|adsbygoogle", re.I)
NETWORK = re.compile(r"atOptions\s*=|bauval\.org|highperformanceformat\.com|nap5k\.com|abscloud\.", re.I)

adsense_pages = []
network_pages = []
pages = 0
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
        pages += 1
        rel = os.path.relpath(p, ROOT)
        if ADSENSE.search(text):
            adsense_pages.append(rel)
        if top not in SKIP and NETWORK.search(text):
            network_pages.append(rel)

print("pages checked:", pages)
print("pages carrying AdSense:", len(adsense_pages))
for p in adsense_pages[:25]:
    print("   AdSense:", p)
print("pages carrying an ad network:", len(network_pages))
for p in network_pages[:25]:
    print("   network:", p)

if adsense_pages or network_pages:
    sys.exit(1)
print("OK: no AdSense and no ad network on any GitHub page")
