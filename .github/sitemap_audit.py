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


NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', re.I)


def status(url):
    """Return (verdict, why). verdict is 'ok', 'dead' or 'unknown'.

    main 26/12 23:17: the map must hold only urls that answer 200 and are indexable. A page whose
    own header says noindex while the map asks google to index it is a contradiction that costs
    trust in the whole file, and a redirecting url is not the page the map promised either.
    """
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            final = r.geturl()
            code = r.status
            body = r.read(20000).decode('utf-8', 'ignore')
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):
            return 'dead', str(e.code)
        return 'unknown', str(e.code)
    except Exception as exc:
        return 'unknown', type(exc).__name__
    if code != 200:
        return 'unknown', str(code)
    if final.rstrip('/') != url.rstrip('/'):
        return 'dead', 'redirect'
    if NOINDEX.search(body):
        return 'dead', 'noindex'
    return 'ok', ''


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else 'sitemap-all.xml'
    workers = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 8
    locs = LOC.findall(Path(src).read_text(encoding='utf-8'))
    if not locs:
        print('::error title=sitemap audit::no locs in %s' % src)
        return 1
    dead, unknown = [], 0
    reasons = {}
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        for u, (verdict, why) in zip(locs, ex.map(status, locs)):
            if verdict == 'dead':
                dead.append(u[len(HOST):] if u.startswith(HOST) else u)
                reasons[why] = reasons.get(why, 0) + 1
            elif verdict == 'unknown':
                unknown += 1
    dead = sorted(set(dead))
    OUT.write_text('# written by .github/sitemap_audit.py - urls that are gone, noindex or a redirect\n'
                   '# %d locs, %d could-not-tell (kept), reasons %s\n' % (len(locs), unknown, reasons)
                   + ''.join(p + '\n' for p in dead), encoding='utf-8')
    print('sitemap audit: %d locs, %d removed %s, %d could-not-tell'
          % (len(locs), len(dead), reasons, unknown))
    return 0


if __name__ == '__main__':
    sys.exit(main())
