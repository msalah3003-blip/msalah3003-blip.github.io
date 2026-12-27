#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A page does not ship without a path to it.

main, 2026-12-27 03:53: pages were being born with no internal link and no counter, and the estate
lost measurable coverage in a single cycle. The counter half lives in counter_backfill.py. This is
the link half.

The path every page is supposed to have is /all-urls.html (and its numbered pages), which is built
from the sitemap in gen_articles_hub.py and linked from /all-articles.html, which the root links.
So: every indexable page in the staged site must appear as a loc in that index.

Generated list pages are exempt - they are the index itself and the per-section hubs, which
all-articles.html links directly.

Exit 1 when more than THRESHOLD pages are missing: one or two is a build-order edge, twenty is a
generator that stopped listing a section.
"""
import pathlib
import re
import sys

HREF = re.compile(r'<li><a href="([^"]+)">', re.I)
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', re.I)
EXEMPT = re.compile(r'(^|/)(all-urls(-\d+)?|all-articles|all|all-pages(-\d+)?|feed|404)\.html$')
THRESHOLD = 20


def main():
    site = pathlib.Path(sys.argv[sys.argv.index('--site') + 1])
    linked = set()
    for p in site.glob('all-urls*.html'):
        for m in HREF.findall(p.read_text(encoding='utf-8', errors='surrogateescape')):
            linked.add(m.rstrip('/') + '/' if not m.endswith('.html') else m)
    if not linked:
        sys.exit('refusing to pass: all-urls.html is missing or empty, so nothing is linked')

    missing = []
    pages = 0
    for p in sorted(site.rglob('*.html')):
        rel = p.relative_to(site).as_posix()
        if EXEMPT.search(rel) or rel.startswith(('_design/', 'print/', '_src/')):
            continue
        head = p.read_text(encoding='utf-8', errors='surrogateescape')[:8000]
        if NOINDEX.search(head):
            continue
        pages += 1
        url = '/' + (rel[:-len('index.html')] if rel.endswith('index.html') else rel)
        if url not in linked and url.rstrip('/') not in linked and url.rstrip('/') + '.html' not in linked:
            missing.append(rel)

    print('indexable pages: %d | linked from the url index: %d | missing: %d'
          % (pages, pages - len(missing), len(missing)))
    for m in missing[:15]:
        print('  not linked:', m)
    if len(missing) > THRESHOLD:
        sys.exit('refusing to publish: %d pages have no path from the url index' % len(missing))


if __name__ == '__main__':
    main()
