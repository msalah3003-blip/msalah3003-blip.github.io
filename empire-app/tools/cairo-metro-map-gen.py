# -*- coding: utf-8 -*-
"""خريطة مترو القاهرة — رسم تخطيطي من إنتاجنا (مفيش ترخيص خارجي).
القواعد المبرمجة:
  1) كل تحويل لازم يقع على خطين بالظبط (assert).
  2) أي تقاطع بين خطين لازم يكون تحويل معلن — مفيش تقاطع عابر (assert).
  3) كل رأس في أي مسار لازم يكون محطة معلنة أو نهاية خط — مفيش رأس زيادة (assert).
"""
W,H=1080,1920
RED,BLUE,GREEN="#C8102E","#0057B8","#00843D"
BG,GOLD,MUT,DIM="#0E1526","#D4A017","#93A4C0","#7C8BA6"

# ---- المسارات: كل رأس محطة معلنة أو نهاية خط ----
LINES={
 "L1":[(950,320),(540,520),(430,700),(540,880),(430,1150)],   # المرج الجديدة … حلوان
 "L2":[(540,270),(540,880),(360,1000),(360,1110)],            # شبرا الخيمة … المنيب
 "L3":[(950,455),(540,700),(430,700),(360,1000)],             # عدلي منصور … جامعة القاهرة
}
INTER={  # الاسم: (نقطة, الخطين)
 "الشهداء":((540,520),("L1","L2")),
 "السادات":((540,880),("L1","L2")),
 "جمال عبدالناصر":((430,700),("L1","L3")),
 "العتبة":((540,700),("L2","L3")),
 "جامعة القاهرة":((360,1000),("L2","L3")),
}
TERMINI={"المرج الجديدة":(950,320),"حلوان":(430,1150),"شبرا الخيمة":(540,270),
         "المنيب":(360,1110),"عدلي منصور":(950,455)}

def seg_dist(p,a,b):
    (px,py),(ax,ay),(bx,by)=p,a,b
    dx,dy=bx-ax,by-ay
    L2=dx*dx+dy*dy
    t=0 if L2==0 else max(0,min(1,((px-ax)*dx+(py-ay)*dy)/L2))
    cx,cy=ax+t*dx,ay+t*dy
    return ((px-cx)**2+(py-cy)**2)**0.5

def on_line(p,pts,tol=0.5):
    return any(seg_dist(p,pts[i],pts[i+1])<=tol for i in range(len(pts)-1))

def proper_cross(p1,p2,p3,p4):
    """نقطة تقاطع داخلية بين الضلعين (مش عند رأس مشترك)."""
    def cr(o,a,b): return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    d1,d2=cr(p3,p4,p1),cr(p3,p4,p2); d3,d4=cr(p1,p2,p3),cr(p1,p2,p4)
    if d1==0 or d2==0 or d3==0 or d4==0: return None
    if ((d1>0)==(d2>0)) or ((d3>0)==(d4>0)): return None
    t=d1/(d1-d2)
    return (p1[0]+t*(p2[0]-p1[0]), p1[1]+t*(p2[1]-p1[1]))

declared=[pt for pt,_ in INTER.values()]
# ---- تحقّق 1: كل تحويل على خطين بالظبط ----
for name,(pt,lns) in INTER.items():
    hits=[k for k,pts in LINES.items() if on_line(pt,pts)]
    assert sorted(hits)==sorted(lns), f"تحويل {name} على {hits} مش {list(lns)}"
    assert len(hits)==2, f"تحويل {name} على {len(hits)} خط"
# ---- تحقّق 2: مفيش تقاطع عابر ----
for a in LINES:
    for b in LINES:
        if a>=b: continue
        for i in range(len(LINES[a])-1):
            for j in range(len(LINES[b])-1):
                x=proper_cross(LINES[a][i],LINES[a][i+1],LINES[b][j],LINES[b][j+1])
                if x is None: continue
                if not any(abs(x[0]-q[0])<=1 and abs(x[1]-q[1])<=1 for q in declared):
                    assert False, f"تقاطع غير معلن بين {a} و{b} عند {x[0]:.0f},{x[1]:.0f}"
# ---- تحقّق 3: كل رأس محطة أو نهاية ----
named=set(TERMINI.values())|{pt for pt,_ in INTER.values()}
for k,pts in LINES.items():
    for v in pts:
        assert v in named, f"رأس غير مسمى في {k}: {v}"

def t(x,y,s,size=26,fill="#fff",anchor="middle",weight="700"):
    return ('<text x="%d" y="%d" font-size="%d" fill="%s" text-anchor="%s" font-weight="%s" '
            'font-family="DejaVu Sans">%s</text>')%(x,y,size,fill,anchor,weight,s)

p=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
   f'<rect width="{W}" height="{H}" fill="{BG}"/>',
   t(540,96,"خريطة مترو القاهرة",52,GOLD),
   t(540,150,"3 خطوط · 89 محطة · 5 تحويلات",28,MUT,weight="400"),
   '<rect x="330" y="182" width="30" height="11" rx="5" fill="%s"/>'%RED, t(372,194,"الأول",25,RED,anchor="start",weight="400"),
   '<rect x="490" y="182" width="30" height="11" rx="5" fill="%s"/>'%BLUE, t(532,194,"التاني",25,BLUE,anchor="start",weight="400"),
   '<rect x="668" y="182" width="30" height="11" rx="5" fill="%s"/>'%GREEN, t(710,194,"التالت",25,GREEN,anchor="start",weight="400")]
COLS={"L1":RED,"L2":BLUE,"L3":GREEN}
for k,pts in LINES.items():
    s=" ".join(f"{x},{y}" for x,y in pts)
    p.append(f'<polyline points="{s}" fill="none" stroke="{COLS[k]}" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>')
