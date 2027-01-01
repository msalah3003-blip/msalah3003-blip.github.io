import json, hashlib
D = json.load(open('out/interior_design.json'))
S = json.load(open('interior.json'))
t = D['totals']
fp = hashlib.sha256(open('out/interior_design.json','rb').read()).hexdigest()[:12]

CSS = """@page{size:A3 landscape;margin:6mm} *{box-sizing:border-box}
body{margin:0;font:11px/1.4 "Segoe UI","Noto Naskh Arabic",sans-serif;color:#151a17}
.hd{display:flex;justify-content:space-between;align-items:flex-start;border-bottom:2px solid #151a17;padding-bottom:5px}
h1{margin:0;font-size:16px} .sub{color:#5d6660;font-size:10px}
h2{font-size:11px;margin:0 0 4px} h3{font-size:10.6px;margin:0 0 4px}
.cols{display:flex;gap:9px;margin-top:6px;align-items:flex-start}
.panel{border:1px solid #c9d0ca;border-radius:6px;padding:5px 7px}
table.d{border-collapse:collapse;font-size:9.2px;width:100%}
table.d th{background:#eef1ec;border:1px solid #9aa39c;padding:2px 4px;font-weight:700}
table.d td{border:1px solid #c9d0ca;padding:1.5px 4px}
td.n{text-align:center} td.r{text-align:right}
.note{border-right:4px solid #0f6b3a;background:#e3f3e8;padding:4px 7px;border-radius:5px;margin-top:5px;font-size:9.0px}
.warn{border-right:4px solid #a01a1a;background:#fbe3e3;padding:4px 7px;border-radius:5px;margin-top:5px;font-size:9.0px}
.bad{color:#a01a1a;font-weight:700} .ok{color:#0f6b3a}
.ft{margin-top:5px;border-top:1px solid #151a17;padding-top:3px;font-size:8.2px;color:#5d6660}
.kpi{display:flex;gap:7px;margin-top:6px}
.k{flex:1;border:1px solid #c9d0ca;border-radius:6px;padding:5px 4px;text-align:center}
.k b{display:block;font-size:15px} .k span{font-size:8.6px;color:#5d6660}
"""
def hdr(code, title, sub):
    return (f"<div class=hd><div><h1>برنامج المنشآت · قسم الداخلي (I)</h1>"
            f"<div class=sub>لوحة {code} — {title}</div><div class=sub>{sub}</div></div>"
            f"<div style='font-size:9.2px;text-align:left;border:1px solid #151a17;padding:4px 6px'>"
            f"<b>{code}</b> · 16 ديسمبر 2026<br>الحالة: <b>design-stage — مش للتنفيذ</b><br>بصمة: {fp}</div></div>")
def foot(x=""):
    ids=' · '.join(s['id'] for s in S['sources'])
    return f"<div class=ft>المصادر: {ids} · تواريخ القراءة على I-001 · {x}</div>"

# ---------- I-001 ----------
src=''.join(f"<tr><td class=n><b>{s['id']}</b></td><td class=r>{s['title_ar']}</td><td class=n>{s['read_at'][:16].replace('T',' ')}</td><td class=n>{s['status']}</td></tr>" for s in S['sources'])
rules=''.join(f"<tr><td class=n><b>{r['id']}</b></td><td class=r>{r['text_ar']}</td><td class=n>{r['source']}</td><td class=n>{r['value']}</td></tr>" for r in S['rules'])
prac=''.join(f"<tr><td class=n><b>{p['id']}</b></td><td class=r>{p['text_ar']}</td></tr>" for p in S['practice'])
lim=''.join(f"<li>{x}</li>" for x in S['limits_ar'])
viol_rows=''.join(f"<tr><td class=r>{v['name']}</td><td class=n class=bad>{v['short']}</td><td class=r class=bad>{v['why']}</td></tr>" for v in D['violations'])

