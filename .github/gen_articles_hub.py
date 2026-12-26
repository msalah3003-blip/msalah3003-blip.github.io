#!/usr/bin/env python3
"""One page per section that lists every page in it, plus a root page that lists the sections.

Built at deploy from the tree, so it cannot drift from what is published. Pages that carry
noindex are left out - a hub exists to be read and followed, not to leak unindexed pages.
"""
import html
import os
import pathlib
import re
import subprocess
import sys

SKIP = re.compile(r'(^|/)(404|all-pages(-\d+)?|index-all|page-\d+|all-articles|feed)\.html$')
SKIP_DIRS = ('.github/', '_site/', 'node_modules/', 'assets/', 'ala-ras-build/', '_src/', 'data/', 'ala-ras-kol-daqiqa/')
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', re.I)
STYLE = ('<style>body{font-family:system-ui,"Segoe UI",Tahoma,sans-serif;line-height:1.8;max-width:820px;'
         'margin:0 auto;padding:24px;color:#1a1a1a}h1{font-size:1.6rem}h2{font-size:1.15rem;margin-top:1.8rem}'
         'a{color:#0b5cad}li{margin:.25rem 0}</style>')


def pages():
    out = subprocess.run(['git', '-c', 'core.quotePath=false', 'ls-files', '-z', '*.html'],
                        capture_output=True, text=True).stdout.split('\0')
    keep = []
    for f in out:
        if SKIP.search(f) or any(f.startswith(d) for d in SKIP_DIRS):
            continue
        try:
            s = open(f, encoding='utf-8', errors='ignore').read()
        except OSError:
            continue
        if NOINDEX.search(s[:6000]):
            continue
        m = re.search(r'<title[^>]*>(.*?)</title>', s, re.S | re.I)
        if not m:
            continue
        keep.append((f, html.unescape(re.sub(r'\s+', ' ', m.group(1))).strip()))
    return keep


def shell(title, body):
    return ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>%s</title><meta name="robots" content="index,follow">%s</head><body>'
            '<p><a href="/">الرئيسية</a> · <a href="/all-articles.html">كل الأقسام</a></p>%s'
            '<p style="margin-top:30px;font-size:13px;color:#666">آخر تحديث: ٢٦ ديسمبر ٢٠٢٦</p>'
            '</body></html>' % (title, STYLE, body))


def main():
    site = sys.argv[sys.argv.index('--site') + 1] if '--site' in sys.argv else '_site'
    rows = pages()
    by = {}
    for f, t in rows:
        sec = f.split('/')[0] if '/' in f else '(الجذر)'
        by.setdefault(sec, []).append((f, t))
    made = 0
    for sec, items in by.items():
        if sec == '(الجذر)' or len(items) < 3:
            continue
        items.sort()
        lis = '\n'.join('<li><a href="/%s">%s</a></li>' % (f, html.escape(t)) for f, t in items)
        body = ('<h1>كل مقالات قسم %s</h1><p>%d صفحة.</p><ul>%s</ul>' % (html.escape(sec), len(items), lis))
        d = os.path.join(site, sec)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'all.html'), 'w', encoding='utf-8').write(shell('كل مقالات %s' % sec, body))
        made += 1
    sections = sorted(((s, len(i)) for s, i in by.items() if s != '(الجذر)' and len(i) >= 3), key=lambda x: -x[1])

    # 2026-12-27 00:12 (main): of 3,679 urls only 902 were reachable by internal link, and 28 of
    # the 99 sections on this host were not linked from the root at all - molakhas alone is 1,656
    # pages that nothing pointed at. This hub only knew this repo's tree, so every sibling section
    # (its own repo, its own index) was missing. Read the map, list every section on the host, and
    # point at the sibling's own index - its index is what links its children.
    local = {s for s, _ in sections}
    sibling = {}
    # the map is copied into _site by a later step, so read it from the repo root first
    main_map = pathlib.Path(site) / 'sitemap-all.xml'
    if not main_map.exists():
        main_map = pathlib.Path('sitemap-all.xml')
    if main_map.exists():
        for loc in re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', main_map.read_text(encoding='utf-8')):
            path = loc.split('msalah3003-blip.github.io', 1)[-1].strip('/')
            if not path:
                continue
            sec = path.split('/')[0]
            if sec and sec not in local:
                sibling[sec] = sibling.get(sec, 0) + 1
    lis = '\n'.join('<li><a href="/%s/all.html">%s</a> — %d صفحة</li>' % (s, html.escape(s), n)
                    for s, n in sections)
    if sibling:
        lis += '\n' + '\n'.join('<li><a href="/%s/">%s</a> — %d صفحة</li>' % (s, html.escape(s), n)
                                 for s, n in sorted(sibling.items(), key=lambda x: -x[1]))
    root = '\n'.join('<li><a href="/%s">%s</a></li>' % (f, html.escape(t)) for f, t in sorted(by.get('(الجذر)', [])))
    body = ('<h1>كل المقالات</h1><h2>الأقسام</h2><ul>%s</ul>'
            '<h2>صفحات الجذر</h2><ul>%s</ul>' % (lis, root))
    open(os.path.join(site, 'all-articles.html'), 'w', encoding='utf-8').write(
        shell('كل المقالات — عالم واحد', body))
    print('section hubs: %d, sibling sections listed: %d, root hub written, pages counted: %d'
          % (made, len(sibling), len(rows)))


if __name__ == '__main__':
    main()
