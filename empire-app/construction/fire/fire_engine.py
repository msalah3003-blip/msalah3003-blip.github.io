import json, math, hashlib, datetime
import os as _os
_EPOCH = int(_os.environ.get('SOURCE_DATE_EPOCH') or 1797427500)
_STAMP = datetime.datetime.fromtimestamp(_EPOCH, datetime.timezone.utc).astimezone().isoformat(timespec='seconds')
F=json.load(open('fire.json'))
E=json.load(open('../electrical/out/design.json'))
P=json.load(open('../electrical/demo-apartment.json'))
sp={s['id']:s for s in E['spaces']}
rect={s['id']:s['rect'] for s in P['spaces']}
R_SMOKE=7.50; R_HEAT=5.3          # EG305-3 3-1-5-9(a) / BS5839-1 21.2.1
S_SMOKE=9.00; S_HEAT=R_HEAT*math.sqrt(2)   # 9.0 مصري / 7.5 BS
SKIP={'balcony','terrace','wc','bathroom'}
HEAT={'kitchen'}
det=[]; rows=[]
def place(rid, x0,y0,x1,y1, s, kind):
    w=x1-x0; h=y1-y0
    nx=max(1,math.ceil(w/s-1e-9)); ny=max(1,math.ceil(h/s-1e-9))
    out=[]
    for a in range(nx):
        for b in range(ny):
            cx=x0+(a+0.5)*w/nx; cy=y0+(b+0.5)*h/ny
            out.append((round(cx,2),round(cy,2)))
    return out, nx*ny
for sid,r in rect.items():
    s=sp[sid]; x0,y0,x1,y1=r; w=round(x1-x0,2); h=round(y1-y0,2); area=round(w*h,2)
    t=s['type']
    if t in SKIP:
        rows.append(dict(space=sid,name=s['name'],dims=f"{w:.2f}×{h:.2f}",area=area,kind='—',n=0,
                         why=('فراغ مفتوح خارج نطاق الكشف' if t in('balcony','terrace') else 'مستثنى — BS 5839-1 §7.9(a) خطر منخفض')))
        continue
    kind='heat' if t in HEAT else 'smoke'
    s_=S_HEAT if kind=='heat' else S_SMOKE
    pts,n=place(sid,x0,y0,x1,y1,s_,kind)
    for i,(cx,cy) in enumerate(pts,1):
        det.append(dict(id=f"{'H' if kind=='heat' else 'S'}{len([d for d in det if d['kind']==kind])+1}",space=sid,kind=kind,x=cx,y=cy))
    rows.append(dict(space=sid,name=s['name'],dims=f"{w:.2f}×{h:.2f}",area=area,kind=kind,n=n,why=f"تباعد {s_:.1f} م · نصف قطر {R_HEAT if kind=='heat' else R_SMOKE} م"))
smoke=[d for d in det if d['kind']=='smoke']; heat=[d for d in det if d['kind']=='heat']
# --- coverage check: every room corner within radius of its detectors
cov=[]
for sid,r in rect.items():
    if sp[sid]['type'] in SKIP: continue
    x0,y0,x1,y1=r; R=R_HEAT if sp[sid]['type'] in HEAT else R_SMOKE
    worst=0; worstp=None
    for cx,cy in [(x0,y0),(x1,y0),(x0,y1),(x1,y1),((x0+x1)/2,(y0+y1)/2)]:
        dmin=min(math.dist((cx,cy),(d['x'],d['y'])) for d in det if d['space']==sid)
        if dmin>worst: worst,worstp=dmin,(round(cx,2),round(cy,2))
    cov.append(dict(space=sid,radius=R,worst=round(worst,2),ok=worst<=R+1e-6))
# --- MCP + panel at entrance
ex0,ey0,ex1,ey1=rect['ENT']
MCP=dict(id='MCP1',space='ENT',x=round(ex0+0.35,2),y=round(ey0+0.35,2),h=1.30)
PANEL=dict(id='FACP',space='ENT',x=round(ex0+0.20,2),y=round(ey1-0.35,2))
# --- sounders: one combined unit per detector
LEVEL1=85.0; REF=3.0; DOOR=20.0
snd=[]
for d in det:
    x0,y0,x1,y1=rect[d['space']]
    corners=[(x0,y0),(x1,y0),(x0,y1),(x1,y1)]
    far=max(math.dist((d['x'],d['y']),c) for c in corners)
    lvl=LEVEL1-20*math.log10(max(far,REF)/REF)
    snd.append(dict(id='SND'+d['id'],space=d['space'],level_at_far=round(lvl,1),
                    need=75.0 if sp[d['space']]['type']=='bedroom' else 65.0))
