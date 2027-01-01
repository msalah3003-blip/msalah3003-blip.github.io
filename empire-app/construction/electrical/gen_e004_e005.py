import json, math, hashlib
d=json.load(open('out/design.json')); P=json.load(open('demo-apartment.json')); E=json.load(open('electrical.json'))
sp={s['id']:s for s in d['spaces']}; rects={s['id']:s['rect'] for s in P['spaces']}
def pe_of(S):
    if S<=16: return S
    if S<=35: return 16
    return round(S/2,1)
# ---- E-004 earthing ----
pe_rows=''
for c in d['circuits']:
    pe_rows+=f"<tr><td class=n>{c['breaker']}A</td><td class=n>{c['cable']:.1f}</td><td class=n>{pe_of(c['cable']):.1f}</td><td class=r>{c['desc'][:40]}</td></tr>"
main_pe=pe_of(d['incoming']['cable'])
# collection area for lightning (geometry only, IEC 62305 formula shape)
L,Wd,Hb=15.05,10.0,8.0
Ad=round(L*Wd+2*3*Hb*(L+Wd)+math.pi*(3*Hb)**2,0)
earthing_html=f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><style>
@page{{size:A3 landscape;margin:8mm}} *{{box-sizing:border-box}}
body{{margin:0;font:11px/1.4 "Segoe UI","Noto Naskh Arabic",sans-serif;color:#151a17}}
.hd{{display:flex;justify-content:space-between;border-bottom:2px solid #151a17;padding-bottom:5px}}
h1{{margin:0;font-size:16px}} .sub{{color:#5d6660;font-size:10px}}
.cols{{display:flex;gap:10px;margin-top:8px}} .panel{{border:1px solid #c9d0ca;border-radius:6px;padding:6px 8px;flex:1}}
table.d{{border-collapse:collapse;font-size:9.8px;width:100%}}
table.d th{{background:#eef1ec;border:1px solid #9aa39c;padding:2px 4px}} table.d td{{border:1px solid #c9d0ca;padding:1.8px 4px}}
td.n{{text-align:center}} .note{{border-right:4px solid #0f6b3a;background:#e3f3e8;padding:5px 8px;border-radius:5px;margin-top:6px;font-size:9.6px}}
.warn{{border-right:4px solid #a01a1a;background:#fbe3e3;padding:5px 8px;border-radius:5px;margin-top:6px;font-size:9.6px}}
.ft{{margin-top:6px;border-top:1px solid #151a17;padding-top:4px;font-size:8.6px;color:#5d6660}}
</style>
<div class=hd><div><h1>برنامج المنشآت · قسم الكهرباء (E)</h1>
<div class=sub>لوحة E-004 — الأرضي والتوصيل المتساوي والصواعق · مشروع تدريبي شقة 150.46 م²</div>
<div class=sub>مقاسات موصل الحماية محسوبة في الكود من مقاس الطور — نفس أرقام المحرك</div></div>
<div style="font-size:9.6px;text-align:left;border:1px solid #151a17;padding:4px 6px"><b>E-004</b> · 16 ديسمبر 2026<br>الحالة: <b>design-stage — مش للتنفيذ</b><br>بصمة: {hashlib.sha256(open('out/design.json','rb').read()).hexdigest()[:12]}</div></div>
<div class=cols>
<div class=panel><h3 style="margin:0 0 4px;font-size:11px">موصل الحماية لكل دارة (جدول 54.2 · IEC 60364-5-54)</h3>
<table class=d><tr><th>قاطع</th><th>طور (مم²)</th><th>PE (مم²)</th><th>الدارة</th></tr>{pe_rows}</table>
<div class=note>القاعدة المقروءة: الطور ≤16 → PE = الطور · 16–35 → 16 مم² · أكبر من 35 → نصف الطور. موصل حماية منفصل لا يقل عن 2.5 مم² لو محمي ميكانيكيًا و4 مم² لو مش محمي.</div></div>
<div class=panel><h3 style="margin:0 0 4px;font-size:11px">التوصيلات</h3>
<table class=d>
<tr><th>البند</th><th>القيمة</th><th>الأساس</th></tr>
<tr><td>موصل الحماية الرئيسي (كابل الدخول {d['incoming']['cable']:.1f} مم²)</td><td class=n><b>{main_pe:.1f} مم²</b></td><td>جدول 54.2</td></tr>
<tr><td>نظام التأريض</td><td class=n>TN-S (مقترح)</td><td>اختيار هندسي — مش مقروء من الكود</td></tr>
<tr><td>قاطع تفاضلي للبرايز</td><td class=n>30 مللي أمبير · {d['boq']['rcd']} دارة</td><td>ممارسة</td></tr>
<tr><td>مقاومة القطب الأرضي</td><td class=n>مش محسوبة</td><td>محتاجة قياس موقع</td></tr>
<tr><td>فحص الحرارة العابرة (k=115)</td><td class=n>مش محسوب</td><td>محتاج تيار عطل متوقع</td></tr>
</table>
<div class=warn><b>نطاق اللوحة:</b> شقة داخل مبنى — الحماية من الصواعق على مستوى المبنى، خارج نطاق هذه الحزمة.<br><span style="color:#5d6660">مرجع فقط: مساحة التجمّع Ad = {Ad:,.0f} م² (15.05×10.00 + محيط 3H بارتفاع 8 م) — محسوبة كمرجع، مش مربوطة بقرار.</span></div>
</div></div>
<div class=ft>المصادر: IEC-B52 (2026-12-15) · IEC 60364-5-54 جدول 54.2 (2026-12-15) · {', '.join(s['id'] for s in E['sources'])}</div>
</html>"""
open('out/E-004.html','w').write(earthing_html)

# ---- E-005 fire alarm ----
def grid(n_room, s): return max(1, math.ceil(n_room[0]/s)*math.ceil(n_room[1]/s))
rows=''; total_smoke=0; total_heat=0
det=''
S=104.0; OX=26; OY=28
def px(x,y): return (OX+x*S, OY+y*S)
plan=''
for sid,r in rects.items():
    x0,y0,x1,y1=r; w=x1-x0; h=y1-y0
    X0,Y0=px(x0,y0); X1,Y1=px(x1,y1)
    plan+=f'<rect x="{X0}" y="{Y0}" width="{X1-X0}" height="{Y1-Y0}" fill="#fbfcfa" stroke="#151a17" stroke-width="1.5"/>'
    plan+=f'<text x="{(X0+X1)/2}" y="{Y0+14}" text-anchor="middle" font-size="9.6">{sp[sid]["name"]}</text>'
    kind = 'heat' if sid in ('KIT',) else ('none' if sid in ('BAL','TER') else 'smoke')
    if kind=='none': rows+=f"<tr><td>{sp[sid]['name']}</td><td class=n>{w:.2f}×{h:.2f}</td><td class=n>—</td><td class=r>خارجي — مش داخل نطاق الإنذار</td></tr>"; continue
    s_ = 6.4 if kind=='heat' else 8.8
    n = grid((w,h), s_)
    cols=max(1,math.ceil(w/s_)); rws=max(1,math.ceil(h/s_))
    k=0
    for a in range(rws):
        for b in range(cols):
            if k>=n: break
            cx=x0+w*(b+0.5)/cols; cy=y0+h*(a+0.5)/rws; X,Y=px(cx,cy)
            plan+=f'<circle cx="{X}" cy="{Y}" r="6" fill="{"#fbe3e3" if kind=="heat" else "#e3f3e8"}" stroke="#151a17" stroke-width="1.2"/><text x="{X}" y="{Y+3.4}" text-anchor="middle" font-size="7.5">{"H" if kind=="heat" else "S"}</text>'
            k+=1
    if kind=='heat': total_heat+=n
    else: total_smoke+=n
    rows+=f"<tr><td>{sp[sid]['name']}</td><td class=n>{w:.2f}×{h:.2f}</td><td class=n>{n}</td><td class=r>{'كاشف حرارة' if kind=='heat' else 'كاشف دخان'}</td></tr>"
fire_html=f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><style>
@page{{size:A3 landscape;margin:7mm}} *{{box-sizing:border-box}}
body{{margin:0;font:11px/1.4 "Segoe UI","Noto Naskh Arabic",sans-serif;color:#151a17}}
.hd{{display:flex;justify-content:space-between;border-bottom:2px solid #151a17;padding-bottom:5px}}
h1{{margin:0;font-size:16px}} .sub{{color:#5d6660;font-size:10px}}
.cols{{display:flex;gap:10px;margin-top:8px}} .panel{{border:1px solid #c9d0ca;border-radius:6px;padding:6px 8px}}
table.d{{border-collapse:collapse;font-size:9.6px;width:100%}}
table.d th{{background:#eef1ec;border:1px solid #9aa39c;padding:2px 4px}} table.d td{{border:1px solid #c9d0ca;padding:1.8px 4px}}
td.n{{text-align:center}} .note{{border-right:4px solid #0f6b3a;background:#e3f3e8;padding:5px 8px;border-radius:5px;margin-top:6px;font-size:9.4px}}
.warn{{border-right:4px solid #a01a1a;background:#fbe3e3;padding:5px 8px;border-radius:5px;margin-top:6px;font-size:9.4px}}
.ft{{margin-top:6px;border-top:1px solid #151a17;padding-top:4px;font-size:8.6px;color:#5d6660}}
</style>
<div class=hd><div><h1>برنامج المنشآت · قسم الكهرباء (E)</h1>
<div class=sub>لوحة E-005 — الإنذار والحريق: توزيع الكواشف · مشروع تدريبي شقة 150.46 م² · تخطيط تخطيطي</div>
<div class=sub>العدد محسوب بقاعدة المسافة (شبكة 8.8 م دخان · 6.4 م حرارة) مش بقسمة المساحة</div></div>
<div style="font-size:9.6px;text-align:left;border:1px solid #151a17;padding:4px 6px"><b>E-005</b> · 16 ديسمبر 2026<br>الحالة: <b>design-stage — مش للتنفيذ</b><br>بصمة: {hashlib.sha256(open('out/design.json','rb').read()).hexdigest()[:12]}</div></div>
<div class=cols><div style="flex:1 1 62%"><svg style="height:700px" width="100%" viewBox="0 0 1750 1120" xmlns="http://www.w3.org/2000/svg">{plan}</svg>
<div style="font-size:9.2px;color:#5d6660">S: كاشف دخان · H: كاشف حرارة (المطبخ) · المسافة من الحيطة 0.5 م على الأقل</div></div>
<div style="flex:1 1 38%">
<div class=panel><h3 style="margin:0 0 4px;font-size:11px">عدد الكواشف لكل فراغ</h3>
<table class=d><tr><th>الفراغ</th><th>المقاس (م)</th><th>العدد</th><th>النوع</th></tr>{rows}
<tr><th>الإجمالي</th><th>—</th><th>{total_smoke+total_heat}</th><th>{total_smoke} دخان + {total_heat} حرارة</th></tr></table></div>
<div class=note><b>القاعدة المقروءة:</b> كاشف دخان نصف قطر 6.2 م وشبكة 8.8 م (≈77 م²) · حرارة 4.5 م و6.4 م (≈40 م²) · غرفة مغلقة واحدة على الأقل كاشف واحد مهما صغرت · 0.5 م من الحيطة ومن مخرج التكييف.</div>
<div class=warn><b>اللي مش محسوب:</b> الطرقة عرضها {rects['COR'][2]-rects['COR'][0]:.2f} م — لو أقل من 2 م القاعدة بتبقى 12.4 م بين الكواشف و6.2 م من آخر حيطة، وهي هنا أعرض فاتحسبت بالشبكة. مسافة الكواشف من مخرج التكييف (0.5 م) مش متحققة على التخطيط. صفارات الإنذار وعددها ونقاط الكسر اليدوية <b>مش محسوبة</b> — محتاجة نص اشتراطات الدفاع المدني المصري، ومش مقروء عندي.</div>
</div></div>
<div class=ft>المصادر: مسافات الكواشف EN 54-14/NFPA 72 (قُرئت 2026-12-15 16:57) · {', '.join(s['id']+' '+s['read_at'][:10] for s in E['sources'])}</div>
</html>"""
open('out/E-005.html','w').write(fire_html)
print('E-004 + E-005 written · smoke',total_smoke,'heat',total_heat,'Ad',Ad,'main PE',main_pe)
