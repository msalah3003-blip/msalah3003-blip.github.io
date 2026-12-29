#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Put the AdSense loader in every published page head, once.

Idempotent: a page that already carries the loader is left untouched.
Skips source trees that are not published (_src, _i18n, build tools, .git).

Usage: python3 .github/adsense_head_inject.py   (prints changed / already / total)
"""
import pathlib, re, sys

CLIENT = "ca-pub-3196295792867801"
TAG = ('<script async crossorigin="anonymous" '
       'src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=%s"></script>' % CLIENT)
SKIP = ('_src', '_i18n', 'ala-ras-build', 'empire-app', '.git', '.github', 'node_modules', '_site')
NETWORK = re.compile(r'nap5k|bauval|atOptions|highperformanceformat|effectivegatecpm|monetag|adsterra', re.I)
SCRIPT = re.compile(r'<script\b[^>]*>.*?</script>|<script\b[^>]*/>', re.I | re.S)

root = pathlib.Path('.')
changed = already = total = 0
skipped_net = False
for f in sorted(root.rglob('*.html')):
    parts = set(f.parts)
    if parts & set(SKIP):
        continue
    total += 1
    s = f.read_text(encoding='utf-8', errors='surrogateescape')
    if NETWORK.search(' '.join(SCRIPT.findall(s))):
        skipped_net = True
        continue
    if 'adsbygoogle.js?client=' in s:
        already += 1
        continue
    if '</head>' not in s:
        continue
    s = s.replace('</head>', TAG + '</head>', 1)
    f.write_text(s, encoding='utf-8', errors='surrogateescape')
    changed += 1
print('total=%d changed=%d already=%d skipped_other_network=%s' % (total, changed, already, skipped_net))