i001=f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><title>I-001</title><style>{CSS}
body{{font-size:10.2px}} .panel{{padding:4px 6px}} table.d{{font-size:9.0px}}</style>
{hdr('I-001','غلاف الحزمة وأساس التصميم والمصادر','14 فراغ · 150.46 م² · كل مساحة ومحيط محسوب من هندسة الشقة نفسها · مشروع تدريبي مش مشروع عميل')}
<div class=warn style="font-size:10.4px;border-right-width:7px;padding:7px 9px;margin-top:6px"><b>أهم نتيجة في الحزمة:</b> فحص الفراغات على <b>المادة 94</b> من لائحة قانون البناء الموحد 119/2008 طلّع <b>{t['violations']} فراغات أقل من الحد الأدنى للبعد</b> في الهندسة التدريبية نفسها اللي كل التخصصات مبنية عليها. التفصيل على I-101 — المخالفة مكتوبة على وش اللوحة مش في هامش.</div>
<div class=kpi>
<div class=k><b>{t['spaces']}</b><span>فراغ</span></div>
<div class=k><b>{t['area']}</b><span>م² مساحة أرضية</span></div>
<div class=k><b>{t['wall']}</b><span>م² حوائط (إجمالي قبل خصم الفتحات)</span></div>
<div class=k><b>{t['tile_wall']}</b><span>م² تكسية حوائط</span></div>
<div class=k><b>{t['paint_wall']}</b><span>م² دهان حوائط</span></div>
<div class=k><b>{t['skirting']}</b><span>م طول وزرة</span></div>
<div class=k style="border-color:#a01a1a"><b class=bad>{t['violations']}</b><span>مخالفة م94</span></div>
</div>
<div class=cols>
<div class=panel style="flex:1.05"><h2>المصادر — بتاريخ قراءة حقيقي</h2>
<table class=d><tr><th>الرمز</th><th>المصدر</th><th>تاريخ القراءة</th><th>الحالة</th></tr>{src}</table>
<div class=note><b>اللي اتقرأ فعلًا:</b> نص المواد <b>93 و94 و96 و97</b> من اللائحة — قرأتها من الصفحة نفسها مش من مقتطف بحث: 2.70/2.30 م صافي ارتفاع · 7.5 م² و2.5 م للغرف السكنية · 3.00/1.50 للمطابخ · 1.50/1.20 للحمامات · 0.80/0.80 لدورات المياه · 8%/10% فتحات تهوية · أبواب 80/70 سم.</div></div>
<div class=panel style="flex:1"><h2>البنود المقروءة اللي بُني عليها الفحص</h2>
<table class=d><tr><th>#</th><th>النص</th><th>المصدر</th><th>القيمة</th></tr>{rules}</table></div>
</div>
<div class=cols>
<div class=panel style="flex:1"><h2>المخالفات — م94</h2>
<table class=d><tr><th>الفراغ</th><th>البعد / الحد</th><th>السبب</th></tr>{viol_rows or '<tr><td colspan=3 class=n>مفيش مخالفة</td></tr>'}</table>
<div class=warn><b>المدخل عرضه 0.41 م</b> في الهندسة التدريبية — م94 مش بيحكم المداخل، فمش مخالفة قانونية، لكنه غير عملي لنقل الأثاث (P5).</div></div>
<div class=panel style="flex:1"><h2>قيم ممارسة — مش بنود</h2>
<table class=d><tr><th>#</th><th>النص</th></tr>{prac}</table>
<div class=note><b>حدود الحزمة:</b><ul style="margin:3px 8px 0;padding:0">{lim}</ul></div></div>
</div>
{foot('مفيش رقم في اللوحة دي من غير بند أو حساب من الهندسة')}"""
open('out/I-001.html','w').write(i001)

# ---------- I-101 : space check ----------
rows=''
for s in D['spaces']:
    dchk = '—' if s['dim_ok'] is None else ('مطابق' if s['dim_ok'] else 'مخالف')
    achk = '—' if s['area_ok'] is None else ('مطابق' if s['area_ok'] else 'مخالف')
    cl = lambda v: '' if v=='مطابق' else ('class=bad' if v=='مخالف' else '')
    rows+=(f"<tr><td class=r>{s['name']}</td><td class=n>{s['type_label']}</td><td class=n>{s['w']}×{s['h']}</td>"
           f"<td class=n>{s['area']}</td><td class=n>{s['min_area'] if s['min_area'] else '—'}</td>"
           f"<td class=n {cl(achk)}>{achk}</td><td class=n>{min(s['w'],s['h'])}</td>"
           f"<td class=n>{s['min_dim'] if s['min_dim'] else '—'}</td><td class=n {cl(dchk)}>{dchk}</td>"
           f"<td class=n>{s['height']}</td><td class=n>{s['height_note'].split('—')[0].strip()}</td></tr>")
i101=f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><title>I-101</title><style>{CSS}</style>
{hdr('I-101','فحص الفراغات على الكود المصري','م94 الحد الأدنى للمسطح والبعد · م93 صافي الارتفاع · 14 فراغ · الفحص آلي من الهندسة مش من جدول مكتوب')}
<div class=cols><div class=panel style="flex:1">
<h2>الفراغات — مساحة وبعد وارتفاع</h2>
<table class=d><tr><th>الفراغ</th><th>الاستخدام</th><th>المقاس (م)</th><th>المساحة (م²)</th><th>حد المساحة</th><th>المساحة</th><th>أقل بعد (م)</th><th>حد البعد</th><th>البعد</th><th>صافي الارتفاع (م)</th><th>الأساس</th></tr>{rows}</table>
<div class=warn style="border-right-color:{'#0f6b3a' if t['violations']==0 else '#a01a1a'};background:{'#e3f3e8' if t['violations']==0 else '#fbe3e3'}"><b>النتيجة: {t["violations"]} مخالفة</b> — {("الهندسة الحالية مطابقة للمادة 94 في الـ14 فراغ. الحالة اللي قبل التصحيح كانت 4 مخالفات في البعد الأدنى: غرفة نوم 2 (2.478 م) · غرفة نوم 3 (2.124 م) · حمام 1 (1.062 م) · حمام 2 (0.885 م)، واتصلحت بتوسيع الفراغات على حساب غرفة النوم الرئيسية والطرقة مع الحفاظ على المساحة الإجمالية 150.46 م².") if t["violations"]==0 else ("كلها في البعد الأدنى مش في المساحة — والبند بيقول «المسطح الداخلي أو أي بعد»، يعني البعد لوحده يكفي للمخالفة.")}</div>
<div class=note><b>الارتفاعات:</b> 2.70 م للفراغات السكنية والمطبخ · 2.30 م للمداخل والطرقات والحمامات ودورات المياه وغرف الغسيل — دي القيم اللي م93 بيسمح بها، والليلة مكتوبة كاختيار تصميمي مطابق للحد الأدنى، مش قياس على رسومات تنفيذية.</div>
<div class=note><b>اللي مش متحقق:</b> <b>م96</b> فتحات التهوية 8% سكني و10% مرافق — مفيش جدول شبابيك في المشروع، فالنسبة مش محسوبة ومش متحقق منها. <b>م97</b> عروض الأبواب 80/70 سم — مفيش جدول أبواب، فمش متحقق.</div>
</div></div>
<div class=cols><div class=panel style="flex:1">
<h2>Rev B — الفراغات اللي اتغيّرت وليه</h2>
<table class=d><tr><th>الفراغ</th><th>قبل (م)</th><th>بعد (م)</th><th>مساحة قبل (م²)</th><th>مساحة بعد (م²)</th><th>السبب</th></tr>
<tr><td class=r>غرفة نوم رئيسية</td><td class=n>3.186</td><td class=n>2.600</td><td class=n>18.00</td><td class=n>14.69</td><td class=r>مصدر العرض للفراغات اللي تحت الحد</td></tr>
<tr><td class=r>غرفة نوم 2</td><td class=n>2.478</td><td class=n><b>2.550</b></td><td class=n>14.00</td><td class=n>14.41</td><td class=r>كانت أقل من 2.5 م — م94</td></tr>
<tr><td class=r>غرفة نوم 3</td><td class=n>2.124</td><td class=n><b>2.550</b></td><td class=n>12.00</td><td class=n>14.41</td><td class=r>كانت أقل من 2.5 م — م94</td></tr>
<tr><td class=r>حمام 1</td><td class=n>1.062</td><td class=n><b>1.250</b></td><td class=n>6.00</td><td class=n>7.06</td><td class=r>كان أقل من 1.20 م — م94</td></tr>
<tr><td class=r>حمام 2</td><td class=n>0.885</td><td class=n><b>1.250</b></td><td class=n>5.00</td><td class=n>7.06</td><td class=r>كان أقل من 1.20 م — م94</td></tr>
<tr><td class=r>طرقة</td><td class=n>2.124</td><td class=n>1.659</td><td class=n>12.00</td><td class=n>9.37</td><td class=r>م94 مش بيحكم الطرقات — استوعبت الباقي</td></tr>
<tr style="background:#eef1ec"><td class=r><b>الإجمالي</b></td><td class=n>—</td><td class=n>—</td><td class=n><b>85.00</b></td><td class=n><b>85.00</b></td><td class=r><b>المساحة الإجمالية 150.46 م² ما اتغيرتش</b></td></tr></table>
<div class=note><b>ليه مش تغيير صامت:</b> كل الكميات في الكهرباء والصحي والحريق والداخلي اتولدت من جديد على الهندسة دي، وكل حزمة اتصدرت Rev B بنص تعديل ونسخة قديمة في <code>superseded/</code>.</div></div></div>
{foot('الفحص بيتنفذ على 14 فراغ في كل مرة الحزمة بتتولد')}"""
open('out/I-101.html','w').write(i101)

