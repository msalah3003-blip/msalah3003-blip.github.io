import json, hashlib, os
d=json.load(open('out/plumb_design.json')); D=json.load(open('plumbing.json'))
fp=hashlib.sha256(open('out/plumb_design.json','rb').read()).hexdigest()[:12]
sheets=[('M-101','التغذية: وحدات التحميل والمقاسات',f"{d['supply']['total_lu']} LU · رئيسي {d['supply']['main_pipe']}"),
        ('M-102','الصرف: وحدات التصريف والمقاسات',f"{d['drainage']['total_du']} DU · stack DN {d['drainage']['stack_dn']} · ميل {d['drainage']['slope_pct']}%"),
        ('M-103','الطلب والتخزين والسخان وأطوال المواسير',f"خزان {d['demand']['tank_l']} لتر · سخان {d['demand']['heater_l']} لتر")]
read=''.join(f"<tr><td><b>{s['id']}</b></td><td>{s['title_ar']}</td><td class=n>{s['read_at'][:16].replace('T',' ')}</td><td class=n>{s['status']}</td></tr>" for s in D['sources'])
files=['plumbing.json','project.json','plumb_engine.py','gen_m.py','out/plumb_design.json']
ftab=''.join(f"<tr><td><code>{f}</code></td><td class=n>{hashlib.sha256(open(f,'rb').read()).hexdigest()[:12]}</td></tr>" for f in files)
html=f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><style>
@page{{size:A3 landscape;margin:9mm}} *{{box-sizing:border-box}}
body{{margin:0;font:11.5px/1.5 "Segoe UI","Noto Naskh Arabic",sans-serif;color:#151a17}}
.hd{{border-bottom:3px solid #151a17;padding-bottom:8px;display:flex;justify-content:space-between;align-items:flex-start}}
h1{{margin:0;font-size:23px}} h2{{font-size:13px;margin:0 0 4px}}
.sub{{color:#5d6660;font-size:11px}} .cols{{display:flex;gap:12px;margin-top:10px;align-items:flex-start}}
.panel{{border:1px solid #c9d0ca;border-radius:8px;padding:8px 10px}}
table.d{{border-collapse:collapse;font-size:10px;width:100%}}
table.d th{{background:#eef1ec;border:1px solid #9aa39c;padding:3px 5px}} table.d td{{border:1px solid #c9d0ca;padding:2.6px 5px}}
td.n{{text-align:center;white-space:nowrap}} .ok{{border-right:4px solid #0f6b3a;background:#e3f3e8}}
.no{{border-right:4px solid #a01a1a;background:#fbe3e3}} ul{{margin:4px 0;padding-inline-start:16px}} li{{margin:2px 0}}
</style>
<div class=hd><div><h1>حزمة التخصص الصحي/الميكانيكا (M)</h1>
<div class=sub>برنامج المنشآت · مشروع تدريبي: شقة 150.46 م² (نموذجي — مش مشروع عميل)</div>
<div class=sub>تلات لوحات · محرك واحد · كل رقم مولّد من <code>out/plumb_design.json</code></div></div>
<div style="border:1px solid #151a17;padding:6px 10px;font-size:10.5px;text-align:left"><b>غلاف الحزمة</b><br>16 ديسمبر 2026<br>الحالة: <b>design-stage — مش للتنفيذ</b><br>بصمة: <code>{fp}</code></div></div>
<div class=cols><div style="flex:1 1 56%">
<div class=panel><h2>اللوحات</h2><table class=d><tr><th>اللوحة</th><th>الموضوع</th><th>الرقم المفتاحي</th></tr>
{''.join(f"<tr><td class=n><b>{a}</b></td><td>{b}</td><td class=n>{c}</td></tr>" for a,b,c in sheets)}</table></div>
<div class=panel style="margin-top:8px"><h2>الأرقام</h2>
{d['supply']['total_lu']} LU على {len(d['supply']['branches'])} فرع · الرئيسي {d['supply']['main_pipe']} (di {d['supply']['main_di']} مم)<br>
{d['drainage']['total_du']} DU · stack DN {d['drainage']['stack_dn']} · أرضي DN {d['drainage']['ground_dn']} بميل {d['drainage']['slope_pct']}% · K {d['drainage']['k']}<br>
طلب {d['demand']['daily_l']} لتر/يوم · خزان {d['demand']['tank_l']} لتر · سخان {d['demand']['heater_l']} لتر</div>
</div>
<div style="flex:1 1 44%">
<div class="panel ok"><h2>المقروء — بتواريخ قراءة</h2><table class=d><tr><th>المعرّف</th><th>إيه اللي قُرئ</th><th>الوقت</th><th>الحالة</th></tr>{read}</table></div>
<div class="panel no" style="margin-top:8px"><h2>مش مقروء / مش محسوب</h2><ul>
<li>منحنى التدفق الحسابي في EN 806-3 → مفيش تحقق سرعة ولا ضغط</li>
<li>مقاسات فرعات الصرف (WC 100 · حوض 50) — قيمة ممارسة</li>
<li>مقاسات تهوية الصرف</li>
<li>استهلاك الفرد 150 لتر · خزان يوم · سخان 50 لتر/فرد — قيم ممارسة</li>
<li>منسوب المياه الجوفية وضغط الشبكة عند الموقع</li></ul></div>
</div></div>
<div class=panel style="margin-top:8px"><h2>ملفات المصدر</h2><table class=d><tr><th>الملف</th><th>sha256 (12)</th></tr>{ftab}</table></div>
</html>"""
open('out/COVER-M.html','w').write(html); print('cover M written')
