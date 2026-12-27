#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the root sitemap from the tree, not from the other sitemaps.

main, 2026-12-26 13:38: «خلّي مولّد sitemap.xml يلف على الشجرة الفعلية (find على كل .html تحت
الجذر، مستثني 404.html والملفات المؤقتة) بدل ما يقرا الخرائط الفرعية.» و«أي خريطة جديدة تتولّد من
نفس المصدر، مش بإيد.»

The tree is the source. Every tracked .html becomes one URL, `index.html` collapses to its
directory, 404 and build/template leftovers are dropped. A map from A-16 is merged in when given,
so nothing it found is lost.

Usage:  python3 .github/gen_sitemap_tree.py [--merge extra.xml] [--out sitemap.xml]
"""
import pathlib
import re
import subprocess
import sys
import urllib.parse
import xml.etree.ElementTree as ET

SITE = 'https://msalah3003-blip.github.io/'
LAST_MOD = '2026-12-26'
SKIP_PARTS = {'.git', '_site', 'node_modules', '__pycache__'}
SKIP_NAMES = {'404.html', 'all-pages.html'}
SKIP_PREFIX = (
    '.github/', 'ala-ras-build/', 'ai-sehha/_src/', 'android/app/src/main/assets/',
    'empire-app/node_modules/',
)
# 2026-12-27 04:41: ala-ras-build is the SOURCE tree (gen.py, templates, editorial records).
# Only 'ala-ras-build/tools/' was skipped, so ten source files were listed as published pages
# and https://…/ala-ras-build/about.html answers 404. A map entry that 404s is worse than a
# missing one: it spends crawl budget on a page that does not exist.


def tracked_html():
    out = subprocess.run(['git', '-c', 'core.quotePath=false', 'ls-files', '-z', '*.html'],
                     capture_output=True, text=True).stdout.split('\0')
    for f in out:
        p = pathlib.PurePosixPath(f)
        if set(p.parts) & SKIP_PARTS:
            continue
        if p.name in SKIP_NAMES:
            continue
        if f.startswith(SKIP_PREFIX):
            continue
        if re.match(r'^(all-pages-\d+|page-\d+)\.html$', p.name):
            continue
        yield f


NOINDEX = re.compile(r'<meta[^>]+name="robots"[^>]+content="[^"]*noindex', re.I)


def is_noindex(f):
    """main, 2026-12-26 13:42: a noindex page inside the map is a contradictory signal and wasted
    crawl budget, so the generator drops it instead of listing it."""
    try:
        return bool(NOINDEX.search(pathlib.Path(f).read_text(encoding='utf-8', errors='ignore')))
    except OSError:
        return False


def url_of(f):
    # 2026-12-27 04:41: the trends pages have Arabic folder names. They were written raw, which
    # is not a valid sitemap loc; the served page is the percent-encoded form (it answers 200).
    # quote() leaves already-ASCII paths untouched, so this cannot double-encode a plain slug.
    p = pathlib.PurePosixPath(f)
    if p.name == 'index.html':
        d = str(p.parent)
        return SITE if d == '.' else SITE + urllib.parse.quote(d) + '/'
    return SITE + urllib.parse.quote(f)


def main():
    urls = {}
    blocked = set()
    for f in tracked_html():
        u = url_of(f)
        if is_noindex(f):
            blocked.add(u)
            continue
        urls[u] = LAST_MOD
    print('noindex pages dropped:', len(blocked))

    merged = 0
    if '--merge' in sys.argv:
        extra = sys.argv[sys.argv.index('--merge') + 1]
        tree = ET.parse(extra)
        ns = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
        for e in tree.getroot().iter(ns + 'loc'):
            u = (e.text or '').strip()
            if u and u not in urls and u not in blocked:
                urls[u] = LAST_MOD
                merged += 1

    out = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else 'sitemap.xml'
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in sorted(urls):
        lines.append('  <url><loc>%s</loc><lastmod>%s</lastmod></url>'
                     % (u.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'), urls[u]))
    lines.append('</urlset>')
    pathlib.Path(out).write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('urls:', len(urls), '| merged from the extra map:', merged, '| written:', out)


if __name__ == '__main__':
    main()
