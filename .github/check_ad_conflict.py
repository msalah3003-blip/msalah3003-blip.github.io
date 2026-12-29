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
# ٢٩/١٢ ٢١:٠٠ (main): البوابة كانت بتقفل النشر ٦ مرات على صفحة الخصوصية لأنها **بتوصف** إن
# شبكة Adsterra اتشالت — الكلمة في نص، مش سكربت. الاسم لوحده مش إعلان. الفصل بقى:
#   NETWORK_CODE: رموز مش بتظهر إلا في كود إعلان — تتطابق زي ما هي.
#   NETWORK_NAME: اسم شبكة بيتطابق بس لما يبقى في URL أو في src/href — مكان السكربت.
NETWORK_CODE = re.compile(r'nap5k|bauval|atOptions|highperformanceformat|effectivegatecpm', re.I)
NETWORK_NAME = re.compile(
    r'(?:https?:)?//[^\s"\'<>]*\b(?:adsterra|monetag)\b[^\s"\'<>]*'
    r'|(?:src|href)\s*=\s*["\'][^"\']*\b(?:adsterra|monetag)\b', re.I)

bad = []
pages = 0
for f in sorted(ROOT.rglob('*.html')):
    s = f.read_text(encoding='utf-8', errors='surrogateescape')
    pages += 1
    a = ADSENSE.search(s)
    n = NETWORK_CODE.search(s) or NETWORK_NAME.search(s)
    if a and n:
        bad.append((str(f), a.group(0)[:40], n.group(0)[:40]))

print('checked %d pages; both networks on %d' % (pages, len(bad)))
for path, a, n in bad[:25]:
    print('::error title=ad-conflict::%s -> adsense(%s) + network(%s)' % (path, a, n))
sys.exit(1 if bad else 0)
