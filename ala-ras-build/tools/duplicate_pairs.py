# duplicate_pairs_live — عدد أزواج الصفحات الحيّة اللي بتشترك في مصدر واحد على الأقل.
# يُضاف في gen.py جوه اللي بيكتب status.json (جنب canonical_mismatch_pages).
#
# الطريقة: كل صفحة HTML تحت ala-ras-kol-daqiqa/، الروابط الخارجية الظاهرة في HTML،
# بعد فك percent-encoding وطرح السوشيال وروابط الموقع نفسه. أي صفحتين بيشتركوا في
# رابط مصدر = زوج. الزوج «حي» لو مفيش واحدة منهم `robots=noindex`.
import glob
import itertools
import os
import re
import urllib.parse

SELF_HOST = 'msalah3003-blip.github.io'
SOCIAL = ('facebook.com', 'twitter.com', 'x.com', 'instagram.com', 't.me', 'telegram',
          'youtube.com', 'whatsapp', 'linkedin.com', 'threads.net', 'tiktok.com')


def _page_sources(html):
    out = set()
    for m in re.finditer(r'href="(https?://[^"]+)"', html):
        u = m.group(1)
        if SELF_HOST in u:
            continue
        host = urllib.parse.urlparse(u).netloc.lower()
        if any(s in host for s in SOCIAL):
            continue
        out.add(urllib.parse.unquote(u).split('?')[0].rstrip('/'))
    return out


def _lang(html):
    m = re.search(r'<html[^>]*\blang=["\']([^"\']+)', html, re.I)
    return (m.group(1).lower().split('-')[0] if m else '')


def _alts(html):
    out = set()
    for m in re.finditer(r'<link[^>]+hreflang=["\']([^"\']+)["\'][^>]*>', html, re.I):
        hm = re.search(r'href=["\']([^"\']+)', m.group(0))
        if hm:
            out.add(urllib.parse.unquote(hm.group(1)).rstrip('/'))
    return out


def _is_alt(me, other, alts_of_other):
    """other بيعلن hreflang على me؟"""
    return any(a.endswith('/' + me.strip('/')) or me.strip('/') in a for a in alts_of_other)


def duplicate_pairs_live(root):
    """(عدد الأزواج المكرّرة الحيّة, كل الأزواج) — قياس واحد، صفر شبكة.

    الزوج مكرّر حي لو: الطرفين index,follow · مش بديلين بـhreflang · نفس اللغة ·
    بيتشاركوا مصدر خارجي واحد على الأقل.
    """
    pages = {}
    for p in glob.glob(os.path.join(root, '**', 'index.html'), recursive=True):
        try:
            html = open(p, encoding='utf-8', errors='replace').read()
        except Exception:
            continue
        slug = os.path.dirname(p)[len(root):].strip('/') or '.'
        pages[slug] = (_page_sources(html),
                       bool(re.search(r'name=["\']robots["\'][^>]*noindex', html, re.I)),
                       _lang(html), _alts(html))
    inv = {}
    for slug, (urls, _ni, _l, _a) in pages.items():
        for u in urls:
            inv.setdefault(u, set()).add(slug)
    pairs = {}
    for u, slugs in inv.items():
        for a, b in itertools.combinations(sorted(slugs), 2):
            pairs[(a, b)] = pairs.get((a, b), 0) + 1
    live = {}
    for (a, b), n in pairs.items():
        if pages[a][1] or pages[b][1]:
            continue                      # واحدة منهم noindex = متعالجة
        if _is_alt(a, b, pages[b][3]) and _is_alt(b, a, pages[a][3]):
            continue                      # نسختين لغة مربوطتين = مش تكرار
        if pages[a][2] != pages[b][2]:
            continue                      # لغتين مختلفتين = مش تكرار
        live[(a, b)] = n
    return len(live), live


if __name__ == '__main__':
    import sys
    n, pairs = duplicate_pairs_live(sys.argv[1] if len(sys.argv) > 1 else '.')
    print('duplicate_pairs_live: %d' % n)
    for (a, b), c in sorted(pairs.items(), key=lambda x: -x[1])[:10]:
        print('  %d | %s | %s' % (c, a, b))
