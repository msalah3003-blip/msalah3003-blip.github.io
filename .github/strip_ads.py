#!/usr/bin/env python3
"""Strip ad-network code from the built site before it is published.

Shape taken from A-09's .github/strip_ads.py (oneworld-explained, 26 Dec): strip
after the build, fail the run if any fingerprint survives. Two things this repo
needs on top of that shape, both learned from failed runs today:

  * the slot container is not always a <div> — 135 exams pages keep theirs in an
    <aside>, which the div-only regex left behind (run 51904780143);
  * the word "Adsterra" in the privacy disclosure is not ad code, so the guard
    looks for executable code only: a script src at a network, an atOptions
    config, or a network hostname (run 51904516346 failed on the prose).

Usage:  python3 .github/strip_ads.py [_site]      (exit 0 clean, exit 1 dirty)
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.')

NET = r'nap5k|bauval|atOptions|highperformanceformat|effectivegatecpm|monetag|adsterra'
FP = re.compile(NET, re.I)
SCR = re.compile(r'<script\b[^>]*>(?:(?!</script>).)*?(?:%s)(?:(?!</script>).)*?</script>[ \t]*\n?' % NET, re.S | re.I)
SRC = re.compile(r'<script\b[^>]*\bsrc="[^"]*(?:%s)[^"]*"[^>]*>\s*</script>[ \t]*\n?' % NET, re.S | re.I)
ELEM = re.compile(r'<(div|aside|section)\b[^>]*\bclass="[^"]*\bad-slot\b[^"]*"[^>]*>.*?</\1>[ \t]*\n?', re.S | re.I)
LIVE = re.compile(r'<script\b[^>]*\bsrc="[^"]*(?:%s)[^"]*"'
                  r'|<[^>]*\bclass="[^"]*\bad-slot\b'
                  r'|atOptions\s*=|nap5k\.com|bauval\.org|highperformanceformat\.com'
                  r'|effectivegatecpm\.com|monetag\.com' % NET, re.I)

n = 0
for f in sorted(ROOT.rglob('*.html')):
    s = f.read_text(encoding='utf-8', errors='surrogateescape')
    # 2026-12-26 (A-14): no fingerprint gate on the container strip. /exams/compare.html
    # carried an empty <aside class="ad-slot"> with no network code in it, so the file was
    # skipped whole and the container shipped. Only the script regexes need the gate.
    t = s
    for _ in range(3):
        t = SCR.sub('', t)
        t = SRC.sub('', t)
        t = ELEM.sub('', t)
    if t != s:
        f.write_text(t, encoding='utf-8', errors='surrogateescape')
        n += 1
print('stripped %d files in %s' % (n, ROOT))

left = []
for f in sorted(ROOT.rglob('*.html')):
    m = LIVE.search(f.read_text(encoding='utf-8', errors='surrogateescape'))
    if m:
        left.append((str(f), m.group(0)[:80]))
for f, why in left[:20]:
    print('::error title=ads::still carries ad code: %s -> %s' % (f, why))
print('files still carrying executable ad code: %d' % len(left))
sys.exit(1 if left else 0)
