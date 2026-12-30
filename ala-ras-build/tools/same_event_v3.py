#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""same_event_v3 — هل المصادر بتتكلم عن نفس الحدث؟

النسخة اللي في gen.py (v2) بتقارن توكنات من الروابط، فالروابط العربية المشفّرة
والمصادر اللي من لغات مختلفة بتفشل مهما كان الخبر واحد. v3 بتقارن **عناوين المصادر**
نفسها، وهي متاحة في كل سجل (`sources[i].title`)، وبعد تطبيع عربي.

القاعدة: مصدرين من نطاقين مختلفين، عنوانهم بيتقاطع في توكنات مميزة. التوكن المميز =
كلمة مش عامة، أو رقم، أو اسم علم. وبنقيس على العناوين مش على الروابط.

الاستخدام:
    same_event_ok_v3(title, sources) -> bool
    python3 same_event_v3.py --measure   # قياس على سجلات editorial/
"""
import json
import re
import sys
import unicodedata

# كلمات عامة في عناوين الأخبار: لو اتشالت، اللي بيفضل هو اسم الحدث.
STOP = set("""
في من على إلى الى عن مع بعد قبل خلال بين حتى أو او ثم قد كان كانت يكون تكون هذا هذه ذلك تلك
ما لا لم لن إن ان أن ألا الا هو هي هم كل بعض غير عند لدى منذ حول ضد نحو دون سوى كما لكن بل
قال قالت قالوا أعلن اعلنت أعلنت كشف كشفت نشر نشرت ذكر ذكرت أوضح أكد اكد شدد أشار أشارت
اليوم أمس امس غدا الأسبوع الاسبوع الشهر العام سنة عام يوم ساعة ساعات دقيقة دقائق
جديد جديدة أول أولى آخر أخرى عدة عدد ملايين مليون ألف الف مليار
the a an of to in on for with and or but after before during between from at by as is are was
were be been being this that these those it its he she they we you i not no new first last
say says said told announce announced report reported according week month year day hour
""".split())

_AR_MAP = {
    'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ى': 'ي', 'ئ': 'ي', 'ؤ': 'و',
    'ة': 'ه', 'ﻻ': 'لا',
}
_AR_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')


def norm_text(s):
    """تطبيع: تشكيل، همزات، تاء مربوطة، أرقام عربية، ترقيم."""
    s = unicodedata.normalize('NFKC', s or '')
    s = ''.join(ch for ch in s if not unicodedata.combining(ch))
    s = s.translate(_AR_DIGITS)
    for a, b in _AR_MAP.items():
        s = s.replace(a, b)
    s = re.sub(r'[^\w\u0600-\u06FF]+', ' ', s)
    return re.sub(r'\s+', ' ', s).strip().lower()


def tokens(s):
    out = set()
    for t in norm_text(s).split():
        if len(t) < 3 and not t.isdigit():
            continue
        if t in STOP:
            continue
        out.add(t)
    return out


def _num(t):
    return t.isdigit() and len(t) >= 2


def _ed1(a, b):
    """مسافة تعديل واحدة؟ (مستخدمة للتقارب الإملائي المحدود فقط)."""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 2:
        return False
    if la == lb:
        diff = sum(1 for x, y in zip(a, b) if x != y)
        return diff <= 1
    if la > lb:
        a, b, la, lb = b, a, lb, la
    i = j = 0
    skipped = 0
    while i < la and j < lb:
        if a[i] == b[j]:
            i += 1
            j += 1
            continue
        skipped += 1
        if skipped > 1:
            return False
        j += 1
    return True


def _close(a, b):
    """كلمتين عربيتين متقاربتين إملائيًا: >=٤ حروف بمسافة ١، و>=٧ بمسافتين.

    الرقم مش بيتقارب، والاسم العلم مش بيتقارب — التقارب للخطأ المطبعي بس.
    """
    if a.isdigit() or b.isdigit():
        return False
    if not (re.search(r'[\u0600-\u06FF]', a) and re.search(r'[\u0600-\u06FF]', b)):
        return False
    m = min(len(a), len(b))
    if m < 4:
        return False
    if _ed1(a, b):
        return True
    if m >= 7 and len(a) == len(b):
        return sum(1 for x, y in zip(a, b) if x != y) <= 2
    return False


def similar(ta, tb, floor=0.34):
    """تشابه عنوانين: تقاطع التوكنات المميزة ÷ أصغر مجموعة، مع وزن للأرقام والأسماء."""
    a, b = tokens(ta), tokens(tb)
    if not a or not b:
        return 0.0, 0
    inter = a & b
    # ٣٠/١٢ ٠٢:٤٥ (main): تقارب إملائي محدود — «الرقاق» و«رقائق» خبر واحد. مقيّد بالكلمات
    # العربية >=٤ حروف وبمسافة ١ (٢ للكلمات >=٧)، ومش على الأرقام.
    _extra = set()
    for x in a:
        if x in b:
            continue
        for y in b:
            if _close(x, y):
                _extra.add(x)
                break
    if _extra:
        inter = inter | _extra
    shared_nums = {t for t in inter if _num(t)}
    # اسم علم/كلمة نادرة: توكن طويل مش رقم
    shared_long = {t for t in inter if not _num(t) and len(t) >= 5}
    ratio = len(inter) / min(len(a), len(b))
    score = ratio + 0.15 * len(shared_nums) + 0.10 * len(shared_long)
    return min(score, 1.5), len(inter)


def domain(u):
    m = re.match(r'https?://([^/]+)', (u or '').strip())
    if not m:
        return ''
    h = m.group(1).lower()
    parts = h.split('.')
    if len(parts) >= 2:
        h = '.'.join(parts[-2:])
    return h


def same_event_ok_v3(title, sources, n_expected=None, floor=0.34, need=2):
    """مصدرين على الأقل من نطاقين مختلفين، عنوانهم بيتقاطع مع بعض أو مع عنوان السجل."""
    srcs = [s for s in (sources or []) if (s.get('title') or s.get('url'))]
    if len(srcs) < 2:
        return False
    best = {}
    for i in range(len(srcs)):
        for j in range(i + 1, len(srcs)):
            a, b = srcs[i], srcs[j]
            if domain(a.get('url')) == domain(b.get('url')):
                continue
            sc, shared = similar(a.get('title') or '', b.get('title') or '', floor)
            ok = sc >= floor or (shared >= 2 and sc >= 0.25)
            if not ok:
                # مسار احتياطي: عنوان المصدر بيتقاطع مع عنوان السجل
                s1, _ = similar(title, a.get('title') or '')
                s2, _ = similar(title, b.get('title') or '')
                ok = s1 >= floor and s2 >= floor
            if ok:
                for d in (domain(a.get('url')), domain(b.get('url'))):
                    best[d] = True
    return len(best) >= need


def _load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def measure():
    import glob
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    if '--root' in sys.argv:
        root = sys.argv[sys.argv.index('--root') + 1]
    fails = _load(os.path.join(root, 'data', 'gate-failures.json'))
    failing = {x['slug'] for x in fails['failing_live_pages'] if 'same_event' in x['problem']}
    recs = {}
    for p in glob.glob(os.path.join(root, 'editorial', '*.json')):
        try:
            r = _load(p)
        except Exception:
            continue
        if isinstance(r, dict) and r.get('slug'):
            recs[r['slug']] = r
    now_pass = now_fail = 0
    still = []
    for slug in sorted(failing):
        r = recs.get(slug)
        if not r:
            continue
        ar = (r.get('langs') or {}).get('ar') or {}
        if same_event_ok_v3(ar.get('title') or '', ar.get('sources') or []):
            now_pass += 1
        else:
            now_fail += 1
            still.append(slug)
    print('same_event failing pages: %d (records found: %d)' % (len(failing), now_pass + now_fail))
    print('v3 passes now: %d | still failing: %d' % (now_pass, now_fail))
    for s in still[:40]:
        print('  still:', s)
    # الانحدار: صفحات مش في قائمة الفشل ومصادرها ٢+ — v3 مايصحّيش يرفضها
    reg = okc = 0
    for slug, r in recs.items():
        if slug in failing:
            continue
        ar = (r.get('langs') or {}).get('ar') or {}
        src = ar.get('sources') or []
        if len(src) < 2:
            continue
        if same_event_ok_v3(ar.get('title') or '', src):
            okc += 1
        else:
            reg += 1
    print('control (not failing, 2+ sources): pass=%d  regressions=%d' % (okc, reg))
    # الإيجابيات الكاذبة: مصدرين من خبرين مختلفين
    import random
    random.seed(7)
    cand = [s for s in recs if len(((recs[s].get('langs') or {}).get('ar') or {}).get('sources') or []) >= 2]
    fp = 0
    trials = 300
    for _ in range(trials):
        a, b = random.sample(cand, 2)
        ta = ((recs[a].get('langs') or {}).get('ar') or {}).get('title') or ''
        sa = ((recs[a].get('langs') or {}).get('ar') or {}).get('sources') or []
        sb = ((recs[b].get('langs') or {}).get('ar') or {}).get('sources') or []
        if same_event_ok_v3(ta, [sa[0], sb[0]]):
            fp += 1
    print('cross-event pairs wrongly accepted: %d / %d' % (fp, trials))
    return 0


if __name__ == '__main__':
    if '--measure' in sys.argv:
        sys.exit(measure())
    print('same_event_v3 selftest')
    S = lambda u, t: {'url': u, 'title': t}
    ok = True
    # نفس الحدث، عنوانين من نطاقين
    ok &= same_event_ok_v3('آبل تصلح ثغرة في iOS 27.3.1',
                           [S('https://a.com/1', 'آبل تصلح ثغرة iOS 27.3.1 بعد استغلالها'),
                            S('https://b.com/2', 'آبل تصلح ثغرة iOS 27.3.1')])
    # حدثين مختلفين
    ok &= not same_event_ok_v3('آبل تصلح ثغرة في iOS',
                               [S('https://a.com/1', 'مصر تعلن موازنة جديدة للعام المقبل'),
                                S('https://b.com/2', 'منتخب الأهلي يفوز على الزمالك')])
    # نفس النطاق مرتين = مصدر واحد
    ok &= not same_event_ok_v3('خبر',
                               [S('https://a.com/1', 'نفس الخبر عن الزلزال في سوريا'),
                                S('https://a.com/2', 'نفس الخبر عن الزلزال في سوريا')])
    print('selftest: %s' % ('PASS' if ok else 'FAIL'))
    sys.exit(0 if ok else 1)
