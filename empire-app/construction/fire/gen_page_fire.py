import json, hashlib, os
D=json.load(open('out/fire_design.json'))
t=D['totals']
fp=hashlib.sha256(open('out/fire_design.json','rb').read()).hexdigest()[:12]
def sha(f): return hashlib.sha256(open(f,'rb').read()).hexdigest()
pdfs=[('F-001','غلاف الحزمة وأساس التصميم','المصادر بتواريخ القراءة · البنود · حدود الحزمة'),
      ('F-101','توزيع الكواشف ونقاط النداء','المسقط بالكامل · 9 كواشف · مقياس رسم'),
      ('F-104','جدول الفراغات وفحص التغطية','14 فراغ · أبعد نقطة 3.99 م'),
      ('F-102','مخطط أحادي الخط وحساب البطارية','منطقة واحدة · 2.2 A·h · فحص مستوى الصوت'),
      ('F-103','مكافحة الحريق اليدوية','طفايتان · أقصى مسار 14.3 م')]
rows=''.join(f"<tr><td class=n><b>{c}</b></td><td>{ti}</td><td class=n>{sub}</td><td class=n><a href='out/{c}.pdf'>PDF</a></td></tr>" for c,ti,sub in pdfs)
src=''.join(f"<tr><td><b>{s['id']}</b></td><td>{s['title_ar']}</td><td class=n>{s['read_at'][:16].replace('T',' ')}</td><td class=n>{s['status']}</td></tr>" for s in D['sources'])
kpi=[(t['detectors'],'كاشف'),(t['mcp'],'نقطة نداء'),(t['sounders'],'صفارة'),(t['zones'],'منطقة'),(t['battery_Ah'],'A·h بطارية'),(t['extinguishers'],'طفاية'),(t['travel_max'],'م أقصى مسار')]
k=''.join(f"<div class=k><b>{v}</b><span>{l}</span></div>" for v,l in kpi)
import glob as _glob
_pk = sorted(_glob.glob('out/F-PACKAGE_*.pdf'))
_pkgline = ("<div class=note style=\"margin-top:10px\"><b>الحزمة كاملة:</b> "
            f"<a href='{_pk[0]}'>{_pk[0].split('/')[-1]}</a> — الخمس لوحات في ملف واحد.</div>") if _pk else ""
