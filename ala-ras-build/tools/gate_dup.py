#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_dup.py — بوابة التكرار: مفتاح «كيان + مجال» بتطابق تام، وتشابه المتن شبكة أمان.

المنطق (main، ٢٦/١٢، #379):
  - مفتاح مطابق تمامًا وسجل بتاريخ النهاردة → رفض آلي (خروج ١)
  - مفتاح مطابق من أيام فاتت            → تحذير (دَين قديم، مش بيوقف البناء)
  - تشابه متن ≥ ٠٫١٠                     → تحذير بشري، الصفحة بتنزل
  - أقل من كده                           → عادي

المفتاح مش العنوان: (المجال + أول كلمتين معنويين من العنوان) بعد شيل كلمات الوقف. التطابق تام،
فـ«قبة فلورنسا» بعنوان تاني بتقع على نفس المفتاح. الشبكة تحت المفتاح لللي المفتاح ما شافهوش.

  python3 tools/gate_dup.py             # بوّابة
  python3 tools/gate_dup.py --report    # طباعة بس
  python3 tools/gate_dup.py --selftest  # يثبت إن البوابة بترفض تكرار حقيقي
"""
import datetime
import glob
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EDITORIAL = os.path.join(ROOT, 'editorial')
CAIRO = datetime.timezone(datetime.timedelta(hours=2))
THRESHOLD = 0.10

STOP = set('في من على عن إلى الى مع بعد قبل بين هذا هذه ذلك التي الذي اللي هو هي كل بعض عند لكن '
           'كما حتى ثم قد لا ما إن أن أو و يا أي اي'.split())


def norm(text):
    text = unicodedata.normalize('NFKC', text or '')
    return re.sub(r'[^\w\u0600-\u06FF ]', ' ', text)


def tokens(text):
    return [w for w in norm(text).split() if len(w) > 2 and w not in STOP]


def key_of(rec):
    toks = tokens(rec['title'])
    if not toks:
        return None
    return (rec.get('field') or '', tuple(sorted(toks[:2])))


def words(text):
    return set(tokens(text))


def sim(a, b):
    A, B = words(a), words(b)
    return len(A & B) / len(A | B) if A and B else 0.0


def records():
    out = []
    for path in sorted(glob.glob(os.path.join(EDITORIAL, '*.json'))):
        try:
            data = json.load(open(path, encoding='utf-8'))
        except Exception as exc:
            print('::warning::%s unreadable: %s' % (os.path.basename(path), exc))
            continue
        for rec in (data if isinstance(data, list) else [data]):
            if not isinstance(rec, dict) or not rec.get('slug'):
                continue
            if str(rec.get('kind') or '').startswith('example'):
                continue
            ar = (rec.get('langs') or {}).get('ar') or {}
            if not ar.get('title'):
                continue
            out.append({
                'slug': rec['slug'],
                'title': ar['title'],
                'body': ' '.join(ar.get('body') or []),
                'field': rec.get('field') or '',
                'published': rec.get('published_at') or '',
            })
    return out


def evaluate(recs, today):
    errors, warnings = [], []
    by_key = {}
    for rec in recs:
        k = key_of(rec)
        if k:
            by_key.setdefault(k, []).append(rec)
    for k, rs in sorted(by_key.items()):
        if len(rs) < 2:
            continue
        fresh = any((r['published'] or '')[:10] >= today for r in rs)
        for i in range(len(rs)):
            for j in range(i + 1, len(rs)):
                line = '%s / %s | %s ↔ %s' % (k[0], ' '.join(k[1]), rs[i]['slug'], rs[j]['slug'])
                (errors if fresh else warnings).append(line)
    for i in range(len(recs)):
        for j in range(i + 1, len(recs)):
            s = sim(recs[i]['title'] + ' ' + recs[i]['body'], recs[j]['title'] + ' ' + recs[j]['body'])
            if s >= THRESHOLD:
                warnings.append('تشابه %.3f | %s ↔ %s' % (s, recs[i]['slug'], recs[j]['slug']))
    return errors, warnings


def selftest():
    base = [{'slug': 'a', 'title': 'قبة فلورنسا تفتح للزوار', 'body': 'نص أول عن القبة', 'field': 'world',
             'published': '2026-12-20T10:00:00+02:00'}]
    dup = base + [{'slug': 'b', 'title': 'قبة فلورنسا: الزوار رجعوا', 'body': 'نص تاني عن القبة',
                   'field': 'world', 'published': '2026-12-26T06:00:00+02:00'}]
    errs, _ = evaluate(dup, '2026-12-26')
    ok = len(errs) == 1
    print('selftest: مفتاح مكرر بتاريخ النهاردة → %d خطأ (%s)' % (len(errs), 'صح' if ok else 'غلط'))
    old = [dict(base[0]), dict(base[0], slug='c', published='2026-12-19T10:00:00+02:00')]
    errs2, warns2 = evaluate(old, '2026-12-26')
    ok2 = not errs2 and warns2
    print('selftest: مفتاح مكرر قديم → %d خطأ و%d تحذير (%s)' % (len(errs2), len(warns2), 'صح' if ok2 else 'غلط'))
    return 0 if (ok and ok2) else 1


def main():
    if '--selftest' in sys.argv:
        return selftest()
    report_only = '--report' in sys.argv
    recs = records()
    today = datetime.datetime.now(CAIRO).date().isoformat()
    errors, warnings = evaluate(recs, today)
    for line in warnings:
        print('::warning::تكرار محتمل: ' + line)
    for line in errors:
        print('::error::مفتاح مكرر: ' + line)
    print('gate_dup: %d سجل · %d خطأ · %d تحذير' % (len(recs), len(errors), len(warnings)))
    return 1 if (errors and not report_only) else 0


if __name__ == '__main__':
    sys.exit(main())
