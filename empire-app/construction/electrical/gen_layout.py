import json, hashlib
d=json.load(open('out/design.json')); P=json.load(open('demo-apartment.json')); E=json.load(open('electrical.json'))
S=104.0; OX=26; OY=28; W=15.05*S; H=10.0*S
sp={s['id']:s for s in d['spaces']}
rects={s['id']:s['rect'] for s in P['spaces']}
circ_of={}
for c in d['circuits']:
    for s in d['spaces']:
        if s['name'] in c['desc']: circ_of.setdefault(s['id'],c)
def px(x,y): return (OX+x*S, OY+y*S)
def rooms_svg():
    out=''
    for sid,r in rects.items():
        x0,y0,x1,y1=r; X0,Y0=px(x0,y0); X1,Y1=px(x1,y1)
        out+=f'<rect x="{X0}" y="{Y0}" width="{X1-X0}" height="{Y1-Y0}" fill="#fbfcfa" stroke="#151a17" stroke-width="1.6"/>'
        out+=f'<text x="{(X0+X1)/2}" y="{Y0+16}" text-anchor="middle" font-size="11" fill="#151a17">{sp[sid]["name"]}</text>'
        out+=f'<text x="{(X0+X1)/2}" y="{Y0+29}" text-anchor="middle" font-size="9" fill="#5d6660">{sp[sid]["area"]:.1f} م² · {sp[sid]["lux"]} lx</text>'
    return out
