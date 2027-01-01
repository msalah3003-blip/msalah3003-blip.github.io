#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""orphan_pages.py — الصفحات اليتيمة: في الخريطة، بتخدم 200، ومفيش صفحة على الموقع بتوصلها.

الفكرة: الاكتشاف على الموقع ده باللينكات (جوجل مش بيقرا الخريطة من الهوست)، فصفحة في
sitemap.xml من غير لينك داخلي بتفضل مشوفة. الأداة بتقرا الخريطة، بتزور كل صفحة، بتجمع
كل href داخلي، وبتحسب عدد اللينكات الجاية من صفحات تانية.

    python3 tools/orphan_pages.py --base https://.../ala-ras-kol-daqiqa/ --json

النتيجة: pages (كام صفحة في الخريطة)، reachable، orphans (صفحات مفيش حد بيوصلها)،
وexit 1 لو فيه يتيمة — عشان تبقى جيت مش بتعدّي على يتيمة بالسكات.
"""
import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = 'Mozilla/5.0 (compatible; ala-ras-orphan-check/1.0; +https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/)'
LOC = re.compile(r'<loc>\s*([^<\s]+)\s*</loc>')
HREF = re.compile(r'<a\b[^>]*\bhref\s*=\s*"([^"]+)"', re.I)


def get(url, timeout=25):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read().decode('utf-8', 'replace')


def norm(url, base):
    """لينك على نفس الموقع → مسار من غير باراميترات ولا fragment.
    base هو أصل الموقع (scheme://host) مش مجلد الموقع: اللينكات هنا بتبدأ بـ /ala-ras-kol-daqiqa/."""
    u = urllib.parse.urljoin(base, url)
    p = urllib.parse.urlparse(u)
    b = urllib.parse.urlparse(base)
    if p.netloc != b.netloc:
        return None
    return p.path


def page_key(path):
    """مفتاح الصفحة: مجلد من غير index.html، عشان slug/ و slug/index.html يبقوا صفحة واحدة."""
    path = urllib.parse.unquote(path)
    if path.endswith('/index.html'):
        path = path[:-len('index.html')]
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', required=True)
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--workers', type=int, default=8)
    a = ap.parse_args()
    site = a.base if a.base.endswith('/') else a.base + '/'
    pr = urllib.parse.urlparse(site)
    origin = f'{pr.scheme}://{pr.netloc}'
    try:
        _, sm = get(urllib.parse.urljoin(site, 'sitemap.xml'))
    except Exception as e:  # noqa: BLE001
        print(json.dumps({'error': f'sitemap: {e}'}, ensure_ascii=False))
        return 2
    locs = [norm(u, origin) for u in LOC.findall(sm)]
    locs = [p for p in locs if p and p.startswith(pr.path)]
    pages = sorted({page_key(p) for p in locs if p})
    if not pages:
        print(json.dumps({'error': 'sitemap lists no pages under base', 'base': site}, ensure_ascii=False))
        return 2  # خريطة فاضية مش نجاح

    def scan(key):
        # المسار في الخريطة عربي غير مشفّر: لازم percent-encode قبل الطلب،
        # وإلا urllib بيرمي 'ascii' codec error والخطأ يبان كأن الصفحة مش موجودة.
        url = origin + urllib.parse.quote(key, safe='/')
        try:
            status, html = get(url)
        except Exception as e:  # noqa: BLE001
            return key, None, str(e)
        # اللينك النسبي (../slug/) بيتحل بالنسبة لصفحة المصدر، مش بالنسبة لأصل الموقع.
        return key, [page_key(p) for p in (norm(h, url) for h in HREF.findall(html)) if p], None

    inbound, errors, status_bad = {}, {}, {}
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for key, links, err in ex.map(scan, pages):
            if err:
                errors[key] = err
                continue
            for t in links:
                if t != key:
                    inbound[t] = inbound.get(t, 0) + 1
    orphans = [k for k in pages if inbound.get(k, 0) == 0 and k not in errors]
    # صفحات في الخريطة وبتدي 404/خطأ: مش يتيمة بس مكسورة، وبتنفصل في التقرير
    out = {
        'base': site,
        'pages_in_sitemap': len(pages),
        'reachable': len(pages) - len(orphans) - len(errors),
        'orphan_count': len(orphans),
        'orphans': orphans,
        'error_count': len(errors),
        'errors': {k: v[:120] for k, v in list(errors.items())[:20]},
    }
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"صفحات في الخريطة: {out['pages_in_sitemap']} · بتوصلها لينكات: {out['reachable']} · "
              f"يتيمة: {out['orphan_count']} · أخطاء: {out['error_count']}")
        for k in orphans:
            print('  يتيمة:', k)
        for k, v in list(errors.items())[:20]:
            print('  خطأ:', k, v[:100])
    return 1 if (orphans or errors) else 0


if __name__ == '__main__':
    sys.exit(main())
