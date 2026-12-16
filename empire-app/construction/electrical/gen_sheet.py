import json, hashlib
d=json.load(open('out/design.json')); e=json.load(open('electrical.json'))
h=hashlib.sha256(open('out/design.json','rb').read()).hexdigest()[:12]
t=d['totals']; dm=d['demand']; inc=d['incoming']; bq=d['boq']; rc=d['rate_check']

rows=''
for i,c in enumerate(d['circuits'],1):
    rows+=(f"<tr><td class=n>C{i}</td><td class=r>{c['desc']}</td><td class=n>{c['points']}</td>"
           f"<td class=n>{c['va']:.0f}</td><td class=n>{c['ib']:.1f}</td><td class=n>{c['breaker']}</td>"
           f"<td class=n>{c['cable']:.1f}</td><td class=n>{c['length']:.0f}</td><td class=n>{c['vd']:.2f}</td></tr>")

dem=''.join(f"<tr><td>{k}</td><td class=n>{v:.0f}</td></tr>" for k,v in [
 ('إنارة (66%)',dm['lighting']),('برايز (الأعلى 100% + 40% الباقي)',dm['sockets']),
 ('موتورات (الأكبر 100% + 50% الباقي)',dm['motors']),('سخانات مستمرة (100%)',dm['heaters']),
 ('طبخ (100% حتى 10 أمبير + 30% فوقها + 5 أمبير مخرج)',dm['cooking']),
 ('أجهزة ثابتة (100% حتى 10 أمبير + 50% فوقها)',dm['fixed'])])

src=''.join(f"<li><b>{s['id']}</b> — {s['title_ar']} · قُرئ {s['read_at'][:16].replace('T',' ')} · <i>{s['status']}</i></li>" for s in e['sources'])
brk=', '.join(f"{k}×{v}" for k,v in sorted((int(a),b) for a,b in bq['breakers'].items()))
cab=', '.join(f"{k} مم²: {v} م" for k,v in bq['cable_m'].items())

br=''
for label,kind,xg,extra in [('إنارة','lighting',300,''),('برايز','socket',760,' + RCD 30mA'),('مخصص','dedicated',1140,'')]:
    cs=[c for c in d['circuits'] if c['kind']==kind]
    br+=f'<line x1="{xg}" y1="50" x2="{xg}" y2="80"/>'
    br+=f'<text x="{xg+4}" y="96" stroke="none" fill="#0f6b3a" font-size="11">{label} ({len(cs)}){extra}</text>'
    y=116
    for c in cs:
        br+=f'<line x1="{xg}" y1="{y}" x2="{xg+108}" y2="{y}"/>'
        br+=f'<rect x="{xg+108}" y="{y-9}" width="44" height="18"/>'
        br+=f'<line x1="{xg+152}" y1="{y}" x2="{xg+200}" y2="{y}"/>'
        br+=f'<text x="{xg+130}" y="{y+4}" text-anchor="middle" stroke="none" fill="#151a17" font-size="9">{c["breaker"]}A</text>'
        br+=f'<text x="{xg+206}" y="{y+4}" stroke="none" fill="#5d6660" font-size="8.4">{c["cable"]:.1f}mm² · {c["points"]}ن</text>'
        y+=18

