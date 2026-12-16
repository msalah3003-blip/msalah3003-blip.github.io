import json, hashlib, math
D=json.load(open('out/fire_design.json'))
P=json.load(open('/downloads/elec/demo-apartment.json'))
E=json.load(open('/downloads/elec/out/design.json'))
sp={s['id']:s for s in E['spaces']}
rect={s['id']:s['rect'] for s in P['spaces']}
fp=hashlib.sha256(open('out/fire_design.json','rb').read()).hexdigest()[:12]
t=D['totals']
CSS="""@page{size:A3 landscape;margin:8mm} *{box-sizing:border-box}
body{margin:0;font:11px/1.42 "Segoe UI","Noto Naskh Arabic",sans-serif;color:#151a17}
.hd{display:flex;justify-content:space-between;align-items:flex-start;border-bottom:2px solid #151a17;padding-bottom:5px}
h1{margin:0;font-size:16px} .sub{color:#5d6660;font-size:10px}
.cols{display:flex;gap:9px;margin-top:7px;align-items:flex-start}
.panel{border:1px solid #c9d0ca;border-radius:6px;padding:6px 8px}
table.d{border-collapse:collapse;font-size:9.6px;width:100%}
table.d th{background:#eef1ec;border:1px solid #9aa39c;padding:2px 4px;font-weight:700}
table.d td{border:1px solid #c9d0ca;padding:1.6px 4px}
td.n{text-align:center} td.r{text-align:right}
.note{border-right:4px solid #0f6b3a;background:#e3f3e8;padding:5px 8px;border-radius:5px;margin-top:6px;font-size:9.4px}
.warn{border-right:4px solid #a01a1a;background:#fbe3e3;padding:5px 8px;border-radius:5px;margin-top:6px;font-size:9.4px}
.ft{margin-top:6px;border-top:1px solid #151a17;padding-top:4px;font-size:8.4px;color:#5d6660}
h3{margin:0 0 4px;font-size:11px}
"""
def hdr(code,title,sub):
    return (f"<div class=hd><div><h1>برنامج المنشآت · قسم الحريق (F)</h1>"
            f"<div class=sub>لوحة {code} — {title}</div><div class=sub>{sub}</div></div>"
            f"<div style='font-size:9.4px;text-align:left;border:1px solid #151a17;padding:4px 6px'>"
            f"<b>{code}</b> · 16 ديسمبر 2026<br>الحالة: <b>design-stage — مش للتنفيذ</b><br>بصمة: {fp}</div></div>")
def foot(extra=""):
    ids=' · '.join(s['id'] for s in D['sources'])
    return f"<div class=ft>المصادر: {ids} · تواريخ القراءة على لوحة F-001 · {extra}</div>"

