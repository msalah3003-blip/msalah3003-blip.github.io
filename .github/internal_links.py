#!/usr/bin/env python3
"""Give every published page an internal link, at publish time.

Main 09:56 (A-04's numbers): 2,501 pages (80.9%) had no internal link, 9 of 88
sections were linked from the home page, /dawak/ linked 2 of 58 and /molakhas/ 1 of
1,127. Google served zero visits in seven days.

This runs on the built artifact (_site), after the generators and before the deploy,
for the same reason the ad strip does: a generator that runs later cannot take the
links away again.

What it does
  1. the home page links every section that exists, with its page count;
  2. every section root lists all of its pages, 60 to a page, with prev/next;
  3. every page it creates links back to its section root.

Usage:  python3 .github/internal_links.py _site [--report]
"""
import html
import os
import re
import sys

PER_PAGE = 60
SKIP = {'.git', '_site', '.github', 'node_modules', 'assets', 'data', 'go', '_src',
        'empire-app', 'ala-ras-build', 'sitemaps', 'og', 'img', 'fonts', 'css', 'js'}
ROOT_MARK = ('<!-- all-sections:start -->', '<!-- all-sections:end -->')


def is_section(base, name):
    if name in SKIP or name.startswith('.'):
        return False
    return os.path.isfile(os.path.join(base, name, 'index.html'))


def pages_in(base, name):
    """Every page under a section, subdirectories included, as paths from the root."""
    out = []
    root = os.path.join(base, name)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith('.'))
        for f in sorted(filenames):
            if not f.endswith('.html') or f == 'index-all.html':
                continue
            if re.match(r'^page-\d+\.html$', f):
                continue
            rel = os.path.relpath(os.path.join(dirpath, f), base).replace(os.sep, '/')
            if rel == name + '/index.html':  # the section root links the list, not itself
                continue
            out.append(rel)
    return sorted(out)


def title_of(path):
    try:
        head = open(path, encoding='utf-8', errors='ignore').read(4000)
    except OSError:
        return None
    m = re.search(r'<title[^>]*>(.*?)</title>', head, re.S | re.I)
    if not m:
        return None
    t = html.unescape(re.sub(r'\s+', ' ', m.group(1))).strip()
    return t[:80] or None


def section_list_block(sections, base):
    rows = []
    for name, count in sections:
        t = title_of(os.path.join(base, name, 'index.html')) or name
        label = t.split('—')[0].split('|')[0].strip() or name
        rows.append('<li><a href="/%s/">%s</a> <span class="n">%d</span></li>'
                    % (html.escape(name), html.escape(label), count))
    return (ROOT_MARK[0] + '\n<nav class="all-sections" aria-label="كل الأقسام">'
            '<h2>كل الأقسام (%d)</h2><ul>\n' % len(sections)
            + '\n'.join(rows) + '\n</ul></nav>\n' + ROOT_MARK[1])


def insert_block(page, block):
    s = open(page, encoding='utf-8', errors='ignore').read()
    if ROOT_MARK[0] in s:
        return re.sub(re.escape(ROOT_MARK[0]) + r'.*?' + re.escape(ROOT_MARK[1]), block, s, flags=re.S)
    for anchor in ('</main>', '<footer', '</body>'):
        i = s.find(anchor)
        if i >= 0:
            return s[:i] + block + '\n' + s[i:]
    return s + block


def page_shell(base, base_section_index, section, n, total, items, prev_href, next_href):
    src = open(base_section_index, encoding='utf-8', errors='ignore').read()
    title = title_of(base_section_index) or section
    head_m = re.search(r'<head[^>]*>.*?</head>', src, re.S | re.I)
    head = head_m.group(0) if head_m else '<head><meta charset="utf-8"></head>'
    head = re.sub(r'<link[^>]+rel=["\']canonical["\'][^>]*>', '', head, flags=re.I)
    lis = '\n'.join('<li><a href="/%s">%s</a></li>'
                    % (html.escape(f), html.escape(title_of(os.path.join(base, f)) or f))
                    for f in items)
    nav = ['<a href="/%s/">الأول</a>' % html.escape(section)]
    if prev_href:
        nav.append('<a href="%s" rel="prev">السابق</a>' % prev_href)
    nav.append('<span>صفحة %d من %d</span>' % (n, total))
    if next_href:
        nav.append('<a href="%s" rel="next">التالي</a>' % next_href)
    return ('<!doctype html><html lang="ar" dir="rtl">' + head +
            '<body><main class="wrap"><h1>%s — صفحة %d من %d</h1>'
            '<p>كل صفحة في القسم، %d في الصفحة.</p><ol class="allpages">%s</ol>'
            '<nav class="pager">%s</nav></main></body></html>'
            % (html.escape(title.split('—')[0].strip() or section), n, total, PER_PAGE, lis, ' · '.join(nav)))


def main():
    base = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else '_site'
    report = '--report' in sys.argv
    if not os.path.isdir(base):
        print('no %s directory' % base)
        return 2
    sections = []
    for name in sorted(os.listdir(base)):
        rel = os.path.join(base, name)
        if os.path.isdir(rel) and is_section(base, name):
            sections.append((name, len(pages_in(base, name)) + 1))
    home = os.path.join(base, 'index.html')
    if os.path.isfile(home):
        open(home, 'w', encoding='utf-8').write(insert_block(home, section_list_block(sections, base)))
    made = 0
    for name, count in sections:
        rel = os.path.join(base, name)
        files = pages_in(base, name)
        if not files:
            continue
        chunks = [files[i:i + PER_PAGE] for i in range(0, len(files), PER_PAGE)]
        total = len(chunks)
        for i, chunk in enumerate(chunks, 1):
            href = '/%s/page-%d.html' % (name, i) if i > 1 else '/%s/' % name
            prev_href = ('/%s/page-%d.html' % (name, i - 1)) if i > 2 else (None if i <= 1 else '/%s/' % name)
            next_href = '/%s/page-%d.html' % (name, i + 1) if i < total else None
            out = page_shell(base, os.path.join(rel, 'index.html'), name, i, total, chunk, prev_href, next_href)
            dest = os.path.join(rel, 'page-%d.html' % i) if i > 1 else os.path.join(rel, 'index-all.html')
            open(dest, 'w', encoding='utf-8').write(out)
            made += 1
        # the section root points at its own full list
        idx = os.path.join(rel, 'index.html')
        s = open(idx, encoding='utf-8', errors='ignore').read()
        link = '<p class="allpages-link"><a href="/%s/index-all.html">كل صفحات القسم (%d)</a></p>' % (name, len(files) + 1)
        if 'index-all.html' not in s:
            for anchor in ('</main>', '<footer', '</body>'):
                j = s.find(anchor)
                if j >= 0:
                    s = s[:j] + link + '\n' + s[j:]
                    break
            open(idx, 'w', encoding='utf-8').write(s)
    if report:
        linked = sum(c for _, c in sections)
        print('sections linked from home: %d' % len(sections))
        print('section pages reachable through a section list: %d' % linked)
        print('list pages written: %d' % made)
    return 0


if __name__ == '__main__':
    sys.exit(main())
