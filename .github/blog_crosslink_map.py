#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Publish the site<->blog pair map at build time, so it cannot drift from the canonical map.

main, 2026-12-26 19:06 (بعد تسليم A-10): «خلّي الخريطة محدّثة — لو نزلت مقالات جديدة ليها بوستات
على المدونة، ضيف الأزواج وبلّغني بالعدد الجديد.» المصدر الوحيد هو .github/canonical_map.json
(الأزواج المتحقق منها)، فالمولّد بيقراه ويطلع JSON + TSV في كل بناء، وبيطبع العدد.

Usage: python3 .github/blog_crosslink_map.py _site
"""
import json
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '_site')
MAP = pathlib.Path(os.environ.get('CANONICAL_MAP', '.github/canonical_map.json'))
SITE = 'https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/%s/'
OUT = ROOT / 'ala-ras-kol-daqiqa' / 'blogger'
TITLE = re.compile(r'<h1[^>]*>(.*?)</h1>', re.S)


def title_of(slug):
    f = ROOT / 'ala-ras-kol-daqiqa' / slug / 'index.html'
    if not f.exists():
        return ''
    m = TITLE.search(f.read_text(encoding='utf-8', errors='ignore'))
    if not m:
        return ''
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', m.group(1))).strip()


pairs = json.loads(MAP.read_text(encoding='utf-8'))
rows = [{'slug': s, 'site_url': SITE % s, 'blog_url': b, 'title': title_of(s), 'canonical': 'blog'}
        for s, b in sorted(pairs.items())]
doc = {'generated_by': 'A-14', 'source': '.github/canonical_map.json',
       'rule': 'canonical is one-way: site -> blog. never add canonical on the blog side.',
       'count': len(rows), 'pairs': rows}
OUT.mkdir(parents=True, exist_ok=True)
(OUT / 'crosslink-map.json').write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding='utf-8')
with open(OUT / 'crosslink-map.tsv', 'w', encoding='utf-8') as fh:
    fh.write('slug\tsite_url\tblog_url\n')
    for r in rows:
        fh.write('%s\t%s\t%s\n' % (r['slug'], r['site_url'], r['blog_url']))
print('crosslink map: %d pairs published (%d with a title)' % (len(rows), sum(1 for r in rows if r['title'])))