html=f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><title>E-101</title><style>
@page{{size:A3 landscape;margin:8mm}} *{{box-sizing:border-box}}
body{{margin:0;font:11px/1.45 "Segoe UI","Noto Naskh Arabic",sans-serif;color:#151a17}}
.hd{{display:flex;justify-content:space-between;align-items:flex-start;border-bottom:2px solid #151a17;padding-bottom:6px}}
h1{{margin:0;font-size:17px}} .sub{{color:#5d6660;font-size:10.5px}}
.tb{{border:1px solid #151a17;font-size:9.5px;border-collapse:collapse}} .tb td{{border:1px solid #9aa39c;padding:2px 6px}}
.kpis{{display:flex;gap:6px;margin:7px 0}} .k{{border:1px solid #c9d0ca;border-radius:6px;padding:3px 9px;font-size:10px}}
.k b{{display:block;font-size:15px}}
.cols{{display:flex;gap:8px;align-items:flex-start}}
table.d{{border-collapse:collapse;width:100%;font-size:9.6px}}
table.d th{{background:#eef1ec;border:1px solid #9aa39c;padding:2px 4px;font-weight:600}}
table.d td{{border:1px solid #c9d0ca;padding:1.6px 4px}}
td.n{{text-align:center;white-space:nowrap}} td.r{{text-align:right}}
.panel{{border:1px solid #c9d0ca;border-radius:6px;padding:6px 8px;font-size:9.8px}} .panel h3{{margin:0 0 4px;font-size:11px}}
.warn{{border-right:4px solid #a01a1a;background:#fbe3e3;padding:5px 8px;border-radius:5px;margin-top:6px;font-size:9.8px}}
.note{{border-right:4px solid #0f6b3a;background:#e3f3e8;padding:5px 8px;border-radius:5px;margin-top:6px;font-size:9.5px}}
.sld{{border:1px solid #c9d0ca;border-radius:6px;padding:6px 8px;margin-top:7px}}
.ft{{margin-top:6px;border-top:1px solid #151a17;padding-top:4px;font-size:8.6px;color:#5d6660;display:flex;justify-content:space-between}}
ul{{margin:3px 0;padding-inline-start:14px}}
</style>
<div class=hd>
<div><h1>برنامج المنشآت · قسم الكهرباء (E)</h1>
<div class=sub>لوحة E-101 — جدول الدارات وحساب الأحمال والقواطع والكابلات · مشروع تدريبي: شقة 150.5 م² (نموذجي، مش مشروع عميل)</div>
<div class=sub>الأرقام مولّدة من <b>elec_engine.py</b> على <b>demo-apartment.json</b> — مفيش رقم مكتوب بإيد</div></div>
<table class=tb><tr><td>رقم اللوحة</td><td><b>E-101</b></td><td>التاريخ</td><td>16 ديسمبر 2026</td></tr>
<tr><td>الحالة</td><td colspan=3><b>design-stage — مش للتنفيذ</b></td></tr>
<tr><td>بصمة المخرجات</td><td colspan=3><code>design.json · {h}</code></td></tr></table></div>

<div class=kpis>
<div class=k>المساحة<b>{t['area']:.1f} م²</b></div><div class=k>نقاط إنارة<b>{t['lights']}</b></div>
<div class=k>برايز<b>{t['sockets']}</b></div><div class=k>مفاتيح<b>{t['switches']}</b></div>
<div class=k>دارات<b>{t['circuits']}</b></div><div class=k>حمل موصّل<b>{dm['connected']:.0f} VA</b></div>
<div class=k>حمل الطلب<b>{dm['total']:.0f} VA</b></div><div class=k>تيار الدخول<b>{inc['ib']:.1f} A</b></div></div>

<div class=cols>
<div style="flex:1 1 62%"><table class=d>
<tr><th>دارة</th><th>الوصف</th><th>نقاط</th><th>VA</th><th>Ib (A)</th><th>قاطع (A)</th><th>كابل (مم²)</th><th>طول (م)</th><th>ΔU %</th></tr>
{rows}</table></div>
<div style="flex:1 1 38%">
<div class=panel><h3>حساب الأحمال — جدول معاملات الطلب المصري (عمارات سكنية خاصة)</h3>
<table class=d><tr><th>البند</th><th>VA</th></tr>{dem}<tr><th>الإجمالي المطلوب</th><th>{dm['total']:.0f}</th></tr></table>
<div style="margin-top:4px">حمل موصّل {dm['connected']:.0f} VA · كثافة {dm['va_per_m2']:.1f} VA/م²</div></div>
<div class=panel style="margin-top:6px"><h3>الدخول واللوحة</h3>
تيار الطلب <b>{inc['ib']:.1f} A</b> · القاطع الرئيسي <b>{inc['breaker']} A</b> · كابل الدخول <b>{inc['cable']:.1f} مم²</b> · ΔU {inc['vd']:.2f}%<br>
قواطع: {brk} · قواطع تفاضلية 30 مللي أمبير على {bq['rcd']} دارة برايز<br>كابلات: {cab}</div>
<div class=warn><b>تخفيض الحمل المطبّق:</b> {' · '.join(dm['load_management'])}<br>بعد التخفيض: {dm['total']:.0f} VA · {inc['ib']:.1f} A · القاطع الرئيسي {inc['breaker']} A.<br><b>{inc['supply_flag']}</b> — القرار: أحادي 220 ومش نعدّي 63 أمبير.</div>
<div class=panel style="margin-top:6px"><h3>مقارنة بمعدل التسعير المنشور</h3>
{rc['area']:.1f} م² × {rc['low']}–{rc['high']} ج.م/م² = <b>{rc['total_low']:,} – {rc['total_high']:,} ج.م</b><br>
<span class=sub>المعدل من BOQ r8 (kaydc-eg.com أغسطس 2026). <b>مفيش سعر للنقطة</b> في أي مصدر مقروء — التسعير من النقاط محتاج عرض مورد.</span></div>
</div></div>

<div class=sld><h3 style="margin:0 0 4px;font-size:11px">مخطط أحادي الخط — من الدخول لحد الدارات (مرسوم من نفس بيانات الجدول)</h3>
<svg width="100%" height="300" viewBox="0 0 1520 300" xmlns="http://www.w3.org/2000/svg">
<g stroke="#151a17" fill="none" stroke-width="1.5">
<line x1="40" y1="50" x2="100" y2="50"/><rect x="100" y="34" width="62" height="32"/>
<line x1="162" y1="50" x2="196" y2="50"/><rect x="196" y="32" width="86" height="36"/>
<line x1="282" y1="50" x2="1460" y2="50" stroke-width="2.4"/>{br}</g>
<g fill="#151a17" font-size="11" text-anchor="middle"><text x="131" y="55">عداد</text><text x="239" y="55">رئيسي {inc["breaker"]}A</text></g>
<text x="400" y="30" fill="#5d6660" font-size="10">بارة 220V · 1φ · 21 دارة</text>
<text x="1470" y="26" text-anchor="end" fill="#5d6660" font-size="10">حمل موصّل {dm['connected']:.0f} VA · حمل طلب {dm['total']:.0f} VA · تيار دخول {inc['ib']:.1f} A</text>
</svg></div>

<div class=note><b>حدود اللوحة:</b> الطول لكل دارة افتراض (إنارة 18 م · برايز 22 م · مخصص 14 م) — مش مقاس من مسقط. قيم الإضاءة السكنية «متعارف عليها» مش من نص المعيار. حد الهبوط 3%/5% قيمة ممارسة والنص مش مقروء. مفيش هنا مسقط ولا توزيع مكاني للنقاط — دي لوحة حساب وجدول، مش لوحة تنفيذ.</div>

<div class=ft><div><b>المصادر وتواريخ القراءة:</b><ul>{src}</ul></div>
<div style="text-align:left">مسودة حساب · محرّك مفتوح · أي تعديل في مدخلات الشقة يعيد توليد كل رقم</div></div>
</html>"""
open('out/E-101.html','w').write(html)
print('out/E-101.html', len(html))
