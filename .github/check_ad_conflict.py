#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fail the deploy when one page carries both AdSense and a third-party ad network.

main, 2026-12-26 13:18: «ممنوع AdSense وAdsterra/Monetag على نفس الصفحة. جوجل بتقفل حساب أدسنس لو
لقيت شبكة تانية بتدفع على نفس المحتوى … الخسارة مش إعلان — الحساب كله.» و«اعمله — فحص تعارض في
الـdeploy بيفشل لو صفحة فيها الاتنين. ده مش حارس إعلانات، ده حماية حساب.»

This checks coexistence only. It never removes an ad and it does not care which network a page uses;
one network per page is the rule, and the page may carry either.

Usage:  python3 .github/check_ad_conflict.py _site     (exit 0 clean, exit 1 a page has both)
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '_site')

ADSENSE = re.compile(r'adsbygoogle|pagead2\.googlesyndication|ca-pub-\d+', re.I)
NETWORK = re.compile(r'nap5k|bauval|atOptions|highperformanceformat|effectivegatecpm|monetag|adsterra', re.I)
# 2026-12-29: الشبكة بتتدوّر في كود السكربت بس (وسم script أو src)، مش في نص الصفحة.
SCRIPT = re.compile(r'<script\b[^>]*>.*?</script>|<script\b[^>]*/>', re.I | re.S)

bad = []
pages = 0
for f in sorted(ROOT.rglob('*.html')):
    s = f.read_text(encoding='utf-8', errors='surrogateescape')
    pages += 1
    a = ADSENSE.search(s)
    code = ' '.join(SCRIPT.findall(s))
    n = NETWORK.search(code)
    if a and n:
        bad.append((str(f), a.group(0)[:40], n.group(0)[:40]))

print('checked %d pages; both networks on %d' % (pages, len(bad)))
for path, a, n in bad[:25]:
    print('::error title=ad-conflict::%s -> adsense(%s) + network(%s)' % (path, a, n))
sys.exit(1 if bad else 0)
