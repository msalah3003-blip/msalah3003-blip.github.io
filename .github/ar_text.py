#!/usr/bin/env python3
"""تطبيع النص العربي قبل أي بحث أو مطابقة.

ليه: 2026-12-29 — بحث عن «السعر المخطط» رجّع صفر كوميت، والحقيقة إن الملف
مكتوب فيه «المخطّط» بشدّة على الطاء. البحث الحرفي قال «مفيش»، وكان غلط.
أي سكربت بيدوّر على محتوى عربي يستخدم الدالة دي.
"""
import re
import sys

TASHKEEL = re.compile('[\u064B-\u0652\u0670\u0640\u200B-\u200F\u061C]')

def normalize(s):
    if not s:
        return ''
    s = TASHKEEL.sub('', s)
    s = s.replace('\u0623', '\u0627').replace('\u0625', '\u0627').replace('\u0622', '\u0627')
    s = s.replace('\u0629', '\u0647')
    s = s.replace('\u0649', '\u064A')
    s = re.sub(r'\s+', ' ', s)
    return s.strip()

def contains(haystack, needle):
    return normalize(needle) in normalize(haystack)

def selftest():
    cases = [
        ('السعر المخطّط · الشراء لسه مش متاح', 'السعر المخطط', True),
        ('السعر المخطّط', 'المخطّط', True),
        ('حزمة مراجعة', 'حزمه مراجعه', True),
        ('مصطفى', 'مصطفي', True),
        ('أحمد', 'احمد', True),
        ('سعر المتجر', 'سعر البائع', False),
    ]
    bad = 0
    for hay, needle, want in cases:
        got = contains(hay, needle)
        if got != want:
            bad += 1
            print('FAIL %r in %r -> %s (want %s)' % (needle, hay, got, want))
    print('selftest: %d cases, %d failures' % (len(cases), bad))
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(selftest())