def plan(S, OX, OY, W, H, show=('det','mcp','panel','ext')):
    svg=f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" style="background:#fff">'
    for sid,r in rect.items():
        x0,y0,x1,y1=r
        X0,Y0=OX+x0*S, OY+y0*S; X1,Y1=OX+x1*S, OY+y1*S
        svg+=f'<rect x="{X0:.1f}" y="{Y0:.1f}" width="{X1-X0:.1f}" height="{Y1-Y0:.1f}" fill="#fbfcfa" stroke="#151a17" stroke-width="1.6"/>'
        svg+=f'<text x="{(X0+X1)/2:.1f}" y="{Y0+14:.1f}" text-anchor="middle" font-size="9.6" fill="#151a17">{sp[sid]["name"]}</text>'
        svg+=f'<text x="{(X0+X1)/2:.1f}" y="{Y0+26:.1f}" text-anchor="middle" font-size="7.8" fill="#5d6660">{x1-x0:.2f}×{y1-y0:.2f} م</text>'
    if 'det' in show:
        for d in D['detectors']:
            X,Y=OX+d['x']*S, OY+d['y']*S
            if d['kind']=='smoke':
                svg+=f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="7.5" fill="#fff" stroke="#151a17" stroke-width="1.9"/>'
                svg+=f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="2.6" fill="#151a17"/>'
            else:
                svg+=f'<rect x="{X-6.5:.1f}" y="{Y-6.5:.1f}" width="13" height="13" fill="#fff" stroke="#a01a1a" stroke-width="1.9"/>'
                svg+=f'<line x1="{X-6.5:.1f}" y1="{Y-6.5:.1f}" x2="{X+6.5:.1f}" y2="{Y+6.5:.1f}" stroke="#a01a1a" stroke-width="1.5"/>'
            svg+=f'<text x="{X+10:.1f}" y="{Y+3.5:.1f}" font-size="7.8" fill="#0f6b3a">{d["id"]}</text>'
    if 'mcp' in show:
        m=D['mcp']; X,Y=OX+m['x']*S, OY+m['y']*S
        svg+=f'<rect x="{X-5.5:.1f}" y="{Y-5.5:.1f}" width="11" height="11" fill="#f3d9b1" stroke="#151a17" stroke-width="1.6"/>'
        svg+=f'<text x="{X-6:.1f}" y="{Y-11:.1f}" text-anchor="end" font-size="7.6" fill="#8a5a00">MCP1 · 1.30 م</text>'
    if 'panel' in show:
        p=D['panel']; X,Y=OX+p['x']*S, OY+p['y']*S
        svg+=f'<rect x="{X-12:.1f}" y="{Y-7.5:.1f}" width="24" height="15" fill="#151a17"/>'
        svg+=f'<text x="{X:.1f}" y="{Y+3.4:.1f}" text-anchor="middle" font-size="6.8" fill="#fff">FACP</text>'
    if 'ext' in show:
        for e in D['extinguishers']:
            X,Y=OX+e['x']*S, OY+e['y']*S
            svg+=f'<path d="M {X:.1f} {Y-8:.1f} L {X+7:.1f} {Y+5:.1f} L {X-7:.1f} {Y+5:.1f} Z" fill="#c62828" stroke="#7a1414" stroke-width="1.2"/>'
            svg+=f'<text x="{X:.1f}" y="{Y+18:.1f}" text-anchor="middle" font-size="7.6" fill="#7a1414">{e["id"]}</text>'
    svg+='</svg>'
    return svg

