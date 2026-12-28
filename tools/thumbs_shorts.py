# -*- coding: utf-8 -*-
"""مصغرات الشورتس — قالب واحد لكل الحلقات.

الإصلاح (٢٨/١٢): النسخة القديمة كانت بتحط النص بـanchor="ms" على y ثابت، فالسطر
الكبير كان بيطلع فوق حد الصورة، والسطر اللي مش داخل في ٤٢٠ بكسل كان بيطلع بره
العمود الآمن (نص مقطوع + نص بره الإطار). دلوقتي:
  1) كل سطر بيتقاس بـtextbbox وبيترسم بـanchor="mm" في صندوقه، فمفيش قص من فوق.
  2) لو السطر أعرض من العمود الآمن بيلفّ على أكتر من سطر بدل ما يخرج.
  3) الارتفاع الكلي بيتقاس، ولو أكبر من المساحة كل الأحجام بتصغر لحد ما يدخل.
  4) فحص نهائي: أي بكسلة نص بره العمود الآمن أو بره الصورة = استثناء، مش صورة.
"""
from PIL import Image, ImageDraw, ImageFont
import os, sys

W, H = 1280, 720
SAFE_W = 420                 # عرض عمود النص الآمن (كارت الشورتس بيقص 37.6% من العرض)
SAFE_X0, SAFE_X1 = 430, 850  # حدود العمود الآمن
TOP, BOTTOM = 70, 600        # المساحة الرأسية للنص
BLACK = "/usr/share/fonts/truetype/noto/NotoSansArabic-Black.ttf"
BOLD = "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf"
LATIN = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
MIN_SIZE = 40


def font(path, size):
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)


def vgrad(w, h, c1, c2):
    im = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / (h - 1)
        im.putpixel((0, y), tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3)))
    return im.resize((w, h))


def _ink_w(d, txt, size):
    bb = d.textbbox((0, 0), txt, font=font(BLACK, size))
    return bb[2] - bb[0]


def _wrap(d, text, size, limit):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if _ink_w(d, t, size) <= limit:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _layout(d, spec, limit=SAFE_W):
    """spec = [(نص, لون, أكبر حجم)] → [(نص, لون, حجم)] كلها داخل العرض."""
    out = []
    for txt, col, size in spec:
        s = size
        while s > MIN_SIZE and _ink_w(d, txt, s) > limit - 4:
            s -= 2
        if _ink_w(d, txt, s) > limit - 4:
            for part in _wrap(d, txt, s, limit):
                out.append((part, col, s))
        else:
            out.append((txt, col, s))
    return out


def _measure(d, laid):
    rows, total = [], 0
    for txt, col, s in laid:
        f = font(BLACK, s)
        bb = d.textbbox((0, 0), txt, font=f)          # anchor الافتراضي la
        w, h = bb[2] - bb[0], bb[3] - bb[1]
        gap = int(s * 0.26)
        rows.append((txt, col, f, w, h, gap))
        total += h + gap
    if rows:
        total -= rows[-1][5]
    return rows, total


def build(name, spec, c1, c2, icon=None, brand="شروحات ببساطة", outdir="/tmp/v3"):
    os.makedirs(outdir, exist_ok=True)
    img = vgrad(W, H, c1, c2)
    d = ImageDraw.Draw(img, "RGBA")
    for x in range(0, W, 80):
        d.line([x, 0, x, H], fill=(255, 255, 255, 8), width=1)
    if icon:
        icon(d)

    scale = 1.0
    for _ in range(12):
        laid = _layout(d, [(t, c, max(MIN_SIZE, int(s * scale))) for t, c, s in spec])
        rows, total = _measure(d, laid)
        if total <= (BOTTOM - TOP):
            break
        scale *= 0.9
    else:
        raise SystemExit("النص مش داخل حتى بأصغر حجم — قصّر الكلام: " + name)

    biggest = max(r[2].size for r in rows)
    if biggest < 70:
        raise SystemExit(f"{name}: الكلام كتير — أكبر سطر نزل لـ{biggest} بكسل، وده مش مقروء في الكارت. قصّر النص.")
    y = TOP + (BOTTOM - TOP - total) // 2
    for txt, col, f, w, h, gap in rows:
        cy = y + h / 2
        d.text((640, cy), txt, font=f, fill=col, anchor="mm")
        # ---- الفحص: الصندوق الفعلي للبكسلات
        left, right = 640 - w / 2, 640 + w / 2
        top, bot = cy - h / 2, cy + h / 2
        if left < SAFE_X0 or right > SAFE_X1:
            raise SystemExit(f"{name}: «{txt}» خارج العمود الآمن ({left:.0f}..{right:.0f})")
        if top < 0 or bot > H:
            raise SystemExit(f"{name}: «{txt}» خارج الصورة ({top:.0f}..{bot:.0f})")
        y += h + gap

    d.text((56, 650), brand, font=font(BOLD, 34), fill=(96, 214, 214, 190))
    img.save(f"{outdir}/{name}.png")

    # معاينة القص بنفس اللي كارت الشورتس بيعمله
    cw = int(H * 2 / 3)
    x0 = (W - cw) // 2
    img.crop((x0, 0, x0 + cw, H)).resize((213, 320)).save(f"{outdir}/{name}_crop.png")
    return img


T, Wt, O, P = (96, 214, 214), (255, 255, 255), (226, 120, 60), (180, 140, 255)


def ic_box(d):
    d.rounded_rectangle([520, 555, 760, 655], 16, outline=(96, 214, 214, 110), width=4)
    d.text((560, 580), ".pdf", font=font(LATIN, 42), fill=(255, 255, 255, 200))


EXAMPLES = [
    ("t_file", [("الملف", Wt, 120), ("مش بيفتح", T, 120), ("الحكاية في الصيغة", Wt, 76)], (10, 26, 32), (14, 44, 52), ic_box),
    ("t_heat", [("الحر", O, 150), ("بيبان أشد", Wt, 110), ("مع الرطوبة", T, 110)], (26, 16, 10), (52, 26, 14), None),
    ("t_wifi", [("واي فاي", T, 130), ("أوضة تانية", Wt, 110), ("إشارة أضعف", Wt, 110)], (8, 20, 40), (12, 34, 60), None),
    ("t_canva", [("اقفل", Wt, 120), ("الذكاء", Wt, 110), ("الاصطناعي", P, 100), ("في كانفا", P, 100)], (18, 12, 34), (40, 24, 64), None),
    ("t_date", [("التاريخ", Wt, 130), ("على العلبة", T, 110), ("مش الانتهاء", Wt, 104)], (12, 26, 20), (18, 46, 34), None),
    ("t_therm", [("الترمومتر", T, 120), ("بيقول رقم", Wt, 110), ("وجسمك تاني", Wt, 104)], (26, 16, 10), (52, 26, 14), None),
]

if __name__ == "__main__":
    for args in EXAMPLES:
        build(*args)
    sheet = Image.new("RGB", (213 * len(EXAMPLES), 320), "white")
    for k, a in enumerate(EXAMPLES):
        sheet.paste(Image.open(f"/tmp/v3/{a[0]}_crop.png"), (k * 213, 0))
    sheet.save("/tmp/v3/sheet_crop.png")
    print("ok:", len(EXAMPLES), "thumbnails + sheet_crop.png")
