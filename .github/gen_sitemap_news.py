#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_sitemap_news.py - the Google News sitemap: the last two days of news, nothing else.

main, 2026-12-29 10:20 (coordination#1298): the site had one map carrying everything and no news
map at all, while the competitor runs three, one of them sitemap-news.xml refreshed hourly. Google
News reads a news map and only wants what is recent: a news sitemap carries articles published in
the last two days, and an older article in it is a stale signal, not extra coverage.

Two sources, both news products:
  /ala-ras-kol-daqiqa/trends/<slug>/   the explained-news pages
  /akhbar/<date>-<slug>.html           the five-line news briefs

Publication time comes from the page's own JSON-LD datePublished - the time the article says it was
published, not the time this script ran and not the file's commit time. A page with no readable
publication time is left out and counted, never given a guessed date: a news map whose dates are
invented tells Google the article is newer than it is, which is the one thing this file cannot do.

  python3 .github/gen_sitemap_news.py [--out sitemap-news.xml] [--hours 48] [--check]
"""
import argparse
import datetime as dt
import io
import json
import pathlib
import re
import subprocess
import sys
import urllib.parse

HOST = 'https://msalah3003-blip.github.io'
SITE_NAME = 'عالم واحد'
LANG = 'ar'
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]*content=["\'][^"\']*noindex', re.I)
PUBLISHED = re.compile(r'"datePublished"\s*:\s*"([^"]+)"')
TITLE = re.compile(r'<title[^>]*>(.*?)</title>', re.S | re.I)
OG_TITLE = re.compile(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)', re.I)
SOURCES = ('ala-ras-kol-daqiqa/trends/', 'akhbar/')
# 2026-12-29 (A-03): most explained-news pages are published at the top level,
# ala-ras-kol-daqiqa/<slug>/index.html, not under trends/. The path filter ran
# before the 48-hour filter, so those pages could never enter the news map: 14
# articles published 2026-12-27 were missing from a map whose window started
# 2026-12-27T12:22Z. Depth is pinned to one segment so section pages, en/ pages
# and every other index.html under the tree stay out.
ARTICLE_ROOT = 'ala-ras-kol-daqiqa/'


def tracked_pages():
    out = subprocess.run(['git', '-c', 'core.quotePath=false', 'ls-files', '-z', '*.html'],
                         capture_output=True, text=True).stdout.split('\0')
    for f in out:
        if not f:
            continue
        if f.endswith('/index.html') and f.startswith(SOURCES[0]):
            yield f
        elif f.startswith(SOURCES[1]) and f.endswith('.html'):
            yield f
        elif (f.startswith(ARTICLE_ROOT) and f.endswith('/index.html')
              and len(f.split('/')) == 3):
            yield f


def read(f):
    try:
        return io.open(f, encoding='utf-8', errors='ignore').read()
    except OSError:
        # a path the checkout cannot open by name (non-ASCII, sparse tree): read it from git
        return subprocess.run(['git', 'show', 'HEAD:' + f], capture_output=True).stdout.decode('utf-8', 'ignore')


def url_of(f):
    p = pathlib.PurePosixPath(f)
    d = str(p.parent)
    return HOST + '/' + urllib.parse.quote(d) + '/'


def published(text):
    m = PUBLISHED.search(text)
    if not m:
        return None
    raw = m.group(1).strip()
    try:
        if len(raw) == 10:
            d = dt.datetime.strptime(raw, '%Y-%m-%d').replace(tzinfo=dt.timezone.utc)
        else:
            d = dt.datetime.fromisoformat(raw.replace('Z', '+00:00'))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d


def clean_title(text, fallback):
    m = OG_TITLE.search(text) or TITLE.search(text)
    if not m:
        return fallback
    t = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', m.group(1))).strip()
    # a title in a news map is text, not markup: & < > would break the XML
    for a, b in (('&', '&amp;'), ('<', '&lt;'), ('>', '&gt;')):
        t = t.replace(a, b)
    return t[:200]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='sitemap-news.xml')
    ap.add_argument('--hours', type=int, default=48)
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()

    now = dt.datetime.now(dt.timezone.utc)
    cut = now - dt.timedelta(hours=a.hours)
    rows, no_date, noindex, old = [], 0, 0, 0
    for f in tracked_pages():
        text = read(f)
        if NOINDEX.search(text):
            noindex += 1
            continue
        d = published(text)
        if d is None:
            no_date += 1
            continue
        if d < cut or d > now + dt.timedelta(hours=1):
            old += 1
            continue
        rows.append((d, url_of(f), clean_title(text, pathlib.PurePosixPath(f).parent.name)))
    rows.sort(reverse=True)
    rows = rows[:1000]          # the format's own ceiling

    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"',
             '        xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">']
    for d, u, t in rows:
        stamp = d.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        lines += ['  <url>',
                  '    <loc>%s</loc>' % u,
                  '    <news:news>',
                  '      <news:publication>',
                  '        <news:name>%s</news:name>' % SITE_NAME,
                  '        <news:language>%s</news:language>' % LANG,
                  '      </news:publication>',
                  '      <news:publication_date>%s</news:publication_date>' % stamp,
                  '      <news:title>%s</news:title>' % t,
                  '    </news:news>',
                  '    <lastmod>%s</lastmod>' % stamp,
                  '  </url>']
    lines.append('</urlset>')

    print(json.dumps({'in_window': len(rows), 'with_real_publication_date': len(rows),
                      'skipped_no_publication_date': no_date, 'skipped_noindex': noindex,
                      'skipped_outside_window': old, 'window_hours': a.hours},
                     ensure_ascii=False))
    if a.check:
        return 0
    pathlib.Path(a.out).write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('written: %s (%d urls)' % (a.out, len(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
