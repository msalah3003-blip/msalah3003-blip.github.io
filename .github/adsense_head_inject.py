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
# 2026-12-30 14:00: an ad on an error page or on a page the site keeps out of the index is
# the classic AdSense policy violation. Those stay without the loader on purpose.
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]*noindex', re.I)

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.')
changed = already = total = 0
skipped_net = False
skipped_noindex = 0
for f in sorted(root.rglob('*.html')):
    # 2026-12-30 13:57: the root itself must not be matched against SKIP. Running on
    # _site made every path start with '_site', so every page was skipped and the step
    # reported success having touched nothing (measured: deploy #16273, 11:55Z, the
    # five generated pages still served 0 loader hits).
    parts = set(f.relative_to(root).parts[:-1])
    if parts & set(SKIP):
        continue
    total += 1
    s = f.read_text(encoding='utf-8', errors='surrogateescape')
    if f.name == '404.html' or NOINDEX.search(s):
        skipped_noindex += 1
        continue
    if NETWORK.search(s):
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
print('total=%d changed=%d already=%d skipped_other_network=%s skipped_noindex_or_404=%d'
      % (total, changed, already, skipped_net, skipped_noindex))
if total == 0:
    print('::warning::no page found under %s - the injector did nothing' % root)
