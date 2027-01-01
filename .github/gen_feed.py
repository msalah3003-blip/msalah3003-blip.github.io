#!/usr/bin/env python3
"""Build the site feed from the tree: the 30 most recently committed pages.

Nothing is stored. The order comes from git itself, so the feed is as fresh as the
last deploy, and a page that is noindex stays out of it.
"""
import html
import os
import re
import subprocess
import sys
from email.utils import formatdate

HOST = 'https://msalah3003-blip.github.io'
SKIP = re.compile(r'(^|/)(404|all-pages(-\d+)?|index-all|page-\d+|all-articles|feed|about|contact|privacy|terms|disclaimer|credits|search)\.html$')
SKIP_DIRS = ('.github/', '_site/', 'node_modules/', 'assets/', 'ala-ras-build/', '_src/', 'data/',
             # the news section rebuilds every 15 minutes and carries its own feed at
             # /ala-ras-kol-daqiqa/feed.xml; including it here would bury every other article.
             'ala-ras-kol-daqiqa/', 'ala-ras-build/')
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', re.I)


def tracked_html():
    out = subprocess.run(['git', '-c', 'core.quotePath=false', 'ls-files', '-z', '*.html'],
                        capture_output=True, text=True).stdout.split('\0')
    return [f for f in out
            if not SKIP.search(f)
            and not any(f.startswith(d) for d in SKIP_DIRS)
            and not f.endswith('ala-ras-kol-daqiwa.html')
            and not f.endswith('/index.html')]


def commit_dates():
    """One pass over git log; the first date seen for a path is its newest commit."""
    out = subprocess.run(['git', 'log', '--pretty=format:__%ct', '--name-only'],
                         capture_output=True, text=True).stdout
    dates, cur = {}, None
    for line in out.splitlines():
        if line.startswith('__'):
            cur = int(line[2:])
        elif line.strip() and cur and line.strip() not in dates:
            dates[line.strip()] = cur
    return dates


def meta(path):
    try:
        s = open(path, encoding='utf-8', errors='ignore').read()
    except OSError:
        return None
    if NOINDEX.search(s[:6000]):
        return None
    t = re.search(r'<title[^>]*>(.*?)</title>', s, re.S | re.I)
    d = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)', s, re.I)
    title = html.unescape(re.sub(r'\s+', ' ', t.group(1))).strip() if t else None
    if not title:
        return None
    desc = html.unescape(d.group(1)).strip() if d else ''
    return title, desc[:300]


def main():
    out = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else '_site/feed.xml'
    limit = int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else 30
    dates = commit_dates()
    rows = []
    for f in tracked_html():
        m = meta(f)
        if not m:
            continue
        url = '%s/%s' % (HOST, f)
        rows.append((dates.get(f, 0), url, m[0], m[1]))
    rows.sort(key=lambda r: -r[0])
    rows = rows[:limit]
    items = []
    for ts, url, title, desc in rows:
        items.append('<item><title>%s</title><link>%s</link><guid>%s</guid>'
                     '<description>%s</description><pubDate>%s</pubDate></item>'
                     % (html.escape(title), url, url, html.escape(desc),
                        formatdate(ts or 0, usegmt=True)))
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>\n'
           '<title>عالم واحد — آخر المقالات</title>\n'
           '<link>%s/</link>\n'
           '<description>آخر %d صفحة منشورة على الموقع، بترتيب آخر تعديل.</description>\n'
           '<language>ar-eg</language>\n'
           '<atom:link href="%s/feed.xml" rel="self" type="application/rss+xml"/>\n'
           '<lastBuildDate>%s</lastBuildDate>\n%s\n</channel></rss>\n'
           % (HOST, limit, HOST, formatdate(rows[0][0] if rows else 0, usegmt=True), '\n'.join(items)))
    open(out, 'w', encoding='utf-8').write(xml)
    print('feed items: %d, written to %s' % (len(items), out))


if __name__ == '__main__':
    main()
