"""The five titles and descriptions, verbatim from main, plus the Japan defence number.

Writes title + dek into ala-ras-build/editorial/<slug>.json (the source gen.py renders into
<title>, meta description, og:title and og:description), and fixes 13.3 -> 13.389 trillion yen
in the Japan dek and body. Nothing else in those files is touched.
"""
import json
import re
import sys

E = 'ala-ras-build/editorial/'

NEW = {
 'fra-robo-advisory-competition-stockastic': {
  'title': 'الرقابة المالية أعلنت تأهل ٥ شركات في الاستشارات الاستثمارية بالذكاء الاصطناعي',
  'dek': '١٥ فريق · ٥ وصلوا النهائي · Stockastic الأولى بـ٣٠٠ ألف جنيه · والأربعة التانيين مسار سريع للجنة الاختبار',
 },
 'telda-pay-android-offline-payments': {
  'title': 'بنك القاهرة وتيلدا يطلقان الدفع بهاتف أندرويد بدون بطاقة أو إنترنت',
  'dek': 'الخدمة اشتغلت ٢١ ديسمبر · الشركتين ما أعلنوش الرسوم ولا حدود المعاملات · قايمة الأجهزة مش منشورة',
 },
 'korea-customs-ai-hack-860000-travelers': {
  'title': 'جمارك كوريا: اختراق بمساعدة الذكاء الاصطناعي يهدد بيانات ٨٦٠ ألف مسافر',
  'dek': 'الجهة هي دائرة الجمارك الكورية (Korea Customs Service) — موقع الإقرارات الجمركية',
 },
 'nature-ai-hallucinated-citations-100000': {
  'title': 'نيتشر: أكثر من ١٠٠ ألف استشهاد مزيّف في ٢٠٢٥ — من ٥٫٥ مليون ورقة',
  'dek': 'الرقم من ملخص الدراسة نفسه · «١٢٨ ألف» اللي في تغطية تانية تقدير مش في الدراسة',
 },
 'japan-fy2027-record-budget-defense-debt': {
  'title': 'اليابان تقر موازنة ٢٠٢٧ بـ١٥١٫٦ تريليون ين — الدفاع ١٣٫٤ تريليون ين و٨٢٫٨ مليار دولار',
  'dek': 'مقارنة الدفاع بالـ١٠ مليار دولار اللي اليابان بتدفعها سنويًا لقواعد أميركية',
 },
}

for slug, new in NEW.items():
    p = E + slug + '.json'
    r = json.load(open(p, encoding='utf-8'))
    ar = r['langs']['ar']
    old_t, old_d = ar.get('title'), ar.get('dek')
    ar['title'] = new['title']
    ar['dek'] = new['dek']
    if r.get('title'):
        r['title'] = new['title']
    changed = 0
    if slug == 'japan-fy2027-record-budget-defense-debt':
        # الرقم الصح من المصدر: ١٣٫٣٨٩ تريليون ين
        def fix(x):
            if isinstance(x, str):
                return (x.replace('١٣.٣ تريليون', '١٣.٣٨٩ تريليون')
                         .replace('١٣٫٣ تريليون', '١٣٫٣٨٩ تريليون'))
            if isinstance(x, list):
                return [fix(i) for i in x]
            return x
        before = json.dumps(ar, ensure_ascii=False)
        ar['dek'] = fix(ar['dek'])
        ar['body'] = fix(ar['body'])
        after = json.dumps(ar, ensure_ascii=False)
        changed = (before.count('١٣.٣ تريليون') + before.count('١٣٫٣ تريليون')) - (after.count('١٣.٣ تريليون') + after.count('١٣٫٣ تريليون'))
    json.dump(r, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('%s\n  title: %s -> %s\n  dek  : %s -> %s\n  number fixes: %d'
          % (slug, (old_t or '')[:40], new['title'][:40], (old_d or '')[:30], new['dek'][:30], changed))

# فحص: العنوان والوصف والـOG كلهم لازم يطلعوا من نفس المصدر بعد البناء
bad = []
for slug in NEW:
    r = json.load(open(E + slug + '.json', encoding='utf-8'))
    if r['langs']['ar']['title'] != NEW[slug]['title'] or r['langs']['ar']['dek'] != NEW[slug]['dek']:
        bad.append(slug)
if bad:
    print('::error::not written: %s' % bad)
    sys.exit(1)
print('all five records carry the new title and description')