html=f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>قسم الحريق — برنامج المنشآت</title>
<style>
*{{box-sizing:border-box}}
body{{margin:0;font:15px/1.7 "Segoe UI","Noto Naskh Arabic",system-ui,sans-serif;color:#151a17;background:#f7f8f6}}
.wrap{{max-width:960px;margin:0 auto;padding:26px 18px 60px}}
h1{{font-size:26px;margin:0 0 4px}} h2{{font-size:17px;margin:26px 0 8px}}
.sub{{color:#5d6660;font-size:13px}}
.tag{{display:inline-block;border:1px solid #a01a1a;color:#a01a1a;border-radius:20px;padding:1px 10px;font-size:12px;margin-top:6px}}
.kpi{{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}}
.k{{flex:1 1 110px;background:#fff;border:1px solid #c9d0ca;border-radius:9px;padding:9px 6px;text-align:center}}
.k b{{display:block;font-size:21px;line-height:1.2}} .k span{{font-size:11.5px;color:#5d6660}}
table{{border-collapse:collapse;width:100%;background:#fff;font-size:13.5px}}
th{{background:#eef1ec;border:1px solid #9aa39c;padding:6px 7px;text-align:right}}
td{{border:1px solid #d7ddd7;padding:5px 7px}} td.n{{text-align:center}}
.note{{background:#e3f3e8;border-right:4px solid #0f6b3a;padding:9px 12px;border-radius:6px;margin-top:12px;font-size:13.5px}}
.warn{{background:#fbe3e3;border-right:4px solid #a01a1a;padding:9px 12px;border-radius:6px;margin-top:12px;font-size:13.5px}}
a{{color:#0f6b3a}}
.ft{{margin-top:26px;border-top:1px solid #c9d0ca;padding-top:10px;font-size:12px;color:#5d6660}}
</style>
<div class=wrap>
<h1>قسم الحريق — برنامج المنشآت</h1>
<div class=sub>حزمة F على مشروع تدريبي «شقة 150.46 م²» — مش مشروع عميل</div>
<div class=tag>design-stage — مش للتنفيذ</div>
<div class=kpi>{k}</div>
<h2>اللوحات</h2>
<table><tr><th>اللوحة</th><th>المحتوى</th><th>الأرقام</th><th>الملف</th></tr>{rows}</table>
{_pkgline}
<div class=note><b>أول مرة الحريق بيبقى له مخرج كامل:</b> {t['detectors']} كاشف ({t['smoke']} دخان + {t['heat']} حرارة) · نقطة نداء واحدة على المدخل الوحيد بارتفاع 1.30 م · {t['sounders']} صفارة · منطقة واحدة · بطارية {t['battery_Ah']} أمبير·ساعة · طفايتان وأقصى مسار {t['travel_max']} م.</div>
<div class=warn style="font-size:11px;border-right-width:7px;padding:8px 10px"><b>حالة الكود المصري 305:</b> الجزء الثالث (أنظمة الكشف والإنذار، 1999) <b>مقروء بالصفحة</b> — 3-1-5-3 و3-1-5-4 و3-1-5-9(أ) و3-1-5-12(ب) وجدول 3(ب) و3-2-2-3 و3-2-2-4 و3-2-2-5 و3-5-3-1 و3-5-3-2. الأجزاء 1 و2 و4 مفتوحة الأغلفة بس، وبنود الصوت والحرارة والبطارية في الجزء الثالث لسه <b>مش مقروءة</b>، فالأرقام دي مصدرها BS 5839-1:2025 وNFPA 10. كل رقم في الحزمة مكتوب جنبه بنده، واللي مش مقروء مكتوب «مش مقروء» على وش اللوحة.</div>
<h2>المصادر وتواريخ القراءة</h2>
<table><tr><th>الرمز</th><th>المصدر</th><th>تاريخ القراءة</th><th>الحالة</th></tr>{src}</table>
<h2>حدود الحزمة</h2>
<div class=note>إنارة الهروب (BS 5266) · الرشاشات · شبكة مكافحة المبنى · إنذار الغاز · حساب الإخلاء — <b>مش متعملة</b>. ومستوى الصوت نموذج حسابي، مش قياس ميداني.</div>
<div class=ft>البصمة: {fp} · {D['computed_at'][:16].replace('T',' ')} · الأرقام مولّدة من <code>fire_engine.py</code>، واللوحات مولّدة من نفس الملف — مش مكتوبة بإيد.</div>
</div></html>"""
open('index.html','w').write(html)
pkg=dict(schema="empire.fire.package/1",discipline="fire",project="demo-apt-150",computed_at=D['computed_at'],
         design_sha=fp,totals=t,
         sheets=[dict(code=c,title_ar=ti,note=sub,file=f"out/{c}.pdf",sha256=sha(f"out/{c}.pdf"),bytes=os.path.getsize(f"out/{c}.pdf")) for c,ti,sub in pdfs],
         package=dict(file="out/F-PACKAGE_FIRE_2026-12-16.pdf",sha256=sha("out/F-PACKAGE_FIRE_2026-12-16.pdf"),bytes=os.path.getsize("out/F-PACKAGE_FIRE_2026-12-16.pdf")),
         page=dict(file="index.html",sha256=sha("index.html"),bytes=os.path.getsize("index.html")),
         sources=D['sources'])
json.dump(pkg,open('package.json','w'),ensure_ascii=False,indent=1)
print("page",os.path.getsize("index.html"),"bytes | package.pdf",pkg['package']['bytes'])
