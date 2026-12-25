from PIL import Image, ImageDraw, ImageFont
BLACK="/usr/share/fonts/truetype/noto/NotoSansArabic-Black.ttf"
BOLD="/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf"
W,H=1280,720
SAFE=420
def font(p,s): return ImageFont.truetype(p,s,layout_engine=ImageFont.Layout.RAQM)
def vgrad(w,h,c1,c2):
    im=Image.new("RGB",(1,h))
    for y in range(h):
        t=y/(h-1); im.putpixel((0,y),tuple(int(c1[i]+(c2[i]-c1[i])*t) for i in range(3)))
    return im.resize((w,h))
def fit(d,text,fp,size,limit=SAFE):
    while size>34:
        f=font(fp,size)
        if d.textlength(text,font=f)<=limit: return f
        size-=4
    return font(fp,size)
def build(name,lines,c1,c2,icon=None):
    img=vgrad(W,H,c1,c2); d=ImageDraw.Draw(img,"RGBA")
    for x in range(0,W,80): d.line([x,0,x,H],fill=(255,255,255,8),width=1)
    if icon: icon(d)
    ys=[130,300,470][:len(lines)] if len(lines)<=3 else [110,245,380,515]
    for (txt,col,size),y in zip(lines,ys):
        f=fit(d,txt,BLACK,size)
        d.text((640,y),txt,font=f,fill=col,anchor="ms")
    d.text((56,650),"شروحات ببساطة",font=font(BOLD,34),fill=(96,214,214,190))
    img.save(f"/tmp/v2/{name}.png")
    # crop preview exactly as the Shorts shelf shows it
    cw=int(H*2/3); x0=(W-cw)//2
    img.crop((x0,0,x0+cw,H)).resize((213,320)).save(f"/tmp/v2/{name}_crop.png")
    return img
import os; os.makedirs("/tmp/v2",exist_ok=True)
T=(96,214,214); Wt=(255,255,255); O=(226,120,60); P=(180,140,255)
def ic_box(d):
    d.rounded_rectangle([520,560,760,660],16,outline=(96,214,214,110),width=4)
    d.text((560,585),".pdf",font=font("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",42),fill=(255,255,255,200))
build("t_file",[("الملف",Wt,120),("مش بيفتح",T,120),("الحكاية في الصيغة",Wt,76)],(10,26,32),(14,44,52),ic_box)
build("t_heat",[("الحر",O,150),("بيبان أشد",Wt,110),("مع الرطوبة",T,110)],(26,16,10),(52,26,14))
build("t_wifi",[("واي فاي",T,130),("أوضة تانية",Wt,110),("إشارة أضعف",Wt,110)],(8,20,40),(12,34,60))
build("t_canva",[("اقفل",Wt,120),("الذكاء",Wt,110),("الاصطناعي",P,100),("في كانفا",P,100)],(18,12,34),(40,24,64))
build("t_date",[("التاريخ",Wt,130),("على العلبة",T,110),("مش الانتهاء",Wt,104)],(12,26,20),(18,46,34))
build("t_therm",[("الترمومتر",T,120),("بيقول رقم",Wt,110),("وجسمك تاني",Wt,104)],(26,16,10),(52,26,14))
sh=Image.new("RGB",(213*6,320),"white")
for k,n in enumerate(["t_file","t_heat","t_wifi","t_canva","t_date","t_therm"]):
    sh.paste(Image.open(f"/tmp/v2/{n}_crop.png"),(k*213,0))
sh.save("/tmp/v2/sheet_crop.png"); print("ok")
