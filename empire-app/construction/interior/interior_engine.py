import json, math, hashlib, datetime
import os as _os
_EPOCH = int(_os.environ.get('SOURCE_DATE_EPOCH') or 1797427500)
_STAMP = datetime.datetime.fromtimestamp(_EPOCH, datetime.timezone.utc).astimezone().isoformat(timespec='seconds')

# محرك الداخلي (I) — كل رقم بيتحسب من هندسة الشقة نفسها + بنود قانون البناء المقروءة
P = json.load(open('../electrical/demo-apartment.json'))
E = json.load(open('../electrical/out/design.json'))
sp = {s['id']: s for s in E['spaces']}

# م94: الحد الأدنى للمسطح والبعد لكل استخدام (لائحة قانون البناء 119/2008)
MIN = {
    'habitable': dict(area=7.5, dim=2.5, label='غرفة سكنية'),
    'kitchen':   dict(area=3.0, dim=1.5, label='مطبخ'),
    'bath':      dict(area=1.5, dim=1.2, label='حمام'),
    'wc':        dict(area=0.8, dim=0.8, label='دورة مياه'),
    'service':   dict(area=None, dim=None, label='مرفق (مفيش حد أدنى في م94)'),
    'other':     dict(area=None, dim=None, label='خارج نطاق م94 (بلكونة/تراس/مدخل/طرقة)'),
}
TYPE = {'LIV':'habitable','DIN':'habitable','MST':'habitable','BED2':'habitable','BED3':'habitable',
        'KIT':'kitchen','BTH1':'bath','BTH2':'bath','WC':'wc','LAU':'service','COR':'other','ENT':'other',
        'BAL':'other','TER':'other'}
NAME_AR = {s['id']: s['name'] for s in E['spaces']}

# م93: صافي الارتفاع — 2.70 للسكني، ويجوز 2.30 للمداخل والطرقات والحمامات
H = {'habitable':2.70,'kitchen':2.70,'service':2.30,'bath':2.30,'wc':2.30,'other':2.30}
H_NOTE = {'habitable':'م93 — 2.70 م صافي للفراغات السكنية','kitchen':'م93 — 2.70 م صافي (المطبخ فراغ سكني)',
          'service':'م93 — 2.30 م مسموح لغرف الغسيل وما في حكمها','bath':'م93 — 2.30 م مسموح للحمامات',
          'wc':'م93 — 2.30 م مسموح لدورات المياه','other':'م93 — 2.30 م مسموح للمداخل والطرقات'}

# التشطيبات — اختيار تصميمي (practice)، مش مقروء من كود
FIN = {
 'LIV': ('بورسلين 60×60 مطفي', 'دهان بلاستيك', 'جبس مستعار', 'بورسلين'),
 'DIN': ('بورسلين 60×60 مطفي', 'دهان بلاستيك', 'جبس مستعار', 'بورسلين'),
 'MST': ('بورسلين 60×60 مطفي', 'دهان بلاستيك', 'جبس مستعار', 'بورسلين'),
 'BED2':('بورسلين 60×60 مطفي', 'دهان بلاستيك', 'محارة ودهان', 'بورسلين'),
 'BED3':('بورسلين 60×60 مطفي', 'دهان بلاستيك', 'محارة ودهان', 'بورسلين'),
 'KIT': ('سيراميك 30×30 مقاوم', 'سيراميك حتى 2.10 م', 'جبس مقاوم للرطوبة', 'سيراميك'),
 'BTH1':('سيراميك 30×30 مقاوم للانزلاق', 'سيراميك حتى 2.10 م', 'جبس مقاوم للرطوبة', 'سيراميك'),
 'BTH2':('سيراميك 30×30 مقاوم للانزلاق', 'سيراميك حتى 2.10 م', 'جبس مقاوم للرطوبة', 'سيراميك'),
 'WC':  ('سيراميك 30×30 مقاوم للانزلاق', 'سيراميك حتى 2.10 م', 'جبس مقاوم للرطوبة', 'سيراميك'),
 'LAU': ('سيراميك 30×30', 'سيراميك حتى 2.10 م', 'محارة ودهان', 'سيراميك'),
 'COR': ('بورسلين 60×60 مطفي', 'دهان بلاستيك', 'جبس مستعار', 'بورسلين'),
 'ENT': ('بورسلين 60×60 مطفي', 'دهان بلاستيك', 'جبس مستعار', 'بورسلين'),
 'BAL': ('بلاط خارجي مقاوم للانزلاق', 'دهان مقاوم للرطوبة', 'محارة ودهان', 'بلاط خارجي'),
 'TER': ('بلاط خارجي مقاوم للانزلاق', 'دهان مقاوم للرطوبة', 'محارة ودهان', 'بلاط خارجي'),
}
TILE_H = 2.10   # ارتفاع تكسية الحوائط في الفراغات المبللة (practice)

