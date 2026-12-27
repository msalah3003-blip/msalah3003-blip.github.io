#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A section hub is linked from the section's own front page.

main, 2026-12-27 04:06: 486 pages had no inbound link from any content page, and 475 of them sat in
sections that already had a working hub - broken hubs, not missing ones. The hubs existed and the
pages were listed in them; nothing on a page a reader browses pointed at the hub, so a crawler that
ignores the two index pages never found it.

This runs at deploy, after gen_articles_hub.py has written /<section>/all.html for every local
section. For each section that has a hub, it makes sure the section's front page (/<section>/) links
it, adding a line before </body> when the link is missing. Generators come and go; this does not
depend on one.
"""
import pathlib
import re
import sys

LINK = '<p class="allpages"><a href="/%s/all.html">كل صفحات القسم</a></p>'
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', re.I)


def main():
    site = pathlib.Path(sys.argv[sys.argv.index('--site') + 1])
    added = already = 0
    missing_hub = []
    for hub in sorted(site.glob('*/all.html')):
        sec = hub.parent.name
        front = hub.parent / 'index.html'
        if not front.exists():
            missing_hub.append(sec)
            continue
        s = front.read_text(encoding='utf-8', errors='surrogateescape')
        if '/%s/all.html' % sec in s or 'href="all.html"' in s:
            already += 1
            continue
        if NOINDEX.search(s[:8000]) or '</body>' not in s:
            continue
        front.write_text(s.replace('</body>', LINK % sec + '</body>', 1),
                         encoding='utf-8', errors='surrogateescape')
        added += 1
    print('section fronts linked to their hub: %d added, %d already linked, %d section(s) with a hub '
          'and no front page' % (added, already, len(missing_hub)))
    for s in missing_hub[:10]:
        print('  no front page:', s)


if __name__ == '__main__':
    main()