for s in snd: s['ok']=s['level_at_far']>=s['need']
# --- battery (BS 5839-1 24.3.5 + Annex E)
I1=0.040+len(det)*0.00015
I2=0.150+len(det)*0.025
T1,T2=24.0,0.5
D=1.0; C=1.25*(T1*I1+D*I2*T2)
if C/20.0 < I2: D=1.75; C=1.25*(T1*I1+D*I2*T2)
sizes=[1.2,2.2,3.2,4.5,7.0,9.0,12.0,17.0,24.0]
Csel=next((x for x in sizes if x>=C), sizes[-1])
# --- cables: panel to each device, manhattan path *1.15
def cab(d): return round(math.dist((PANEL['x'],PANEL['y']),(d['x'],d['y']))*1.15,1)
loop=[cab(d) for d in det]
mcp_travel=round(max(math.dist(c,(MCP['x'],MCP['y']))*1.15 for sid,r in rect.items() for c in [(r[0],r[1]),(r[2],r[1]),(r[0],r[3]),(r[2],r[3])]),1)
area_per=round(sum(sp[sid]['area'] for sid in rect if sp[sid]['type'] not in SKIP)/len(det),2)
cable=dict(detection_loop_m=round(sum(loop),1),sounders_m=round(sum(loop),1),
           mcp_m=cab(MCP), spec_det="2×1.5 مم² مقاوم للحريق (FP200 أو ما يعادله)",
           spec_snd="2×2.5 مم² مقاوم للحريق")
# --- extinguishers (NFPA 10 22.9 m)
cx0,cy0,cx1,cy1=rect['COR']; entc=((ex0+ex1)/2,(ey0+ey1)/2)
end1=(cx0+0.5,cy0+0.6); end2=(cx1-0.5,cy0+0.6)
fe1x,fe1y = end1 if math.dist(end1,entc)<=math.dist(end2,entc) else end2
EXT=[dict(id='FE-1',space='COR',x=round(fe1x,2),y=round(fe1y,2),type_ar='بودرة ABC 6 كجم',cls='A/B/C'),
     dict(id='FE-2',space='KIT',x=round((rect['KIT'][0]+rect['KIT'][2])/2,2),y=round(rect['KIT'][1]+0.6,2),type_ar='ثاني أكسيد كربون 2 كجم',cls='B/C')]
ext_rows=[]
for sid,r in rect.items():
    if sp[sid]['type'] in ('balcony','terrace'): continue
    x0,y0,x1,y1=r
    worst=0
    for c in [(x0,y0),(x1,y0),(x0,y1),(x1,y1)]:
        dmin=min(math.dist(c,(e['x'],e['y']))*1.15 for e in EXT)
        worst=max(worst,dmin)
    ext_rows.append(dict(space=sid,name=sp[sid]['name'],travel=round(worst,1),ok=worst<=22.9))
travel_max=max(r['travel'] for r in ext_rows)
out=dict(schema="empire.fire.design/1",project=F['project'],title_ar=F['title_ar'],
         computed_at=_STAMP,
         engine_sha=hashlib.sha256(open('fire_engine.py','rb').read()).hexdigest()[:12],
         spec_sha=hashlib.sha256(open('fire.json','rb').read()).hexdigest()[:12],
         totals=dict(spaces=len(rect),area=round(sum(r[2]-r[0] for r in []) or E['totals']['area'],2),
                     detectors=len(det),smoke=len(smoke),heat=len(heat),
                     mcp=1,sounders=len(snd),zones=1,
                     battery_Ah=Csel,battery_min_Ah=round(C,2),mcp_travel=mcp_travel,area_per_detector=area_per,
                     extinguishers=len(EXT),travel_max=travel_max,
                     cable_detection=cable['detection_loop_m'],cable_sounders=cable['sounders_m']),
         detectors=det,rooms=rows,coverage=cov,mcp=MCP,panel=PANEL,sounders=snd,
         battery=dict(I1=round(I1,4),I2=round(I2,3),T1=T1,T2=T2,D=D,Cmin=round(C,3),Csel=Csel,
                      check=f"Cmin/20 = {C/20:.3f} A {'<' if C/20<I2 else '>='} I2 = {I2:.3f} A → D = {D}"),
         cable=cable,extinguishers=EXT,extinguisher_travel=ext_rows,
         sources=F['sources'],rules=F['rules'],practice=F['practice'])
json.dump(out,open('out/fire_design.json','w'),ensure_ascii=False,indent=1)
t=out['totals']
print("detectors",t['detectors'],"smoke",t['smoke'],"heat",t['heat'],"sounders",t['sounders'])
print("battery Cmin",out['battery']['Cmin'],"->",t['battery_Ah'],"Ah |",out['battery']['check'])
print("travel max",t['travel_max'],"m | ext",t['extinguishers'])
print("cable det",t['cable_detection'],"m snd",t['cable_sounders'],"m mcp",cable['mcp_m'])
print("coverage all ok:",all(c['ok'] for c in cov),"worst:",max(c['worst'] for c in cov))
print("sounders all ok:",all(s['ok'] for s in snd),"min level",min(s['level_at_far'] for s in snd))
print("rooms table:")
for r in rows: print("  ",r['space'],r['kind'],r['n'],r['why'])
