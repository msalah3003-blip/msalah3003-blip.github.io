SECTION_HEAD = {
    # عنوان الصفحة والـh1 لكل قسم، بلغة القسم كاملة. ممنوع أي أثر لاسم الفولدر:
    # "كل مقالات es" كان عنوان صفحة إسبانية، و"كل مقالات al-aqeedah" عنوان عربي بسلاج إنجليزي.
    'es': 'Todos los artículos',
    'en': 'All articles',
    'fr': 'Tous les articles',
    'de': 'Alle Artikel',
    'deep-depths': 'كل مقالات قسم الأعماق',
    'water-atlas': 'كل مقالات قسم أطلس الماء العربي',
    'al-aqeedah': 'كل مقالات قسم العقيدة',
}

SECTION_DESC = {
    'en': ('Every article on the site in one page, with the title and the direct link, '
           'updated whenever a new article is published.'),
    # وصف <القسم>/all.html لكل قسم ليه نسخته. القسم اللي مش هنا بياخد السطر العام.
    'deep-depths': ('كل مقالات قسم الأعماق: الشعاب المرجانية مدن مش صخور، وأعمق نقطة في المحيط '
                    'وليه المية هناك مش بتغلي، والحبار العملاق بعين بحجم طبق، والحوت اللي بيموت '
                    'بيفتح مطعم في القاع. كل مقال بعنوانه ولينكه المباشر.'),
    'water-atlas': ('كل مقالات أطلس الماء العربي: بحر قزوين بحر ولا بحيرة، وتحلية المية وطاقتها، '
                    'ومية العالم المتجمدة في الجليد، والنيل اللي بيقطع صحرا، وقناة تحت الأرض بقالها '
                    'ألفين سنة. كل مقال بعنوانه ولينكه المباشر.'),
}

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
import urllib.parse

# 2026-12-29 01:18 (main): `all` joins the skip list - /SECTION/all.html was linking to itself
# from the hub it lives on. /SECTION/all/ is the archive; the .html twin is a redirect.
SKIP = re.compile(r'(^|/)(404|all|all-pages(-\d+)?|index-all|page-\d+|all-articles|feed)\.html$')
SKIP_DIRS = ('.github/', '_site/', 'node_modules/', 'assets/', 'ala-ras-build/', '_src/', 'data/')
fin_host = 'https://msalah3003-blip.github.io'

# 2027-01-02: قسم اندمج في موقع «هندسة» الموحّد — أرشيف القسم بيعلن المسار المدموج، مش مسار
# القسم القديم. الأقسام اللي مش في الخريطة (لسه ما اندمجتش) بتفضل على مسارها زي الأول.
MERGED_SECTIONS = {
    'green-building': '/handasa/green-building/all.html',
    'water-atlas': '/handasa/water-atlas/all.html',
    'reference': '/handasa/reference/all.html',
}


def archive_url(sec, host):
    """مسار أرشيف القسم: المسار المدموج لو القسم في الخريطة، وإلا مسار القسم على الموقع."""
    p = MERGED_SECTIONS.get(sec)
    return (host + p) if p else '%s/%s/all.html' % (host, sec)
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


