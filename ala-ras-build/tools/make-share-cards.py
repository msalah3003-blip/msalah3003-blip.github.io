#!/usr/bin/env python3
"""مولد كروت المشاركة — على رأس كل دقيقة.

بيقرا صفحات الموقع المبنية ويطلّع لكل مقال كارت 1080×1350 (واتساب) و1200×630 (og).

    python3 make-share-cards.py --site ../site --out ../site/img/share

بيشتغل على HTML البناء زي ما هو: بياخد العنوان من <h1>، والصورة من og:image،
والقسم والتاريخ من نفس الميتا اللي البناء بيكتبها. مفيش أي تعديل على الريبو.

ملاحظة تشغيل: محتاج خط عربي فيه تشكيل حروف (raqm). الخط الافتراضي Noto Naskh Arabic
لأنه نفس خط المتن في التصميم، وAmiri لو متاح.
"""
import argparse
import json
import hashlib, io, os, re, sys, hashlib
from urllib.parse import urljoin, urlparse
from PIL import Image, ImageDraw, ImageFont, features
from bs4 import BeautifulSoup
import requests

if not features.check('raqm'):
    sys.exit("PIL needs libraqm for Arabic shaping. Install: apt-get install libraqm0")

PAPER   = (248, 245, 238)
INK     = (18, 16, 12)
INK2    = (58, 51, 42)
MUTED   = (123, 114, 102)
RULE    = (222, 213, 196)
ACCENT  = (156, 29, 21)

FONT_CANDIDATES = [
    ("/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf",
     "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf"),
    ("/usr/share/fonts/truetype/amiri/Amiri-Bold.ttf",
     "/usr/share/fonts/truetype/amiri/Amiri-Regular.ttf"),
]
def fonts():
    for b, r in FONT_CANDIDATES:
        if os.path.exists(b) and os.path.exists(r):
            return b, r
    sys.exit("No Arabic font found (Noto Naskh Arabic or Amiri).")

BOLD, REG = fonts()
LATIN = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
if not os.path.exists(LATIN):
    LATIN = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def F(path, size):
    return ImageFont.truetype(path, size)

def wrap_rtl(draw, text, font, max_w):
    """تكسير عربي: كل كلمة بتتقاس لوحدها، والاتجاه rtl عند الرسم."""
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font, direction="rtl") <= max_w:
            cur = t
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    return lines

def fit_headline(draw, text, max_w, max_h, hi=96, lo=44):
    size = hi
    while size > lo:
        f = F(BOLD, size)
        lines = wrap_rtl(draw, text, f, max_w)
        lh = int(size * 1.42)
        if len(lines) * lh <= max_h and len(lines) <= 5:
            return f, lines, lh
        size -= 4
    f = F(BOLD, lo)
    return f, wrap_rtl(draw, text, f, max_w)[:5], int(lo * 1.42)

def cover(im, w, h):
    im = im.convert("RGB")
    s = max(w / im.width, h / im.height)
    im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
    x = (im.width - w) // 2
    y = (im.height - h) // 3
    return im.crop((x, y, x + w, y + h))

def load_photo(src, site_root):
    try:
        if src.startswith("http"):
            r = requests.get(src, timeout=25, headers={"User-Agent": "share-cards/1.0"})
            r.raise_for_status()
            return Image.open(io.BytesIO(r.content))
        p = src if os.path.isabs(src) else os.path.join(site_root, src.lstrip("./"))
        return Image.open(p)
    except Exception:
        return None

def mark(draw, x, y, size):
    """علامة الموقع: مربع بلون التمييز وفيه «ع» — نفس الحرف اللي في pubbox."""
    draw.rectangle([x, y, x + size, y + size], fill=ACCENT)
    f = F(BOLD, int(size * 0.66))
    draw.text((x + size / 2, y + size / 2 + 1), "ع", font=f, fill=PAPER, anchor="mm", direction="rtl")

