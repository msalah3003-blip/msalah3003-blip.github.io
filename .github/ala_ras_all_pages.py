#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rebuild ala-ras-kol-daqiqa/all-pages.html from the built tree, every publish.

مسار ١٠، وكيل ١٢٤ · 30/12: the section publishes hourly, so a hand-built index is a snapshot:
measured at 12:26, 4 pages published after the index was built had no inlink again. This step
rebuilds the index from the tree the build just wrote - the same source sitemap.xml is generated
from - so the number stays 0 instead of drifting.

Two rules, both asked for:
  * a scan that finds nothing never overwrites the good file. No sitemap, no pages, no write:
    the old index stays and the reason goes to the log.
  * the index never links to itself. A page that links itself counts as its own inlink and hides
    the orphan it was supposed to expose.

Usage: python3 ala_ras_all_pages.py --site ala-ras-kol-daqiqa
"""
import html
import pathlib
import urllib.parse
import re
import sys

BASE = 'https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/'
OUT = 'all-pages.html'
SKIP = {'all-pages.html', '404.html'}
TITLE = re.compile(r'<title[^>]*>(.*?)</title>', re.S | re.I)
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', re.I)

HEAD = '''<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>كل صفحات «على رأس كل دقيقة» — {n} صفحة | عالم واحد</title>
<meta name="description" content="فهرس كامل لكل صفحات قسم «على رأس كل دقيقة»: {n} صفحة بالعناوين، مرتّبة أبجديًا، مع روابط الأقسام.">
<meta name="robots" content="index,follow">
<link rel="canonical" href="{base}{out}">
<style>body{{font-family:system-ui,"Segoe UI",Tahoma,sans-serif;max-width:1080px;margin:0 auto;padding:22px 18px 60px;line-height:1.8;color:#1d1b16;background:#fff}}
h1{{font-size:1.5rem;line-height:1.4;margin:0 0 6px}}h2{{font-size:1.15rem;margin:28px 0 10px}}
p.lead{{color:#4a453a;margin:0 0 18px}}
ul{{margin:0;padding-inline-start:1.1em;columns:2;column-gap:28px}}
li{{margin:.25rem 0}}a{{color:#0f5c4a}}
@media(max-width:640px){{ul{{columns:1}}}}</style>
</head>
<body>
<h1>كل صفحات «على رأس كل دقيقة»</h1>
<p class="lead">{n} صفحة، مرتّبة أبجديًا بالعنوان. الصفحة دي موجودة عشان كل صفحة في القسم يكون لها لينك داخل الموقع، مش الخريطة بس. <a href="./">رجوع لقسم على رأس كل دقيقة</a>.</p>
<h2>الأقسام ({nq})</h2>
<ul>
{qlist}
</ul>
<h2>كل الصفحات ({na})</h2>
<ul>
{list}
</ul>
</body>
</html>
'''


def title_of(p):
    try:
        s = p.read_text(encoding='utf-8', errors='ignore')[:4000]
    except OSError:
        return None
    m = TITLE.search(s)
    if not m:
        return None
    t = html.unescape(re.sub(r'<[^>]+>', '', m.group(1)))
    t = re.sub(r'\s+', ' ', t).strip()
    return re.sub(r'\s*[·|—-]\s*(عالم واحد|على رأس كل دقيقة).*$', '', t).strip() or None


def is_hub(rel):
    return rel == 'index.html' or rel.endswith('/index.html') and '/qism/' in rel


def from_sitemap(site):
    """[(relpath, title, is_hub)] read from the tree's own sitemap.xml, in sitemap order."""
    sm = site / 'sitemap.xml'
    if not sm.exists():
        return []
    locs = re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', sm.read_text(encoding='utf-8', errors='ignore'))
    rows = []
    for u in locs:
        if not u.startswith(BASE):
            continue
        rel = urllib.parse.unquote(u[len(BASE):]) or 'index.html'
        if rel.endswith('/'):
            rel += 'index.html'
        f = site / rel
        try:
            if not f.exists():
                continue
        except OSError:
            # a name the filesystem refuses (too long, encoded) is not a page this index can link
            continue
        t = title_of(f)
        if not t:
            continue
        rows.append((rel, t, is_hub(rel)))
    return rows


def from_tree(site):
    """Fallback: every indexable page in the tree, when the sitemap is missing or empty."""
    rows = []
    for p in sorted(site.rglob('*.html')):
        rel = p.relative_to(site).as_posix()
        if rel in SKIP or rel.startswith(('img/', '_design/')):
            continue
        head = p.read_text(encoding='utf-8', errors='ignore')[:8000]
        if NOINDEX.search(head):
            continue
        t = title_of(p)
        if not t:
            continue
        rows.append((rel, t, is_hub(rel)))
    return rows


NAV = re.compile(r'<a class="s idx" href="((?:\.\./)*)all/">كل الصفحات</a>')


def ensure_nav(site):
    """Put the index link in the section nav of every page that carries the nav.

    The nav is written by the build (tools/render_design.py). Editing the builder is the other half
    of this fix and it is not in this patch, so the link is added to the built pages here instead:
    this step runs after every build, so the link cannot be lost by a rebuild. A page that already
    has it is left alone; a page without the nav anchor is left alone too.
    """
    done = 0
    for p in sorted(site.rglob('*.html')):
        if p.name == OUT:
            continue
        s = p.read_text(encoding='utf-8', errors='surrogateescape')
        if 'all-pages.html' in s:
            continue
        m = NAV.search(s)
        if not m:
            continue
        link = m.group(0) + '<a class="s idx" href="%sall-pages.html">الفهرس الكامل</a>' % m.group(1)
        p.write_text(s[:m.start()] + link + s[m.end():], encoding='utf-8', errors='surrogateescape')
        done += 1
    print('all-pages: nav link added to %d page(s)' % done)
    return done


def main():
    site = pathlib.Path(sys.argv[sys.argv.index('--site') + 1]).resolve()
    rows = from_sitemap(site)
    src = 'sitemap.xml'
    if not rows:
        rows = from_tree(site)
        src = 'tree scan (sitemap missing or empty)'
    rows = [r for r in rows if r[0] != OUT]          # never link the index to itself
    if not rows:
        print('all-pages: 0 pages from %s under %s - old index left untouched' % (src, site))
        return 1
    hubs = sorted([r for r in rows if r[2]], key=lambda x: x[1])
    arts = sorted([r for r in rows if not r[2]], key=lambda x: x[1])
    li = lambda rs: '\n'.join('<li><a href="%s">%s</a></li>' % (html.escape(r[0]), html.escape(r[1])) for r in rs)
    page = HEAD.format(n=len(rows), nq=len(hubs), na=len(arts), base=BASE, out=OUT,
                       qlist=li(hubs), list=li(arts))
    tmp = site / (OUT + '.tmp')
    tmp.write_text(page, encoding='utf-8')
    tmp.replace(site / OUT)
    print('all-pages: wrote %d links from %s (%d sections + %d pages)' % (len(rows), src, len(hubs), len(arts)))
    ensure_nav(site)
    return 0


if __name__ == '__main__':
    sys.exit(main())
