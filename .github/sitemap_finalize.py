#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One place that decides what may sit in the map google is given.

main, 2026-12-26 23:10: three sitemaps reported three counts, 109 xml files were listed as pages,
arabic paths were raw, and dead urls sat in the map. Every rule now lives here and both writers
(the daily rebuild and the deploy step) call it:

  * a loc must be an http url on this host
  * never a .xml (a sitemap is not a page)
  * never the source tree that is not published (ala-ras-build/, .github/, android/, *_src/)
  * never a path in .github/dead_sitemap_paths.txt (refreshed by the daily audit)
  * non-ascii is percent-encoded, so the url is fetchable as written
  * index.html collapses to its directory, then dedupe and sort
"""
import os
import pathlib
import re
import urllib.parse

HOST = 'https://msalah3003-blip.github.io'
# 2026-12-27: a lastmod with a time component is a clock reading, not a page date.
# 238 urls in one map shared 2026-12-27T19:26:37Z while their own files last changed
# at other times. Only YYYY-MM-DD is published; anything else is dropped.
DATE_ONLY = re.compile(r'^\d{4}-\d{2}-\d{2}$')
DEAD_FILE = pathlib.Path(__file__).with_name('dead_sitemap_paths.txt')
UNPUBLISHED = ('ala-ras-build/', '.github/', 'android/', 'ai-sehha/_src/', 'empire-app/node_modules/',
               'node_modules/', '_site/')


# 2026-12-27 (main): three paths stay off the map on purpose, and only the map changes -
# the pages keep serving 200 and keep their canonical.
#   /simple-explainers/     retired into /sharh-bebasata/ (noindex + banner on its pages)
#   /market/disclosure/     kept live, out of the map
#   /market/en/disclosure/  kept live, out of the map
EXCLUDE_MAP = frozenset((
    # The hub page and the pages that only serve it. The articles under it are real
    # content and stay in the map: noindex on a page does not inherit to its children,
    # and neither does a sitemap exclusion. Every entry is an exact path, never a
    # prefix - a prefix removes the whole tree under it.
    '/simple-explainers',
    '/simple-explainers/about.html',
    '/simple-explainers/archive.html',
    '/simple-explainers/disclaimer.html',
    '/simple-explainers/privacy.html',
    '/simple-explainers/start-here.html',
    '/simple-explainers/en',
    # Kept live, out of the map only. Each holds a single index.html, so an exact path
    # covers the whole page - nothing sits under them.
    '/market/disclosure',
    '/market/en/disclosure',
    # 2026-12-29 02:53 (main): the ala-ras section has ONE archive, at /all/. Its .html twin is a
    # redirect to it (noindex, follow) and the archive itself is a way in, not a page that competes
    # in the index. Both are excluded here by name, on purpose - the exclusion is the rule, not a
    # side effect of a file happening to be missing or carrying a tag.
    '/ala-ras-kol-daqiqa/all.html',
    '/ala-ras-kol-daqiqa/all',
    # 2026-12-29 17:37 (main, A-14): a second page on the same FCA story. The earlier one
    # (/uk-fca-ai-agents-bank-passwords/, published 13:10) keeps the index; this one (13:12)
    # points its canonical there and leaves the map. It stays live and answers 200.
    '/ala-ras-kol-daqiqa/fca-ai-agents-bank-data-warning',
))


def excluded(rest):
    return rest.rstrip('/') in EXCLUDE_MAP





def dead_paths():
    if not DEAD_FILE.exists():
        return set()
    out = set()
    for line in DEAD_FILE.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if line and not line.startswith('#'):
            out.add(line if line.startswith('/') else '/' + line)
    return out


def encode(url):
    parts = urllib.parse.urlsplit(url)
    path = urllib.parse.quote(urllib.parse.unquote(parts.path), safe="/!$&'()*+,;=:@-._~")
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, path, parts.query, ''))


def normalize(url):
    url = encode(url.strip())
    if url.endswith('/index.html'):
        url = url[:-len('index.html')]
    return url


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def noindex_page(rest):
    """2027-01-01 (main): صفحة بتطلب إنها ماتتفهرسش مش عنوان في الخريطة.

    /search/ كانت بتتعلن في خريطة القسم وفيها <meta name="robots" content="noindex"> —
    الخريطة بتطلب فهرسة صفحة بتطلب العكس. القاعدة بتتقرا من الملف المبني نفسه، فبتغطي
    الصفحات الثابتة والسجلات وأي حاجة تتضاف بعد كده. ملف مش موجود = الحكم القديم،
    عشان بناء لسه ماكتبش الصفحة مايشيلهاش من الخريطة.
    """
    rel = rest.strip('/')
    if not rel:
        return False
    fp = os.path.join(ROOT, rel, 'index.html')
    try:
        with open(fp, encoding='utf-8', errors='replace') as f:
            head = f.read(4000)
    except Exception:
        return False
    return 'content="noindex' in head.replace("'", '"')


def keep(url, dead):
    if not url.startswith(HOST):
        return False
    rest = url[len(HOST):]
    if rest.lower().endswith('.xml'):
        return False
    # 2026-12-27 00:25: /market/static/app.css was in the map. A sitemap lists pages; a stylesheet
    # is not one. Any loc whose last segment carries an extension other than .html is not a page.
    last = rest.rstrip('/').rsplit('/', 1)[-1]
    if '.' in last and not last.lower().endswith(('.html', '.htm')):
        return False
    if any(rest.startswith('/' + p) for p in UNPUBLISHED):
        return False
    if rest in dead or excluded(rest):
        return False
    if noindex_page(rest):
        return False
    return True


def finalize(urls):
    dead = dead_paths()
    seen = set()
    for u in urls:
        n = normalize(u)
        if keep(n, dead):
            seen.add(n)
    return sorted(seen)


def write_xml(urls, out):
    """Write the map. `urls` is a list of locs, or a {loc: lastmod} mapping.

    A-14, 2026-12-27 14:58: the deploy step passed a list, so the map it published had no
    <lastmod> at all - 1,273 dates computed by gen_sitemap_all.py were thrown away on every
    deploy. The dates ride through now; a page with no date stays undated instead of getting
    a made-up one.
    """
    if isinstance(urls, dict):
        items = sorted(urls.items())
        body = ''.join(
            '  <url><loc>%s</loc>%s</url>\n'
            % (u, '<lastmod>%s</lastmod>' % lm if (lm and DATE_ONLY.match(lm)) else '')
            for u, lm in items)
        n = len(items)
    else:
        urls = sorted(urls)
        body = ''.join('  <url><loc>%s</loc></url>\n' % u for u in urls)
        n = len(urls)
    pathlib.Path(out).write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + '</urlset>\n',
        encoding='utf-8')
    return n
