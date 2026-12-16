import json, hashlib
d=json.load(open('out/design.json')); P=json.load(open('demo-apartment.json'))
R=json.load(open('out/routes.json')); E=json.load(open('electrical.json'))
S=104.0; OX=26; OY=28; W=15.05*S; H=10.0*S
sp={s['id']:s for s in d['spaces']}; rects={s['id']:s['rect'] for s in P['spaces']}
panel=R['panel']
def px(x,y): return (OX+x*S, OY+y*S)
body=''
for sid,r in rects.items():
    x0,y0,x1,y1=r; X0,Y0=px(x0,y0); X1,Y1=px(x1,y1)
    body+=f'<rect x="{X0}" y="{Y0}" width="{X1-X0}" height="{Y1-Y0}" fill="#fbfcfa" stroke="#151a17" stroke-width="1.5"/>'
    body+=f'<text x="{(X0+X1)/2}" y="{Y0+15}" text-anchor="middle" font-size="10">{sp[sid]["name"]}</text>'
PX,PY=px(panel['x'],panel['y']); TY=px(0,panel['trunk_y'])[1]
body+=f'<line x1="{px(0.2,panel["trunk_y"])[0]}" y1="{TY}" x2="{PX}" y2="{TY}" stroke="#0f6b3a" stroke-width="4" opacity="0.55"/>'
for sid,r in R['routes'].items():
    CX,CY=px(r['cx'],r['cy'])
    body+=f'<polyline points="{PX},{TY} {CX},{TY} {CX},{CY}" fill="none" stroke="#0f6b3a" stroke-width="1.6" stroke-dasharray="7 4"/>'
    body+=f'<circle cx="{CX}" cy="{CY}" r="3.5" fill="#0f6b3a"/>'
    body+=f'<text x="{CX+6}" y="{CY-6}" font-size="8.6" fill="#0f6b3a">{r["length"]:.1f}م</text>'
body+=f'<rect x="{PX-13}" y="{PY-13}" width="26" height="26" fill="#fdf0d5" stroke="#8a5a00" stroke-width="2"/><text x="{PX}" y="{PY+4}" text-anchor="middle" font-size="9" fill="#8a5a00">LP</text>'
rows=''.join(f"<tr><td>{sp[sid]['name']}</td><td class=n>{r['length']:.1f}</td><td class=n>{sum(1 for c in d['circuits'] if sp[sid]['name'] in c['desc'])}</td></tr>" for sid,r in sorted(R['routes'].items(), key=lambda kv:-kv[1]['length']))
cab=', '.join(f"{k} مم²: {v} م" for k,v in d['boq']['cable_m'].items())
html=f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><style>
@page{{size:A3 landscape;margin:7mm}} *{{box-sizing:border-box}}
body{{margin:0;font:11px/1.4 "Segoe UI","Noto Naskh Arabic",sans-serif;color:#151a17}}
.hd{{display:flex;justify-content:space-between;border-bottom:2px solid #151a17;padding-bottom:5px}}
h1{{margin:0;font-size:16px}} .sub{{color:#5d6660;font-size:10px}}
.cols{{display:flex;gap:10px;margin-top:8px}} .panel{{border:1px solid #c9d0ca;border-radius:6px;padding:6px 8px}}
table.d{{border-collapse:collapse;font-size:9.6px;width:100%}}
table.d th{{background:#eef1ec;border:1px solid #9aa39c;padding:2px 4px}} table.d td{{border:1px solid #c9d0ca;padding:1.6px 4px}}
td.n{{text-align:center}} .note{{border-right:4px solid #0f6b3a;background:#e3f3e8;padding:5px 8px;border-radius:5px;margin-top:6px;font-size:9.4px}}
.warn{{border-right:4px solid #a01a1a;background:#fbe3e3;padding:5px 8px;border-radius:5px;margin-top:6px;font-size:9.4px}}
.ft{{margin-top:6px;border-top:1px solid #151a17;padding-top:4px;font-size:8.6px;color:#5d6660}}
</style>
<div class=hd><div><h1>برنامج المنشآت · قسم الكهرباء (E)</h1>
<div class=sub>لوحة E-003 — مسار المواسير والأطوال المقاسة · مشروع تدريبي شقة 150.46 م² · تخطيط تخطيطي</div>
<div class=sub>الأطوال محسوبة من هندسة المستطيلات في <b>route.py</b> — مش افتراض</div></div>
<div style="font-size:9.6px;text-align:left;border:1px solid #151a17;padding:4px 6px"><b>E-003</b> · 16 ديسمبر 2026<br>الحالة: <b>design-stage — مش للتنفيذ</b><br>بصمة: {hashlib.sha256(open('out/design.json','rb').read()).hexdigest()[:12]}</div></div>
<div class=cols><div style="flex:1 1 64%"><svg style="height:700px" width="100%" viewBox="0 0 {W+2*OX} {H+2*OY}" xmlns="http://www.w3.org/2000/svg">{body}</svg>
<div style="font-size:9.2px;color:#5d6660">الخط السميك: المسار الرئيسي على محور الطرقة · المتقطع: فرع لكل فراغ · LP: لوحة التوزيع · الرقم: طول المسار بالمتر</div></div>
<div style="flex:1 1 36%">
<div class=panel><h3 style="margin:0 0 4px;font-size:11px">أطوال المسارات — من الهندسة</h3>
<table class=d><tr><th>الفراغ</th><th>طول المسار (م)</th><th>دارات</th></tr>{rows}
<tr><th>الإجمالي</th><th>{R['total']:.1f}</th><th>—</th></tr></table></div>
<div class=panel style="margin-top:6px;font-size:9.8px">كابلات بعد الأطوال المقاسة: {cab}<br>حمل الطلب {d['demand']['total']} VA · {d['incoming']['ib']} A · قاطع {d['incoming']['breaker']} A · هبوط الدخول {d['incoming']['vd']}%</div>
<div class=warn><b>اللي مش محسوب هنا:</b> قطر المواسير ونسبة التعبئة محتاجة جدول من الكود مش مقروء عندي — فمفيش قطر مكتوب على اللوحة دي. وعدد الدارات لكل فراغ محسوب من نص وصف الدارة في المحرك، مش من تحليل مكاني للنقاط.</div>
<div class=note><b>اللي اتغير:</b> أطوال الدارات في E-101 بقت من المسار المقاس بدل الافتراض (18/22/14 م) — ده غيّر كميات الكابلات والهبوط.</div>
</div></div>
<div class=ft>المصادر: {', '.join(s['id']+' ('+s['read_at'][:10]+')' for s in E['sources'])} · مسار المواسير هندسة مش كود</div>
</html>"""
open('out/E-003.html','w').write(html); print('wrote E-003')
