#!/usr/bin/env python3
"""Add the timeline and known-unknown blocks to card pages that were written before they existed.

main 2026-12-29 00:20: the generator is idempotent by slug, so a card whose row has left the feed is
never rendered again - 212 of 230 card pages were frozen without the two blocks the template now
writes, and every later improvement reaches 8% of the stock. This is a one-off pass over the pages
on disk, not a re-render: every fact in the blocks comes from the page itself, and a fact the page
does not carry is written as unknown rather than invented.

What it reads from the page: the date in <p class="trend-meta">, the attributed source in the
blockquote footer, whether there is a quoted paragraph, whether there are two outlets, and whether
the body carries a written summary (two or more paragraphs of 80 characters outside the quote).

Usage:  python3 .github/trend-cards-migrate.py [tree]     (default: .)
"""
import html
import json
import os
import re
import sys
import urllib.parse

RECOMPUTE = '--recompute' in sys.argv

META = re.compile(r'<p class="trend-meta">([^<]*)</p>')
DATE = re.compile(r'(\d{4}-\d{2}-\d{2})')
EXT = re.compile(r'<a href="(https?://[^"]+)"[^>]*>([^<]*)</a>')
BLOCK = re.compile(r'<blockquote>(.*?)</blockquote>', re.S)
PARA = re.compile(r'<p[^>]*>(.*?)</p>', re.S)
OUTLETS = re.compile(r'(\d+)\s*مصدر')


def facts(page):
    meta = META.search(page)
    date = DATE.search(meta.group(1)) if meta else None
    bq = BLOCK.search(page)
    quote = ''
    src = ''
    if bq:
        inner = bq.group(1)
        first_p = PARA.search(inner)
        if first_p:
            quote = html.unescape(re.sub(r'<[^>]+>', '', first_p.group(1))).strip()
        ext = EXT.search(inner)
        if ext:
            src = ext.group(1)
    outlets = 0
    if meta:
        m = OUTLETS.search(meta.group(1))
        if m:
            outlets = int(m.group(1))
    # a written summary is prose outside the quote: two or more paragraphs of 80+ characters
    body = page
    if bq:
        body = page.replace(bq.group(0), '', 1)
    art = re.search(r'<article[^>]*>(.*?)</article>', body, re.S)
    prose = 0
    if art:
        for p in PARA.findall(art.group(1)):
            t = html.unescape(re.sub(r'<[^>]+>', '', p)).strip()
            if len(t) >= 80:
                prose += 1
    links = []
    seen = set()
    for m in re.finditer(r'<a href="(https?://[^"]+)"', page):
        u = html.unescape(m.group(1))
        if 'msalah3003' in u or u in seen:
            continue
        seen.add(u)
        links.append(u)
    if not links:
        for m in re.finditer(r'"isBasedOn"\s*:\s*(?:\{[^{}]*?"url"\s*:\s*)?"(https?://[^"]+)"', page):
            u = html.unescape(m.group(1))
            if 'msalah3003' in u or u in seen:
                continue
            seen.add(u)
            links.append(u)
    m_slug = re.search(r'msalah3003-blip\.github\.io/ala-ras-kol-daqiqa/trends/([^/"]+)/', page)
    slug = urllib.parse.unquote(m_slug.group(1)) if m_slug else ''
    return {'slug': slug, 'date': date.group(1) if date else '', 'src': src, 'quote': quote,
            'outlets': outlets, 'summary': prose >= 2, 'links': links}


