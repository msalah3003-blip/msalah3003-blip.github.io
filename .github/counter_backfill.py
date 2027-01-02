#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Every published page carries the counter.

main, 2026-12-27 03:53: 490 pages entered the map in six hours and counter coverage fell from 64.8%
to 49%. Measured on the served site at 03:54: 2,713 of 5,199 pages carried the counter, 2,486 did
not, and 2,134 of those were molakhas, whose build never had it.

This is the main repo's half: any page in the staged site without the GoatCounter snippet gets it,
right before </body>. A page that already carries one is left alone. molakhas has its own copy of
this step in its own workflow, because it publishes from a zip in a different repo.
"""
import pathlib
import re
import sys

SNIPPET = ('<script data-goatcounter="https://alasrkol-daqiqa.goatcounter.com/count" '
           'async src="//gc.zgo.at/count.js"></script>')
HAS = re.compile(r'goatcounter|gc\.zgo\.at', re.I)
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', re.I)


def main():
    site = pathlib.Path(sys.argv[sys.argv.index('--site') + 1])
    added, already, skipped = 0, 0, 0
    for p in sorted(site.rglob('*.html')):
        rel = p.relative_to(site).as_posix()
        if rel.startswith(('_design/', 'print/', '_src/', 'android/')):   # android/ = the app's own assets, not site pages
            skipped += 1
            continue
        s = p.read_text(encoding='utf-8', errors='surrogateescape')
        if HAS.search(s):
            already += 1
            continue
        if NOINDEX.search(s[:8000]):
            skipped += 1
            continue
        if '</body>' not in s:
            skipped += 1
            continue
        p.write_text(s.replace('</body>', SNIPPET + '</body>', 1), encoding='utf-8', errors='surrogateescape')
        added += 1
    print('counter added to %d page(s); %d already had one; %d skipped' % (added, already, skipped))


if __name__ == '__main__':
    main()
