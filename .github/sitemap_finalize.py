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
import pathlib
import urllib.parse

HOST = 'https://msalah3003-blip.github.io'
DEAD_FILE = pathlib.Path(__file__).with_name('dead_sitemap_paths.txt')
UNPUBLISHED = ('ala-ras-build/', '.github/', 'android/', 'ai-sehha/_src/', 'empire-app/node_modules/',
               'node_modules/', '_site/')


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
import pathlib
import urllib.parse

HOST = 'https://msalah3003-blip.github.io'
DEAD_FILE = pathlib.Path(__file__).with_name('dead_sitemap_paths.txt')
UNPUBLISHED = ('ala-ras-build/', '.github/', 'android/', 'ai-sehha/_src/', 'empire-app/node_modules/',
               'node_modules/', '_site/')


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
    if rest in dead:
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
            % (u, '<lastmod>%s</lastmod>' % lm if lm else '')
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