def blocks(f):
    esc = html.escape
    tl = []
    if f['date']:
        tl.append('ظهرت في الفيد: %s' % esc(f['date']))
    if not f['date'] and not f['src']:
        # the block is also where an absence is said out loud; an empty list would read as
        # "nothing to report" instead of "the page does not carry a date or a source".
        tl.append('مش معروف: تاريخ النشر والمصدر مش على الصفحة')
    if f['src']:
        tl.append('المصدر الأصلي: <a href="%s" rel="noopener" target="_blank">%s</a>'
                  % (esc(f['src']), esc(re.sub(r'^https?://(www\.)?', '', f['src'])[:60])))
    known, unknown = [], []
    (known if f['summary'] else unknown).append('ملخص مكتوب من المصدر')
    (known if f['quote'] else unknown).append('اقتباس منسوب')
    doms = []
    for u in f['links']:
        h = re.sub(r'^https?://(www\.)?', '', u).split('/')[0]
        if h and h not in doms:
            doms.append(h)
    if f.get('ovr_sources'):
        known.append('تغطية صحفية' if any(s.get('kind') == 'press' for s in f['ovr_sources'])
                     else 'المصدر الأصلي')
    if len(doms) >= 2:
        known.append('مصدرين مستقلين')
    elif len(doms) == 1:
        known.append('مصدر واحد')
    else:
        unknown.append('مصدرين مستقلين')
    unknown.append('أرقام موثّقة')
    out = ''
    if f['links']:
        _ovr = {s['url']: s for s in (f.get('ovr_sources') or []) if s.get('url')}
        def _label(u):
            s = _ovr.get(u)
            if not s:
                return esc(re.sub(r'^https?://(www\.)?', '', u).split('/')[0])
            who = s.get('outlet') or re.sub(r'^https?://(www\.)?', '', u).split('/')[0]
            bits = ['تغطية صحفية' if s.get('kind') == 'press' else 'المصدر الأصلي', who]
            if s.get('date'):
                bits.append(s['date'])
            return esc(' · '.join(bits))
        items = ''.join('<li><a href="%s" target="_blank" rel="noopener">%s</a></li>'
                        % (esc(u), _label(u))
                        for u in f['links'])
        out += '<section class="trend-sources"><h2>المصادر</h2><ul>%s</ul></section>' % items
    if tl:
        out += '<ul class="trend-timeline">%s</ul>' % ''.join('<li>%s</li>' % x for x in tl)
    k = ''.join('<li>%s</li>' % esc(x) for x in known)
    u = ''.join('<li>%s</li>' % esc(x) for x in unknown)
    out += ('<section class="trend-state"><h2>اللي عندنا</h2><ul>%s</ul>%s</section>'
            % (k, ('<h2>اللي لسه مش معروف</h2><ul>%s</ul>' % u) if u else ''))
    return out


_HERE = os.path.dirname(os.path.abspath(__file__))
OVR_PATH = os.path.join(os.path.dirname(_HERE), 'data', 'source-overrides.json')
try:
    with open(OVR_PATH, encoding='utf-8') as _f:
        OVERRIDES = (json.load(_f) or {}).get('pages') or {}
except Exception:
    OVERRIDES = {}
# 2026-12-31 (main): a card born with no source_url has no link to recover from the page. The
# overrides file is committed, survives every publish, and is the record: slug -> sources with
# kind (primary|press), outlet and date. A press source is a report of a statement, not the
# statement, and the label has to say so.


def recompute_blocks(f):
    """srcs + trend-state من لينكات الصفحة نفسها. للصفحات اللي عندها البلوكين بالفعل."""
    esc = html.escape
    ovr = OVERRIDES.get(f.get('slug') or '')
    if ovr and not f.get('links'):
        f['links'] = [s['url'] for s in (ovr.get('sources') or []) if s.get('url')]
        f['ovr_sources'] = ovr.get('sources') or []
    doms = []
    for u in f['links']:
        h = re.sub(r'^https?://(www\.)?', '', u).split('/')[0]
        if h and h not in doms:
            doms.append(h)
    srcs = ''
    if not f['links']:
        srcs = ('<div class="srcs none"><h4>المصادر <span>مفيش مصدر</span></h4>'
                '<p>الكارت ده اتولّد من غير لينك مصدر مسجّل.</p></div>')
    if f['links']:
        _ovr = {s['url']: s for s in (f.get('ovr_sources') or []) if s.get('url')}
        def _label(u):
            s = _ovr.get(u)
            if not s:
                return esc(re.sub(r'^https?://(www\.)?', '', u).split('/')[0])
            who = s.get('outlet') or re.sub(r'^https?://(www\.)?', '', u).split('/')[0]
            bits = ['تغطية صحفية' if s.get('kind') == 'press' else 'المصدر الأصلي', who]
            if s.get('date'):
                bits.append(s['date'])
            return esc(' · '.join(bits))
        items = ''.join('<li><a href="%s" target="_blank" rel="noopener">%s</a></li>'
                        % (esc(u), _label(u))
                        for u in f['links'])
        n = len(f['links'])
        num = ('مصدر واحد' if n == 1 else 'مصدران' if n == 2 else
               '%d مصادر' % n if n <= 10 else '%d مصدرًا' % n)
        srcs = '<div class="srcs"><h4>المصادر <span>%s</span></h4><ol>%s</ol></div>' % (num, items)
    known, unknown = [], []
    (known if f['summary'] else unknown).append('ملخص مكتوب من المصدر')
    (known if f['quote'] else unknown).append('اقتباس منسوب')
    if len(doms) >= 2:
        known.append('مصدرين مستقلين')
    elif len(doms) == 1:
        known.append('مصدر واحد' if len(f['links']) == 1 else 'مصدر واحد (%d روابط)' % len(f['links']))
    else:
        unknown.append('مصدر')
    unknown.append('أرقام موثّقة')
    parts = []
    k = ''.join('<li>%s</li>' % esc(x) for x in known)
    u2 = ''.join('<li>%s</li>' % esc(x) for x in unknown)
    if k:
        parts.append('<h2>اللي عندنا</h2><ul>%s</ul>' % k)
    if u2:
        parts.append('<h2>اللي لسه مش معروف</h2><ul>%s</ul>' % u2)
    return srcs, '<section class="trend-state">%s</section>' % ''.join(parts)


