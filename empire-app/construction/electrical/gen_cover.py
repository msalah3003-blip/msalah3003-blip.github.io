import json, hashlib
d=json.load(open('out/design.json')); E=json.load(open('electrical.json')); R=json.load(open('out/routes.json'))
fp=hashlib.sha256(open('out/design.json','rb').read()).hexdigest()[:12]
def sha(f):
    return hashlib.sha256(open(f,'rb').read()).hexdigest()[:12]
sheets=[('E-101','جدول الدارات وحساب الأحمال والقواطع والكابلات + مخطط أحادي الخط',f"{d['totals']['circuits']} دارة · {d['demand']['total']} VA · {d['incoming']['ib']} A"),
        ('E-001','توزيع نقاط الإنارة',f"{d['totals']['lights']} نقطة على {len(d['spaces'])} فراغ"),
        ('E-002','توزيع البرايز والمخارج',f"{d['totals']['sockets']} بريزة + 9 مخارج أجهزة"),
        ('E-003','مسار المواسير والأطوال المقاسة',f"{R['total']} متر إجمالي مسار"),
        ('E-004','الأرضي والتوصيل المتساوي',"موصل حماية رئيسي 16 مم² · PE = الطور"),
        ('E-005','الإنذار والحريق: توزيع الكواشف',"9 كواشف (8 دخان + 1 حرارة)")]
read=''.join(f"<tr><td><b>{s['id']}</b></td><td>{s['title_ar']}</td><td class=n>{s['read_at'][:16].replace('T',' ')}</td><td class=n>{s['status']}</td></tr>" for s in E['sources'])
read+="<tr><td><b>IEC-54</b></td><td>IEC 60364-5-54 جدول 54.2 — مقاسات موصل الحماية</td><td class=n>2026-12-15 16:57</td><td class=n>read_secondary</td></tr>"
read+="<tr><td><b>FIRE-SPACING</b></td><td>مسافات كواشف الدخان والحرارة (EN 54-14 / NFPA 72)</td><td class=n>2026-12-15 16:57</td><td class=n>read_secondary</td></tr>"
files=['electrical.json','demo-apartment.json','elec_engine.py','elec_engine.js','route.py','gen_sheet.py','gen_layout.py','gen_route_sheet.py','gen_e004_e005.py','out/design.json','out/routes.json','PACKAGE-INDEX.md']
ftab=''.join(f"<tr><td><code>{f}</code></td><td class=n>{sha(f)}</td></tr>" for f in files if __import__('os').path.exists(f))
html=f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><style>
@page{{size:A3 landscape;margin:9mm}} *{{box-sizing:border-box}}
body{{margin:0;font:11.5px/1.5 "Segoe UI","Noto Naskh Arabic",sans-serif;color:#151a17}}
.hd{{border-bottom:3px solid #151a17;padding-bottom:8px;display:flex;justify-content:space-between;align-items:flex-start}}
h1{{margin:0;font-size:24px}} h2{{font-size:13px;margin:0 0 4px}}
.sub{{color:#5d6660;font-size:11px}}
.cols{{display:flex;gap:12px;margin-top:10px;align-items:flex-start}}
.panel{{border:1px solid #c9d0ca;border-radius:8px;padding:8px 10px}}
table.d{{border-collapse:collapse;font-size:10px;width:100%}}
table.d th{{background:#eef1ec;border:1px solid #9aa39c;padding:3px 5px}}
table.d td{{border:1px solid #c9d0ca;padding:2.6px 5px;vertical-align:top}}
td.n{{text-align:center;white-space:nowrap}}
.ok{{border-right:4px solid #0f6b3a;background:#e3f3e8}}
.no{{border-right:4px solid #a01a1a;background:#fbe3e3}}
.wr{{border-right:4px solid #8a5a00;background:#fdf0d5}}
ul{{margin:4px 0;padding-inline-start:16px}} li{{margin:2px 0}}
</style>
<div class=hd><div><h1>حزمة التخصص الكهربائي (E)</h1>
<div class=sub>برنامج المنشآت · قسم الكهرباء · مشروع تدريبي: شقة 150.46 م² (نموذجي — مش مشروع عميل، ومش الفيلا)</div>
<div class=sub>ست لوحات · محرك بايثون ونسخة JS بنفس الأرقام · كل رقم على اللوحات مولّد من <code>out/design.json</code></div></div>
<div style="border:1px solid #151a17;padding:6px 10px;font-size:10.5px;text-align:left">
<b>غلاف الحزمة · Rev B</b><br>16 ديسمبر 2026<br>الحالة: <b>design-stage — مش للتنفيذ</b><br>بصمة المخرجات: <code>{fp}</code></div></div>

<div class=cols>
<div style="flex:1 1 58%">
<div class=panel><h2>اللوحات</h2>
<table class=d><tr><th>اللوحة</th><th>الموضوع</th><th>الرقم المفتاحي</th></tr>
{''.join(f"<tr><td class=n><b>{a}</b></td><td>{b}</td><td class=n>{c}</td></tr>" for a,b,c in sheets)}</table></div>
<div class=panel style="margin-top:8px"><h2>الأرقام — من المحرك</h2>
{d['totals']['area']} م² · {d['totals']['lights']} نقطة إنارة · {d['totals']['sockets']} بريزة · {d['totals']['switches']} مفتاح · {d['totals']['circuits']} دارة<br>
حمل موصّل {d['demand']['connected']} VA · حمل طلب <b>{d['demand']['total']} VA</b> · تيار <b>{d['incoming']['ib']} A</b> · قاطع {d['incoming']['breaker']} A · كابل دخول {d['incoming']['cable']} مم²<br>
تعاقب الحمل: {' · '.join(d['demand']['load_management'])}<br>
<b>{d['incoming']['supply_flag']}</b></div>
</div>
<div style="flex:1 1 42%">
<div class="panel ok"><h2>المقروء — بتواريخ قراءة حقيقية</h2>
<table class=d><tr><th>المعرّف</th><th>إيه اللي قُرئ</th><th>وقت القراءة</th><th>الحالة</th></tr>{read}</table></div>
<div class="panel no" style="margin-top:8px"><h2>مش مقروء / مش محسوب — ومفيش رقم مكانه</h2>
<ul><li>قطر المواسير ونسبة التعبئة (جدول كود)</li>
<li>صفارات الإنذار ونقاط الكسر اليدوية — اتحسبوا في حزمة الحريق (F)</li>
<li>فحص الحرارة العابرة k=115 (محتاج تيار عطل متوقع)</li>
<li>قيم الإضاءة السكنية «متعارف عليها» مش من نص المعيار</li>
<li>حد الهبوط 3%/5% قيمة ممارسة</li>
<li>تسعير النقاط — المعروض معدل مساحة فقط (10,081–20,011 ج.م)</li></ul></div>
<div class="panel wr" style="margin-top:8px"><h2>محتاج قياس موقع</h2>
<ul><li>مقاومة القطب الأرضي</li><li>تيار العطل المتوقع عند اللوحة</li></ul></div>
</div></div>
<div class=panel style="margin-top:8px"><h2>ملفات المصدر داخل الحزمة</h2>
<table class=d><tr><th>الملف</th><th>sha256 (12)</th></tr>{ftab}</table></div>
<div style="margin-top:6px;font-size:9px;color:#5d6660">نطاق الحماية من الصواعق: شقة داخل مبنى — الحماية على مستوى المبنى، خارج نطاق هذه الحزمة. مساحة التجمّع Ad = 3,162 م² مرجع فقط.</div>
</html>"""
open('out/COVER.html','w').write(html); print('cover written')
