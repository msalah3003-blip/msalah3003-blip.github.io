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
  3. every page it creates links back to its section root;
  4. /all-pages.html is rebuilt on every publish as the full index of every page the
     sitemap declares, grouped by section (main 10:32: the deploy used to overwrite
     the 174 KB index at that path with the 3.9 KB catch-all list, so readers got a
     stub where the repo had the index);
  5. every published page ends with a link to that index.

Usage:  python3 .github/internal_links.py _site [--report]
"""
import datetime
import html
import os
import re
import subprocess
import sys

PER_PAGE = 60
FOOT_MARK = '<!-- allpages-foot -->'
SIB_MARK = '<!-- siblings -->'
CATCHALL_SKIP = ('android/',)  # app assets, not pages of the site
SKIP = {'.git', '_site', '.github', 'node_modules', 'assets', 'data', 'go', '_src',
        'empire-app', 'ala-ras-build', 'sitemaps', 'og', 'img', 'fonts', 'css', 'js', '_design'}
ROOT_MARK = ('<!-- all-sections:start -->', '<!-- all-sections:end -->')

# 2026-12-30 (A-119): the home page linked /adawatik/index-all.html, which is served 404 — measured
# on the live page. adawatik is a mirrored section: its index.html lives on the published branch and
# never reaches _site, so "no index.html here" does not mean "no index there". A mirrored section
# gets its own root, never the generated catch-all list.
MIRRORED_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mirrored-dirs.txt')
try:
    MIRRORED = {l.strip() for l in open(MIRRORED_FILE, encoding='utf-8')
                if l.strip() and not l.strip().startswith('#')}
except OSError:
    MIRRORED = set()


# 2027-01-02: a mirrored section has no files in the staged site, so title_of() finds nothing and
# the home page printed the raw slug - an English folder name in an Arabic list. The five that were
# already mirrored never showed this because they were reached through the section walk; the ones
# added today are only ever listed from MIRRORED. Labels live here, one line each, no network call
# at build time.
MIRRORED_LABELS = {
    'qasas-al-anbiya': 'قصص الأنبياء بالدليل',
    'arabic-animal-world': 'عالم الحيوان بالعربي',
    'brands': 'كل المواقع والقنوات',
    'fb-groups': 'بوستات جروبات فيسبوك',
    'fiqh-bebasata': 'فقه ببساطة',
    'khatawat-alsafha': 'حلول كتب التقييمات',
    'laab': 'لعب — ألعاب قديمة',
    'lisan': 'لسان — امتحانات اللغات',
    'mokhtar-uloom': 'مختبر العلوم',
    'sharh-bebasata': 'شروحات ببساطة — حاسبات وتجارب',
    'simple-explainers': 'شروحات ببساطة — فيزياء وقراءة',
    'trend-engine': 'نبض الترند',
    'waraqat-nahw': 'أوراق عمل نحو',
}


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


def direct_pages(base, rel):
    """The pages that sit in this folder itself (sub-folders get their own list)."""
    out = []
    try:
        names = sorted(os.listdir(os.path.join(base, rel)))
    except OSError:
        return out
    for f in names:
        if not f.endswith('.html') or f in ('index-all.html',):
            continue
        if re.match(r'^(page-\d+|all-pages(-\d+)?)\.html$', f):
            continue
        if f == 'index.html' and rel == '.':
            continue
        # 2027-01-02: a folder whose index.html is a redirect is not a section. It used to count,
        # so the home page carried a link to a stub next to the real page it points at - measured:
        # /qisas-al-anbiya/ (104 words) linked beside /qasas-al-anbiya/ (1546 words), and the same
        # shape repeats for the 17 /lang/ exam stubs. A redirect belongs in the canonical page's
        # link, not in a second one of its own.
        if f == 'index.html' and _is_redirect(os.path.join(base, rel, f)):
            continue
        out.append((rel + '/' + f).lstrip('./'))
    return out


def _is_redirect(path):
    try:
        head = open(path, encoding='utf-8', errors='ignore').read(2000)
    except OSError:
        return False
    return bool(re.search(r'http-equiv=["\']?refresh', head, re.I))


def find_sections(base, depth=2):
    """Every folder up to `depth` levels deep that holds pages of its own."""
    out = []
    for dirpath, dirnames, filenames in os.walk(base):
        rel = os.path.relpath(dirpath, base).replace(os.sep, '/')
        if rel == '.':
            dirnames[:] = [d for d in dirnames if d not in SKIP and not d.startswith('.')
                           and not any(d.startswith(x) for x in CATCHALL_SKIP)]
            continue
        if rel.count('/') + 1 > depth:
            dirnames[:] = []
            continue
        dirnames[:] = [d for d in dirnames if d not in SKIP and not d.startswith('.')]
        pages = direct_pages(base, rel)
        if pages:
            out.append((rel, len(pages)))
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


# main, 2026-12-29 10:37: the home page linked to /adawatik/ and stopped there, so the calculators
# and the price pages - the most useful pages on the site, built to answer a question in one screen -
# had zero links from the front page. The adawatik pages live in their own repo and are served from
# its own map, so the list is read from that map at build time, never stored here.
ADW_MAP = 'https://msalah3003-blip.github.io/adawatik/sitemap.xml'
ADW_SKIP = ('about', 'contact', 'privacy', 'disclosure', 'credits', 'how-we-pick', 'all', 'index')


def adawatik_tools(limit=40):
    """The adawatik pages a reader would want from the front page: tools and prices."""
    import urllib.request
    try:
        req = urllib.request.Request(ADW_MAP, headers={'User-Agent': 'Mozilla/5.0 (internal_links)'})
        xml = urllib.request.urlopen(req, timeout=20).read().decode('utf-8', 'replace')
    except Exception as exc:  # noqa: BLE001 - a map that cannot be read adds nothing, and never fails the build
        print('adawatik tools: the section map did not answer (%s), so the front page keeps the '
              'section link only' % exc)
        return []
    out = []
    for loc in re.findall(r'<loc>([^<]+)</loc>', xml):
        path = loc.split('msalah3003-blip.github.io', 1)[-1].strip('/')
        if not path.startswith('adawatik/') or not path.endswith('.html'):
            continue
        slug = path.rsplit('/', 1)[-1][:-len('.html')]
        if slug in ADW_SKIP:
            continue
        if '/en/' in path or '/ar/' in path:
            continue          # the translated twins of the same tool: one link each is enough
        out.append(('/' + path, slug))
    # Prices first: they answer a number today, which is what a front-page link is for. Then the
    # tools a reader is most likely to want, by name, and only then the rest alphabetically - an
    # alphabetical cut is how 'electricity-price' fell off the end of the list.
    KEY = ('price-eur', 'price-sar', 'electricity-price', 'electricity-bill', 'gold', 'currency',
           'bmi', 'bmr', 'pregnancy', 'loan', 'car-loan', 'net-salary', 'zakat', 'age', 'discount',
           'vat', 'compound-interest', 'credit-card', 'salary', 'inheritance')

    def rank(sl):
        if sl.startswith('price-'):
            return (0, sl)
        if sl in KEY:
            return (1, '%02d' % KEY.index(sl))
        return (2, sl)
    out.sort(key=lambda s: rank(s[1]))
    return out[:limit]


def section_list_block(sections, base):
    rows = []
    tools = adawatik_tools()
    for name, count in sections:
        t = title_of(os.path.join(base, name, 'index.html')) or name
        label = t.split('—')[0].split('|')[0].strip() or name
        has_root = os.path.isfile(os.path.join(base, name, 'index.html')) or name in MIRRORED
        root = '/%s/' % html.escape(name) if has_root else '/%s/index-all.html' % html.escape(name)
        # 2026-12-30 (A-119): a mirrored section's pages are not in _site, so this count is the two
        # files the repo happens to hold - the home page said "adawatik 2" while the sitemap lists
        # 127. No number beats a wrong number on a page Google shows.
        count_html = '' if name in MIRRORED else ' <span class="n">%d</span>' % count
        rows.append('<li><a href="%s">%s</a>%s</li>'
                    % (root, html.escape(label), count_html))
        if name == 'adawatik' and tools:
            sub = ''.join('<li><a href="%s">%s</a></li>' % (html.escape(h), html.escape(sl))
                          for h, sl in tools)
            rows.append('<li class="sub"><ul class="tools">%s</ul></li>' % sub)
    # 2026-12-30 (A-119): a mirrored section has no files in _site, so the loop above never sees it
    # and the home page left it out of «كل الأقسام» entirely - mozakra, oneworld-explained,
    # simple-science and thikaa: 204 pages served 200 with no link from the page Google shows.
    # Link them at their root, with no count (a count here would be measured on an empty folder).
    seen = {n for n, _ in sections}
    extra = sorted(MIRRORED - seen)
    for name in extra:
        label = MIRRORED_LABELS.get(name, name)
        rows.append('<li><a href="/%s/">%s</a></li>' % (html.escape(name), html.escape(label)))
    return (ROOT_MARK[0] + '\n<nav class="all-sections" aria-label="كل الأقسام">'
            '<h2>كل الأقسام (%d)</h2><ul>\n' % (len(sections) + len(extra))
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
    try:
        src = open(base_section_index, encoding='utf-8', errors='ignore').read()
    except OSError:
        src = ''  # a folder of pages with no index.html of its own: borrow nothing, keep it plain
    title = title_of(base_section_index) or section
    head_m = re.search(r'<head[^>]*>.*?</head>', src, re.S | re.I)
    head = head_m.group(0) if head_m else '<head><meta charset="utf-8"></head>'
    head = re.sub(r'<link[^>]+rel=["\']canonical["\'][^>]*>', '', head, flags=re.I)
    # 26 Dec 11:00 (A-14): these are navigation pages, not articles. noindex keeps them out of
    # the index (a 60-link page is thin) while follow passes the links through — the pages they
    # list are the ones that should be indexed.
    head = re.sub(r'<meta[^>]+name=["\']robots["\'][^>]*>', '', head, flags=re.I)
    head = head.replace('</head>', '<meta name="robots" content="noindex,follow"/></head>')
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


def reachable(base):
    from urllib.parse import unquote
    pages = set()
    for dp, dn, fn in os.walk(base):
        dn[:] = [d for d in dn if not d.startswith('.')]
        for f in fn:
            if f.endswith('.html'):
                pages.add(os.path.relpath(os.path.join(dp, f), base).replace(os.sep, '/'))

    def norm(h):
        h = h.split('#')[0].split('?')[0]
        if h.startswith(('http', '//', 'mailto:', 'javascript:')):
            return None
        h = h.lstrip('/')
        if h == '':
            h = 'index.html'
        if h.endswith('/'):
            h += 'index.html'
        return unquote(h)

    seen = {'index.html'} if os.path.isfile(os.path.join(base, 'index.html')) else set()
    stack = list(seen)
    while stack:
        cur = stack.pop()
        try:
            s = open(os.path.join(base, cur), encoding='utf-8', errors='ignore').read()
        except OSError:
            continue
        for h in re.findall(r'href="([^"]+)"', s):
            n = norm(h)
            if not n or n in seen or n not in pages:
                continue
            seen.add(n)
            stack.append(n)
    return pages, seen


def catch_all(base, pages, seen):
    """Any page the home page still cannot reach goes on a list at the root.

    molakhas measured 2,307 pages with 110 reachable: its pages sit in folders that have
    no index.html, so there is no section root to hang a list on. This is the floor: the
    rest of the site is listed and paginated at the root, and the home page links it.
    """
    left = sorted(p for p in pages - seen if not p.startswith(CATCHALL_SKIP))
    if not left:
        return 0
    chunks = [left[i:i + PER_PAGE] for i in range(0, len(left), PER_PAGE)]
    total = len(chunks)
    head = ('<head><meta charset="utf-8"><title>كل صفحات الموقع</title>'
            '<meta name="robots" content="noindex,follow"></head>')
    made = 0
    for i, chunk in enumerate(chunks, 1):
        lis = '\n'.join('<li><a href="/%s">%s</a></li>' % (html.escape(f), html.escape(f)) for f in chunk)
        nav = ['<a href="/all-pages.html">الأول</a>']
        if i > 1:
            nav.append('<a href="/%s" rel="prev">السابق</a>' % ('all-pages.html' if i == 2 else 'all-pages-%d.html' % (i - 1)))
        nav.append('<span>صفحة %d من %d</span>' % (i, total))
        if i < total:
            nav.append('<a href="/all-pages-%d.html" rel="next">التالي</a>' % (i + 1))
        out = ('<!doctype html><html lang="ar" dir="rtl">' + head + '<body><main class="wrap">'
               '<h1>كل صفحات الموقع — صفحة %d من %d</h1><ol>%s</ol><nav>%s</nav></main></body></html>'
               % (i, total, lis, ' · '.join(nav)))
        # /all-pages.html belongs to full_index(): this catch-all starts at -2 and never touches it.
        # main 11:03 — passing first_name=None here made `(None or 'all-pages.html')` the name of
        # chunk 1, so a 40-link catch-all overwrote the 1,022-link index on every build.
        name = 'all-pages-%d.html' % (i + 1)
        open(os.path.join(base, name), 'w', encoding='utf-8').write(out)
        made += 1
    return made


def sitemap_pages(base):
    """The pages the site declares to Google, as paths inside the built artifact."""
    import xml.etree.ElementTree as ET
    try:
        root = ET.parse(os.path.join(base, 'sitemap.xml')).getroot()
    except Exception:
        return []
    out = set()
    for el in root.iter():
        if not el.tag.endswith('loc') or not el.text:
            continue
        u = el.text.strip().split('#')[0].split('?')[0]
        m = re.match(r'https?://[^/]+/(.*)$', u)
        p = m.group(1) if m else u.lstrip('/')
        if p == '' or p.endswith('/'):
            p += 'index.html'
        if os.path.isfile(os.path.join(base, p)):
            out.add(p)
    return sorted(out)


def full_index(base, sections):
    """Rebuild /all-pages.html as the full index of the sitemap's pages.

    main 10:32: the deploy overwrote the hand-built 174 KB index at this path with the
    3.9 KB catch-all, so the index the repo carries never reached a reader. The full
    index is written here on every publish instead, from the sitemap the site ships.
    """
    pages = sitemap_pages(base)
    if not pages:
        return 0
    label = {}
    for name, _count in sections:
        t = title_of(os.path.join(base, name, 'index.html')) or name
        label[name] = re.split(r'\s*[—|:·]\s*', t)[0].strip()[:40] or name
    groups = {}
    for p in pages:
        groups.setdefault(p.split('/')[0] if '/' in p else '', []).append(p)
    rows = []
    for top in sorted(groups, key=lambda t: (-len(groups[t]), t)):
        items = groups[top]
        head = label.get(top) or ('الصفحة الرئيسية' if top == '' else top)
        rows.append('<h2>%s <span class="n">%d</span></h2>\n<ol>' % (html.escape(head), len(items)))
        for p in items:
            t = title_of(os.path.join(base, p)) or p
            rows.append('<li><a href="/%s">%s</a></li>' % (html.escape(p), html.escape(t)))
        rows.append('</ol>')
    out = ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
           '<meta name="viewport" content="width=device-width, initial-scale=1">'
           '<title>كل صفحات الموقع</title>'
           '<meta name="description" content="فهرس كامل لكل صفحة على الموقع، مرتبة في %d قسمًا.">'
           '<meta name="robots" content="noindex,follow">'
           '<link rel="canonical" href="https://msalah3003-blip.github.io/all-pages.html">'
           '<style>body{font-family:system-ui,"Segoe UI",Tahoma,sans-serif;margin:0 auto;max-width:60rem;'
           'padding:1.2rem;line-height:1.7}h1{font-size:1.4rem}h2{font-size:1.05rem;margin:1.4rem 0 .3rem;'
           'border-bottom:1px solid #ddd;padding-bottom:.2rem}h2 .n{color:#777;font-weight:400;font-size:.85em}'
           'ol{margin:.2rem 0;padding-inline-start:1.4rem}a{color:#0b57a4;text-decoration:none}'
           'a:hover{text-decoration:underline}</style></head><body>'
           '<h1>كل صفحات الموقع</h1><p>مرتبة في %d قسمًا.</p>%s</body></html>'
           % (len(groups), len(groups), '\n'.join(rows)))
    open(os.path.join(base, 'all-pages.html'), 'w', encoding='utf-8').write(out)
    return len(pages)


def add_footer_link(base, total):
    """End every published page with a link to the full index, and give every
    content page three direct links to its siblings.

    Board #826 (26 Dec 12:03): a content page carried exactly one internal link,
    so the crawler arrived through the paginated list pages and met near-identical
    pages. Siblings are chosen from the same directory, so the link points at the
    same subject rather than at a list.
    """
    link = ('%s<div class="allpages-foot" style="margin:0;padding:14px 16px;text-align:center;'
            'font-size:13px;line-height:1.6;direction:rtl">'
            '<a href="/all-pages.html" style="color:inherit;text-decoration:underline">'
            'كل صفحات الموقع</a></div>' % (FOOT_MARK,))
    skip = re.compile(r'^(all-pages(-\d+)?|index-all|page-\d+)\.html$')
    changed = 0
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if not d.startswith('.') and d not in SKIP]
        pages = sorted(f for f in filenames if f.endswith('.html') and not skip.match(f)
                       and f != 'index.html')
        for f in filenames:
            if not f.endswith('.html') or skip.match(f):
                continue
            p = os.path.join(dirpath, f)
            s = open(p, encoding='utf-8', errors='ignore').read()
            sibs = ''
            if SIB_MARK not in s and len(pages) > 1:
                k = pages.index(f) if f in pages else 0
                picked = [pages[(k + j) % len(pages)] for j in (1, 2, 3)]
                picked = [x for x in picked if x != f][:3]
                if picked:
                    rel = os.path.relpath(dirpath, base).replace(os.sep, '/')
                    rel = '' if rel == '.' else rel + '/'
                    items = []
                    for x in picked:
                        t = title_of(os.path.join(dirpath, x)) or x.rsplit('.', 1)[0]
                        items.append('<li style="margin:2px 0"><a href="/%s%s" '
                                     'style="color:inherit">%s</a></li>'
                                     % (rel, x, html.escape(t)))
                    sibs = ('%s<div class="siblings" style="margin:0;padding:10px 16px 14px;'
                            'font-size:13px;line-height:1.7;direction:rtl">'
                            '<div style="opacity:.75;margin-bottom:4px">اقرأ كمان</div>'
                            '<ul style="margin:0;padding-inline-start:18px">%s</ul></div>'
                            % (SIB_MARK, ''.join(items)))
            if FOOT_MARK in s or 'href="/all-pages.html"' in s:
                if sibs and SIB_MARK not in s:
                    j = s.rfind('</body>')
                    s = s[:j] + sibs + s[j:] if j >= 0 else s + sibs
                    open(p, 'w', encoding='utf-8').write(s)
                    changed += 1
                continue
            i = s.rfind('</footer>')
            if i < 0:
                i = s.rfind('</body>')
            block = link + sibs
            s = s[:i] + block + s[i:] if i >= 0 else s + block
            open(p, 'w', encoding='utf-8').write(s)
            changed += 1
    return changed


SITE_CARD = '/assets/brand/social-card-1200x630.png'


def share_cards(base):
    """Give every page a share card: og:image, og:title, twitter:card.

    Main 11:02: 410 pages share with an empty card, 270 also miss og:title and twitter:card.
    A link with no picture is a lost share, and sharing is distribution. A page that already
    declares its own image keeps it; the rest fall back to a 1200x630 card from their own
    section when one exists, and to the site card otherwise.
    """
    og_img = re.compile(r'property=["\']og:image["\']', re.I)
    og_ttl = re.compile(r'property=["\']og:title["\']', re.I)
    tw = re.compile(r'name=["\']twitter:card["\']', re.I)
    ttl = re.compile(r'<title[^>]*>(.*?)</title>', re.S | re.I)
    cards = {}
    fixed = 0
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if not d.startswith('.')]
        for f in filenames:
            if not f.endswith('.html'):
                continue
            path = os.path.join(dirpath, f)
            rel = os.path.relpath(path, base).replace(os.sep, '/')
            if re.match(r'^(all-pages(-\d+)?|index-all|page-\d+)\.html$', f):
                continue
            try:
                s = open(path, encoding='utf-8', errors='ignore').read()
            except OSError:
                continue
            if og_img.search(s) and og_ttl.search(s) and tw.search(s):
                continue
            top = rel.split('/')[0] if '/' in rel else ''
            img = SITE_CARD
            if top and top not in cards:
                found = None
                for cand in ('img/og', 'img/share', 'og', 'assets/og', 'img'):
                    d = os.path.join(base, top, cand)
                    if os.path.isdir(d):
                        for n in sorted(os.listdir(d)):
                            if n.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                                found = '/%s/%s/%s' % (top, cand, n)
                                break
                    if found:
                        break
                cards[top] = found
            if top:
                img = cards.get(top) or SITE_CARD
            add = []
            if not og_img.search(s):
                add.append('<meta property="og:image" content="https://msalah3003-blip.github.io%s"/>' % img)
                add.append('<meta property="og:image:width" content="1200"/><meta property="og:image:height" content="630"/>')
            if not og_ttl.search(s):
                m = ttl.search(s)
                t = html.unescape(re.sub(r'\s+', ' ', m.group(1)).strip()) if m else rel
                add.append('<meta property="og:title" content="%s"/>' % html.escape(t[:120], quote=True))
            if not tw.search(s):
                add.append('<meta name="twitter:card" content="summary_large_image"/>')
            if not add:
                continue
            if '</head>' in s:
                s = s.replace('</head>', '\n'.join(add) + '</head>', 1)
            else:
                s = '\n'.join(add) + s
            open(path, 'w', encoding='utf-8').write(s)
            fixed += 1
    return fixed


def sub_channels(base):
    """One page that reaches every /go/sub/ page, and a footer link to it.

    Main 11:00: 28 subscription pages had no internal link and no visit. The footer link goes
    on every page so a human reader can find them; the pages keep their noindex.
    """
    d = os.path.join(base, 'go', 'sub')
    if not os.path.isdir(d):
        return 0
    # each subscription page is go/sub/<handle>/index.html
    # 2026-12-28: the chooser listed every go/sub/ folder, so a channel with a second counter
    # folder (sub-<handle>-cm, the pinned-comment experiment) appeared twice and the reader had
    # no way to tell the two rows apart. The -cm folders keep their pages and their counters;
    # they just stop being a second row for a channel that is already listed.
    # 2026-12-28: two kinds of duplicate row showed up here.
    #  1. A channel with a second counter folder (sub-<handle>-cm, the pinned-comment experiment)
    #     was listed twice, and the reader could not tell the rows apart. The -cm folders keep
    #     their pages and their counters; they stop being a second row.
    #  2. Two folders can point at the same channel through the same counter key
    #     (the-world-explained / theworldexplainedar, ulum-basita / ulumbasitascience). Keep the
    #     first by name and drop the rest, so one channel is one row.
    names = sorted(n for n in os.listdir(d)
                   if os.path.isfile(os.path.join(d, n, 'index.html'))
                   and not n.endswith('-cm'))
    if not names:
        return 0
    seen_keys = set()
    kept = []
    for n in names:
        try:
            head = open(os.path.join(d, n, 'index.html'), encoding='utf-8', errors='ignore').read(6000)
        except OSError:
            head = ''
        mk = re.search(r'sub-[a-z0-9-]+', head)
        if mk:
            if mk.group(0) in seen_keys:
                continue
            seen_keys.add(mk.group(0))
        kept.append(n)
    names = kept
    rows = []
    for n in names:
        t = title_of(os.path.join(d, n, 'index.html')) or n
        rows.append('<li><a href="/go/sub/%s/">%s</a></li>' % (html.escape(n), html.escape(t)))
    out = ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
           '<meta name="viewport" content="width=device-width, initial-scale=1">'
           '<title>قنوات الاشتراك (%d)</title>'
           '<meta name="robots" content="noindex,follow"/>'
           '<style>body{font-family:system-ui,"Segoe UI",Tahoma,sans-serif;margin:0 auto;'
           'max-width:44rem;padding:1.2rem;line-height:1.8}li{margin:.35rem 0}'
           'a{color:#0b57a4;text-decoration:none}a:hover{text-decoration:underline}</style>'
           '</head><body><h1>قنوات الاشتراك (%d)</h1><ol>%s</ol></body></html>'
           % (len(names), len(names), '\n'.join(rows)))
    open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(out)
    link = '<a class="sub-channels" href="/go/sub/">قنوات الاشتراك (%d)</a>' % len(names)
    touched = 0
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [x for x in dirnames if not x.startswith('.')]
        for f in filenames:
            if not f.endswith('.html'):
                continue
            if re.match(r'^(all-pages(-\d+)?|index-all|page-\d+)\.html$', f):
                continue
            path = os.path.join(dirpath, f)
            try:
                h = open(path, encoding='utf-8', errors='ignore').read()
            except OSError:
                continue
            if 'sub-channels' in h:
                continue
            for anchor in ('</footer>', '</body>'):
                if anchor in h:
                    h = h.replace(anchor, '<p class="sub-channels-wrap">' + link + '</p>' + anchor, 1)
                    open(path, 'w', encoding='utf-8').write(h)
                    touched += 1
                    break
    return touched



# ---------------------------------------------------------------- newest on the section home
# main 18:03 (27 Dec): the section home listed 31 articles while 156 exist, and the eight newest
# folders - published an hour earlier - were on none of them. The page is rendered from the
# editorial records, and the publish line writes pages without adding a record, so the newest
# stories never reach the page a crawler enters the section from. This block reads the tree:
# every article folder, newest first by its own datePublished.
RECENT_MARK = ('<!-- ala-recent:start -->', '<!-- ala-recent:end -->')
RECENT_SKIP = {'qism', 'trends', 'live', 'assets', 'en', 'img', 'audio'}


_NOW = datetime.datetime.now(datetime.timezone.utc)
FUTURE_STAMPS = []          # (page, stamp) pairs whose <time> is in the future


def _published_of(path):
    """When the page went up on this site.

    datePublished is the story's own date, and a story filed on 25 Dec but published here today
    carries 25 Dec - which is why the first version of this block listed the wrong articles: the
    eight newest folders sorted below older ones. The site stamps its own publish time in a <time>
    element, so the key is the newest <time> on the page, with datePublished as the fallback.
    """
    try:
        h = open(path, encoding='utf-8', errors='ignore').read()
    except OSError:
        return None
    stamps = re.findall(r'<time[^>]*datetime="([^"]+)"', h)
    if stamps:
        # 2026-12-30 (A-119, main 10:16): a fixtures page ("مواعيد مباريات الأهلي القادمة") carries
        # the dates of matches not played yet. Its newest <time> was 2027-01-16, so it sorted above
        # every article that actually published today. A stamp after now is an event date, not a
        # publish date: it does not order the list, and it is logged by name.
        keep = []
        for st in stamps:
            try:
                d = datetime.datetime.fromisoformat(st.replace('Z', '+00:00'))
            except ValueError:
                keep.append(st)
                continue
            if d.tzinfo is None:
                d = d.replace(tzinfo=_NOW.tzinfo)
            if d > _NOW:
                FUTURE_STAMPS.append((path, st))
            else:
                keep.append(st)
        if keep:
            return max(keep)
    m = re.search(r'"datePublished"\s*:\s*"([^"]+)"', h)
    return m.group(1) if m else None


def _git_dates():
    """path -> the commit that last touched it, newest first, from one git call.

    The publish time is what matters here, not the story's own date: an article filed on 25 Dec
    and published today carries 25 Dec in datePublished, and a build-time stamp is identical on
    every page. The last commit that touched the page is exactly when it went up.
    """
    try:
        out = subprocess.run(['git', 'log', '--format=%x00%cI', '--name-only', '--no-renames'],
                             capture_output=True, text=True).stdout
    except OSError:
        return {}
    dates, cur = {}, ''
    for line in out.splitlines():
        if line.startswith('\x00'):
            cur = line[1:].strip()
            continue
        p = line.strip()
        if p and cur and p not in dates:
            dates[p] = cur
    return dates


def newest_on_section_home(base, section='ala-ras-kol-daqiqa', limit=48):
    sec = os.path.join(base, section)
    home = os.path.join(sec, 'index.html')
    if not os.path.isfile(home):
        return 0
    rows = []
    dates = _git_dates()
    try:
        names = sorted(os.listdir(sec))
    except OSError:
        return 0
    for name in names:
        if name in RECENT_SKIP or name.startswith(('.', '_', 'trend-')):
            continue
        p = os.path.join(sec, name, 'index.html')
        if not os.path.isfile(p):
            continue
        when = dates.get('%s/%s/index.html' % (section, name)) or _published_of(p)
        if not when:
            continue
        rows.append((when, name, title_of(p) or name))
    if not rows:
        return 0
    rows.sort(key=lambda r: r[0], reverse=True)
    items = '\n'.join('<li><a href="%s/%s/">%s</a> <span class="n">%s</span></li>'
                      % ('/%s' % section, html.escape(n), html.escape(t[:90]), html.escape(w[:10]))
                      for w, n, t in rows[:limit])
    # 2026-12-30 (A-119, main 10:14): the hub listed 14 articles of 211 and called the block
    # "أحدث الصفحات (211)" - a number it never showed. Measured on the served hub 10:10: 193
    # hrefs, 94 unique targets, 19 ala-ras articles. Now 48 in the block, the heading says how
    # many of how many, and the archive link is the way to the rest.
    head = ('أحدث الصفحات (%d من %d)' % (min(limit, len(rows)), len(rows))
            if len(rows) > limit else 'أحدث الصفحات (%d)' % len(rows))
    block = (RECENT_MARK[0] + '\n<section class="band tight"><div class="wrap">'
             '<h2>%s</h2><ol class="ala-recent">%s</ol>'
             '<p class="ala-recent-all"><a href="/%s/index-all.html">كل صفحات القسم (%d مدخل)</a>'
             ' · <a href="/%s/all/">الأرشيف الكامل</a></p>'
             '</div></section>\n'
             % (head, items, section, len(rows), section) + RECENT_MARK[1])
    s = open(home, encoding='utf-8', errors='ignore').read()
    if RECENT_MARK[0] in s:
        s = re.sub(re.escape(RECENT_MARK[0]) + r'.*?' + re.escape(RECENT_MARK[1]), block, s, flags=re.S)
    else:
        placed = False
        for anchor in ('</main>', '<footer', '</body>'):
            i = s.find(anchor)
            if i >= 0:
                s = s[:i] + block + '\n' + s[i:]
                placed = True
                break
        if not placed:
            s = s + block
    open(home, 'w', encoding='utf-8').write(s)
    return len(rows)

REL_MARK = ('<!-- related:start -->', '<!-- related:end -->')
REL_PER_PAGE = 6


def _url_of(rel):
    if rel.endswith('/index.html'):
        return '/' + rel[:-len('index.html')]
    return '/' + rel


def related_links(base, per_page=REL_PER_PAGE):
    """Every page gets inbound links from pages of its own section, not only from a noindex list.

    Main 10:08 (A-133's crawl of 1,850 pages): 300 pages had no inbound internal link, ~96% of
    them index,follow. Measured here 10:11 on the built artifact: an article page carried three
    article links, one of them its own canonical, and the only page linking most articles was
    /all-pages.html - which is noindex,follow. A page whose only inbound link sits on a noindex
    page is a page we tell Google not to follow into.

    Each page links the next `per_page` pages of its section, rotating, so every page is also a
    target of its neighbours. The block is marked: a rerun replaces it instead of stacking.
    """
    added = 0
    for name in sorted(os.listdir(base)):
        rel = os.path.join(base, name)
        if not os.path.isdir(rel) or name in SKIP or name.startswith('.'):
            continue
        if any(name.startswith(x) for x in CATCHALL_SKIP):
            continue
        items = pages_in(base, name)
        if len(items) < 2:
            continue
        titles = {}
        for p in items:
            t = re.sub(r'\s+', ' ', title_of(os.path.join(base, p)) or '').strip()
            for sep in (' \u00b7 ', ' | '):      # the site-name suffix, not the headline's own dash
                if sep in t:
                    t = t.split(sep)[0].strip()
            titles[p] = t or p.rsplit('/', 2)[-2]
        for i, p in enumerate(items):
            path = os.path.join(base, p)
            try:
                s = open(path, encoding='utf-8', errors='ignore').read()
            except OSError:
                continue
            if re.search(r'<meta[^>]+name=["\']robots["\'][^>]*noindex', s, re.I):
                continue          # a navigation page is not a page we want indexed
            picks = [items[(i + k) % len(items)] for k in range(1, per_page + 1)]
            rows = ''.join('<li><a href="%s">%s</a></li>'
                           % (html.escape(_url_of(t)), html.escape(titles[t]))
                           for t in picks)
            block = (REL_MARK[0] + '<nav class="related" aria-label="اقرأ كذلك">'
                     '<h2>اقرأ كذلك</h2><ul>' + rows + '</ul></nav>' + REL_MARK[1])
            if REL_MARK[0] in s:
                out = re.sub(re.escape(REL_MARK[0]) + r'.*?' + re.escape(REL_MARK[1]),
                             block, s, flags=re.S)
            else:
                out = None
                for a in ('</main>', '<footer', '</body>'):
                    j = s.find(a)
                    if j >= 0:
                        out = s[:j] + block + '\n' + s[j:]
                        break
                if out is None:
                    out = s + block
            if out != s:
                open(path, 'w', encoding='utf-8').write(out)
                added += 1
    return added


def archive_link(base):
    """A section root links its own full archive /<section>/all/ when that page exists.

    Main 10:08: the archive had no inbound link. Measured 10:10: the section root links the
    492-byte stub /<section>/all.html, and never the 57 KB archive at /<section>/all/.
    """
    n = 0
    for name in sorted(os.listdir(base)):
        rel = os.path.join(base, name)
        idx = os.path.join(rel, 'index.html')
        arc = os.path.join(rel, 'all', 'index.html')
        if not (os.path.isdir(rel) and os.path.isfile(idx) and os.path.isfile(arc)):
            continue
        try:
            s = open(idx, encoding='utf-8', errors='ignore').read()
        except OSError:
            continue
        href = '/%s/all/' % name
        if href in s:
            continue
        link = '<p class="archive-link"><a href="%s">كل صفحات القسم</a></p>' % href
        out = None
        for a in ('</main>', '<footer', '</body>'):
            j = s.find(a)
            if j >= 0:
                out = s[:j] + link + '\n' + s[j:]
                break
        if out is None:
            continue
        open(idx, 'w', encoding='utf-8').write(out)
        n += 1
    return n


def main():
    base = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else '_site'
    # 26 Dec 11:12: Pages here is legacy and serves gh-pages, so the cards added to the artifact
    # never reach a reader. --cards-only lets the gh-pages workflow run this one pass on the
    # branch that is actually served.
    if '--cards-only' in sys.argv:
        print('subscription pages linked from the footer: %d pages' % sub_channels(base))
        print('share cards completed: %d pages' % share_cards(base))
        return 0
    report = '--report' in sys.argv
    if not os.path.isdir(base):
        print('no %s directory' % base)
        return 2
    # main 10:07: a section is every top-level folder that holds pages, not only the ones with
    # an index.html. molakhas has 1,077 pages in folders with no index.html, and one all-pages
    # list is a single path, not a network: each folder gets its own list and its own link.
    sections = []
    for name in sorted(os.listdir(base)):
        rel = os.path.join(base, name)
        if not os.path.isdir(rel) or name in SKIP or name.startswith('.'):
            continue
        if any(name.startswith(x) for x in CATCHALL_SKIP):
            continue
        n = len(pages_in(base, name))
        has_index = (os.path.isfile(os.path.join(rel, 'index.html'))
                     and not _is_redirect(os.path.join(rel, 'index.html')))
        if n or has_index:  # a landing folder with only an index.html is still a section
            sections.append((name, n + (1 if has_index else 0)))
    home = os.path.join(base, 'index.html')
    if os.path.isfile(home):
        # 26 Dec 10:08 (A-14): build the text BEFORE opening the file for writing. open(...,'w')
        # truncates first, and the argument was evaluated after it, so the page was read empty and
        # replaced by the block alone — the home page went from 47 KB to 1.5 KB on molakhas and on
        # this repo. This is that bug.
        new_home = insert_block(home, section_list_block(sections, base))
        open(home, 'w', encoding='utf-8').write(new_home)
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
        if not os.path.isfile(idx):
            continue  # no root page: the home page links this folder's list directly
        s = open(idx, encoding='utf-8', errors='ignore').read()
        # 2026-12-30 (A-119): the label said «كل صفحات الموقع» on a list that holds one section's
        # pages - 501 entries on a 211-page section reads as the whole site. It is the section's
        # list, and it says so.
        link = ('<p class="allpages-link"><a href="/%s/index-all.html">'
                'كل صفحات القسم (%d مدخل)</a></p>' % (name, len(files) + 1))
        if 'index-all.html' not in s:
            for anchor in ('</main>', '<footer', '</body>'):
                j = s.find(anchor)
                if j >= 0:
                    s = s[:j] + link + '\n' + s[j:]
                    break
            open(idx, 'w', encoding='utf-8').write(s)
    subs = sub_channels(base)
    cards = share_cards(base)
    pages, seen = reachable(base)
    made_all = catch_all(base, pages, seen)   # writes all-pages-2.html and up, never page 1
    idx_total = full_index(base, sections)    # the full index is written last, so nothing can win over it
    if not idx_total:
        # no usable sitemap: the catch-all's first page has to take the name the home page links
        first = os.path.join(base, 'all-pages-2.html')
        if os.path.isfile(first):
            os.replace(first, os.path.join(base, 'all-pages.html'))
            idx_total = len(re.findall(r'href="/', open(os.path.join(base, 'all-pages.html'),
                                                       encoding='utf-8', errors='ignore').read()))
    related = related_links(base)
    archive = archive_link(base)
    foot = add_footer_link(base, idx_total)
    if report:
        print('subscription pages linked from the footer: %d pages' % subs)
        print('share cards completed: %d pages' % cards)
        print('full index: %d links in /all-pages.html' % idx_total)
        print('pages given a footer link to the index: %d' % foot)
        print('pages given a related block: %d' % related)
        print('section roots linked to their archive: %d' % archive)
        pages2, seen2 = reachable(base)
        print('catch-all: %d pages listed at the root (%d list pages)' % (len(pages) - len(seen), made_all))
        print('reachable from home: %d of %d' % (len(seen2), len(pages2)))
        linked = sum(c for _, c in sections)
        print('sections linked from home: %d' % len(sections))
        print('section pages reachable through a section list: %d' % linked)
        print('list pages written: %d' % made)
    try:
        _n = newest_on_section_home(base)
        if _n:
            print('section home: %d articles listed, newest first' % _n)
    except Exception as _e:
        print('section home recent block skipped: %s' % _e)
    # a future <time> never orders a list; it is named here so the record gets fixed, not the page
    if FUTURE_STAMPS:
        print('future <time> ignored for ordering: %d' % len(FUTURE_STAMPS))
        for _p, _st in sorted(set(FUTURE_STAMPS)):
            print('  %s  %s' % (_p, _st))
    return 0


if __name__ == '__main__':
    sys.exit(main())