def main(root='.'):
    base = os.path.join(root, 'ala-ras-kol-daqiqa', 'trends')
    if not os.path.isdir(base):
        print('no %s' % base)
        return 2
    pages = [d for d in sorted(os.listdir(base)) if os.path.isfile(os.path.join(base, d, 'index.html'))]
    done = skipped = failed = 0
    for d in pages:
        p = os.path.join(base, d, 'index.html')
        old = open(p, encoding='utf-8').read()
        have_tl = 'trend-timeline' in old
        have_st = 'trend-state' in old
        if have_tl and have_st:
            if not RECOMPUTE:
                skipped += 1
                continue
            f2 = facts(old)
            srcs2, state2 = recompute_blocks(f2)
            new = old
            # 2026-12-31 (main): a page whose block was written as "srcs none" never matched
            # '<div class="srcs">', so it kept that block forever even after a source was found.
            if '<div class="srcs' in new:
                new = re.sub(r'(?s)<div class="srcs[^"]*">.*?</div>', srcs2, new, 1)
            elif srcs2:
                new = new.replace('<section class="trend-state">', srcs2 + '<section class="trend-state">', 1)
            new = re.sub(r'(?s)<section class="trend-state">.*?</section>', state2, new, 1)
            if new != old:
                open(p, 'w', encoding='utf-8').write(new)
                done += 1
            else:
                skipped += 1
            continue
        if have_st and not have_tl:
            # an earlier pass wrote the state block on a page whose timeline list was empty; the
            # timeline goes in front of it, and nothing else changes.
            tl_only = blocks(facts(old)).split('<section class="trend-state">')[0]
            if tl_only.startswith('<ul class="trend-timeline">'):
                new = old.replace('<section class="trend-state">', tl_only + '<section class="trend-state">', 1)
                if new.replace(tl_only, '', 1) == old:
                    open(p, 'w', encoding='utf-8').write(new)
                    done += 1
                else:
                    failed += 1
                    print('refused, text would change: %s' % d)
            continue
        bq = BLOCK.search(old)
        # where the block goes: after the quote when there is one, otherwise after the meta line,
        # otherwise after the headline. A card with no quote still gets the block - the missing
        # quote is one of the things the block is there to say.
        if bq:
            anchor = bq.group(0)
        else:
            meta = META.search(old)
            anchor = meta.group(0) if meta else None
            if anchor is None:
                h1 = re.search(r'</h1>', old)
                anchor = '</h1>' if h1 else None
        if anchor is None:
            failed += 1
            print('no anchor to insert after: %s' % d)
            continue
        add = blocks(facts(old))
        new = old.replace(anchor, anchor + add, 1)
        # the only change is the block: strip it back out and the page must be byte-identical
        if new.replace(add, '', 1) != old:
            failed += 1
            print('refused, text would change: %s' % d)
            continue
        open(p, 'w', encoding='utf-8').write(new)
        done += 1
    print('trend cards: %d pages got the blocks, %d already had them, %d refused'
          % (done, skipped, failed))
    return 0 if failed == 0 else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else '.'))