# ---------------------------------------------------------------- حروف الخط
# البطاقة بترسم بخط PIL مش بالمتصفح، فمش عندها fallback: الحرف اللي مش في الـTTF بيطلع مربع
# فاضي في الصورة بس. «·» (U+00B7) بالذات مش في Noto Naskh Arabic، وظهر مربعًا في اختبار
# 2026-12-25. البطاقة بتستبدله بفاصلة عربية، وأي حرف تاني ناقص بيوقف التوليد بدل ما يترسم مربع.
SAFE_SUB = {"\u00b7": "، ", "\u2022": "، ", "\u2027": "، ", "\u2219": "، "}
_CMAP = None


def _font_cmap():
    global _CMAP
    if _CMAP is None:
        from fontTools.ttLib import TTFont
        have = set()
        for path in (BOLD, REG, LATIN):
            try:
                f = TTFont(path, fontNumber=0, lazy=True)
                for t in f["cmap"].tables:
                    have.update(t.cmap.keys())
                f.close()
            except Exception:  # noqa: BLE001
                continue
        _CMAP = have
    return _CMAP


def safe(text):
    """نص جاهز للرسم: بيدوّر الحروف اللي الخط مش بيرسمها بدل ما تسيب مربع فاضي في الصورة."""
    if not text:
        return text
    have = _font_cmap()
    out = []
    for ch in text:
        if ch in SAFE_SUB:
            out.append(SAFE_SUB[ch])
        elif ord(ch) < 128 or ch.isspace() or not have or ord(ch) in have:
            out.append(ch)
        else:
            sys.exit("✗ البطاقة: الحرف %r (U+%04X) مش في خط البطاقة — أضفه لـSAFE_SUB أو غيّر النص"
                     % (ch, ord(ch)))
    return "".join(out)