def shell(title, body, desc='', canonical=''):
    # 2026-12-28 (main 15:28): every hub page was written with a title and no description at all.
    # A hub with no description is the one page a search result shows with nothing under the link.
    d = '<meta name="description" content="%s">' % html.escape(desc, quote=True) if desc else ''
    # 2026-12-28 18:28 (main): the hub pages carried no canonical at all. Each one names itself.
    c = '<link rel="canonical" href="%s">' % html.escape(canonical, quote=True) if canonical else ''
    # 2026-12-28 18:41 (main): the hubs carried no og tags at all, so a shared link showed no card.
    # Same title/description as the page, a section image when the brand set has one, and the url.
    og = ''
    if canonical:
        sec = canonical.rstrip('/').split('/')[-2] if canonical.rstrip('/').endswith('all.html') else ''
        img = os.path.join('assets', 'brand', 'og-%s-1200x630.png' % sec) if sec else ''
        if not img or not os.path.isfile(img):
            img = os.path.join('assets', 'brand', 'og-about-1200x630.png')
        og = ('<meta property="og:type" content="website">'
              '<meta property="og:title" content="%s">'
              '<meta property="og:url" content="%s">'
              '<meta property="og:image" content="%s/%s">'
              '<meta name="twitter:card" content="summary_large_image">'
              % (html.escape(title, quote=True), html.escape(canonical, quote=True), fin_host, img.replace(os.sep, '/')))
        if desc:
            og += ('<meta property="og:description" content="%s">'
                   '<meta name="twitter:description" content="%s">'
                   % (html.escape(desc, quote=True), html.escape(desc, quote=True)))
    return ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>%s</title>%s%s%s<meta name="robots" content="index,follow">%s</head><body>'
            '<p><a href="/">الرئيسية</a> · <a href="/all-articles.html">كل الأقسام</a></p>%s'
            '<p style="margin-top:30px;font-size:13px;color:#666">آخر تحديث: ٢٦ ديسمبر ٢٠٢٦</p>'
            '</body></html>' % (title, d, c, og, STYLE, body))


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
        # 2026-12-27 00:23: the hrefs were raw Arabic paths. A browser encodes them, a crawler that
        # takes the href literally gets an error - 41 ala-ras trends pages measured unreachable for
        # exactly that reason. Encode the path, and collapse index.html to the directory.
        def href_of(f):
            u = '/' + f
            if u.endswith('/index.html'):
                u = u[:-len('index.html')]
            return urllib.parse.quote(u, safe="/-._~")
        lis = '\n'.join('<li><a href="%s">%s</a></li>' % (href_of(f), html.escape(t)) for f, t in items)
        sec_head = SECTION_HEAD.get(sec)
        if not sec_head:
            # no hand-written head: use the section's own Arabic title, never the folder name.
            idx_head = os.path.join(site, sec, 'index.html')
            cand = ''
            if os.path.exists(idx_head):
                with open(idx_head, encoding='utf-8') as fh:
                    mt = re.search(r'<title>(.*?)</title>', fh.read(4000), re.S)
                if mt:
                    cand = re.sub(r'\s*[|·—-]\s*[^|·—-]{0,40}$', '', mt.group(1)).strip()
            sec_head = cand if cand and not re.search(r'[A-Za-z]{3,}', cand) else 'كل مقالات هذا القسم'
        body = ('<h1>%s</h1><p>%d صفحة.</p><ul>%s</ul>' % (html.escape(sec_head), len(items), lis))
        d = os.path.join(site, sec)
        os.makedirs(d, exist_ok=True)
        if sec == 'es':
            # 2026-12-28 (agent-01MAVAQEGFY027E91946DHW2GY): the es hub is a Spanish page and carried
            # the generic Arabic line, with a count that drifts. Its own description, no count.
            desc = ('Todos los artículos del sitio en una sola página, con el título y el enlace directo, '
                    'actualizada cada vez que se publica un artículo nuevo.')
        elif sec == 'fr':
            desc = ('Tous les articles du site sur une seule page, avec le titre et le lien direct, '
                    'mise à jour à chaque nouvel article publié.')
        elif sec == 'de':
            desc = ('Alle Artikel der Website auf einer Seite, mit Titel und direktem Link, aktualisiert, '
                    'sobald ein neuer Artikel erscheint.')
        elif sec == 'al-aqeedah':
            desc = ('كل مقالات قسم العقيدة بالدليل، ١١ صفحة: تفسير سور قصيرة، ومعنى الشهادة وشروطها، '
                    'والفرق بين النبي والرسول، ومصادر الصور ورخصها. كل مسألة بدليلها.')
        elif sec in SECTION_DESC:
            # 2026-12-28 (main): the two hubs fell through to the generic line, which put the raw
            # English slug inside Arabic copy ("كل مقالات قسم deep-depths"). Each section that has
            # its own copy gets it here; no count, because a count drifts and the list below is
            # already the index.
            desc = SECTION_DESC[sec]
        else:
            # 2026-12-28 (main): no generated string may mix Arabic copy with an English slug.
            # A section without its own description takes its Arabic name from its own index
            # page, not from the folder name. The folder name is only a last resort.
            title = ''
            idx = os.path.join(site, sec, 'index.html')
            if os.path.exists(idx):
                with open(idx, encoding='utf-8') as fh:
                    head = fh.read(4000)
                mt = re.search(r'<title>(.*?)</title>', head, re.S)
                if mt:
                    title = re.sub(r'\s*[|·—-]\s*[^|·—-]{0,40}$', '', mt.group(1)).strip()
            if title and not re.search(r'[A-Za-z]{3,}', title):
                desc = '%s — كل المقالات في صفحة واحدة بالعنوان واللينك المباشر، محدَّثة كل ما ينشر مقال جديد.' % title
            else:
                desc = 'كل مقالات هذا القسم في صفحة واحدة: %d صفحة بالعنوان واللينك، محدَّثة.' % len(items)
        # 2026-12-29 01:18 (main): one archive per section. A section whose builder already writes
        # its archive at all/index.html (ala-ras-kol-daqiqa) must not also get a full all.html page -
        # two archives of the same content, both index,follow, both in the sitemap. The .html twin
        # becomes a redirect to the archive: same URL people may already hold, one page in the index.
        if os.path.exists(os.path.join(d, 'all', 'index.html')):
            open(os.path.join(d, 'all.html'), 'w', encoding='utf-8').write(
                '<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
                '<title>كل الصفحات — %s</title>'
                '<meta name="robots" content="noindex, follow">'
                '<link rel="canonical" href="%s/%s/all/">'
                '<meta http-equiv="refresh" content="0; url=/%s/all/">'
                "<script>location.replace('/%s/all/')</script>"
                '</head><body><p><a href="/%s/all/">كل الصفحات</a></p></body></html>'
                % (html.escape(sec_head), fin_host, sec, sec, sec, sec))
            made += 1
            continue
        open(os.path.join(d, 'all.html'), 'w', encoding='utf-8').write(
            shell(sec_head, body, desc, archive_url(sec, fin_host)))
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
    # Every url in the map gets one inbound link from the domain root, 200 to a page. A section
    # whose own index is thin (market lists 17 of 105, ala-ras 60 of 172) still becomes reachable.
    all_urls = []
    seen_u = set()
    if main_map.exists():
        for loc in re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', main_map.read_text(encoding='utf-8')):
            u = loc.replace(fin_host, '')
            if u and u not in seen_u:
                seen_u.add(u)
                all_urls.append(u)
    # 2026-12-27 04:01: the map is rebuilt once a day, so pages published in this same run were
    # absent from the index - sixteen of them, found by check_url_index.py on the first deploy.
    # The staged tree is the truth: union it in, minus noindex pages and the generated list pages.
    staged = 0
    for f in sorted(pathlib.Path(site).rglob('*.html')):
        rel = f.relative_to(site).as_posix()
        if rel.startswith(('_design/', 'print/', '_src/')) or rel.split('/')[-1] in (
                'all.html', 'all-articles.html', 'all-pages.html', '404.html') or rel.startswith('all-pages-'):
            continue
        try:
            head = f.read_text(encoding='utf-8', errors='surrogateescape')[:8000]
        except OSError:
            continue
        if 'noindex' in head.lower():
            continue
        u = '/' + (rel[:-len('index.html')] if rel.endswith('index.html') else rel)
        if u not in seen_u:
            seen_u.add(u)
            all_urls.append(u)
            staged += 1
    if staged:
        print('url index: %d page(s) added from the staged tree, not yet in the map' % staged)
    all_urls.sort()
    CHUNK = 200
    chunks = [all_urls[i:i + CHUNK] for i in range(0, len(all_urls), CHUNK)]
    for n, chunk in enumerate(chunks, start=1):
        name = 'all-urls.html' if n == 1 else 'all-urls-%d.html' % n
        lis2 = '\n'.join('<li><a href="%s">%s</a></li>' % (html.escape(u), html.escape(u)) for u in chunk)
        # 2026-12-27 04:04: the pages chained forward only, so a crawler that landed on page 5 had
        # no way back and a reader could not tell how far the list ran. Both directions now, and the
        # page says how many urls the whole index carries.
        nav = []
        if n > 1:
            nav.append('<a href="%s">السابق</a>' % ('/all-urls.html' if n == 2 else '/all-urls-%d.html' % (n - 1)))
        if n < len(chunks):
            nav.append('<a href="/all-urls-%d.html">التالي</a>' % (n + 1))
        nxt = ('<p>%s</p>' % ' · '.join(nav)) if nav else ''
        body2 = ('<h1>كل روابط الموقع (%d)</h1><p>صفحة %d من %d — كل صفحة فيها %d رابط.</p><ul>%s</ul>%s'
                 % (len(all_urls), n, len(chunks), CHUNK, lis2, nxt))
        page = shell('كل روابط الموقع — %d' % n, body2).replace(
            '<meta name="robots" content="index,follow">',
            '<meta name="robots" content="noindex,follow">')
        open(os.path.join(site, name), 'w', encoding='utf-8').write(page)

    body = ('<h1>كل المقالات</h1><h2>الأقسام</h2><ul>%s</ul>'
            '<h2>صفحات الجذر</h2><ul>%s</ul>'
            '<h2>كل الروابط</h2><ul><li><a href="/all-urls.html">فهرس كامل لكل روابط الموقع — %d رابط</a></li></ul>'
            % (lis, root, len(all_urls)))
    open(os.path.join(site, 'all-articles.html'), 'w', encoding='utf-8').write(
        shell('كل المقالات — عالم واحد', body))
    print('section hubs: %d, sibling sections listed: %d, url index pages: %d (%d urls), pages counted: %d'
          % (made, len(sibling), len(chunks), len(all_urls), len(rows)))


if __name__ == '__main__':
    main()
