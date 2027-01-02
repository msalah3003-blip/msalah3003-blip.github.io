#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""اختبار: الـhreflang بياخد الكانونيكال لو موجود، ومسار الصفحة لو مفيش."""
import importlib.util, os, sys
spec = importlib.util.spec_from_file_location('lg', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lang_guard.py'))
lg = importlib.util.module_from_spec(spec); spec.loader.exec_module(lg)
BASE = 'https://msalah3003-blip.github.io'
fails = 0
def check(name, out, want):
    global fails
    ok = want in out
    print(('✔' if ok else '✘'), name, '|', out.replace('\n', ' '))
    if not ok: fails += 1

# ١) صفحة كانونيكالها مختلف عن مسارها → hreflang بالكانونيكال
out = lg.alternates('/green-building/calc.html', 'ar', None, BASE, BASE + '/handasa/green-building/calc.html')
check('canonical مختلف', out, 'href="%s/handasa/green-building/calc.html"' % BASE)
if '/green-building/calc.html"' in out.replace('/handasa/green-building/calc.html', ''):
    print('✘ لسه فيه إشارة للمسار القديم'); fails += 1

# ٢) صفحة بلا canonical → hreflang بمسارها
out2 = lg.alternates('/green-building/calc.html', 'ar', None, BASE, None)
check('بلا canonical', out2, 'href="%s/green-building/calc.html"' % BASE)

# ٣) canonical فاضي (سلسلة فاضية) → يرجع للمسار
out3 = lg.alternates('/x/y.html', 'ar', None, BASE, '')
check('canonical فاضي', out3, 'href="%s/x/y.html"' % BASE)

print('\nالنتيجة:', 'نجح' if fails == 0 else 'فشل %d' % fails)
sys.exit(1 if fails else 0)