def lights_svg():
    out=''
    for s in d['spaces']:
        x0,y0,x1,y1=rects[s['id']]; w=x1-x0; h=y1-y0; n=s['lights']
        cols=max(1,round((n*w/h)**0.5)); rows=max(1,-(-n//cols))
        k=0
        for r in range(rows):
            for c in range(cols):
                if k>=n: break
                cx=x0+w*(c+0.5)/cols; cy=y0+h*(r+0.5)/rows; X,Y=px(cx,cy)
                out+=f'<circle cx="{X}" cy="{Y}" r="6" fill="#fff" stroke="#151a17" stroke-width="1.4"/><line x1="{X-9}" y1="{Y}" x2="{X+9}" y2="{Y}" stroke="#151a17" stroke-width="1"/><line x1="{X}" y1="{Y-9}" x2="{X}" y2="{Y+9}" stroke="#151a17" stroke-width="1"/>'
                k+=1
    return out
def sockets_svg():
    out=''
    for s in d['spaces']:
        x0,y0,x1,y1=rects[s['id']]; n=s['sockets']
        for i in range(n):
            cx=x0+(x1-x0)*(i+0.5)/n; X,Y=px(cx,y1-0.25)
            out+=f'<rect x="{X-5}" y="{Y-6}" width="10" height="12" fill="#fff" stroke="#0f6b3a" stroke-width="1.3"/><line x1="{X-2}" y1="{Y-3}" x2="{X+2}" y2="{Y-3}" stroke="#0f6b3a"/><line x1="{X-2}" y1="{Y+2}" x2="{X+2}" y2="{Y+2}" stroke="#0f6b3a"/>'
        X,Y=px(x0+0.35,y0+0.35)
        out+=f'<circle cx="{X}" cy="{Y}" r="6" fill="#fff" stroke="#a01a1a" stroke-width="1.5"/><line x1="{X}" y1="{Y-6}" x2="{X+4}" y2="{Y-10}" stroke="#a01a1a" stroke-width="1.5"/>'
    return out
def appl_svg():
    out=''
    for a in P['appliances']:
        x0,y0,x1,y1=rects[a['space']]; X,Y=px((x0+x1)/2, y0+(y1-y0)*0.28)
        out+=f'<rect x="{X-9}" y="{Y-9}" width="18" height="18" rx="3" fill="#fdf0d5" stroke="#8a5a00" stroke-width="1.3"/><text x="{X}" y="{Y+4}" text-anchor="middle" font-size="9" fill="#8a5a00">{a["va"]/1000:.1f}</text>'
    return out
def sheet(no,title,mode):
    body = rooms_svg() + (lights_svg() if mode=='L' else '') + sockets_svg() + (appl_svg() if mode=='P' else '')
    legend = ('<b>دوائر بخط متصل:</b> نقطة إنارة سقفية 12 وات 1200 لومن · <span style="color:#0f6b3a">■</span> بريزة · <span style="color:#a01a1a">○</span> مفتاح'
              if mode=='L' else
              '<b>الدايرات:</b> <span style="color:#0f6b3a">■</span> بريزة 16 أمبير · <span style="color:#8a5a00">■</span> مخرج جهاز مخصص (الرقم = كيلوفولت أمبير) · <span style="color:#a01a1a">○</span> مفتاح')
    rows=''.join(f"<tr><td>{s['name']}</td><td class=n>{s['area']:.1f}</td><td class=n>{s['lux']}</td><td class=n>{s['lights']}</td><td class=n>{s['sockets']}</td><td class=n>{s['switches']}</td><td class=n>{circ_of.get(s['id'],{}).get('breaker','—')}</td></tr>" for s in d['spaces'])
    return f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><style>
@page{{size:A3 landscape;margin:7mm}} *{{box-sizing:border-box}}
body{{margin:0;font:11px/1.4 "Segoe UI","Noto Naskh Arabic",sans-serif;color:#151a17}}
.hd{{display:flex;justify-content:space-between;border-bottom:2px solid #151a17;padding-bottom:5px}}
h1{{margin:0;font-size:16px}} .sub{{color:#5d6660;font-size:10px}}
.cols{{display:flex;gap:10px;margin-top:8px}} .panel{{border:1px solid #c9d0ca;border-radius:6px;padding:6px 8px}}
table.d{{border-collapse:collapse;font-size:9.6px;width:100%}}
table.d th{{background:#eef1ec;border:1px solid #9aa39c;padding:2px 4px}}
table.d td{{border:1px solid #c9d0ca;padding:1.6px 4px}} td.n{{text-align:center}}
.note{{border-right:4px solid #0f6b3a;background:#e3f3e8;padding:5px 8px;border-radius:5px;margin-top:6px;font-size:9.4px}}
.ft{{margin-top:6px;border-top:1px solid #151a17;padding-top:4px;font-size:8.6px;color:#5d6660}}
</style>
<div class=hd><div><h1>برنامج المنشآت · قسم الكهرباء (E)</h1>
<div class=sub>لوحة {no} — {title} · مشروع تدريبي شقة 150.46 م² · تخطيط تخطيطي مش مسقط معماري مقاس</div>
<div class=sub>الأرقام والنقاط مولّدة من <b>elec_engine.py</b> + <b>gen_layout.py</b> على <b>demo-apartment.json</b></div></div>
<div style="font-size:9.6px;text-align:left;border:1px solid #151a17;padding:4px 6px">
<b>{no}</b> · 16 ديسمبر 2026<br>الحالة: <b>design-stage — مش للتنفيذ</b><br>بصمة: {hashlib.sha256(open('out/design.json','rb').read()).hexdigest()[:12]}</div></div>
<div class=cols><div style="flex:1 1 64%"><svg style="height:790px" width="100%" viewBox="0 0 {W+2*OX} {H+2*OY+30}" xmlns="http://www.w3.org/2000/svg">{body}</svg>
<div style="font-size:9.4px;color:#5d6660">{legend}</div></div>
<div style="flex:1 1 36%"><div class=panel style="font-size:9.8px">إجمالي: {d['totals']['lights']} نقطة إنارة · {d['totals']['sockets']} بريزة · {d['totals']['switches']} مفتاح · {d['totals']['circuits']} دارة<br>
حمل الطلب {d['demand']['total']} VA · تيار الدخول {d['incoming']['ib']} A · قاطع رئيسي {d['incoming']['breaker']} A<br><b>{d['incoming']['supply_flag']}</b></div>
<div class=note><b>حدود اللوحة:</b> التخطيط مستطيلات بمقاسات محسوبة، مش مسقط مقاس. مسار المواسير مش مرسوم على اللوحة دي. الأطوال في جدول الدارات افتراض.</div>
<div class=panel style="margin-top:6px"><h3 style="margin:0 0 4px;font-size:11px">جدول الفراغات — نفس أرقام المحرك</h3>
<table class=d><tr><th>الفراغ</th><th>م²</th><th>lx</th><th>إنارة</th><th>برايز</th><th>مفاتيح</th><th>قاطع</th></tr>{rows}</table></div></div></div>
<div class=ft>المصادر: {', '.join(s['id']+' ('+s['read_at'][:10]+')' for s in E['sources'])} · المساحات محسوبة من المستطيلات</div>
</html>"""
for no,title,mode,fn in [('E-001','توزيع نقاط الإنارة','L','out/E-001.html'),('E-002','توزيع البرايز والمخارج','P','out/E-002.html')]:
    open(fn,'w').write(sheet(no,title,mode)); print('wrote',fn)
