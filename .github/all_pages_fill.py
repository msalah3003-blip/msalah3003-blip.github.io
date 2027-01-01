#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""all_pages_fill.py — يملا الفجوة في all-pages.html (#1661).

all-pages.html هو الفهرس اللي الزائر بيشوفه، وall-urls.html هو اللي البوابة بتفحصه.
اتنين بغرضين، وحراسة واحد بس خلّت التاني يتدهور: ٦٧٤ صفحة indexable كانت غايبة عن
all-pages.html والبناء ناجح.

السكربت بيمشي على الشجرة المستضافة، وبيضيف كل صفحة indexable مش موجودة في
all-pages.html جوه بلوك واحد معلّم بـ`<!-- all-pages-extra -->`. الإضافة مرة واحدة،
فالتشغيل التاني مايغيّرش حاجة.

مش بيفشل البناء: لو حصل استثناء بيطلع تحذير وبيرجع 0.
"""
import pathlib
import re
import sys

HREF = re.compile(r'<li><a href="([^"]+)">', re.I)
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', re.I)
EXEMPT = re.compile(r'(^|/)(all-urls(-\d+)?|all-articles|all|all-pages(-\d+)?|feed|404)\.html$')
ANCHOR = '<!-- all-pages-extra -->'


def norm(u):
    return u.rstrip('/') + '/' if not u.endswith('.html') else u


def main():
    try:
        site = pathlib.Path(sys.argv[sys.argv.index('--site') + 1])
        target = site / 'all-pages.html'
        if not target.exists():
            print('all-pages-fill: no all-pages.html — nothing to fill')
            return 0
        html = target.read_text(encoding='utf-8', errors='surrogateescape')
        if ANCHOR in html:
            print('all-pages-fill: already filled')
            return 0
        linked = {norm(m) for m in HREF.findall(html)}
        rows = []
        for p in sorted(site.rglob('*.html')):
            rel = p.relative_to(site).as_posix()
            if EXEMPT.search(rel) or rel.startswith(('_design/', 'print/', '_src/')):
                continue
            head = p.read_text(encoding='utf-8', errors='surrogateescape')[:8000]
            if NOINDEX.search(head):
                continue
            url = '/' + (rel[:-len('index.html')] if rel.endswith('index.html') else rel)
            if norm(url) in linked:
                continue
            m = re.search(r'<title>(.*?)</title>', head, re.S)
            title = re.sub(r'\s+', ' ', m.group(1)).strip()[:90] if m else rel
            rows.append((url, title))
        if not rows:
            print('all-pages-fill: nothing missing')
            return 0
        items = ''.join('<li><a href="%s">%s</a></li>' % (u, t.replace('&', '&amp;').replace('<', '&lt;'))
                        for u, t in rows)
        block = (ANCHOR + '\n<section class="allpages-extra"><h2>صفحات تانية على الموقع'
                 ' <span class="n">%d</span></h2><ul class="alllist">%s</ul></section>\n'
                 % (len(rows), items))
        if '</main>' in html:
            html = html.replace('</main>', block + '</main>', 1)
        else:
            html = html.replace('</body>', block + '</body>', 1)
        target.write_text(html, encoding='utf-8', errors='surrogateescape')
        print('all-pages-fill: added %d page(s) missing from all-pages.html' % len(rows))
        return 0
    except Exception as exc:
        print('::warning title=all-pages-fill::skipped: %r' % (exc,))
        return 0


if __name__ == '__main__':
    sys.exit(main())
