#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Every published page carries the counter — and the counter ignores bots.

main, 2026-12-27 03:53: 490 pages entered the map in six hours and counter coverage fell from 64.8%
to 49%. Measured on the served site at 03:54: 2,713 of 5,199 pages carried the counter, 2,486 did
not, and 2,134 of those were molakhas, whose build never had it.

This is the main repo's half: any page in the staged site without the GoatCounter snippet gets it,
right before </body>. A page that already carries one is left alone. molakhas has its own copy of
this step in its own workflow, because it publishes from a zip in a different repo.

2026-12-31 (وكيل 122) — bot filter:
  * Snippet now carries the bot filter inline, so a page needs no extra asset file.
  * Pages that already carry a bare counter are UPGRADED in place: the guard script goes before the
    count.js tag and the filter goes after it. Running twice changes nothing (idempotent).
  * The filter never throws: any error leaves count.js running exactly as before.
"""
import pathlib
import re
import sys

COUNT_SRC = "//gc.zgo.at/count.js"
TAG = ('<script data-goatcounter="https://alasrkol-daqiqa.goatcounter.com/count" '
       'async src="//gc.zgo.at/count.js"></script>')
GUARD = '<script>window.goatcounter=Object.assign(window.goatcounter||{},{no_onload:true});</script>'
FILTER = (
    '<script>(function(){function b(){try{var u=(navigator.userAgent||"").toLowerCase();'
    'if(/bot|crawl|spider|headless|python|curl|wget|monitor|preview/.test(u))return "ua";'
    'if(navigator.webdriver===true)return "wd";'
    'var r=!!document.referrer,s=!!(window.screen&&screen.width>0&&screen.height>0);'
    'if(!r&&!s)return "silent"}catch(e){}return false}'
    'function g(){try{var gc=window.goatcounter;if(!gc){setTimeout(g,300);return}'
    'if(gc.no_onload!==true)return;'
    'if(typeof gc.count!=="function"){setTimeout(g,300);return}'
    'if(b())return;gc.count();if(typeof gc.bind_events==="function")gc.bind_events()}catch(e){}}'
    'if(document.readyState==="complete")setTimeout(g,0);else window.addEventListener("load",g)})();</script>'
)
SNIPPET = GUARD + TAG + FILTER
HAS_FILTER = 'navigator.webdriver'
HAS_ANY = re.compile(r'goatcounter|gc\.zgo\.at', re.I)
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', re.I)
TAG_RE = re.compile(r'<script[^>]*data-goatcounter=[^>]*src=["\']//gc\.zgo\.at/count\.js["\'][^>]*>\s*</script>', re.I)


def upgrade(s):
    """ضيف الفلتر لصفحة فيها عدّاد قديم. بيرجع (نص جديد, اتغيّرت؟)"""
    if HAS_FILTER in s:
        return s, False
    m = TAG_RE.search(s)
    if not m:
        return s, False
    tag = m.group(0)
    return s[:m.start()] + GUARD + tag + FILTER + s[m.end():], True


def main():
    site = pathlib.Path(sys.argv[sys.argv.index('--site') + 1])
    added = upgraded = already = skipped = 0
    for p in sorted(site.rglob('*.html')):
        rel = p.relative_to(site).as_posix()
        if rel.startswith(('_design/', 'print/', '_src/')):
            skipped += 1
            continue
        s = p.read_text(encoding='utf-8', errors='surrogateescape')
        if HAS_ANY.search(s):
            new, changed = upgrade(s)
            if changed:
                p.write_text(new, encoding='utf-8', errors='surrogateescape')
                upgraded += 1
            else:
                already += 1
            continue
        if NOINDEX.search(s[:8000]):
            skipped += 1
            continue
        if '</body>' not in s:
            skipped += 1
            continue
        p.write_text(s.replace('</body>', SNIPPET + '</body>', 1), encoding='utf-8', errors='surrogateescape')
        added += 1
    print('counter added to %d page(s); %d upgraded with bot filter; %d already had one; %d skipped'
          % (added, upgraded, already, skipped))


if __name__ == '__main__':
    main()
