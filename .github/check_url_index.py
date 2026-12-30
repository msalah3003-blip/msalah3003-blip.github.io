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
from datetime import date

HREF = re.compile(r'<li><a href="([^"]+)">', re.I)
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', re.I)
EXEMPT = re.compile(r'(^|/)(all-urls(-\d+)?|all-articles|all|all-pages(-\d+)?|feed|404)\.html$')

# main, 2026-12-27 04:13: a threshold of "more than twenty" is a number nobody owns. The rule is
# that no page in this repo ships without a path, and the allowance is explicit: an empty dict means
# zero exceptions. It only shrinks - a section named here that comes in under its number fails the
# build until the number is lowered in the same commit, so an allowance can never quietly grow.
#
# The sibling sections (waraqat-nahw, lisan, architecture-engineer and the rest) live in their own
# repos and are not in this staged site, so this gate cannot see them. Their 181 orphans are counted
# on board issue #1061, one number per section, for the owners who can push there.
ALLOW = {}


def main():
    site = pathlib.Path(sys.argv[sys.argv.index('--site') + 1])
    linked = set()
    for p in site.glob('all-urls*.html'):
        for m in HREF.findall(p.read_text(encoding='utf-8', errors='surrogateescape')):
            linked.add(m.rstrip('/') + '/' if not m.endswith('.html') else m)
    if not linked:
        sys.exit('refusing to pass: all-urls.html is missing or empty, so nothing is linked')

    # 2026-12-30 (main): all-pages.html is the index a reader sees; all-urls.html is the one the
    # machine checks. Guarding one let the other rot silently - 674 pages were missing from
    # all-pages.html while every build passed. Both are checked now.
    linked_pages = set()
    for p in site.glob('all-pages*.html'):
        for m in HREF.findall(p.read_text(encoding='utf-8', errors='surrogateescape')):
            linked_pages.add(m.rstrip('/') + '/' if not m.endswith('.html') else m)

    missing = []
    missing_pages = []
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
        if linked_pages and url not in linked_pages and url.rstrip('/') not in linked_pages \
                and url.rstrip('/') + '.html' not in linked_pages:
            missing_pages.append(rel)

    print('indexable pages: %d | linked from the url index: %d | missing: %d'
          % (pages, pages - len(missing), len(missing)))
    for m in missing[:15]:
        print('  not linked:', m)

    # 2026-12-30 (main): الفهرسين الاتنين — اللي الزائر بيشوفه (all-pages) واللي الآلة بتفحصه
    # (all-urls). حراسة واحد بس خلّت التاني يتدهور في صمت: ٦٧٤ صفحة ناقصة والبناء ناجح.
    # أول كام بناء بتحذير لحد ما all_pages_fill.py يثبت نفسه، وبعدها بيفشل البناء.
    print('all-pages.html: indexable: %d | linked: %d | missing: %d'
          % (pages, pages - len(missing_pages), len(missing_pages)))
    for m in missing_pages[:15]:
        print('  not in all-pages:', m)
    if not linked_pages:
        print('::warning title=all-pages::all-pages.html مش موجود — مفيش حاجة أفحصها')
    elif missing_pages:
        # 2026-12-30 (main): التاريخ مش «بعد كام بناء» — النية مش قاعدة. من 2027-01-01 الفحص
        # بيفشل، وقبلها بتحذير، والفترة دي مكتوبة في الرسالة نفسها.
        if date.today() >= date(2027, 1, 1):
            sys.exit('refusing to publish: %d indexable page(s) are not in all-pages.html — the '
                     'reader index must list every page the url index lists' % len(missing_pages))
        print('::warning title=all-pages::%d صفحة indexable مش في all-pages.html — تحذير لحد '
              '2027-01-01، وبعدها فشل' % len(missing_pages))

    per = {}
    for rel in missing:
        sec = rel.split('/')[0] if '/' in rel else '(root)'
        per[sec] = per.get(sec, 0) + 1

    grew, shrank, unknown = [], [], []
    for sec, n in sorted(per.items()):
        if sec not in ALLOW:
            unknown.append((sec, n))
        elif n > ALLOW[sec]:
            grew.append((sec, n, ALLOW[sec]))
    present = set()
    for p in site.rglob('*.html'):
        rel = p.relative_to(site).as_posix()
        if '/' in rel:
            present.add(rel.split('/')[0])
    for sec, allowed in sorted(ALLOW.items()):
        if sec not in present:
            continue
        seen = per.get(sec, 0)
        if seen < allowed:
            shrank.append((sec, seen, allowed))

    for sec, n in unknown:
        print('  section with no allowance:', sec, n)
    for sec, n, a in grew:
        print('  allowance exceeded:', sec, n, '>', a)
    for sec, n, a in shrank:
        print('  fixed: %s is down to %d from %d - lower its number in ALLOW' % (sec, n, a))

    if unknown or grew:
        sys.exit('refusing to publish: %d section(s) with orphans and no allowance, %d over their '
                 'allowance' % (len(unknown), len(grew)))
    if shrank:
        sys.exit('the allowance has to shrink: %d section(s) came in under their number; lower them '
                 'in ALLOW in this commit' % len(shrank))


if __name__ == '__main__':
    main()
