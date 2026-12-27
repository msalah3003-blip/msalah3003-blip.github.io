#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Apply the verified site->blog canonical map to the built site before it is published.

main, 2026-12-26: a page whose article is duplicated on the blog must point at the blog, not at
itself. The map is .github/canonical_map.json (slug -> blog URL) and every entry was checked
paragraph by paragraph by A-10 (coordination#741). It runs on the build, next to the ad strip,
because ala-ras-build/gen.py rewrites the canonical from the slug on every rebuild: patching the
source page alone is undone by the next build.

Usage:  python3 .github/apply_canonical.py _site      (exit 1 if a mapped page exists but has no
                                                       canonical tag to rewrite)
"""
import json
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '_site')
MAP = pathlib.Path(os.environ.get('CANONICAL_MAP', '.github/canonical_map.json'))
CANON = re.compile(r'<link rel="canonical" href="[^"]*">')
ROBOTS = re.compile(r'<meta name="robots" content="[^"]*">')

if not ROOT.exists():
    print('::error title=canonical::the site root %s does not exist - wrong path, not an empty build' % ROOT)
    sys.exit(1)
if not MAP.exists():
    print('::error title=canonical::the map %s is missing' % MAP)
    sys.exit(1)

pairs = json.loads(MAP.read_text(encoding='utf-8'))
applied, missing, broken = 0, [], []
for slug, blog in sorted(pairs.items()):
    f = ROOT / 'ala-ras-kol-daqiqa' / slug / 'index.html'
    if not f.exists():
        missing.append(slug)
        continue
    s = f.read_text(encoding='utf-8')
    t, k = CANON.subn('<link rel="canonical" href="%s">' % blog, s, count=1)
    if k != 1:
        broken.append(slug)
        continue
    # main, 2026-12-27 04:24: the blog is the indexable copy, so the site page must not compete
    # with it. A canonical alone still lets this page be indexed; robots must say noindex too.
    # follow, not nofollow: the page keeps passing its internal links to the section.
    t, r = ROBOTS.subn('<meta name="robots" content="noindex,follow">', t, count=1)
    if r != 1:
        broken.append(slug + ' (no robots tag)')
        continue
    if t != s:
        f.write_text(t, encoding='utf-8')
    applied += 1
print('canonical map: %d applied, %d not in this build, %d without a canonical tag'
      % (applied, len(missing), len(broken)))
if missing:
    print('::notice::not in this build: %s' % ', '.join(missing[:10]))
for slug in broken:
    print('::error title=canonical::no canonical tag in %s' % slug)
sys.exit(1 if broken else 0)
