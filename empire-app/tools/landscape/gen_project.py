# -*- coding: utf-8 -*-
"""مولّد مرايا المشروع — empire-app/data/landscape/villa-garden.json

القاعدة (قرار 2026-12-13): detail.* هو المصدر الوحيد. أي مصفوفة على المستوى
الأعلى (stages · zones · elements · maintenance) بتتولّد منه، وممنوع تتكتب بإيد.

  python3 gen_project.py            # فحص: يفشل لو المرايا مش مطابقة
  python3 gen_project.py --write    # يولّد المرايا من detail ثم يفحص

الخروج: 0 = مطابق · 1 = اختلاف أو ملف ناقص.
"""
import json, sys, hashlib

# المسار نسبي لجذر الريبو (مش مسار جهاز): السكربت بيتشغّل من غير وسيط
PATH = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else \
    'empire-app/data/landscape/villa-garden.json'
MIRRORS = ('stages', 'zones', 'elements', 'maintenance')


def load():
    with open(PATH, encoding='utf-8') as f:
        return json.load(f)


def save(v):
    with open(PATH, 'w', encoding='utf-8') as f:
        json.dump(v, f, ensure_ascii=False, indent=1)


def compare(v):
    d = v.get('detail') or {}
    bad = []
    for k in MIRRORS:
        src = d.get(k)
        if src is None:
            bad.append((k, 'detail.%s مش موجود' % k)); continue
        top = v.get(k)
        if top is None:
            bad.append((k, 'المرآة فوق مش موجودة — شغّل --write')); continue
        if top != src:
            if isinstance(top, list) and isinstance(src, list):
                bad.append((k, 'مختلفة: فوق %d عنصر · جوه %d عنصر' % (len(top), len(src))))
            else:
                bad.append((k, 'مختلفة'))
    return bad


def main():
    write = '--write' in sys.argv
    v = load()
    if write:
        d = v['detail']
        for k in MIRRORS:
            v[k] = json.loads(json.dumps(d[k]))
        save(v)
        print('اتولّدت المرايا: ' + ' · '.join('%s=%d' % (k, len(v[k])) for k in MIRRORS))
        v = load()
    bad = compare(v)
    b = open(PATH, 'rb').read()
    print('%s · %d بايت · sha256 %s' % (PATH, len(b), hashlib.sha256(b).hexdigest()[:16]))
    if bad:
        print('فشل الفحص:')
        for k, why in bad:
            print('  ✗ %s — %s' % (k, why))
        print('الإصلاح: python3 gen_project.py %s --write' % PATH)
        return 1
    print('الفحص تمام: المرايا مطابقة لـdetail.* في ' + ' · '.join(MIRRORS))
    return 0


if __name__ == '__main__':
    sys.exit(main())
