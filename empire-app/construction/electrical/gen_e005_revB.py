import json, math, hashlib
# E-005 Rev A — يقرأ أرقام حزمة الحريق من نفس المحرك، مش بيحسبها لوحده
F = json.load(open('/downloads/fire/out/fire_design.json'))
P = json.load(open('demo-apartment.json'))
sp = {s['id']: s for s in json.load(open('out/design.json'))['spaces']}
rects = {s['id']: s['rect'] for s in P['spaces']}
t = F['totals']

S = 104.0; OX = 26; OY = 34
def px(x, y): return (OX + x * S, OY + y * S)

plan = ''
for sid, r in rects.items():
    x0, y0, x1, y1 = r
    X0, Y0 = px(x0, y0); X1, Y1 = px(x1, y1)
    plan += f'<rect x="{X0:.1f}" y="{Y0:.1f}" width="{X1-X0:.1f}" height="{Y1-Y0:.1f}" fill="#fbfcfa" stroke="#151a17" stroke-width="1.5"/>'
    plan += f'<text x="{(X0+X1)/2:.1f}" y="{Y0+14:.1f}" text-anchor="middle" font-size="9.4">{sp[sid]["name"]}</text>'
    plan += f'<text x="{(X0+X1)/2:.1f}" y="{Y0+26:.1f}" text-anchor="middle" font-size="7.8" fill="#5d6660">{x1-x0:.2f}×{y1-y0:.2f} م</text>'
for d in F['detectors']:
    X, Y = px(d['x'], d['y'])
    if d['kind'] == 'smoke':
        plan += f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="6.6" fill="#e3f3e8" stroke="#151a17" stroke-width="1.3"/>'
    else:
        plan += f'<rect x="{X-6:.1f}" y="{Y-6:.1f}" width="12" height="12" fill="#fbe3e3" stroke="#a01a1a" stroke-width="1.4"/>'
    plan += f'<text x="{X:.1f}" y="{Y+3.2:.1f}" text-anchor="middle" font-size="7">{d["id"]}</text>'
m = F['mcp']; X, Y = px(m['x'], m['y'])
plan += f'<rect x="{X-5:.1f}" y="{Y-5:.1f}" width="10" height="10" fill="#f3d9b1" stroke="#151a17" stroke-width="1.4"/>'
plan += f'<text x="{X-8:.1f}" y="{Y+3.4:.1f}" text-anchor="end" font-size="7.4" fill="#8a5a00">MCP1</text>'
p = F['panel']; X, Y = px(p['x'], p['y'])
plan += f'<rect x="{X-11:.1f}" y="{Y-7:.1f}" width="22" height="14" fill="#151a17"/>'
plan += f'<text x="{X:.1f}" y="{Y+3.2:.1f}" text-anchor="middle" font-size="6.6" fill="#fff">FACP</text>'

rows = ''
for r in F['rooms']:
    k_ar = {'smoke': 'دخان', 'heat': 'حرارة', 'none': 'بدون'}.get(r['kind'], r['kind'])
    rows += f"<tr><td>{r['name']}</td><td class=n>{r['dims']}</td><td class=n>{r['area']}</td><td class=n>{k_ar}</td><td class=n><b>{r['n']}</b></td><td class=r>{r['why']}</td></tr>"
rows += f"<tr style='background:#eef1ec'><th>الإجمالي</th><th class=n>—</th><th class=n><b>150.46</b></th><th class=n>{t['smoke']} دخان + {t['heat']} حرارة</th><th class=n><b>{t['detectors']}</b></th><th class=r>+ نقطة نداء واحدة</th></tr>"

amendment = ('Rev A (16 Dec 2026): عدد الكواشف 12 ← 9، بعد تطبيق §7.9(a) BS 5839-1 باستثناء الحمّامات ودورة المياه. انظر حزمة F للتفصيل.<br>'
 'Rev B (16 Dec 2026): تعديل هندسة الفراغات لتحقيق المادة 94 من لائحة قانون البناء 119/2008 — غرفة نوم 2 من 2.478 لـ2.550 م · غرفة نوم 3 من 2.124 لـ2.550 م · حمام 1 من 1.062 لـ1.250 م · حمام 2 من 0.885 لـ1.250 م · غرفة النوم الرئيسية من 3.186 لـ2.600 م · الطرقة من 2.124 لـ1.659 م. المساحة الإجمالية ما اتغيرتش: 150.46 م². انظر حزمة I-101.')

