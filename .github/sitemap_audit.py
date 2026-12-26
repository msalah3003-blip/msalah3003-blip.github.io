#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fetch every loc in the map and record the ones that do not exist.

main, 2026-12-26 23:10: a sitemap google cannot trust is the door shut. The map merged section
sitemaps verbatim, so dead urls sat in it. This runs in the daily job (not on every deploy - the
site deploys about 1500 times a day), writes .github/dead_sitemap_paths.txt, and
sitemap_finalize.py drops those paths on the next build.

Only 404 and 410 mean the page does not exist. A 403, a 429, a 5xx or a connection error is
"we could not tell", and a loc is never dropped on a could-not-tell - a rate-limited audit must
not empty the map.

Usage:  python3 .github/sitemap_audit.py sitemap-all.xml [--workers 8]
Exit 1 if the file has no locs at all (a broken audit must not look like a clean one).
"""
import concurrent.futures as cf
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

HOST = 'https://msalah3003-blip.github.io'
UA = {'User-Agent': 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'}
LOC = re.compile(r'<loc>\s*([^<\s]+)\s*</loc>')
OUT = Path(__file__).with_name('dead_sitemap_paths.txt')


def status(url):
    for method in ('HEAD', 'GET'):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA, method=method), timeout=20) as r:
                return r.status
        except urllib.error.HTTPError as e:
            if method == 'HEAD' and e.code in (403, 405, 501):
                continue
            return e.code
        except Exception:
            if method == 'HEAD':
                continue
            return 'ERR'
    return 'ERR'


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else 'sitemap-all.xml'
    workers = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 8
    locs = LOC.findall(Path(src).read_text(encoding='utf-8'))
    if not locs:
        print('::error title=sitemap audit::no locs in %s' % src)
        return 1
    dead, unknown = [], 0
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        for u, st in zip(locs, ex.map(status, locs)):
            if st in (404, 410):
                dead.append(u[len(HOST):] if u.startswith(HOST) else u)
            elif st != 200:
                unknown += 1
    dead = sorted(set(dead))
    OUT.write_text('# written by .github/sitemap_audit.py - urls in the map that answered 404/410\n'
                   '# %d locs, %d could-not-tell (kept)\n' % (len(locs), unknown)
                   + ''.join(p + '\n' for p in dead), encoding='utf-8')
    print('sitemap audit: %d locs, %d dead, %d could-not-tell' % (len(locs), len(dead), unknown))
    return 0


if __name__ == '__main__':
    sys.exit(main())
