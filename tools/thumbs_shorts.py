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

# ---------------------------------------------------------------- نصّ آمن
# خط نوتو العربي بيرسم بعض الرموز مربع فاضي. الدالة دي بترصدهم قبل النشر.
SUGGEST = {
    "\u066a": "في المية", "%": "في المية", "\u066b": "فاصلة", "\u00b0": "درجة",
    "=": "يساوي", "+": "زائد", "&": "و", "#": "(ممنوع: هاشتاج)",
    "~": "شيله", "`": "شيله", "^": "شيله", "|": "شيله", "\\": "شيله",
}
# ترقيم عادي بيترسم صح مع العربي
SAFE_PUNCT = set(".,:;!?()[]{}-\u2014\u2013'\"\u00ab\u00bb/\n @_")

def _is_arabic(o):
    return (0x0600 <= o <= 0x06FF or 0x0750 <= o <= 0x077F
            or 0xFB50 <= o <= 0xFDFF or 0xFE70 <= o <= 0xFEFF)

def _is_digit(o):
    return 0x0660 <= o <= 0x0669 or 0x06F0 <= o <= 0x06F9 or 0x0030 <= o <= 0x0039

def check_text(text):
    """يرجّع list من (المحرف, السبب/الاقتراح). فاضية = النص سليم."""
    bad = []
    for i, ch in enumerate(text):
        o = ord(ch)
        if o in (0x066A, 0x066B, 0x066C, 0x066D):  # ٪ ٫ ٬ ٭ عربية بس مش في الخط
            bad.append((ch, SUGGEST.get(ch, "اكتبها كلام: بالمية / فاصلة / فاصل آلاف")))
            continue
        if ch.isspace() or _is_digit(o) or _is_arabic(o) or ch in SAFE_PUNCT:
            continue
        if ch.isascii() and ch.isalpha():
            prev = text[i-1] if i else ""
            nxt = text[i+1] if i+1 < len(text) else ""
            if (prev and _is_arabic(ord(prev))) or (nxt and _is_arabic(ord(nxt))):
                bad.append((ch, "لاتيني ملزوق في عربي — اكتبه عربي: «الذكاء الاصطناعي»"))
            continue
        bad.append((ch, SUGGEST.get(ch, "مش في الخط — شيله أو اكتبه كلام")))
    if "#" in text:
        bad.append(("#", "ممنوع هاشتاج في أي كابشن"))
    if "حلقة جديدة" in text:
        bad.append(("حلقة جديدة", "العنوان = كلام المشاهد نفسه"))
    return bad

def assert_clean(text, label=""):
    bad = check_text(text)
    if bad:
        raise ValueError(label + ": " + "، ".join(f"«{c}» → {s}" for c, s in bad))
    return True

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--check":
        bad = check_text(" ".join(sys.argv[2:]))
        for c, s in bad:
            print(f"«{c}» → {s}")
        print("سليم" if not bad else "فيه مشاكل")
        sys.exit(1 if bad else 0)
