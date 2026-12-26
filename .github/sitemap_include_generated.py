#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Add the pages the build itself writes to the maps, and collapse index.html to its directory.

coordination#893, 2026-12-26 18:47 (A-14): the maps are built from the git tree, but 40 pages
exist only after the build - all-articles.html and one /SECTION/all.html per section, written by
gen_articles_hub.py. They are live, 200, `index,follow`, and were in no map at all. Seven locs
also carried index.html, which duplicates the directory URL the same page already answers on.
Both are fixed here, on the built output, after the generators have run.

go/sub/ pages are deliberately left out: they are `noindex,nofollow` counters.

Usage: python3 .github/sitemap_include_generated.py --site _site
"""
import pathlib
import re
import sys

HOST = 'https://msalah3003-blip.github.io'
LOC = re.compile(r'<loc>\s*([^<\s]+)\s*</loc>')
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', re.I)
HEAD = ('<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')


def is_noindex(p):
    try:
        return bool(NOINDEX.search(p.read_text(encoding='utf-8', errors='ignore')[:6000]))
    except OSError:
        return False


def generated(site):
    urls = set()
    for p in site.rglob('*.html'):
        if p.name not in ('all.html', 'all-articles.html'):
            continue
        if is_noindex(p):
            continue
        urls.add(HOST + '/' + p.relative_to(site).as_posix())
    return urls


def norm(u):
    return u[:-len('index.html')] if u.endswith('/index.html') else u


def main():
    site = pathlib.Path(sys.argv[sys.argv.index('--site') + 1])
    extra = generated(site)
    for name in ('sitemap-all.xml', 'sitemap.xml'):
        m = site / name
        if not m.exists():
            continue
        # a sitemap lists pages, not other sitemaps: 109 section sitemap urls were inside the
        # urlset on 26 Dec, 2.9% of the map, and google reads a .xml inside a urlset as junk.
        urls = {norm(u) for u in LOC.findall(m.read_text(encoding='utf-8'))
                if u.startswith('http') and not u.lower().endswith('.xml')}
        before = len(urls)
        urls |= extra
        body = ''.join('  <url><loc>%s</loc></url>\n' % u for u in sorted(urls))
        m.write_text(HEAD + body + '</urlset>\n', encoding='utf-8')
        print('%s: %d locs -> %d (+%d generated, index.html collapsed)' % (name, before, len(urls), len(extra)))


if __name__ == '__main__':
    main()