for k,pts in LINES.items():   # تدوير الزوايا مهما كان الرندر
    for vx,vy in pts[1:-1]:
        p.append(f'<circle cx="{vx}" cy="{vy}" r="6.5" fill="{COLS[k]}"/>')
for name,(x,y) in TERMINI.items():
    p.append(f'<circle cx="{x}" cy="{y}" r="9" fill="#fff" stroke="{BG}" stroke-width="3"/>')

LBL={"الشهداء":("UL",470,466),"السادات":("R",615,872),"العتبة":("R",615,745),
     "جمال عبدالناصر":("UL",365,650),"جامعة القاهرة":("DR2",330,1032)}
for name,(pt,lns) in INTER.items():
    x,y=pt; side,lx,ly=LBL[name]
    p.append(f'<rect x="{x-17}" y="{y-17}" width="34" height="34" rx="7" fill="{GOLD}" stroke="#fff" stroke-width="3"/>')
    p.append(f'<rect x="{x-11}" y="{y-5}" width="9" height="10" fill="{COLS[lns[0]]}"/>')
    p.append(f'<rect x="{x+2}" y="{y-5}" width="9" height="10" fill="{COLS[lns[1]]}"/>')
    pair={"L1":"الأول","L2":"التاني","L3":"التالت"}
    txt=f"{pair[lns[0]]} × {pair[lns[1]]}"
    if side=="UL":
        p.append(f'<line x1="{x-14}" y1="{y-14}" x2="{lx+8}" y2="{ly+10}" stroke="#5A6B88" stroke-width="2"/>')
        p.append(t(lx,ly,name,27,"#fff","end")); p.append(t(lx,ly+30,txt,20,GOLD,"end",weight="400"))
    elif side=="R":
        p.append(f'<line x1="{x+17}" y1="{y}" x2="{lx-8}" y2="{ly+8}" stroke="#5A6B88" stroke-width="2"/>')
        p.append(t(lx,ly,name,27,"#fff","start")); p.append(t(lx,ly+30,txt,20,GOLD,"start",weight="400"))
    elif side=="L":
        p.append(f'<line x1="{x-17}" y1="{y+8}" x2="{lx+8}" y2="{ly+8}" stroke="#5A6B88" stroke-width="2"/>')
        p.append(t(lx,ly,name,27,"#fff","end")); p.append(t(lx,ly+30,txt,20,GOLD,"end",weight="400"))
    elif side=="DR2":
        p.append(f'<line x1="{x-16}" y1="{y+16}" x2="{lx+10}" y2="{ly-16}" stroke="#5A6B88" stroke-width="2"/>')
        p.append(t(lx,ly,name,27,"#fff","end")); p.append(t(lx,ly+30,txt,20,GOLD,"end",weight="400"))
    elif side=="DR":
        p.append(f'<line x1="{x+14}" y1="{y+14}" x2="{lx-8}" y2="{ly-10}" stroke="#5A6B88" stroke-width="2"/>')
        p.append(t(lx,ly,name,27,"#fff","start")); p.append(t(lx,ly+30,txt,20,GOLD,"start",weight="400"))

TL={"المرج الجديدة":(930,296,"end"),"حلوان":(455,1140,"start"),"شبرا الخيمة":(540,246,"middle"),
    "المنيب":(330,1148,"end"),"عدلي منصور":(930,432,"end")}
for name,(x,y,a) in TL.items():
    p.append(t(x,y,name,26,MUT,anchor=a,weight="400"))

p+=[t(140,1196,"الخط الأول · 35 محطة · 44 كم",23,RED,anchor="start",weight="400"),
    t(150,340,"الخط التاني · 20 محطة · 21.6 كم",23,BLUE,anchor="start",weight="400"),
    t(600,1040,"الخط التالت · 34 محطة · 41.2 كم",23,GREEN,anchor="start",weight="400"),
    f'<rect x="80" y="1220" width="920" height="450" rx="20" fill="#131C30"/>',
    t(960,1272,"التحويلات الخمسة",30,GOLD,anchor="end")]
rows=[("الشهداء","الأول × التاني","L1","L2"),("السادات","الأول × التاني","L1","L2"),
      ("جمال عبدالناصر","الأول × التالت","L1","L3"),("العتبة","التاني × التالت","L2","L3"),
      ("جامعة القاهرة","التاني × التالت","L2","L3")]
y=1330
for name,pair,a,b in rows:
    p.append(f'<rect x="930" y="{y-20}" width="18" height="18" rx="3" fill="{COLS[a]}"/>')
    p.append(f'<rect x="902" y="{y-20}" width="18" height="18" rx="3" fill="{COLS[b]}"/>')
    p.append(f'<text x="870" y="{y}" text-anchor="end" font-family="DejaVu Sans">'
             f'<tspan font-size="27" font-weight="700" fill="#fff">{name}</tspan>'
             f'<tspan font-size="22" font-weight="400" fill="{GOLD}" dx="16">{pair}</tspan></text>')
    y+=74
p+=[t(540,1735,"الرسم تخطيطي — المحطات الرئيسية والتحويلات بس",24,MUT,weight="400"),
    t(540,1782,"الأطوال وعدد المحطات: cairometro.org · التحويلات: بيان وزارة النقل 11 مايو 2024",19,DIM,weight="400"),
    t(540,1850,"خريطة من إنتاجنا — مفيش عليها ترخيص خارجي",19,DIM,weight="400"),
    '</svg>']
open('/downloads/cairo-metro-schematic.svg','w',encoding='utf-8').write("\n".join(p))
print("PASS: 5 تحويلات على خطين · 0 تقاطع عابر · 0 رأس زيادة")
