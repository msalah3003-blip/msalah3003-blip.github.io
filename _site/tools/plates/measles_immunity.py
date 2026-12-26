from PIL import Image, ImageDraw, ImageFont
import glob, os

W,H = 1200,675
CREAM=(247,243,232); MAROON=(74,30,26); GOLD=(201,162,39); TEAL=(15,61,62); INK=(45,38,32); GREY=(150,140,125)

def ar(size):
    cands = sorted(glob.glob('/usr/share/fonts/truetype/noto/NotoSansArabic-*.ttf'))
    pref = [c for c in cands if 'Bold' in c and 'Condensed' not in c] or cands
    return ImageFont.truetype(pref[0], size)

LAT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def lat(size): return ImageFont.truetype(LAT, size)

def rtl(d, xy, txt, f, fill, anchor='ra'):
    d.text(xy, txt, font=f, fill=fill, anchor=anchor, direction='rtl', language='ar')

def frame(progress):
    im = Image.new('RGB',(W,H),CREAM); d = ImageDraw.Draw(im)
    d.rectangle([0,0,W,10], fill=GOLD)
    rtl(d, (W-70, 40), 'الحصبة: من يُعتبر محميًا؟', ar(58), MAROON)
    rtl(d, (W-70, 118), 'الأرقام من مراكز السيطرة على الأمراض، تحديث مارس 2026', ar(25), INK)
    sw = int((W-140)*progress)
    d.rectangle([W-70-sw, 162, W-70, 168], fill=GOLD)
    cards = [(90,'97%','جرعتان','حماية مدى الحياة'), (630,'93%','جرعة واحدة','حماية عالية')]
    for i,(x,num,lab,cap) in enumerate(cards):
        d.rounded_rectangle([x,205,x+480,445], radius=18, fill=(255,255,255), outline=(228,216,192), width=2)
        cx = x+240
        d.text((cx, 300), num, font=lat(92), fill=GOLD if i==0 else MAROON, anchor='mm')
        rtl(d, (cx, 378), lab, ar(31), INK, anchor='mm')
        rtl(d, (cx, 416), cap, ar(19), GREY, anchor='mm')
    d.rectangle([70,478,W-70,481], fill=(210,198,176))
    d.ellipse([W-88-9,470,W-88+9,488], fill=TEAL)
    rtl(d, (W-110, 498), 'مَن وُلد قبل 1957: محمي افتراضيًا', ar(24), TEAL)
    rtl(d, (70, 498), '1957 وما بعدها: يحتاج دليلًا موثقًا', ar(24), INK, anchor='la')
    rtl(d, (W-70, 540), 'ولا حاجة لجرعة تنشيطية بعد جرعتين موثقتين', ar(26), MAROON)
    d.rectangle([0, H-58, W, H], fill=TEAL)
    rtl(d, (W-130, H-29), 'عالم واحد', ar(25), CREAM, anchor='mm')
    d.text((W-215, H-36), 'ONE WORLD', font=lat(20), fill=(214,226,224), anchor='ra')
    d.text((28, H-40), 'CDC 2026', font=lat(22), fill=(214,226,224))
    return im

frames = [frame(p) for p in (0.3,0.65,1.0,1.0)]
frames[0].save('/tmp/owe/measles-immunity-plate.webp', save_all=True, append_images=frames[1:],
               duration=[650,650,1800,600], loop=0, quality=88, method=4)
frames[2].save('/tmp/owe/measles-immunity-plate-still.webp', quality=90, method=4)
frames[2].convert('RGB').save('/tmp/plate_preview.png')
print('ok', os.path.getsize('/tmp/owe/measles-immunity-plate.webp'))
