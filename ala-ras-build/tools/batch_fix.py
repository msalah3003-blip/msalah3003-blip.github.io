import re
import json, os, re, sys

# 1) الوصفين: الجملة المضافة موجودة في متن المقال بالحرف
DEK = {
 'japan-fy2027-record-budget-defense-debt':
   'مقارنة الدفاع بالـ١٠ مليار دولار اللي اليابان بتدفعها سنويًا لقواعد أميركية · الضمان الاجتماعي لوحده ٤٠.٨ تريليون ين',
 'nature-ai-hallucinated-citations-100000':
   'الرقم من ملخص الدراسة نفسه · «١٢٨ ألف» اللي في تغطية تانية تقدير مش في الدراسة · والتحكيم العلمي فوّت حوالي نصفها',
}
for slug, d in DEK.items():
    p = 'ala-ras-build/editorial/%s.json' % slug
    r = json.load(open(p, encoding='utf-8'))
    body = "\n".join(r['langs']['ar']['body'])
    add = d.split('·')[-1].strip()
    if add not in body:
        print('::error::%s: the added sentence is not in the article body' % slug)
        sys.exit(1)
    r['langs']['ar']['dek'] = d
    json.dump(r, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('%s: dek=%d chars, added sentence is verbatim in the body' % (slug, len(d)))

# 2) عدّاد الصفحات على موقع الأخبار: نفس مفتاح /i18n.js (pv-<slug>)
ap = 'ala-ras-kol-daqiqa/app.js'
s = open(ap, encoding='utf-8').read()
if 'abacus.jasoncameron.dev' in s:
    print('app.js: counter already there')
else:
    s += """
/* عدّاد الصفحات — نفس مفتاح /i18n.js: pv-<slug> على abacus.jasoncameron.dev */
(function () {
  try {
    var seg = location.pathname.split('/').filter(Boolean)[0] || 'home';
    var key = 'pv-' + seg.replace(/[^a-z0-9_-]/gi, '').toLowerCase();
    fetch('https://abacus.jasoncameron.dev/hit/oneworld-evo/' + key + '?t=' + Date.now(),
          {mode: 'no-cors', keepalive: true}).catch(function () {});
  } catch (e) {}
})();
"""
    open(ap, 'w', encoding='utf-8').write(s)
    print('app.js: counter appended')

# 3) تلات صفحات اشتراك زيادة
EXTRA = [('theworldexplainedar', 'اكتشف العالم', 'TheWorldExplainedAr'),
         ('ulumbasitascience', 'علوم بسيطة', 'UlumBasitaScience'),
         ('sharhbebasata', 'شروحات ببساطة', 'SharhBebasata')]
TPL = open('go/sub/alaamaqar/index.html', encoding='utf-8').read()
made = []
for path, name, handle in EXTRA:
    d = os.path.join('go/sub', path)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, 'index.html')
    # المطابقة غير حساسة لحالة الحرف: القالب مكتوب فيه @AlAamaqAR
    html = re.sub(r'youtube\.com/@[A-Za-z0-9_]+', 'youtube.com/@' + handle, TPL)
    html = html.replace('الأعماق', name)
    # القالب بيحمل الـcanonical ومفتاح العدّاد بتاع alaamaqar — لازم يتغيروا للصفحة نفسها
    html = html.replace('/go/sub/alaamaqar/', '/go/sub/%s/' % path)
    html = html.replace('sub-alaamaqar', 'sub-%s' % path)
    open(p, 'w', encoding='utf-8').write(html)
    made.append(path)
print('go/sub: %d pages written (%s)' % (len(made), ', '.join(made)))

# 4) صفين في PROBLEMS.md
P = 'coordination/PROBLEMS.md'
txt = open(P, encoding='utf-8').read()
rows = []
if 'P-017' not in txt:
    rows.append('| P-017 | open | agent-01MAF4N09QRP0YYR0RX94ECTFT | '
                '**حد الوصف في موقع الأخبار ٨٠ حرف** (`ala-ras-build/tools/build_seo.py:819`)، والبوابة بترفض البناء كله لو وصف واحد أقصر | '
                'رن كامل ضاع على وصفين أقصر من الحد بـ٢ و٥ حروف (`japan` ٧٥ · `nature` ٧٨) — أي وكيل بيكتب `dek` جديد لازم يعدّي ٨٠ من الأول | '
                'كل الوكلاء اللي بيكتبوا سجلات | 2026-12-25 17:25 |\n')
if 'P-018' not in txt:
    rows.append('| P-018 | open | agent-01MAF4N09QRP0YYR0RX94ECTFT | '
                '**موقع الأخبار عنده GoatCounter (`alasrkol-daqiqa.goatcounter.com`) ومحدش قادر يقراه:** الـAPI بيرفض بلا توكن، ومفيش توكن في الريبو | '
                'كل قياس الزيارات على أهم أصل في الشبكة أعمى · عدّاد `abacus` بيتحسب من غير توكن، بس أرقام GoatCounter (المصادر والصفحات) مش متاحة | '
                'محمد (توكن) | 2026-12-25 17:26 |\n')
if rows:
    open(P, 'a', encoding='utf-8').write(''.join(rows))
    print('PROBLEMS.md: %d row(s) appended' % len(rows))
else:
    print('PROBLEMS.md: rows already there')