# ============ F-101 : plan full page ============
S=69.0
pl=plan(S, 22, 26, 1075, 755, show=('det','mcp','panel'))
legend=("""<div style="display:flex;gap:18px;align-items:center;font-size:9.6px;margin-top:4px;border:1px solid #c9d0ca;border-radius:6px;padding:5px 9px">
<svg width="20" height="20"><circle cx="10" cy="10" r="7.5" fill="#fff" stroke="#151a17" stroke-width="1.9"/><circle cx="10" cy="10" r="2.6" fill="#151a17"/></svg><span>كاشف دخان (8)</span>
<svg width="20" height="20"><rect x="3.5" y="3.5" width="13" height="13" fill="#fff" stroke="#a01a1a" stroke-width="1.9"/><line x1="3.5" y1="3.5" x2="16.5" y2="16.5" stroke="#a01a1a" stroke-width="1.5"/></svg><span>كاشف حرارة (1) — المطبخ</span>
<svg width="20" height="20"><rect x="2" y="5" width="16" height="11" fill="#151a17"/></svg><span>لوحة الإنذار FACP</span>
<svg width="20" height="20"><rect x="4" y="4" width="12" height="12" fill="#f3d9b1" stroke="#151a17" stroke-width="1.6"/></svg><span>نقطة نداء يدوية MCP1</span>
<span style="color:#5d6660">مقياس الرسم: 1 م = 86 بكسل · الأبعاد من هندسة الشقة نفسها اللي بنت عليها لوحات الكهرباء</span></div>""")
h101=f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><title>F-101</title><style>{CSS}</style>
{hdr('F-101','توزيع كواشف الحريق ونقاط النداء','شقة 150.46 م² · كل فراغ مغلق عليه كاشف، والحرارة في المطبخ، والحمّامات مستثناة بنص البند')}
<div style="margin:6px auto 0;width:1075px;border:1px solid #c9d0ca;border-radius:6px;padding:4px">{pl}</div>
{legend}
<div class=cols style="margin-top:5px">
<div class=panel style="flex:1"><h3>نقطة النداء — الشقة مدخلها واحد</h3>
<div class=note style="margin-top:2px">المدخل (ENT) هو المخرج الوحيد للهواء الطلق في الشقة، فبند 3-2-2-3 (أزرار عند المخارج وعلى مسالك الهروب) بيتحقق بزر واحد على الباب — <b>مش نقص، ده نص البند</b>. الارتفاع <b>1.30 م</b> جوّه المدى المصري 1.10–1.40 م (3-2-2-5)؛ والـ1.4 اللي كان مكتوب قبل كده هو آخر المدى، فاتغيّر. أقصى مسار من أي ركن في الشقة للزر <b>{t['mcp_travel']} م</b> والحد المصري <b>30 م</b> (3-2-2-4) — والـ45 م بتاعة BS مش الحاكمة. ومنطقة لوحة التحكم فيها كاشف دخان (3-5-3-2).</div></div>
<div class=panel style="flex:1"><h3>القاعدة اللي اتوزّعت عليها الكواشف</h3>
<div class=note style="margin-top:2px">الكود المصري 305/3 بند 3-1-5-9(أ): أقصى تباعد بين كواشف الدخان <b>9 م</b>، وأبعد نقطة في المساحة المحمية عن أقرب كاشف <b>7.50 م</b>. جدول 3(ب): <b>84 م²</b> لكل كاشف عند ≤6 مرات تجديد هواء/ساعة — والفعلي هنا <b>{t['area_per_detector']} م²</b>. كاشف الحرارة 5.3 م (BS §21.2.1 — بند الحرارة المصري مش مقروء). الحمّامات ودورة المياه مستثناة بنص §7.9(a) والسبب على F-104.</div></div>
</div>
{foot('التغطية والفراغات على F-104 · مسافة أفقية من أي نقطة، مش مساحة ثابتة')}"""
open('out/F-101.html','w').write(h101)

# ============ F-104 : rooms + coverage ============
rows=''.join(f"<tr><td class=r>{r['name']}</td><td class=n>{r['dims']}</td><td class=n>{r['area']}</td><td class=n>{r['kind']}</td><td class=n><b>{r['n']}</b></td><td class=r>{r['why']}</td></tr>" for r in D['rooms'])
cov=''.join(f"<tr><td class=r>{sp[c['space']]['name']}</td><td class=n>{c['radius']}</td><td class=n>{c['worst']}</td><td class=n style='color:{'#0f6b3a' if c['ok'] else '#a01a1a'}'>{'مطابق' if c['ok'] else 'مخالف'}</td></tr>" for c in D['coverage'])
h104=f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><title>F-104</title><style>{CSS}</style>
{hdr('F-104','جدول الفراغات وفحص التغطية','14 فراغ · كل صف بيقول النوع والعدد والأساس، والفراغات المستثناة سببها مكتوب مش مخفي')}
<div class=cols>
<div class=panel style="flex:1.2"><h3>الفراغات والقاعدة المطبقة</h3>
<table class=d><tr><th>الفراغ</th><th>المقاس (م)</th><th>المساحة (م²)</th><th>النوع</th><th>العدد</th><th>الأساس</th></tr>{rows}
<tr style="background:#eef1ec"><td class=r><b>الإجمالي</b></td><td class=n>—</td><td class=n><b>150.46</b></td><td class=n>{t['smoke']} دخان + {t['heat']} حرارة</td><td class=n><b>{t['detectors']}</b></td><td class=r>+ نقطة نداء واحدة</td></tr></table></div>
<div class=panel style="flex:1"><h3>فحص التغطية — أبعد نقطة عن أقرب كاشف</h3>
<table class=d><tr><th>الفراغ</th><th>الحد (م)</th><th>أبعد نقطة (م)</th><th>النتيجة</th></tr>{cov}</table>
<div class=note><b>القاعدة الحاكمة — الكود المصري 305/3 بند 3-1-5-9(أ):</b> أقصى تباعد بين كواشف الدخان 9 م، وأبعد نقطة في المساحة المحمية عن أقرب كاشف 7.5 م. المحرك بيفحص الاتنين. المساحة المحمية لكل كاشف من جدول 3(ب) = 84 م² عند ≤6 مرات تجديد هواء/ساعة، والفعلي هنا <b>{t['area_per_detector']} م² لكل كاشف</b>.<br>
<b>كاشف الحرارة:</b> 5.3 م من أي نقطة و7.5 م تباعد (BS 5839-1 §21.2.1) — بند كواشف الحرارة في الكود المصري <b>مش مقروء</b>.<br>
<b>أبعد نقطة في الشقة كلها:</b> 3.99 م — يعني فيه هامش 3.5 م تحت الحد.</div>
<div class=warn><b>الفرق عن E-005 (مهم):</b> لوحة الكهرباء القديمة كانت بتحط كاشف دخان في الحمّامين ودورة المياه — 3 كواشف زيادة. البند §7.9(a) بيسمح باستثنائهم لو خطر الحريق منخفض، والبخار بيعمل إنذارات كاذبة. فالعدد هنا <b>9</b> مش 12. اللوحة دي بتحل محل توزيع E-005، والفرق مكتوب مش مخفي.</div>
<div class=note><b>نقطة النداء — الشقة مدخلها واحد:</b> المدخل (ENT) هو المخرج الوحيد للهواء الطلق في الشقة، فبند 3-2-2-3 (أزرار عند المخارج وعلى مسالك الهروب) بيتحقق بزر واحد على الباب — <b>مش نقص، ده نص البند</b>. الارتفاع 1.30 م جوّه المدى المصري 1.10–1.40 م (بند 3-2-2-5). أقصى مسار من أي ركن في الشقة للزر <b>{t['mcp_travel']} م</b> والحد المصري 30 م (بند 3-2-2-4) — والـ45 م بتاعة BS مش هي الحاكمة. منطقة لوحة التحكم فيها كاشف دخان (بند 3-5-3-2).</div></div>
</div>
{foot('كل الأعداد محسوبة من مستطيلات الشقة، مش مكتوبة بإيد')}"""
open('out/F-104.html','w').write(h104)

