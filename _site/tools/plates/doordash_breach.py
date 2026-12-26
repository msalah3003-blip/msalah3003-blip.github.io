from PIL import Image, ImageDraw, ImageFont
import glob, os
W,H=1200,675
CREAM=(247,243,232); MAROON=(74,30,26); GOLD=(201,162,39); TEAL=(15,61,62); INK=(45,38,32); GREY=(150,140,125); WHITE=(255,255,255)
def ar(size):
    c=sorted(glob.glob('/usr/share/fonts/truetype/noto/NotoSansArabic-*.ttf'))
    p=[x for x in c if 'Bold' in x and 'Condensed' not in x] or c
    return ImageFont.truetype(p[0], size)
LAT='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def lat(s): return ImageFont.truetype(LAT,s)
def rtl(d,xy,t,f,fill,anchor='ra'): d.text(xy,t,font=f,fill=fill,anchor=anchor,direction='rtl',language='ar')

out_items=['الاسم','البريد الإلكتروني','رقم الهاتف','عنوان التوصيل ومكان التسليم']
kept_items=['كلمات المرور','بيانات البطاقات','الحساب البنكي الكامل','أرقام الهوية ورخصة القيادة']

def frame(step):
    im=Image.new('RGB',(W,H),CREAM); d=ImageDraw.Draw(im)
    d.rectangle([0,0,W,10],fill=GOLD)
    rtl(d,(W-70,44),'ما خرج من بيانات المستخدمين وما بقي',ar(46),MAROON)
    rtl(d,(W-70,108),'هجوم بأدوات ذكاء اصطناعي مؤتمتة، من أواخر أكتوبر إلى أواخر نوفمبر',ar(24),INK)
    x0,x1,y=140,1060,205
    d.line([x0,y,x1,y],fill=(226,214,190),width=8)
    prog=min(1.0, step/3.0)
    if prog>0:
        d.line([x1-(x1-x0)*prog,y,x1,y],fill=GOLD,width=8)
        cx=x1-(x1-x0)*prog
        d.ellipse([cx-9,y-9,cx+9,y+9],fill=MAROON if prog<1 else GOLD)
    rtl(d,(x1,y-44),'أواخر أكتوبر',ar(22),INK,anchor='ra')
    rtl(d,(x0,y+26),'أواخر نوفمبر',ar(22),INK,anchor='la')
    by,bh=282,268
    bw=(W-140-40)//2
    rx=W-70-bw
    lx=70
    for (bx,head,items,col) in [(rx,'خرج',out_items,MAROON),(lx,'لم يخرج',kept_items,TEAL)]:
        show = 1 if step>=1 else 0
        d.rounded_rectangle([bx,by,bx+bw,by+bh],radius=18,fill=WHITE,outline=GOLD if show else (228,216,192),width=3)
        d.rectangle([bx,by,bx+bw,by+8],fill=col)
        rtl(d,(bx+bw-26,by+30),head,ar(34),col)
        for i,it in enumerate(items):
            shown = step>=2 or (step>=1 and i<2)
            yy=by+92+i*38
            d.rectangle([bx+bw-26,yy+11,bx+bw-16,yy+21],fill=GOLD if shown else (228,216,192))
            rtl(d,(bx+bw-34,yy),it,ar(23),INK if shown else (215,206,190))
    rtl(d,(W-70,566),'الشركة لم تعلن عدد المتأثرين ولا طبيعة الثغرة',ar(26),MAROON)
    d.rectangle([0,H-58,W,H],fill=TEAL)
    rtl(d,(W-120,H-29),'عالم واحد',ar(25),CREAM,anchor='mm')
    d.text((W-330,H-36),'ONE WORLD',font=lat(20),fill=(214,226,224))
    d.text((28,H-40),'DoorDash / BleepingComputer, Dec 2026',font=lat(17),fill=(214,226,224))
    return im
fr=[frame(i) for i in (1,2,2,3,3)]
fr[0].save('/tmp/owe/doordash-breach-plate.webp',save_all=True,append_images=fr[1:],duration=[700,700,1400,1800,700],loop=0,quality=88,method=4)
fr[3].save('/tmp/owe/doordash-breach-plate-still.webp',quality=90,method=4)
fr[3].convert('RGB').save('/tmp/plate3_preview.png')
print('ok',os.path.getsize('/tmp/owe/doordash-breach-plate.webp'))