spaces = []
viol = []
for sid, r in [(s['id'], s['rect']) for s in P['spaces']]:
    x0,y0,x1,y1 = r
    w, h = round(x1-x0,3), round(y1-y0,3)
    area = round(w*h, 2)
    t = TYPE[sid]; mn = MIN[t]
    dim = min(w, h)
    dim_ok = None if mn['dim'] is None else dim >= mn['dim'] - 1e-9
    area_ok = None if mn['area'] is None else area >= mn['area'] - 1e-9
    per = round(2*(w+h), 2)
    hh = H[t]
    fl, wa, ce, sk = FIN[sid]
    row = dict(id=sid, name=NAME_AR[sid], type=t, type_label=mn['label'], w=w, h=h, area=area,
               min_area=mn['area'], min_dim=mn['dim'], dim_ok=dim_ok, area_ok=area_ok,
               height=hh, height_note=H_NOTE[t], perimeter=per,
               floor_area=area, ceiling_area=area, wall_area=round(per*hh,2),
               skirting=per, floor=fl, wall=wa, ceil=ce)
    if t in ('bath','wc','kitchen','service'):
        row['tile_wall_area'] = round(per*min(TILE_H,hh),2)
        row['paint_wall_area'] = round(max(0, per*(hh-min(TILE_H,hh))),2)
    else:
        row['tile_wall_area'] = 0.0
        row['paint_wall_area'] = round(per*hh,2)
    spaces.append(row)
    if dim_ok is False or area_ok is False:
        why = []
        if area_ok is False: why.append(f"المساحة {area} م² أقل من {mn['area']} م²")
        if dim_ok is False: why.append(f"أقل بعد {dim} م أقل من {mn['dim']} م")
        viol.append(dict(id=sid, name=NAME_AR[sid], why=' · '.join(why), short=f"{dim} م / {mn['dim']} م" if dim_ok is False else f"{area} / {mn['area']} م²"))

tot = dict(
    spaces=len(spaces), area=round(sum(s['area'] for s in spaces),2),
    floor=round(sum(s['floor_area'] for s in spaces),2),
    ceiling=round(sum(s['ceiling_area'] for s in spaces),2),
    wall=round(sum(s['wall_area'] for s in spaces),2),
    tile_wall=round(sum(s['tile_wall_area'] for s in spaces),2),
    paint_wall=round(sum(s['paint_wall_area'] for s in spaces),2),
    skirting=round(sum(s['skirting'] for s in spaces),2),
    violations=len(viol),
)
WASTE_TILE, WASTE_PAINT, WASTE_GYPSUM = 0.10, 0.05, 0.07
q = [
 dict(item='بورسلين أرضيات (60×60)', net=round(sum(s['floor_area'] for s in spaces if s['floor'].startswith('بورسلين')),2), waste=WASTE_TILE),
 dict(item='سيراميك أرضيات (30×30)', net=round(sum(s['floor_area'] for s in spaces if s['floor'].startswith('سيراميك')),2), waste=WASTE_TILE),
 dict(item='بلاط خارجي مقاوم للانزلاق', net=round(sum(s['floor_area'] for s in spaces if s['floor'].startswith('بلاط')),2), waste=WASTE_TILE),
 dict(item='سيراميك حوائط حتى 2.10 م', net=tot['tile_wall'], waste=WASTE_TILE),
 dict(item='دهان حوائط (بلاستيك/مقاوم)', net=tot['paint_wall'], waste=WASTE_PAINT),
 dict(item='سقف جبس مستعار', net=round(sum(s['ceiling_area'] for s in spaces if 'جبس' in s['ceil']),2), waste=WASTE_GYPSUM),
 dict(item='محارة ودهان سقف', net=round(sum(s['ceiling_area'] for s in spaces if 'محارة' in s['ceil']),2), waste=WASTE_PAINT),
 dict(item='وزرة (طول)', net=tot['skirting'], waste=0.05),
]
for r in q:
    r['with_waste'] = round(r['net']*(1+r['waste']),2)

out = dict(schema='empire.interior.design/1', project='demo-apt-150',
           title_ar='قسم الداخلي (I) — مشروع تدريبي شقة 150.46 م²',
           computed_at=_STAMP,
           spec_sha=hashlib.sha256(open('interior.json','rb').read()).hexdigest()[:12],
           spaces=spaces, violations=viol, totals=tot, quantities=q, tile_h=TILE_H,
           waste=dict(tile=WASTE_TILE, paint=WASTE_PAINT, gypsum=WASTE_GYPSUM))
json.dump(out, open('out/interior_design.json','w'), ensure_ascii=False, indent=1)
print('spaces', tot['spaces'], 'area', tot['area'], 'wall', tot['wall'], 'violations', tot['violations'])
for v in viol: print('  VIOLATION', v['id'], v['name'], v['why'])
for r in q: print('  Q', r['item'], r['net'], '->', r['with_waste'])