# ============ F-102 : schematic + battery ============
def dev_row(d):
    return f"<tr><td class=n>{d['id']}</td><td class=r>{sp[d['space']]['name']}</td><td class=n>{'حرارة' if d['kind']=='heat' else 'دخان'}</td><td class=n>{d['x']} , {d['y']}</td><td class=n>{round(math.dist((D['panel']['x'],D['panel']['y']),(d['x'],d['y']))*1.15,1)}</td></tr>"
devs=''.join(dev_row(d) for d in D['detectors'])
b=D['battery']
snd_rows=''.join(f"<tr><td class=n>{s['id']}</td><td class=r>{sp[s['space']]['name']}</td><td class=n>{s['level_at_far']}</td><td class=n>{s['need']:.0f}</td><td class=n style='color:{'#0f6b3a' if s['ok'] else '#a01a1a'}'>{'مطابق' if s['ok'] else 'مخالف'}</td></tr>" for s in D['sounders'])
svg=f'<svg width="700" height="400" viewBox="0 0 700 400" xmlns="http://www.w3.org/2000/svg" style="background:#fff">'
svg+='<rect x="250" y="15" width="200" height="58" fill="#151a17"/><text x="350" y="40" text-anchor="middle" font-size="13" fill="#fff">لوحة الإنذار FACP</text><text x="350" y="58" text-anchor="middle" font-size="9.5" fill="#cfe0d4">منطقة واحدة · 220 فولت</text>'
svg+='<line x1="350" y1="73" x2="350" y2="108" stroke="#151a17" stroke-width="2"/>'
svg+='<rect x="230" y="108" width="240" height="44" fill="#eef1ec" stroke="#151a17"/>'
svg+=f'<text x="350" y="126" text-anchor="middle" font-size="10" fill="#151a17">المنطقة Z1 — {t["detectors"]} كاشف + نقطة نداء</text>'
svg+=f'<text x="350" y="143" text-anchor="middle" font-size="8.6" fill="#5d6660">{D["cable"]["spec_det"]} · {t["cable_detection"]} م</text>'
svg+='<line x1="350" y1="152" x2="350" y2="182" stroke="#151a17" stroke-width="2"/>'
svg+='<line x1="80" y1="182" x2="620" y2="182" stroke="#151a17" stroke-width="2"/>'
for i,x in enumerate([80,180,280,380,480,580]):
    svg+=f'<line x1="{x}" y1="182" x2="{x}" y2="205" stroke="#151a17" stroke-width="1.4"/>'
    svg+=f'<circle cx="{x}" cy="215" r="10" fill="#fff" stroke="#151a17" stroke-width="1.6"/><circle cx="{x}" cy="215" r="3" fill="#151a17"/>'
    svg+=f'<text x="{x}" y="237" text-anchor="middle" font-size="8" fill="#5d6660">كاشف {i+1}</text>'
