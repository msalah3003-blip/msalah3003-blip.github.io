#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Each mapped site page declares itself; the blog post points at the site page.

main, 2026-12-31 01:05 (Order todo-01MASNZSSVJMSJC4E52WYVJ8XW): the direction is reversed.
The 2026-12-28 rule pointed every mapped site page's canonical at its blog post. That handed the
index away: the site page told Google "the original is over there", so the site's own URL was
never the one Google kept - 62 pages known out of ~3,300. The site page is the original now and
declares itself; the blog post is the copy and must point at the site page.

The pair list is still the only source: .github/canonical_map.json. The pairs stay as they are -
the list is useful, the direction was wrong. A page that is not in that file is not touched.

The blog side is not this script: it rewrites the published site tree only. Every line it prints
names the blog post that still has to be flipped on Blogger.

Usage: python3 .github/apply_canonical.py --site _site      (exit 1 if a mapped page is missing)
"""
import argparse
import json
import pathlib
import re
import sys

SITE = 'https://msalah3003-blip.github.io'
CANON = re.compile(r'<link rel="canonical" href="[^"]*"\s*/?>', re.I)
# 2026-12-29 00:33 (main): a page that says two different things about which URL it is has
# told the crawler nothing. og:url moves with the canonical, always - so it moves with it here too.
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
        own = '%s/ala-ras-kol-daqiqa/%s/' % (SITE, slug)
        new = CANON.sub('<link rel="canonical" href="%s">' % own, text, count=1)
        if OGURL.search(new):
            new = OGURL.sub('<meta property="og:url" content="%s">' % own, new, count=1)
            ogdone += 1
        if new == text:
            same += 1
            print('already self: %s (blog post still to flip: %s)' % (slug, blog))
            continue
        if not a.dry_run:
            f.write_text(new, encoding='utf-8', errors='surrogateescape')
        done += 1
        print('self now   : %s (blog post still to flip: %s)' % (slug, blog))
    print('pairs              : %d' % len(pairs))
    print('canonical set self : %d' % done)
    print('og:url set self    : %d' % ogdone)
    print('already self       : %d' % same)
    print('missing page       : %d' % missing)
    print('no canonical tag   : %d' % nocanon)
    if missing or nocanon:
        sys.exit(1)


if __name__ == '__main__':
    main()
