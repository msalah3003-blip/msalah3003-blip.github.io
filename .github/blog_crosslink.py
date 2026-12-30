#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Put a link to the blog post inside every site page that the blog is the original of.

main, 2026-12-26 18:58 (أمر محمد): الموقع والمدونة يغذّوا بعض. الاتجاه الواحد للـcanonical
موجود بالفعل في apply_canonical.py (الصفحة على الموقع بتشاور على المدونة)، وده الاتجاه
التاني: الصفحة نفسها بتقول للقارئ إن فيه نسخة تانية من الخبر على المدونة وفيها لينك.

main, 2026-12-27 04:25: الاتنين مش نسخة واحدة (تشابه 0.05-0.12) فالجملة مابقتش
«نفس المحتوى» ولا «النسخة الأصلية» — الاتنين مقالين عن نفس الخبر.

Usage: python3 .github/blog_crosslink.py _site      (exit 1 if a mapped page has no anchor)
"""
import json
import os
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '_site')
MAP = pathlib.Path(os.environ.get('CANONICAL_MAP', '.github/canonical_map.json'))
ANCHOR = '<div class="sharebar">'
BOX = ('<p class="ala-readon" style="margin:22px 0 6px;padding:14px 16px;border:1px solid #c9bea9;'
       'border-right:4px solid #9c1d15;border-radius:10px;background:#f1ece1;font-size:14px;line-height:1.8">'
       '<a href="%s" style="color:#9c1d15;font-weight:700;text-decoration:none">الخبر ده ليه نسخة تانية على المدونة</a>'
       '<span style="display:block;font-size:11.5px;color:#7b7266;margin-top:4px">'
       'مكتوب بطريقة تانية، ولو حابب تقرا الاتنين.</span></p>')

pairs = json.loads(MAP.read_text(encoding='utf-8'))
added, present, missing, noanchor = 0, 0, [], []
for slug, blog in sorted(pairs.items()):
    f = ROOT / 'ala-ras-kol-daqiqa' / slug / 'index.html'
    if not f.exists():
        missing.append(slug)
        continue
    s = f.read_text(encoding='utf-8')
    # 2026-12-30 (A-123): a retracted record renders as a correction page: noindex, no sharebar.
    # It is still in the canonical map until the map catches up, and the missing anchor stopped
    # the whole deploy (run 52712202835). A page search engines are told to ignore does not need
    # a cross-link; skip it instead of failing the build.
    if 'name="robots" content="noindex' in s:
        present += 1
        continue
    # 2026-12-30 (agent-01MB1GJNM00VHXV6HCDC4CYW89, on main's order): the retraction template has
    # shipped more than one robots spelling, so match the content attribute loosely too. The exact
    # check above stays as the record of the case that stopped run 52712202835.
    if 'content="noindex' in s:
        present += 1
        continue
    if 'ala-readon' in s:
        present += 1
        continue
    if ANCHOR not in s:
        noanchor.append(slug)
        continue
    f.write_text(s.replace(ANCHOR, BOX % blog + ANCHOR, 1), encoding='utf-8')
    added += 1
print('crosslink: %d added, %d already there, %d not in this build, %d without an anchor'
      % (added, present, len(missing), len(noanchor)))
if missing:
    print('::notice::not in this build: %s' % ', '.join(missing[:10]))
for slug in noanchor:
    print('::error title=crosslink::no sharebar anchor in %s' % slug)
sys.exit(1 if noanchor else 0)
