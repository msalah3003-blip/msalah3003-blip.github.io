import json, hashlib, os
D=json.load(open('out/fire_design.json'))
F=json.load(open('fire.json'))
t=D['totals']
fp=hashlib.sha256(open('out/fire_design.json','rb').read()).hexdigest()[:12]
def sha(f):
    return hashlib.sha256(open(f,'rb').read()).hexdigest()[:12]
sheets=[('F-101','توزيع كواشف الحريق ونقاط النداء على المسقط',f"{t['detectors']} كاشف ({t['smoke']} دخان + {t['heat']} حرارة) + نقطة نداء"),
        ('F-104','جدول الفراغات وفحص التغطية',f"14 فراغ · أبعد نقطة {max(c['worst'] for c in D['coverage'])} م"),
        ('F-102','مخطط أحادي الخط وحساب البطارية',f"منطقة واحدة · بطارية {t['battery_Ah']} A·h · 24 س + 30 د"),
        ('F-103','مكافحة الحريق اليدوية ومسافات الوصول',f"طفايتان · أقصى مسار {t['travel_max']} م ≤ 22.9 م")]
src=''.join(f"<tr><td><b>{s['id']}</b></td><td>{s['title_ar']}</td><td class=n>{s['read_at'][:16].replace('T',' ')}</td><td class=n>{s['status']}</td></tr>" for s in D['sources'])
rules=''.join(f"<tr><td class=n><b>{r['id']}</b></td><td>{r['text_ar']}</td><td class=n>{r['source']}</td></tr>" for r in D['rules'])
prac=''.join(f"<tr><td class=n><b>{p['id']}</b></td><td>{p['text_ar']}</td></tr>" for p in D['practice'])
files=['fire.json','fire_engine.py','gen_fire.py','gen_cover_fire.py','out/fire_design.json','out/F-101.pdf','out/F-104.pdf','out/F-102.pdf','out/F-103.pdf']
ftab=''.join(f"<tr><td><code>{f}</code></td><td class=n>{sha(f)}</td><td class=n>{os.path.getsize(f):,}</td></tr>" for f in files if os.path.exists(f))
CSS="""@page{size:A3 landscape;margin:9mm} *{box-sizing:border-box}
body{margin:0;font:11.5px/1.5 "Segoe UI","Noto Naskh Arabic",sans-serif;color:#151a17}
.hd{border-bottom:3px solid #151a17;padding-bottom:8px;display:flex;justify-content:space-between;align-items:flex-start}
h1{margin:0;font-size:25px} h2{font-size:12.5px;margin:0 0 4px}
.sub{color:#5d6660;font-size:11px}
.cols{display:flex;gap:12px;margin-top:10px;align-items:flex-start}
.panel{border:1px solid #c9d0ca;border-radius:8px;padding:8px 10px}
table.d{border-collapse:collapse;font-size:9.8px;width:100%}
table.d th{background:#eef1ec;border:1px solid #9aa39c;padding:2.5px 4px}
table.d td{border:1px solid #c9d0ca;padding:2px 4px}
td.n{text-align:center}
.kpi{display:flex;gap:8px;margin-top:8px}
.k{flex:1;border:1px solid #151a17;border-radius:7px;padding:6px 8px;text-align:center}
.k b{display:block;font-size:19px;line-height:1.2}
.k span{font-size:9.4px;color:#5d6660}
.note{border-right:4px solid #0f6b3a;background:#e3f3e8;padding:6px 9px;border-radius:5px;margin-top:6px;font-size:9.6px}
.warn{border-right:4px solid #a01a1a;background:#fbe3e3;padding:6px 9px;border-radius:5px;margin-top:6px;font-size:9.6px}
.ft{margin-top:8px;border-top:1px solid #151a17;padding-top:5px;font-size:8.8px;color:#5d6660}
"""
h=f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><title>F-001</title><style>{CSS}
@page{{margin:3mm 5mm}} body{{font-size:9.9px}} .ft{{margin-top:3px;padding-top:3px}} .panel{{padding:4px 6px}} table.d{{font-size:9.0px}} .note,.warn{{font-size:8.8px}} h2{{font-size:10.6px;margin:2px 0}}</style>
<div class=hd><div><h1>برنامج المنشآت · قسم الحريق (F)</h1>
<div class=sub>F-001 — غلاف الحزمة وأساس التصميم والمصادر · مشروع تدريبي «شقة 150.46 م²» — مش مشروع عميل</div>
<div class=sub>كل رقم هنا طالع من <code>fire_engine.py</code> · البصمة <b>{fp}</b> · {D['computed_at'][:16].replace('T',' ')}</div></div>
<div style="font-size:10px;text-align:left;border:1px solid #151a17;padding:5px 8px">16 ديسمبر 2026<br><b>design-stage — مش للتنفيذ</b><br>5 لوحات: غلاف + 4</div></div>
<div class=warn style="font-size:10.6px;border-right-width:7px;padding:8px 10px;margin-top:7px"><b>مصدر الأرقام — حالة الكود المصري:</b> الكود المصري 305/3 (1999) <b>مقروء بالصفحة</b> — البنود 3-1-5-3 و3-1-5-4 و3-1-5-9(أ) و3-1-5-12(ب) وجدول 3(ب) و3-2-2-3 و3-2-2-4 و3-2-2-5 و3-5-3-1 و3-5-3-2 هي أساس التوزيع والارتفاعات والمسافات في الحزمة دي. الأجزاء 1 و2 و4 <b>مفتوحة الأغلفة بس</b>، وبند الصوت بقى مصري (3-4-2)، وبنود الحرارة والبطارية والمناطق <b>لسه مش مقروءة</b> — والأرقام دي جايه من BS 5839-1:2025 وNFPA 10 بتواريخ قراءة في الجدول تحت.</div>
<div class=kpi>
<div class=k><b>{t['detectors']}</b><span>كاشف ({t['smoke']} دخان + {t['heat']} حرارة)</span></div>
<div class=k><b>{t['mcp']}</b><span>نقطة نداء · 1.30 م</span></div>
<div class=k><b>{t['sounders']}</b><span>صفارة مدمجة</span></div>
<div class=k><b>{t['zones']}</b><span>منطقة إنذار</span></div>
<div class=k><b>{t['battery_Ah']}</b><span>أمبير·ساعة بطارية</span></div>
<div class=k><b>{t['extinguishers']}</b><span>طفاية</span></div>
<div class=k><b>{t['travel_max']} م</b><span>أقصى مسار للطفاية</span></div>
</div>
<div class=cols>
<div class=panel style="flex:1.1"><h2>المصادر — بتاريخ قراءة حقيقي</h2>
<table class=d><tr><th>الرمز</th><th>المصدر</th><th>تاريخ القراءة</th><th>الحالة</th></tr>{src}</table>
<div class=note><b>الكود المصري 305/3 — إزاي اتقرأ:</b> الملفات اللي لقيتها على النت صور ممسوحة ضوئيًا بدون أي طبقة نص (صفر حرف مستخرج)، فقرأت الصفحات بالعين: 20 و21 و22 و27 و28 و33 و34، وأخدت البنود بأرقامها في الجدول اللي تحت. واللي لسه ما وصلتوش مكتوب «مش مقروء» على وش اللوحة — مش سايبها فاضي ومش خابط رقم.</div>
<div class=note><b>مين بيحكم إيه:</b> التباعد والتغطية وارتفاع نقطة النداء ومسافاتها والكاشف على لوحة التحكم — <b>الكود المصري 305/3</b> (3-1-5-9أ · 3-2-2-4 · 3-2-2-5 · 3-5-3-2). استثناء الحمّامات (§7.9(a)) والصوت المصري (3-4-2) وBS (§15.1.1) للمقارنة والبطارية (§24.3.5 + Annex E) والمساحة 84 م² (جدول 3ب) — من نص BS 5839-1:2025 الكامل (1,042,347 حرف مستخرج). وكاشف الحرارة ومسافة الطفاية: بندهم المصري مش مقروء، فالمصدر BS §21.2.1 وNFPA 10.</div></div>
<div class=panel style="flex:1"><h2>البنود المقروءة</h2>
<table class=d><tr><th>#</th><th>النص</th><th>المصدر</th></tr>{rules}</table></div>
</div>
<div class=cols>
<div class=panel style="flex:1"><h2>قيم ممارسة — مكتوبة على اللوحة كمان</h2>
<table class=d><tr><th>#</th><th>النص</th></tr>{prac}</table>
<div class=note style="font-size:8.6px;padding:3px 6px"><b>بند مقابل ممارسة:</b> البند له رقم مادة في معيار مقروء. الممارسة قيمة جهاز متعارف عليها (تيارات، مستوى صفارة) — لو جه داتاشيت مورد، الرقم يتغيّر وتُعاد اللوحة.</div></div>
<div class=panel style="flex:1"><h2>اللوحات والملفات</h2>
<table class=d><tr><th>اللوحة</th><th>المحتوى</th><th>الأرقام</th></tr>
{''.join(f"<tr><td class=n><b>{c}</b></td><td>{ti}</td><td class=n>{n}</td></tr>" for c,ti,n in sheets)}</table>
<table class=d style="margin-top:6px"><tr><th>الملف</th><th>sha256</th><th>بايت</th></tr>{ftab}</table></div>
</div>
<div class=cols><div class=panel style="flex:1"><h2>ما اتغيّر في الحزمة دي — ومصدر كل تغيير</h2>
<table class=d style="font-size:8.7px"><tr><th>#</th><th>إيه اللي اتغيّر</th><th>قبل</th><th>بعد</th><th>على أي أساس</th></tr>
<tr><td class=n>1</td><td class=r>عدد الكواشف</td><td class=n>12 (على E-005)</td><td class=n><b>9</b></td><td class=r>استثناء الحمّامين ودورة المياه — §7.9(a) · التفصيل على F-104</td></tr>
<tr><td class=n>2</td><td class=r>تباعد الكواشف</td><td class=n>10.6 م (BS بس)</td><td class=n><b>9.0 م تباعد · 7.50 م تغطية</b></td><td class=r>الكود المصري 305/3 بند 3-1-5-9(أ) — أدق من BS فبقى هو الحاكم</td></tr>
<tr><td class=n>3</td><td class=r>ارتفاع نقطة النداء</td><td class=n>1.4 م</td><td class=n><b>1.30 م</b></td><td class=r>المدى المصري 1.10–1.40 م (3-2-2-5) — و1.4 كان آخر المدى بالظبط</td></tr>
<tr><td class=n>4</td><td class=r>مسافة الوصول لنقطة النداء</td><td class=n>مش محسوبة (45 م من BS)</td><td class=n><b>{t['mcp_travel']} م · الحد 30 م</b></td><td class=r>بند 3-2-2-4 — والمحرك بقى بيحسب المسار بدل ما يستعير حد BS</td></tr>
<tr><td class=n>5</td><td class=r>مصدر بند الصوت والتسمية</td><td class=n>BS §15.1.1 · «أقل مستوى» غامضة</td><td class=n><b>مصري 3-4-2 · أدنى قيمة 82.5 · متوسط 84.6 dB(A)</b></td><td class=r>البند المصري هو الحاكم، والحد بيتحقق نقطة بنقطة مش بالمتوسط — F-102</td></tr>
<tr><td class=n>6</td><td class=r>حالة الكود المصري</td><td class=n>«مش مقروء» بالكامل</td><td class=n><b>الجزء الثالث مقروء بالصفحة</b></td><td class=r>10 بنود بأرقامها · الأجزاء 1 و2 و4 أغلفة بس</td></tr>
<tr><td class=n>7</td><td class=r>هندسة الفراغات (Rev B)</td><td class=n>4 فراغات أقل من الحد الأدنى للبعد</td><td class=n><b>صفر مخالفة · 150.46 م² زي ما هي</b></td><td class=r>م94 لائحة قانون البناء 119/2008 — التفصيل على E-005 Rev B و I-101</td></tr>
</table>
<div class=note style="font-size:8.7px;padding:4px 7px"><b>Rev B غيّرت:</b> كابل الكشف 74.1 ← 75.1 م · المساحة لكل كاشف 13.09 ← 12.75 م². <b>واللي ما اتغيّرش:</b> 9 صفارات · بطارية {t['battery_Ah']} A·h · طفايتان · أقصى مسار {t['travel_max']} م · منطقة إنذار واحدة. البصمة {fp}.</div></div></div>
<div class=warn><b>حدود الحزمة (مكتوبة على وشها):</b> إنارة الهروب (BS 5266) · الرشاشات · شبكة مكافحة المبنى · إنذار الغاز · حساب الإخلاء — <b>مش متعملة</b>. والصوت نموذج حسابي مش قياس ميداني. والمشروع تدريبي، مش مشروع عميل، ومش للتنفيذ.</div>

<div class=ft>الحزمة دي بديل رسمي لتوزيع الكواشف اللي كان على E-005 في حزمة الكهرباء: العدد اتغيّر من 12 لـ9 لأن الحمّامين ودورة المياه اتشالوا بنص §7.9(a). السبب مكتوب على F-104 مش مخفي.</div>
"""
open('out/F-001.html','w').write(h)
print("cover written")
