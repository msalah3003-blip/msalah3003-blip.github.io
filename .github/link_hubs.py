#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A section hub is linked from the section's own front page.

main, 2026-12-27 04:06: 486 pages had no inbound link from any content page, and 475 of them sat in
sections that already had a working hub - broken hubs, not missing ones. The hubs existed and the
pages were listed in them; nothing on a page a reader browses pointed at the hub, so a crawler that
ignores the two index pages never found it.

This runs at deploy, after gen_articles_hub.py has written /<section>/all.html for every local
section. For each section that has a hub, it makes sure the section's front page (/<section>/) links
it, adding a line before </body> when the link is missing. Generators come and go; this does not
depend on one.
"""
import json
import pathlib
import re
import sys

LINK = '<p class="allpages"><a href="/%s/all.html">كل صفحات القسم</a></p>'
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', re.I)

# main, 2026-12-29 08:11: a topic hub earns its place only if every member page points up to it and
# the hub points to every member. Both directions come from ONE map file (data/hubs/<id>.json) and
# this step, which already runs at every deploy on the built tree - so the links cannot be erased by
# a rebuild, and nothing is written into a generated page by hand.
# Each member gets the up-link (one box, above the text) and its 3 nearest siblings by date.
HUB_DIR = pathlib.Path(__file__).resolve().parent.parent / 'data' / 'hubs'
HUB_MARK = re.compile(r'(?s)<!--hub:([a-z0-9-]+)-->.*?<!--/hub:\1-->\n?')
HUB_BOX = ('<a href="%s" style="display:block;border:1px solid #d8cfc0;border-radius:10px;'
           'padding:10px 14px;text-decoration:none;font-size:15px"><b>ملف:</b> %s — %d صفحة '
           'عن نفس التحوّل ›</a>')


def _hub_rel(site, page_dir, url):
    return pathlib.Path(url.strip('/')).as_posix() and (
        '../' * len(page_dir.relative_to(site).parts)
        + pathlib.Path(url.strip('/')).as_posix() + '/')


def _hub_block(site, page_dir, hub, siblings):
    up = _hub_rel(site, page_dir, hub['url'])
    out = ['<!--hub:%s-->' % hub['id'], '<p class="hubup" style="margin:0 0 18px">',
           HUB_BOX % (up, hub['title'], len(hub['members'])), '</p>']
    if siblings:
        items = ''.join('<li style="margin:2px 0"><a href="%s">%s</a></li>'
                        % (_hub_rel(site, page_dir, s['url']), s['title']) for s in siblings)
        out.append('<div class="hubsib" style="margin:0 0 18px;font-size:14px">'
                   '<b>صفحات في نفس الملف</b><ul style="margin:6px 0 0;padding-inline-start:18px">'
                   + items + '</ul></div>')
    out.append('<!--/hub:%s-->' % hub['id'])
    return ''.join(out) + '\n'


# main, 2026-12-29 08:35: the "related pages" block was measured today at 7 of 34 links being truly
# related (21%), so on a hub member it is noise, not linking: it spreads the page's weight over 3-10
# links that are mostly not related. On a member page it goes, and the hub block is the only lateral
# linking. Removing is idempotent - a second run finds nothing to remove.
REL_BLK = re.compile(r'(?s)<div class="blk"><h3>صفحات قريبة.*?</ul></div>\s*')
REL_BAND = re.compile(r'(?s)<section class="band">.*?</section>\s*')
REL_MORE = re.compile(r'(?s)<section class="trend-more">.*?</section>\s*')


def strip_related(text):
    return REL_MORE.sub('', REL_BAND.sub('', REL_BLK.sub('', text)))


# main, 2026-12-29 08:35: the home page opens with five doors - three answer a question with a
# number in one second, two are content. The block lives in data/home/doors5.html and is injected
# here, at deploy, right under the hero and above the categories nav: the home page is a committed
# file with one owner, so nothing is edited by hand and nothing can be erased by a rebuild.
HOME_BLOCK = pathlib.Path(__file__).resolve().parent.parent / 'data' / 'home' / 'doors5.html'
HOME_MARK = re.compile(r'(?s)<!--doors5-->.*?<!--/doors5-->\n?')
# 2026-12-29 10:46: the doors block's own header comment QUOTES the anchor string ("وقبل
# <nav class="cats">"), so injecting at the first <nav class="cats" landed inside that comment and
# split it open: the rest of the comment rendered as text on the live home page, above the doors.
# Comments in an injected block are for whoever reads the file, not for the served page, so they are
# stripped before injection - the served bytes get smaller and no comment can ever hold an anchor.
COMMENT = re.compile(r'(?s)<!--(?!hub:|/hub:|doors5|/doors5).*?-->')


def _body(path):
    return COMMENT.sub('', path.read_text(encoding='utf-8')).strip() + '\n'
CATS = '<nav class="cats"'


def link_home_doors(site):
    home = site / 'index.html'
    if not (HOME_BLOCK.is_file() and home.exists()):
        return 'no data/home/doors5.html or no home page'
    text = HOME_MARK.sub('', home.read_text(encoding='utf-8', errors='surrogateescape'))
    if CATS not in text:
        return 'no <nav class="cats"> on the home page'
    block = ('<!--doors5-->\n' + _body(HOME_BLOCK) + '<!--/doors5-->\n')
    home.write_text(text.replace(CATS, block + CATS, 1),
                    encoding='utf-8', errors='surrogateescape')
    return 'doors5 injected above the categories nav'


# main, 2026-12-29: the English home page is a separate page (hreflang), not a JS switch, so the
# doors block needs a twin there. Same five pages, same links, English copy. It lives in
# data/home/doors5-en.html and is injected at deploy, before the channels section: en/index.html is
# a committed page with one owner, so nothing is edited by hand.
HOME_BLOCK_EN = pathlib.Path(__file__).resolve().parent.parent / 'data' / 'home' / 'doors5-en.html'
EN_ANCHOR = '<section id="channels">'


def link_home_doors_en(site):
    home = site / 'en' / 'index.html'
    if not (HOME_BLOCK_EN.is_file() and home.exists()):
        return 'no data/home/doors5-en.html or no /en/ home page'
    text = HOME_MARK.sub('', home.read_text(encoding='utf-8', errors='surrogateescape'))
    if EN_ANCHOR not in text:
        return 'no <section id="channels"> on the English home page'
    block = ('<!--doors5-->\n' + _body(HOME_BLOCK_EN) + '<!--/doors5-->\n')
    home.write_text(text.replace(EN_ANCHOR, block + EN_ANCHOR, 1),
                    encoding='utf-8', errors='surrogateescape')
    return 'doors5 (English) injected above the channels section'


# main, 2026-12-29 10:33: the home page draws its cards in JavaScript, so its markup carries very
# few links: a crawler that reads the HTML finds almost nothing to follow. This block puts 30 real
# <a href> links into the page itself - the ten sections, three indexes, seventeen tools - and it is
# injected here with its own marker, so it is idempotent and no one edits index.html by hand.
HOME_ALL = pathlib.Path(__file__).resolve().parent.parent / 'data' / 'home' / 'hub-all.html'
ALL_MARK = re.compile(r'(?s)<!--hub:all-->.*?<!--/hub:all-->\n?')


def link_home_hub_all(site):
    home = site / 'index.html'
    if not (HOME_ALL.is_file() and home.exists()):
        return 'no data/home/hub-all.html or no home page'
    text = ALL_MARK.sub('', home.read_text(encoding='utf-8', errors='surrogateescape'))
    if CATS not in text:
        return 'no <nav class="cats"> on the home page'
    block = ('<!--hub:all-->\n' + _body(HOME_ALL) + '<!--/hub:all-->\n')
    home.write_text(text.replace(CATS, block + CATS, 1),
                    encoding='utf-8', errors='surrogateescape')
    return 'hub:all injected above the categories nav (%d links)' % block.count('<a href')


# main, 2026-12-29 12:19: measured by crawling every property's front page: 15 of 110 have ZERO links
# to another property of his. Google already sees those section fronts (9 of the 44 indexed pages were
# section hubs), so a link from one is the fastest discovery path the site owns. Each gets the same four
# fixed links plus the five sections nearest it in subject, injected at deploy with its own marker.
SECTION_LINKS = ('ala-ras-kol-daqiqa', 'darak', 'dawak', 'exams', 'fb-groups', 'fiqh-bebasata',
                 'market', 'news', 'nusuk-codes', 'payroll', 'petro', 'qasas-al-anbiya',
                 'sallaha-codes', 'souqna', 'wazeefna')
NEAR = {
    'ala-ras-kol-daqiqa': ('akhbar', 'news', 'petro', 'market', 'exams'),
    'news': ('ala-ras-kol-daqiqa', 'akhbar', 'petro', 'market', 'exams'),
    'darak': ('souqna', 'shop', 'market', 'payroll', 'wazeefna'),
    'souqna': ('darak', 'shop', 'market', 'payroll', 'wazeefna'),
    'market': ('shop', 'adawatik', 'souqna', 'darak', 'payroll'),
    'petro': ('ala-ras-kol-daqiqa', 'news', 'market', 'akhbar', 'exams'),
    'dawak': ('exams', 'wazeefna', 'sallaha-codes', 'nusuk-codes', 'payroll'),
    'exams': ('dawak', 'wazeefna', 'payroll', 'nusuk-codes', 'sallaha-codes'),
    'wazeefna': ('exams', 'payroll', 'dawak', 'nusuk-codes', 'sallaha-codes'),
    'payroll': ('wazeefna', 'exams', 'nusuk-codes', 'sallaha-codes', 'dawak'),
    'nusuk-codes': ('sallaha-codes', 'exams', 'payroll', 'dawak', 'wazeefna'),
    'sallaha-codes': ('nusuk-codes', 'exams', 'payroll', 'wazeefna', 'dawak'),
    'fb-groups': ('molakhas-all', 'sections', 'follow', 'ala-ras-kol-daqiqa', 'market'),
    'fiqh-bebasata': ('al-aqeedah', 'molakhas-all', 'sections', 'follow', 'qasas-al-anbiya'),
    'qasas-al-anbiya': ('al-aqeedah', 'fiqh-bebasata', 'molakhas-all', 'sections', 'follow'),
}
SEC_MARK = re.compile(r'(?s)<!--seclinks-->.*?<!--/seclinks-->\n?')
SEC_FIXED = (('/molakhas-all.html', 'كل الملخصات في صفحة واحدة'),
             ('/sections/', 'كل الأقسام'),
             ('/follow/', 'تابع القنوات'),
             ('/', 'الصفحة الرئيسية'))


def _label(slug):
    return {'molakhas-all': 'كل الملخصات', 'sections': 'كل الأقسام', 'follow': 'تابع القنوات',
            'ala-ras-kol-daqiqa': 'على رأس كل دقيقة', 'adawatik': 'أدواتك', 'akhbar': 'أخبار بخمسة أسطر',
            'al-aqeedah': 'العقيدة بالدليل', 'market': 'السوق', 'shop': 'أوبن شيلف'}.get(
        slug, slug.replace('-', ' '))


def link_section_home_links(site):
    """Give each zero-link section front a fixed block of links to the rest of the site."""
    done, missing = [], []
    for slug in SECTION_LINKS:
        page = site / slug / 'index.html'
        if not page.exists():
            missing.append(slug)
            continue
        text = SEC_MARK.sub('', page.read_text(encoding='utf-8', errors='surrogateescape'))
        # main, 2026-12-29 14:20: the three sibling-repo fronts list /sections/ and /follow/ in NEAR
        # as well as in SEC_FIXED, so they rendered the same two links twice. One row per href.
        pairs, seen = [], set()
        def key(h):
            return h.rstrip('/').replace('.html', '')
        for href, label in SEC_FIXED:
            if key(href) not in seen:
                seen.add(key(href)); pairs.append((href, label))
        for n in NEAR[slug]:
            href = '/%s/' % n
            if key(href) not in seen:
                seen.add(key(href)); pairs.append((href, _label(n)))
        rows = ''.join('<li><a href="%s">%s</a></li>' % (h, l) for h, l in pairs)
        block = ('<!--seclinks-->\n<nav class="seclinks" aria-label="من الموقع" '
                 'style="max-width:880px;margin:26px auto;padding:16px 18px;border-top:1px solid '
                 'rgba(128,128,128,.3);font-size:15px;line-height:1.9">'
                 '<div style="font-weight:700;margin-bottom:6px">من الموقع</div>'
                 '<ul style="margin:0;padding-inline-start:1.2rem">%s</ul></nav>\n'
                 '<!--/seclinks-->\n' % rows)
        if '</main>' in text:
            text = text.replace('</main>', block + '</main>', 1)
        elif '</body>' in text:
            text = text.replace('</body>', block + '</body>', 1)
        else:
            missing.append(slug)
            continue
        page.write_text(text, encoding='utf-8', errors='surrogateescape')
        done.append(slug)
    return 'section fronts linked: %d (%s)%s' % (
        len(done), ', '.join(done[:6]),
        (' | not in this tree, their own repo: ' + ', '.join(missing)) if missing else '')


def link_hub_members(site):
    """Put the up-link and the 3 nearest siblings into every member page. Idempotent."""
    if not HUB_DIR.is_dir():
        return 'no data/hubs'
    done = []
    for f in sorted(HUB_DIR.glob('*.json')):
        hub = json.loads(f.read_text(encoding='utf-8'))
        members = sorted(hub['members'], key=lambda m: (m.get('date') or '', m['url']))
        n = miss = 0
        for i, m in enumerate(members):
            page = site / m['url'].strip('/') / 'index.html'
            if not page.exists():
                miss += 1
                continue
            text = HUB_MARK.sub('', page.read_text(encoding='utf-8', errors='surrogateescape'))
            text = strip_related(text)
            order = sorted(range(len(members)), key=lambda j: (abs(j - i), j))
            block = _hub_block(site, page.parent, hub,
                               [members[j] for j in order if j != i][:3])
            if '<div class="prose">' in text:
                text = text.replace('<div class="prose">', '<div class="prose">' + block, 1)
            elif '</h1>' in text:
                text = text.replace('</h1>', '</h1>\n' + block, 1)
            else:
                miss += 1
                continue
            page.write_text(text, encoding='utf-8', errors='surrogateescape')
            n += 1
        done.append('%s %d/%d%s' % (hub['id'], n, len(members),
                                    (' (%d not found)' % miss) if miss else ''))
    return ', '.join(done)


def main():
    site = pathlib.Path(sys.argv[sys.argv.index('--site') + 1])
    added = already = 0
    missing_hub = []
    for hub in sorted(site.glob('*/all.html')):
        sec = hub.parent.name
        front = hub.parent / 'index.html'
        if not front.exists():
            missing_hub.append(sec)
            continue
        s = front.read_text(encoding='utf-8', errors='surrogateescape')
        if '/%s/all.html' % sec in s or 'href="all.html"' in s:
            already += 1
            continue
        if NOINDEX.search(s[:8000]) or '</body>' not in s:
            continue
        front.write_text(s.replace('</body>', LINK % sec + '</body>', 1),
                         encoding='utf-8', errors='surrogateescape')
        added += 1

    # 2026-12-27 (A-14, coordination#1200): a subfolder landing page links its section's hub too.
    # /ala-ras-kol-daqiqa/trends/ listed 3 pages while the section hub listed all 80 trend pages,
    # so a reader who landed on the trends page had no way to browse the rest. Only folders that
    # actually hold a set of pages (10 or more subfolders) get the line, so article language copies
    # under <slug>/en/ are left alone.
    for front in sorted(site.glob('*/*/index.html')):
        folder = front.parent
        sec = folder.parent.name
        hub = folder.parent / 'all.html'
        if not hub.exists():
            continue
        if sum(1 for sub in folder.iterdir()
               if sub.is_dir() and (sub / 'index.html').exists()) < 10:
            continue
        s2 = front.read_text(encoding='utf-8', errors='surrogateescape')
        if '/%s/all.html' % sec in s2 or 'href="all.html"' in s2:
            already += 1
            continue
        if NOINDEX.search(s2[:8000]) or '</body>' not in s2:
            continue
        front.write_text(s2.replace('</body>', LINK % sec + '</body>', 1),
                         encoding='utf-8', errors='surrogateescape')
        added += 1
    print('hub members linked up: %s' % link_hub_members(site))
    print('home doors: %s' % link_home_doors(site))
    print('home doors (en): %s' % link_home_doors_en(site))
    print('home hub:all: %s' % link_home_hub_all(site))
    print('section fronts: %s' % link_section_home_links(site))
    print('section fronts linked to their hub: %d added, %d already linked, %d section(s) with a hub '
          'and no front page' % (added, already, len(missing_hub)))
    for s in missing_hub[:10]:
        print('  no front page:', s)


if __name__ == '__main__':
    main()
