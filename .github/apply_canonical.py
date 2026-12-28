#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Point each mapped site page's canonical at its blog post.

main, 2026-12-28 13:46: the blog is the original, not the site. Blogger indexes (21 of 22 in Bing
with an accepted sitemap) while the site is crawled at five pages a day with 44 of 3524 indexed, and
the ads live on the blog. So the site page carries rel=canonical to the blog post and the blog stays
self-canonical. Never the other way round.

The pair list is the only source: .github/canonical_map.json (15 verified pairs). A page that is not
in that file is not touched - no guessing from slugs or titles.

Usage: python3 .github/apply_canonical.py --site _site      (exit 1 if a mapped page is missing)
"""
import argparse
import json
import os
import pathlib
import re
import sys

CANON = re.compile(r'<link rel="canonical" href="[^"]*"\s*/?>', re.I)
# 2026-12-29 00:33 (main): a page that says two different things about which URL it is has
# told the crawler nothing. og:url moves with the canonical, always.
OGURL = re.compile(r'<meta property="og:url" content="[^"]*"\s*/?>', re.I)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', default='_site')
    ap.add_argument('--map', default='.github/canonical_map.json')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    pairs = json.loads(pathlib.Path(a.map).read_text(encoding='utf-8'))
    done = same = missing = nocanon = ogdone = 0
    for slug, blog in sorted(pairs.items()):
        f = pathlib.Path(a.site) / 'ala-ras-kol-daqiqa' / slug / 'index.html'
        if not f.exists():
            missing += 1
            print('missing page: %s' % slug)
            continue
        text = f.read_text(encoding='utf-8', errors='surrogateescape')
        if not CANON.search(text):
            nocanon += 1
            print('no canonical tag: %s' % slug)
            continue
        new = CANON.sub('<link rel="canonical" href="%s">' % blog, text, count=1)
        if OGURL.search(new):
            new = OGURL.sub('<meta property="og:url" content="%s">' % blog, new, count=1)
            ogdone += 1
        if new == text:
            same += 1
            continue
        if not a.dry_run:
            f.write_text(new, encoding='utf-8', errors='surrogateescape')
        done += 1
    print('pairs              : %d' % len(pairs))
    print('canonical set      : %d' % done)
    print('og:url moved with it: %d' % ogdone)
    print('already correct    : %d' % same)
    print('missing page       : %d' % missing)
    print('no canonical tag   : %d' % nocanon)
    if missing or nocanon:
        sys.exit(1)


if __name__ == '__main__':
    main()
