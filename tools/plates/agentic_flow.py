from PIL import Image, ImageDraw, ImageFont
import glob, os
W,H=1200,675
CREAM=(247,243,232); MAROON=(74,30,26); GOLD=(201,162,39); TEAL=(15,61,62); INK=(45,38,32); GREY=(150,140,125)
def ar(size):
    c=sorted(glob.glob('/usr/share/fonts/truetype/noto/NotoSansArabic-*.ttf'))
    p=[x for x in c if 'Bold' in x and 'Condensed' not in x] or c
    return ImageFont.truetype(p[0], size)
LAT='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def lat(s): return ImageFont.truetype(LAT,s)
def rtl(d,xy,t,f,fill,anchor='ra'): d.text(xy,t,font=f,fill=fill,anchor=anchor,direction='rtl',language='ar')

def frame(step):
    im=Image.new('RGB',(W,H),CREAM); d=ImageDraw.Draw(im)
    d.rectangle([0,0,W,10],fill=GOLD)
    rtl(d,(W-70,42),'الأداة الوكيلية: أربع خطوات تنفّذها بنفسها',ar(50),MAROON)
    rtl(d,(W-70,116),'بدل أن ينتظر المهاجم كل خطوة، تنفّذ الأداة السلسلة كاملة وتنتقل إلى الهدف التالي',ar(24),INK)
    d.rectangle([W-70-int((W-140)*min(1,step/3.0)),162,W-70,168],fill=GOLD)
    steps=['تفحص','تختار هدفًا','تجرّب مدخلًا','تنتقل للتالي']
    bw,bh,gap=250,150,26
    total=4*bw+3*gap; x0=(W-total)//2; y=250
    for i,s in enumerate(steps):
        x=x0+(3-i)*(bw+gap)
        done = i < step
        fill=(255,255,255) if not done else (252,246,229)
        outline=GOLD if done else (228,216,192)
        d.rounded_rectangle([x,y,x+bw,y+bh],radius=16,fill=fill,outline=outline,width=3 if done else 2)
        rtl(d,(x+bw/2,y+bh/2),s,ar(30),MAROON if done else GREY,anchor='mm')
        d.text((x+bw/2, y+bh+16), str(i+1), font=lat(22), fill=GREY, anchor='ma')
        if i>0:
            ax=x-4; ay=y+bh//2
            d.line([ax-gap+8,ay,ax,ay],fill=GOLD if done else (210,198,176),width=3)
    rtl(d,(W-70,470),'السرعة هي الفرق: ما كان يحتاج فريقًا صار يحتاج أداة',ar(28),TEAL)
    rtl(d,(W-70,515),'«أطر هجوم وكيلية» بحسب تنبيه وكالة الأمن السيبراني الأمريكية',ar(24),INK)
    d.rectangle([0,H-58,W,H],fill=TEAL)
    rtl(d,(W-120,H-29),'عالم واحد',ar(25),CREAM,anchor='mm')
    d.text((W-330,H-36),'ONE WORLD',font=lat(20),fill=(214,226,224))
    d.text((28,H-40),'CISA 2026',font=lat(22),fill=(214,226,224))
    return im
fr=[frame(i) for i in (1,2,3,4,4)]
fr[0].save('/tmp/owe/agentic-attack-flow.webp',save_all=True,append_images=fr[1:],duration=[600,600,600,1800,600],loop=0,quality=88,method=4)
fr[3].save('/tmp/owe/agentic-attack-flow-still.webp',quality=90,method=4)
fr[3].convert('RGB').save('/tmp/plate2_preview.png')
print('ok',os.path.getsize('/tmp/owe/agentic-attack-flow.webp'))