html = f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><style>
@page{{size:A3 landscape;margin:7mm}} *{{box-sizing:border-box}}
body{{margin:0;font:11px/1.4 "Segoe UI","Noto Naskh Arabic",sans-serif;color:#151a17}}
.hd{{display:flex;justify-content:space-between;border-bottom:2px solid #151a17;padding-bottom:5px}}
h1{{margin:0;font-size:16px}} .sub{{color:#5d6660;font-size:10px}}
.cols{{display:flex;gap:10px;margin-top:8px}} .panel{{border:1px solid #c9d0ca;border-radius:6px;padding:6px 8px}}
table.d{{border-collapse:collapse;font-size:9.4px;width:100%}}
table.d th{{background:#eef1ec;border:1px solid #9aa39c;padding:2px 4px}} table.d td{{border:1px solid #c9d0ca;padding:1.8px 4px}}
td.n{{text-align:center}} td.r{{text-align:right}}
.note{{border-right:4px solid #0f6b3a;background:#e3f3e8;padding:5px 8px;border-radius:5px;margin-top:6px;font-size:9.2px}}
.warn{{border-right:4px solid #a01a1a;background:#fbe3e3;padding:5px 8px;border-radius:5px;margin-top:6px;font-size:9.2px}}
.rev{{border:2px solid #a01a1a;background:#fff6e5;padding:7px 10px;border-radius:6px;margin-top:7px;font-size:11px}}
.ft{{margin-top:6px;border-top:1px solid #151a17;padding-top:4px;font-size:8.6px;color:#5d6660}}
</style>
<div class=hd><div><h1>برنامج المنشآت · قسم الكهرباء (E)</h1>
<div class=sub>لوحة E-005 — الإنذار والحريق: توزيع الكواشف · مشروع تدريبي شقة 150.46 م² · تخطيط تخطيطي مش مسقط مقاس</div>
<div class=sub>العدد محسوب من محرك الحريق (fire_engine.py) بقاعدة الكود المصري 305/3 — نفس أرقام حزمة F بالحرف</div></div>
<div style="font-size:9.6px;text-align:left;border:1px solid #151a17;padding:4px 6px"><b>E-005 · Rev B</b> · 16 ديسمبر 2026<br>الحالة: <b>design-stage — مش للتنفيذ</b><br>بصمة: {hashlib.sha256(json.dumps(F,sort_keys=True).encode()).hexdigest()[:12]}</div></div>
<div class=rev><b>سجل التعديل:</b> {amendment}</div>
<div class=cols><div style="flex:1 1 60%"><svg style="height:660px" width="100%" viewBox="0 0 1750 1150" xmlns="http://www.w3.org/2000/svg">{plan}</svg>
<div style="font-size:9.2px;color:#5d6660">كاشف دخان (أخضر) · كاشف حرارة في المطبخ (أحمر) · MCP1 نقطة النداء عند المدخل · FACP لوحة التحكم · الحمّامات ودورة المياه بدون كواشف بنص §7.9(a)</div></div>
<div style="flex:1 1 40%">
<div class=panel><h3 style="margin:0 0 4px;font-size:11px">عدد الكواشف لكل فراغ — Rev A</h3>
<table class=d><tr><th>الفراغ</th><th>المقاس (م)</th><th>المساحة (م²)</th><th>النوع</th><th>العدد</th><th>الأساس</th></tr>{rows}</table></div>
<div class=note><b>القاعدة الحاكمة (الكود المصري 305/3):</b> بند 3-1-5-9(أ) — أقصى تباعد 9 م وأبعد نقطة 7.50 م عن أقرب كاشف · جدول 3(ب) — 84 م² لكل كاشف عند ≤6 مرات تجديد هواء/ساعة والفعلي {t['area_per_detector']} م² · بند 3-1-5-3 — الحساس 2.5–60 سم من السقف · بند 3-1-5-4 — 10 سم على الأقل من الحيطة.</div>
<div class=note><b>اللي زاد في Rev A:</b> نقطة نداء واحدة عند المدخل على ارتفاع 1.30 م (بنود 3-2-2-3 و3-2-2-5) وأقصى مسار {t['mcp_travel']} م والحد 30 م (3-2-2-4) · {t['sounders']} صفارة بأدنى مستوى {min(s['level_at_far'] for s in F['sounders'])} dB(A) (BS §15.1.1) · بطارية {t['battery_Ah']} A·h (BS §24.3.5 + Annex E) · منطقة واحدة.</div>
<div class=warn><b>حدود اللوحة:</b> التخطيط مش مسقط مقاس ومعتمدش على معاينة موقع. بنود الصوت والحرارة والبطارية في الكود المصري <b>مش مقروءة</b> — أرقامها من BS 5839-1 بتواريخ قراءة على F-001. حزمة F هي المرجع التفصيلي، واللوحة دي بتتسق معاها ومش بديل عنها.</div>
</div></div>
<div class=ft>المصادر: الكود المصري 305/3 (1999) بنود 3-1-5-3 · 3-1-5-4 · 3-1-5-9(أ) · جدول 3(ب) · 3-2-2-3 · 3-2-2-4 · 3-2-2-5 · 3-5-3-2 (قُرئت 2026-12-16) · BS 5839-1:2025 §7.9(a) · §15.1.1 · §24.3.5 + Annex E · حزمة F بصمة {hashlib.sha256(open('/downloads/fire/out/fire_design.json','rb').read()).hexdigest()[:12]}</div>
</html>"""
open('out/E-005_RevB.html', 'w').write(html)
print('E-005 Rev A written · detectors', t['detectors'], '· smoke', t['smoke'], '· heat', t['heat'])