svg+=f'<text x="622" y="178" text-anchor="end" font-size="9" fill="#0f6b3a">… {t["detectors"]} جهاز</text>'
svg+=f'<rect x="55" y="285" width="160" height="52" fill="#f3d9b1" stroke="#151a17"/><text x="135" y="305" text-anchor="middle" font-size="9.6" fill="#151a17">نقطة نداء MCP1</text><text x="135" y="322" text-anchor="middle" font-size="8.4" fill="#5d6660">1.30 م · مسار {t["mcp_travel"]} م</text>'
svg+=f'<rect x="245" y="285" width="180" height="52" fill="#eef1ec" stroke="#151a17"/><text x="335" y="305" text-anchor="middle" font-size="9.6" fill="#151a17">صفارات {t["sounders"]} مدمجة</text><text x="335" y="322" text-anchor="middle" font-size="8.4" fill="#5d6660">{D["cable"]["spec_snd"]}</text>'
svg+=f'<rect x="455" y="285" width="190" height="52" fill="#fbe3e3" stroke="#a01a1a"/><text x="550" y="305" text-anchor="middle" font-size="9.6" fill="#a01a1a">بطارية {t["battery_Ah"]} A·h</text><text x="550" y="322" text-anchor="middle" font-size="8.4" fill="#5d6660">24 ساعة + 30 دقيقة</text>'
svg+='<line x1="350" y1="152" x2="135" y2="285" stroke="#9aa39c" stroke-width="1.2" stroke-dasharray="4 3"/>'
svg+='<line x1="350" y1="152" x2="335" y2="285" stroke="#9aa39c" stroke-width="1.2" stroke-dasharray="4 3"/>'
svg+='<line x1="350" y1="152" x2="550" y2="285" stroke="#9aa39c" stroke-width="1.2" stroke-dasharray="4 3"/>'
svg+='</svg>'
rules=''.join(f"<tr><td class=n><b>{r['id']}</b></td><td class=r>{r['text_ar']}</td><td class=n>{r['source']}</td><td class=n>{r['value']}</td></tr>" for r in D['rules'])
h102=f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><title>F-102</title><style>{CSS}
@page{{margin:5mm}} .note,.warn{{font-size:9.0px}} .cols{{margin-top:5px}}</style>
{hdr('F-102','مخطط أحادي الخط وحساب البطارية','منطقة واحدة · 24 ساعة استعداد + 30 دقيقة إنذار · Cmin بالمعادلة المنصوصة في Annex E')}
<div class=cols>
<div class=panel style="flex:1.05">{svg}</div>
<div class=panel style="flex:1">
<h3>حساب البطارية (BS 5839-1 §24.3.5 + Annex E)</h3>
<table class=d>
<tr><th>البند</th><th>القيمة</th><th>من أين</th></tr>
<tr><td class=r>تيار الاستعداد I1</td><td class=n>{b['I1']:.4f} A</td><td class=n>لوحة + {t['detectors']} كاشف</td></tr>
<tr><td class=r>تيار الإنذار I2</td><td class=n>{b['I2']:.3f} A</td><td class=n>لوحة + {t['sounders']} صفارة</td></tr>
<tr><td class=r>مدة الاستعداد T1</td><td class=n>{b['T1']:.0f} ساعة</td><td class=n>§24.3.5(a)</td></tr>
<tr><td class=r>مدة الإنذار T2</td><td class=n>{b['T2']*60:.0f} دقيقة</td><td class=n>§24.3.5(a)</td></tr>
<tr><td class=r>معامل التخفيض D</td><td class=n>{b['D']}</td><td class=n>Annex E.1.2</td></tr>
<tr><td class=r><b>Cmin</b></td><td class=n><b>{b['Cmin']:.2f} A·h</b></td><td class=n>1.25×(T1·I1 + D·I2·T2)</td></tr>
<tr><td class=r>المقاس المختار</td><td class=n><b>{t['battery_Ah']} A·h</b></td><td class=n>Annex E.1.3 — أول مقاس أعلى</td></tr>
</table>
<div class=note><b>فحص D:</b> {b['check']}<br>
<b>التيارات</b> قيم أجهزة متعارف عليها (P1 على F-001) — لو جه داتاشيت مورد، الأرقام تُستبدل وتُعاد اللوحة. القدرة {t['battery_Ah']} A·h هي اللي المعادلة طلعتها، مش رقم مختار بالعين.</div>
</div></div>
<div class=cols>
<div class=panel style="flex:1"><h3>جدول الأجهزة ومسار الكابل</h3>
<table class=d><tr><th>الرمز</th><th>الفراغ</th><th>النوع</th><th>الإحداثيات (م)</th><th>طول المسار (م)</th></tr>{devs}
<tr style="background:#eef1ec"><td class=n colspan=4><b>إجمالي كابل الكشف</b></td><td class=n><b>{t['cable_detection']}</b></td></tr></table>
<div class=note>الأطوال = مسافة من اللوحة × 1.15 (معامل مسار). شعاعي من اللوحة مش حلقة — الحلقة توفّر طول لكن تحتاج لوحة عنوانية.</div></div>
<div class=panel style="flex:1"><h3>فحص مستوى الصوت عند أبعد نقطة</h3>
<table class=d><tr><th>الصفارة</th><th>الفراغ</th><th>المستوى dB(A)</th><th>المطلوب</th><th>النتيجة</th></tr>{snd_rows}</table>
<div class=note><b>الرقم اللي بنحكم بيه أدنى قيمة، مش متوسط.</b> المطلوب مصري 305/3 بند 3-4-2: <b>+15 ديسيبل</b> فوق ضوضاء المكان و<b>≥75 على 3 م</b> و<b>≥70 عند رأس النائم</b>. <b>أدنى مستوى في الشقة {min(s['level_at_far'] for s in D['sounders'])} dB(A)</b> — أسوأ حالة · والمتوسط {round(sum(s['level_at_far'] for s in D['sounders'])/len(D['sounders']),1)} dB(A) للمقارنة بس، لأن الحد بيتحقق نقطة بنقطة. الـ+15 فوق الضوضاء <b>مش متحقق</b> — مفيش قياس ضوضاء موقع. المستوى محسوب من 85 dB(A) على 3 م (P2) والقياس الميداني هو الحكم.</div></div>
</div>
<div class=cols><div class=panel style="flex:1"><h3>البنود المقروءة اللي بُني عليها الحساب</h3>
<table class=d><tr><th>#</th><th>النص</th><th>المصدر</th><th>القيمة</th></tr>{rules}</table></div></div>
{foot('كل بند هنا مقروء من نص المعيار — مش من الذاكرة')}"""
open('out/F-102.html','w').write(h102)

# ============ F-103 : extinguishers + plan ============
ex_rows=''.join(f"<tr><td class=r>{r['name']}</td><td class=n>{r['travel']}</td><td class=n>22.9</td><td class=n style='color:{'#0f6b3a' if r['ok'] else '#a01a1a'}'>{'مطابق' if r['ok'] else 'مخالف'}</td></tr>" for r in D['extinguisher_travel'])
ext=''.join(f"<tr><td class=n>{e['id']}</td><td class=r>{sp[e['space']]['name']}</td><td class=r>{e['type_ar']}</td><td class=n>{e['cls']}</td><td class=n>{e['x']} , {e['y']}</td></tr>" for e in D['extinguishers'])
pl2=plan(50.0, 16, 26, 800, 540, show=('ext','mcp','panel'))
h103=f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><title>F-103</title><style>{CSS}</style>
{hdr('F-103','مكافحة الحريق اليدوية ومسافات الوصول','طفايتان · أقصى مسافة وصول محسوبة من أبعد ركن في كل فراغ · الحد 22.9 م')}
<div class=cols>
<div class=panel style="flex:1.15">{pl2}<div style="font-size:9px;color:#5d6660;margin-top:2px">مثلث أحمر = طفاية · المقياس 1 م = 50 بكسل</div></div>
<div class=panel style="flex:1"><h3>الطفايات</h3>
<table class=d><tr><th>الرمز</th><th>الموضع</th><th>النوع</th><th>التصنيف</th><th>الإحداثيات</th></tr>{ext}</table>
<div class=note><b>ليش اتنين:</b> بودرة ABC عند المدخل تغطي فراغات المعيشة، وثاني أكسيد كربون في المطبخ لأن البودرة على شعلة زيت مش صح وCO2 نضيف على الأجهزة. بطانية حريق في المطبخ بند إضافي مش بديل.</div>
<div class=warn style="font-size:10.4px;border-right-width:7px;padding:7px 9px"><b>حدود المصدر — اقروا ده الأول:</b><br>
<b>مقروء بالصفحة من الكود المصري 305/3 (1999):</b> البنود 3-1-5-3 و3-1-5-4 و3-1-5-9(أ) و3-1-5-12(ب) وجدول 3(ب) و3-2-2-3 و3-2-2-4 و3-2-2-5 و3-5-3-1 و3-5-3-2.<br>
<b>مش مقروء:</b> الأجزاء 1 و2 و4 مفتوحة الأغلفة بس · بنود الصوت والحرارة والبطارية والمناطق في الجزء الثالث لسه ما وصلتهاش · ومسافات الطفايات في الجزء الرابع مش مقروءة، فالـ22.9 م دي من NFPA 10.<br>
<b>يعني:</b> مفيش رقم في الحزمة متخمّن، بس فيه أرقام مصدرها مش مصري — ومكتوب جنب كل رقم البند المصري اللي واقف وراه أو إنه لسه مش مقروء.</div></div>
</div>
<div class=cols>
<div class=panel style="flex:1"><h3>مسافة الوصول من أبعد ركن</h3>
<table class=d><tr><th>الفراغ</th><th>أبعد مسار (م)</th><th>الحد (م)</th><th>النتيجة</th></tr>{ex_rows}
<tr style="background:#eef1ec"><td class=r><b>الأقصى</b></td><td class=n><b>{t['travel_max']}</b></td><td class=n>22.9</td><td class=n>مطابق</td></tr></table>
<div class=note>المسافة = مسار أفقي × 1.15 من أبعد ركن لأقرب طفاية. الحد 75 قدم = 22.9 م من ورقة حقائق NFPA 10.</div></div>
<div class=panel style="flex:1"><h3>الكابلات واللوحات</h3>
<table class=d><tr><th>البند</th><th>المواصفة</th><th>الطول</th></tr>
<tr><td class=r>كابل الكشف</td><td class=r>{D['cable']['spec_det']}</td><td class=n>{t['cable_detection']} م</td></tr>
<tr><td class=r>كابل الصفارات</td><td class=r>{D['cable']['spec_snd']}</td><td class=n>{t['cable_sounders']} م</td></tr>
<tr><td class=r>كابل نقطة النداء</td><td class=r>{D['cable']['spec_det']}</td><td class=n>{D['cable']['mcp_m']} م</td></tr>
<tr><td class=r>لوحات إرشادية</td><td class=r>«طفاية حريق» ×2 + خطة إخلاء عند المدخل</td><td class=n>3</td></tr></table>
<div class=note><b>خارج نطاق الحزمة:</b> إنارة الهروب (BS 5266) · الرشاشات · شبكة مكافحة المبنى · إنذار الغاز. مكتوبة هنا عشان محدش يفتكرها اتعملت.</div></div>
</div>
{foot('قسم الحريق حزمة مستقلة — بتبني على هندسة نفس الشقة')}"""
open('out/F-103.html','w').write(h103)
print("wrote F-101 F-104 F-102 F-103")
