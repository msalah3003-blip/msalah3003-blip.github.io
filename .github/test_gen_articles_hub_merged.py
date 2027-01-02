#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""اختبار: أرشيف القسم بياخد المسار المدموج للأقسام اللي في الخريطة، ومساره للأقسام اللي برّه."""
import importlib.util, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('gah', os.path.join(HERE, 'gen_articles_hub.py'))
gah = importlib.util.module_from_spec(spec); spec.loader.exec_module(gah)
HOST = gah.fin_host
fails = 0
def check(sec, want):
    global fails
    got = gah.archive_url(sec, HOST)
    ok = got == want
    print(('✔' if ok else '✘'), '%-22s' % sec, '->', got.replace(HOST, ''))
    if not ok:
        print('   المتوقع:', want.replace(HOST, '')); fails += 1

check('green-building', HOST + '/handasa/green-building/all.html')
check('water-atlas',    HOST + '/handasa/water-atlas/all.html')
check('reference',      HOST + '/handasa/reference/all.html')
check('technical-office', HOST + '/technical-office/all.html')
check('geotech-ar',     HOST + '/geotech-ar/all.html')

print('\nالنتيجة:', 'نجح ٥/٥' if fails == 0 else 'فشل %d' % fails)
sys.exit(1 if fails else 0)