def card(article, site_root, out_path, W=1080, H=1350):
    photo = load_photo(article["image"], site_root) if article["image"] else None
    c = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(c)

    photo_h = 742
    if photo is not None:
        c.paste(cover(photo, W, photo_h), (0, 0))
    else:
        d.rectangle([0, 0, W, photo_h], fill=(233, 226, 211))
        mark(d, W // 2 - 80, photo_h // 2 - 80, 160)

    # شريط التمييز بين الصورة والنص
    d.rectangle([0, photo_h, W, photo_h + 6], fill=ACCENT)

    pad = 64
    y = photo_h + 46
    mark(d, W - pad - 56, y, 56)
    d.text((W - pad - 74, y + 12), safe(article["site"]), font=F(BOLD, 27), fill=INK, anchor="ra", direction="rtl")
    kicker = "، ".join([p for p in [article.get("section"), article.get("time")] if p])
    if kicker:
        d.text((W - pad - 74, y + 44), safe(kicker), font=F(REG, 21), fill=MUTED, anchor="ra", direction="rtl")

    body_top = y + 92
    max_w = W - pad * 2
    f, lines, lh = fit_headline(d, safe(article["title"]), max_w, H - body_top - 150)
    ty = body_top
    for ln in lines:
        d.text((W - pad, ty), ln, font=f, fill=INK, anchor="ra", direction="rtl")
        ty += lh

    # خط فاصل + سطر المصدر في الآخر
    d.line([pad, H - 108, W - pad, H - 108], fill=RULE, width=2)
    d.text((W - pad, H - 80), article["host"], font=F(LATIN, 21), fill=MUTED, anchor="ra", direction="ltr")
    d.text((pad, H - 78), "على رأس كل دقيقة", font=F(BOLD, 22), fill=ACCENT, anchor="la")

    c.save(out_path, "JPEG", quality=88, optimize=True, progressive=True)
    return out_path

def og_card(article, site_root, out_path, W=1200, H=630):
    photo = load_photo(article["image"], site_root) if article["image"] else None
    c = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(c)
    if photo is not None:
        c.paste(cover(photo, W, H), (0, 0))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        od.rectangle([0, int(H * .42), W, H], fill=(12, 10, 7, 190))
        c = Image.alpha_composite(c.convert("RGBA"), ov).convert("RGB")
        d = ImageDraw.Draw(c)
        ink, muted = (248, 245, 238), (222, 213, 196)
    else:
        ink, muted = INK, MUTED
    pad = 56
    mark(d, W - pad - 46, pad, 46)
    d.text((W - pad - 60, pad + 8), safe(article["site"]), font=F(BOLD, 22), fill=ink, anchor="ra", direction="rtl")
    f, lines, lh = fit_headline(d, safe(article["title"]), W - pad * 2 - 40, 250, hi=60, lo=30)
    y = H - pad - 54 - len(lines) * lh
    for ln in lines[:3]:
        d.text((W - pad, y), ln, font=f, fill=ink, anchor="ra", direction="rtl")
        y += lh
    d.text((W - pad, H - pad - 26), article["host"], font=F(LATIN, 18), fill=muted, anchor="ra", direction="ltr")
    c.save(out_path, "JPEG", quality=88, optimize=True, progressive=True)
    return out_path

def read_article(path, base_url):
    html = open(path, encoding="utf-8", errors="replace").read()
    s = BeautifulSoup(html, "lxml")
    h1 = s.find("h1")
    title = (h1.get_text(" ", strip=True) if h1 else "") or (s.find("title").get_text(strip=True) if s.find("title") else "")
    og = s.find("meta", property="og:image")
    image = og.get("content") if og else ""
    sec = s.find("meta", property="article:section")
    tm = s.find("meta", property="article:published_time")
    when = ""
    if tm and tm.get("content"):
        m = re.search(r"T(\d{2}:\d{2})", tm["content"])
        when = m.group(1) if m else ""
    return {"title": title, "image": image, "section": sec.get("content") if sec else "",
            "time": when, "site": "على رأس كل دقيقة",
            "host": urlparse(base_url).netloc}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True, help="جذر الموقع المبني")
    ap.add_argument("--out", required=True, help="مجلد الكروت (img/share)")
    ap.add_argument("--base", default="https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    state_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                              ".cards-state.json")
    try:
        state = json.load(open(state_path, encoding="utf-8"))
    except Exception:
        state = {}
    made = 0
    for root, _, files in os.walk(a.site):
        if "/img" in root or "/fonts" in root:
            continue
        for fn in files:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(root, fn)
            slug = os.path.basename(root) if fn == "index.html" else fn[:-5]
            if not slug or slug in (".", "..") or not any(c.isalnum() for c in slug):
                continue  # مجلد مش مقال (زي img/share نفسه) — من غير كارت باسم "..jpg"
            if slug in ("index", "about", "contact", "credits", "data", "privacy", "terms",
                        "disclaimer", "search", "editorial-method", "share-cards", "all",
                        "site", "en"):  # «site» = جذر الموقع نفسه لما المسار بيتبعت كـsymlink
                continue
            art = read_article(p, a.base)
            if len(art["title"]) < 12:
                continue
            # الكارت بيتولّد لو العنوان أو القسم اتغيّر أو الملف ناقص. قبل كده كل الجولة كانت
            # بتعيد 160 كارت وتدفعهم، وده اللي خلّى الدفعة 281 ملف ووقعت على rate limit.
            key = hashlib.sha1((art["title"] + "|" + (art.get("section") or "") + "|" + (art.get("date") or ""))
                               .encode("utf-8")).hexdigest()[:16]
            f1 = os.path.join(a.out, slug + ".jpg")
            f2 = os.path.join(a.out, slug + "-1200x630.jpg")
            if state.get(slug) == key and os.path.exists(f1) and os.path.exists(f2):
                continue
            card(art, a.site, f1)
            og_card(art, a.site, f2)
            state[slug] = key
            made += 1
            print("card:", slug, "|", art["title"][:50])
            if a.limit and made >= a.limit:
                return
    try:
        json.dump(state, open(state_path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    except Exception as e:
        print("cards state not saved:", e)
    print("done:", made, "cards")

if __name__ == "__main__":
    main()
