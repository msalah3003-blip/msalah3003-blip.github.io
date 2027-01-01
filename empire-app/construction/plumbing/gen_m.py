import json, hashlib
d=json.load(open('out/plumb_design.json')); D=json.load(open('plumbing.json'))
fp=hashlib.sha256(open('out/plumb_design.json','rb').read()).hexdigest()[:12]
def head(no,title,sub):
    return f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><style>
@page{{size:A3 landscape;margin:8mm}} *{{box-sizing:border-box}}
body{{margin:0;font:11.5px/1.5 "Segoe UI","Noto Naskh Arabic",sans-serif;color:#151a17}}
.hd{{display:flex;justify-content:space-between;border-bottom:2px solid #151a17;padding-bottom:6px}}
h1{{margin:0;font-size:17px}} .sub{{color:#5d6660;font-size:10.5px}}
.panel{{border:1px solid #c9d0ca;border-radius:7px;padding:8px 10px;margin-top:8px}}
h2{{font-size:12.5px;margin:0 0 5px}}
table.d{{border-collapse:collapse;font-size:10.2px;width:100%}}
table.d th{{background:#eef1ec;border:1px solid #9aa39c;padding:3px 5px}}
table.d td{{border:1px solid #c9d0ca;padding:2.4px 5px}}
td.n{{text-align:center;white-space:nowrap}}
.note{{border-right:4px solid #0f6b3a;background:#e3f3e8;padding:6px 9px;border-radius:5px;margin-top:8px;font-size:10px}}
.warn{{border-right:4px solid #a01a1a;background:#fbe3e3;padding:6px 9px;border-radius:5px;margin-top:8px;font-size:10px}}
.cols{{display:flex;gap:10px;align-items:flex-start}}
.ft{{margin-top:8px;border-top:1px solid #151a17;padding-top:5px;font-size:8.8px;color:#5d6660}}
</style>
<div class=hd><div><h1>برنامج المنشآت · قسم الصحي/الميكانيكا (M)</h1>
<div class=sub>لوحة {no} — {title} · مشروع تدريبي شقة 150.46 م² (نموذجي)</div>
<div class=sub>{sub}</div></div>
<div style="font-size:10px;text-align:left;border:1px solid #151a17;padding:5px 8px"><b>{no}</b> · 16 ديسمبر 2026<br>الحالة: <b>design-stage — مش للتنفيذ</b><br>بصمة: {fp}</div></div>"""


def supply_svg(d):
    rows=d['supply']['branches']; y=70; out=''
    out+='<rect x="40" y="20" width="120" height="34"/><text x="100" y="42" text-anchor="middle" font-size="11">خزان 600 لتر</text>'
    out+='<line x1="100" y1="54" x2="100" y2="80"/>'
    out+='<rect x="40" y="80" width="120" height="30"/><text x="100" y="100" text-anchor="middle" font-size="10">مضخة / شبكة</text>'
    out+='<line x1="100" y1="110" x2="100" y2="130"/><line x1="100" y1="130" x2="420" y2="130" stroke-width="3"/>'
    out+=f'<text x="430" y="118" font-size="10" fill="#0f6b3a" stroke="none" text-anchor="start">رئيسي {d["supply"]["main_pipe"]} · {d["supply"]["total_lu"]} LU</text>'
    for i,b in enumerate(rows):
        x=150+i*95
        out+=f'<line x1="{x}" y1="130" x2="{x}" y2="170"/>'
        out+=f'<rect x="{x-30}" y="170" width="60" height="26" rx="3"/><text x="{x}" y="187" text-anchor="middle" font-size="9.5">{b["pipe"]}</text>'
        out+=f'<text x="{x}" y="212" text-anchor="middle" font-size="9">{b["space"]} · {b["lu"]}LU</text>'
    return out

def drain_svg(d):
    out=''
    out+='<line x1="700" y1="40" x2="700" y2="230" stroke-width="5"/>'
    out+='<text x="714" y="46" font-size="10" fill="#0f6b3a" stroke="none" fill="#151a17">stack DN 100</text>'
    for i,g in enumerate(d['drainage']['groups']):
        y=70+i*32
        out+=f'<line x1="700" y1="{y}" x2="620" y2="{y}"/>'
        out+=f'<rect x="540" y="{y-13}" width="80" height="26" rx="3"/><text x="580" y="{y+4}" text-anchor="middle" font-size="9" stroke="none" fill="#151a17">DN {g["branch_dn"]}</text>'
        out+=f'<text x="500" y="{y+4}" text-anchor="middle" font-size="9.5" stroke="none" fill="#151a17">{g["space"]} · {g["du"]} DU</text>'
    out+='<line x1="700" y1="230" x2="700" y2="250"/><line x1="700" y1="250" x2="860" y2="250" stroke-width="4"/>'
    out+=f'<text x="770" y="240" text-anchor="middle" font-size="10" fill="#0f6b3a" stroke="none" fill="#151a17">أرضي DN {d["drainage"]["ground_dn"]} · ميل {d["drainage"]["slope_pct"]}%</text>'
    return out

rows=''.join(f"<tr><td class=n>{s['space']}</td><td class=r>{' · '.join(f['type'] for f in s['fixtures'])}</td><td class=n>{s['lu']}</td><td class=n>{s['pipe']}</td><td class=n>{s['di']}</td></tr>" for s in d['supply']['branches'])
m101=head('M-101','التغذية: وحدات التحميل والمقاسات','وحدات التحميل لكل نقطة سحب ومقاسات المواسير من جدول PP في EN 806-3')+f"""
<div class=cols><div style="flex:1 1 60%"><div class=panel><h2>الفرعات — من وحدات التحميل</h2>
<table class=d><tr><th>الفراغ</th><th>النقاط</th><th>LU</th><th>الماسورة</th><th>di (مم)</th></tr>{rows}
<tr><th>الرئيسي</th><th>—</th><th>{d['supply']['total_lu']}</th><th>{d['supply']['main_pipe']}</th><th>{d['supply']['main_di']}</th></tr></table>
<div class=note>1 LU = 0.1 لتر/ث (مقروء). جدول PP: لحد 3 LU → 16×2.7 · لحد 6 → 20×3.4 · لحد 13 → 25×4.2 · لحد 30 → 32×5.4.</div></div></div>
<div style="flex:1 1 40%"><div class=panel><h2>حدود مقروءة من EN 806-3</h2>
<table class=d><tr><th>البند</th><th>القيمة</th></tr>
<tr><td>أقصى سرعة في الرئيسي والموزع</td><td class=n>{D['limits']['v_main_m_s']} م/ث</td></tr>
<tr><td>أقصى سرعة في الوصلات</td><td class=n>{D['limits']['v_connection_m_s']} م/ث</td></tr>
<tr><td>أقصى ضغط في الشبكة</td><td class=n>{D['limits']['p_max_bar']} بار</td></tr>
<tr><td>أقل ضغط عند نقطة السحب</td><td class=n>{D['limits']['p_min_at_outlet_bar']} بار</td></tr></table></div>
<div class=warn><b>اللي مش محسوب:</b> التحقق من السرعة محتاج منحنى التدفق الحسابي في EN 806-3 — <b>مش مقروء عندي</b>، ومجموع LU مش تدفق تصميم. فمفيش سرعة ولا ضغط على اللوحة دي.</div></div></div>
<div class=panel><h2>مخطط رأسي — التغذية</h2>
<svg width="100%" height="240" viewBox="0 0 900 240" xmlns="http://www.w3.org/2000/svg" style="font:11px 'Segoe UI',sans-serif" fill="none" stroke="#151a17" stroke-width="1.6">{supply_svg(d)}</svg></div>
<div class=ft>المصدر: EN 806-3 (قُرئ 2026-12-15 16:59) · ملاحظة قراءة جدول PP: خلايا مدموجة، وكل مقاس بيخدم لحد قيمة LU اللي على حد بلوكه — لو القراءة غلط المقاس يزيد مش يقل.</div></html>"""
open('out/M-101.html','w').write(m101)

rows=''.join(f"<tr><td class=n>{g['id']}</td><td class=n>{g['space']}</td><td class=r>{' · '.join(g['types'])}</td><td class=n>{g['du']}</td><td class=n>{g['branch_dn']}</td></tr>" for g in d['drainage']['groups'])
m102=head('M-102','الصرف: وحدات التصريف والمقاسات','وحدات التصريف DU لكل مجموعة من EN 12056-2 وقواعد المقاسات المقروءة')+f"""
<div class=cols><div style="flex:1 1 60%"><div class=panel><h2>مجموعات الصرف</h2>
<table class=d><tr><th>المجموعة</th><th>الفراغ</th><th>التركيبات</th><th>DU</th><th>فرع DN</th></tr>{rows}
<tr><th colspan=3>الإجمالي</th><th>{d['drainage']['total_du']}</th><th>—</th></tr></table></div></div>
<div style="flex:1 1 40%"><div class=panel><h2>الرأسي والأرضي</h2>
<table class=d><tr><th>البند</th><th>القيمة</th></tr>
<tr><td>ماسورة الصرف الرأسية</td><td class=n><b>DN {d['drainage']['stack_dn']}</b></td></tr>
<tr><td>ماسورة الأرضية</td><td class=n><b>DN {d['drainage']['ground_dn']}</b></td></tr>
<tr><td>ميل ماسورة الأرضية</td><td class=n><b>{d['drainage']['slope_pct']}%</b></td></tr>
<tr><td>معامل K السكني</td><td class=n>{d['drainage']['k']}</td></tr></table>
<div class=note>القاعدة المقروءة: أي ماسورة مع وجود WC لا تقل عن DN 100 · ماسورة الأرضية بنصف ملى بميل 1% ولا تقل عن DN 100.</div></div>
<div class=warn><b>مش مقروء:</b> مقاسات الفرعات (WC 100 · حوض 50 · مطبخ 50) قيمة <b>ممارسة</b> مش من جدول. وتهوية الصرف مقاساتها من جداول مش مقروءة، فمفيش مقاس vent.</div></div></div>
<div class=panel><h2>مخطط رأسي — الصرف</h2>
<svg width="100%" height="270" viewBox="0 0 900 270" xmlns="http://www.w3.org/2000/svg" style="font:11px 'Segoe UI',sans-serif" fill="none" stroke="#151a17" stroke-width="1.6">{drain_svg(d)}</svg></div>
<div class=ft>المصدر: EN 12056-2 (قُرئ 2026-12-15 16:59) · DU: حوض 0.5 · دش 0.6 · مطبخ/غسالات 0.8 · WC 2.0.</div></html>"""
open('out/M-102.html','w').write(m102)

lg=''.join(f"<tr><td class=n>{k}</td><td class=n>{v}</td></tr>" for k,v in sorted(d['lengths'].items(), key=lambda kv:-kv[1]))
m103=head('M-103','الطلب والتخزين والسخان وأطوال المواسير','أرقام الطلب والتخزين قيم ممارسة معلَّمة — والأطوال من هندسة المسارات')+f"""
<div class=cols><div style="flex:1 1 50%"><div class=panel><h2>الطلب اليومي والتخزين</h2>
<table class=d><tr><th>البند</th><th>القيمة</th></tr>
<tr><td>عدد الأفراد</td><td class=n>{d['demand']['persons']}</td></tr>
<tr><td>استهلاك الفرد</td><td class=n>{d['demand']['l_per_person_day']} لتر/يوم <b>(ممارسة)</b></td></tr>
<tr><td>الطلب اليومي</td><td class=n><b>{d['demand']['daily_l']} لتر/يوم</b></td></tr>
<tr><td>سعة الخزان</td><td class=n><b>{d['demand']['tank_l']} لتر</b> ({d['demand']['storage_days']} يوم — ممارسة)</td></tr>
<tr><td>سعة السخان</td><td class=n><b>{d['demand']['heater_l']} لتر</b> (50 لتر/فرد — ممارسة)</td></tr></table>
<div class=warn><b>حدود:</b> الأرقام التلاتة اللي عليها «ممارسة» مش من جدول مقروء — تقدير متعارف عليه ومكتوب كده، مش حصر.</div></div>
<div class=panel><h2>ملخص التخصص</h2>
{d['supply']['total_lu']} LU على {len(d['supply']['branches'])} فرع · الرئيسي {d['supply']['main_pipe']}<br>
{d['drainage']['total_du']} DU · stack DN {d['drainage']['stack_dn']} · أرضي DN {d['drainage']['ground_dn']} بميل {d['drainage']['slope_pct']}%<br>
خزان {d['demand']['tank_l']} لتر · سخان {d['demand']['heater_l']} لتر</div></div>
<div style="flex:1 1 50%"><div class=panel><h2>أطوال المسارات من بئر الخدمة</h2>
<table class=d><tr><th>الفراغ</th><th>طول (م)</th></tr>{lg}</table></div>
<div class=note>الأطوال من هندسة المستطيلات (مانهاتن من البئر لمركز كل فراغ + 1.2 م نزلة) — مش أطوال ثابتة.</div></div></div>
<div class=ft>المصادر: EN 806-3 · EN 12056-2 (قُرئا 2026-12-15 16:59) · قيم الممارسة معلَّمة على الجداول</div></html>"""
open('out/M-103.html','w').write(m103)
print('wrote M-101..M-103')