# ---------- I-102 : finishes ----------
frows=''
for s in D['spaces']:
    frows+=(f"<tr><td class=r>{s['name']}</td><td class=n>{s['floor']}</td><td class=n>{s['wall']}</td><td class=n>{s['ceil']}</td>"
            f"<td class=n>{s['floor_area']}</td><td class=n>{s['wall_area']}</td><td class=n>{s['tile_wall_area'] or '—'}</td>"
            f"<td class=n>{s['paint_wall_area']}</td><td class=n>{s['ceiling_area']}</td><td class=n>{s['skirting']}</td></tr>")
i102=f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><title>I-102</title><style>{CSS}</style>
{hdr('I-102','جدول التشطيبات والمساحات','أرضية · حوائط · سقف لكل فراغ · كل مساحة = مقاس الفراغ × ارتفاعه، والوزرة = محيطه')}
<div class=panel>
<table class=d><tr><th>الفراغ</th><th>الأرضية</th><th>الحوائط</th><th>السقف</th><th>أرضية (م²)</th><th>حوائط إجمالي (م²)</th><th>تكسية حوائط (م²)</th><th>دهان (م²)</th><th>سقف (م²)</th><th>وزرة (م)</th></tr>{frows}
<tr style="background:#eef1ec"><td class=r><b>الإجمالي</b></td><td class=n>—</td><td class=n>—</td><td class=n>—</td><td class=n><b>{t['floor']}</b></td><td class=n><b>{t['wall']}</b></td><td class=n><b>{t['tile_wall']}</b></td><td class=n><b>{t['paint_wall']}</b></td><td class=n><b>{t['ceiling']}</b></td><td class=n><b>{t['skirting']}</b></td></tr></table>
<div class=note><b>حوائط إجمالية قبل خصم الفتحات</b> — مفيش جدول أبواب وشبابيك في المشروع (P4)، فمفيش خصم. لو اتضاف الجدول، الخصم بيتحسب ويُعاد إصدار اللوحة.</div>
<div class=note><b>تكسية الحوائط 2.10 م</b> في الفراغات المبللة (مطبخ · حمامات · دورة مياه · غسيل) والباقي فوقها دهان مقاوم للرطوبة (P2).</div>
</div>
{foot('المساحات من هندسة الشقة — نفس المستطيلات اللي الكهرباء والصحي والحريق اتبنوا عليها')}"""
open('out/I-102.html','w').write(i102)

# ---------- I-103 : quantities ----------
qrows=''.join(f"<tr><td class=r>{q['item']}</td><td class=n>{q['net']}</td><td class=n>{int(q['waste']*100)}%</td><td class=n><b>{q['with_waste']}</b></td></tr>" for q in D['quantities'])
i103=f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><title>I-103</title><style>{CSS}</style>
{hdr('I-103','كميات التشطيبات بالهالك','الكمية الصافية من I-102 + نسبة هالك ممارسة · مفيش تسعير في الحزمة')}
<div class=cols><div class=panel style="flex:1">
<h2>الكميات</h2>
<table class=d><tr><th>البند</th><th>الصافي</th><th>الهالك</th><th>المطلوب للمشتريات</th></tr>{qrows}</table>
<div class=note><b>الهالك ممارسة مش حساب:</b> بلاط 10% · دهان 5% · جبس 7% (P3). دي نسب تقديرية للمشتريات، والكمية الصافية هي اللي محسوبة من الهندسة.</div>
<div class=warn><b>مفيش تسعير:</b> الحزمة كميات بس. أي رقم فلوس محتاج عروض موردين بتاريخ، ومش موجود هنا.</div>
</div>
<div class=panel style="flex:1">
<h2>ملخص اللي اتحسب وإيه اللي لأ</h2>
<table class=d><tr><th>البند</th><th>الحالة</th></tr>
<tr><td class=r>مساحات الأرضيات والأسقف والحوائط</td><td class=n class=ok>محسوبة من الهندسة</td></tr>
<tr><td class=r>أطوال الوزرة</td><td class=n class=ok>محسوبة (محيط الفراغ)</td></tr>
<tr><td class=r>خصم الأبواب والشبابيك</td><td class=n class=bad>مش معمول — مفيش جدول فتحات</td></tr>
<tr><td class=r>نسبة فتحات التهوية م96</td><td class=n class=bad>مش متحقق</td></tr>
<tr><td class=r>عروض الأبواب م97</td><td class=n class=bad>مش متحقق</td></tr>
<tr><td class=r>مناسيب التشطيب (RL)</td><td class=n class=bad>مش موجودة</td></tr>
<tr><td class=r>قطاعات تفصيلية وتفاصيل تنفيذ</td><td class=n class=bad>خارج الحزمة</td></tr>
<tr><td class=r>تسعير</td><td class=n class=bad>مش موجود</td></tr></table>
<div class=note><b>الخطوة اللي بتقفل الحزمة:</b> جدول أبواب وشبابيك — بيه يتخصم من الحوائط ويتحقق م96 وم97، وتتغير الكميات. اللوحة دي بتتولد من المحرك، فالتحديث بيتعاد تلقائيًا.</div>
</div></div>
{foot('الكميات بتتولد من نفس المحرك اللي بيولد الفحص — مفيش رقم مكتوب بإيد')}"""
open('out/I-103.html','w').write(i103)
print('wrote I-001 I-101 I-102 I-103 · violations', t['violations'])
