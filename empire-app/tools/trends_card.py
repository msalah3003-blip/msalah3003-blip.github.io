#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One shareable card per trend row: 1200x630, made here, nothing borrowed.

The owner's law of 27 Dec: no article goes live without an image, the image is made by us (a diagram,
a chart, a simple illustration - never a stock photo and never lifted from another site), the alt text
is Arabic and says what the picture shows, and the page carries an og:image at 1200x630.

What this draws is the story's own facts, which is the only picture we can honestly claim: the headline
in Arabic, how many outlets carried it, and how old it is. The bar row is the corroboration count, the
one number that separates a trend from a single desk's opinion.
"""
import os
import re

from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 630
BG = (13, 20, 33)
BG2 = (22, 33, 54)
INK = (245, 248, 252)
MUTED = (150, 166, 190)
ACCENT = (255, 122, 89)
GOOD = (56, 189, 148)

FONT_DIRS = ["/usr/share/fonts/truetype/noto", "/usr/share/fonts/opentype/noto",
             "/usr/share/fonts/truetype/dejavu"]
BOLD_NAMES = ["NotoSansArabic-Bold.ttf", "NotoKufiArabic-Bold.ttf", "NotoNaskhArabic-Bold.ttf",
              "DejaVuSans-Bold.ttf"]
REG_NAMES = ["NotoSansArabic-Regular.ttf", "NotoKufiArabic-Regular.ttf", "NotoNaskhArabic-Regular.ttf",
             "DejaVuSans.ttf"]


def _font(names, size):
    for d in FONT_DIRS:
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p):
                try:
                    return ImageFont.truetype(p, size)
                except Exception:
                    continue
    return ImageFont.load_default()


def _wrap(draw, text, font, max_w):
    """Arabic wraps by word; the renderer shapes each line, so a line break never splits a letter."""
    words = (text or "").split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def alt_text(it):
    """Arabic alt text that describes the picture, not a placeholder."""
    title = (it.get("title_ar") or "").strip()
    n = it.get("outlet_count")
    age = it.get("age_hours_true")
    bits = ["بطاقة خبر بالعربية عنوانها: %s" % title]
    if isinstance(n, int) and n > 0:
        bits.append("وتحتها مربعات ملوّنة تمثّل عدد المصادر التي نشرت الخبر (%d مصدرًا)" % n)
    if isinstance(age, (int, float)):
        bits.append("وعمر الخبر %d ساعة" % round(age))
    return "، ".join(bits) + "."


def draw_card(it, out_path):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # a quiet diagonal weave, drawn rather than photographed: it keeps a flat colour from reading as
    # an empty placeholder without pretending to be a picture of the story
    for x in range(-H, W, 46):
        d.line([(x, H), (x + H, 0)], fill=(30, 44, 68), width=1)
    d.rectangle([0, 0, W, 8], fill=ACCENT)
    d.rectangle([0, H - 96, W, H], fill=BG2)

    pad = 64
    title = (it.get("title_ar") or it.get("title") or "").strip()
    size = 62
    while size > 34:
        f = _font(BOLD_NAMES, size)
        lines = _wrap(d, title, f, W - 2 * pad)
        if len(lines) <= 3:
            break
        size -= 4
    f_title = _font(BOLD_NAMES, size)
    lines = _wrap(d, title, f_title, W - 2 * pad)[:3]
    # the headline sits in the middle of the card, not jammed under the masthead: an empty band above
    # a short headline reads as a broken layout at thumbnail size
    block_h = int(len(lines) * size * 1.45)
    y = max(150, (H - 120 - block_h) // 2 + 20)
    for ln in lines:
        d.text((W - pad, y), ln, font=f_title, fill=INK, anchor="ra", direction="rtl", language="ar")
        y += int(size * 1.45)
    # the outlet that carried it, by name: a card that names its source is checkable
    src = (it.get("quote_source") or it.get("source_url") or "")
    src = re.sub(r"^https?://(www\.)?", "", src).split("/")[0]
    if src and "msalah3003-blip.github.io" in src:
        src = ""  # our own address is not the story's source
    if src:
        # the domain is Latin, and the Arabic font carries no Latin glyphs - it drew a row of boxes
        f_src = _font(["DejaVuSans.ttf", "LiberationSans-Regular.ttf"], 24)
        d.text((W - pad, y + 18), src, font=f_src, fill=ACCENT, anchor="ra")

    # the corroboration bars: one filled square per outlet, up to ten, then "+"
    n = it.get("outlet_count")
    n = n if isinstance(n, int) and n > 0 else 1
    f_lbl = _font(REG_NAMES, 28)
    d.text((W - pad, 74), "على رأس كل دقيقة", font=f_lbl, fill=MUTED, anchor="ra",
           direction="rtl", language="ar")
    # a drawn dot, not a character: the Arabic font carries no separator glyph and renders a box
    dw = d.textlength("على رأس كل دقيقة", font=f_lbl)
    d.ellipse([W - pad - dw - 26, 86, W - pad - dw - 20, 92], fill=MUTED)
    d.text((W - pad - dw - 34, 74), "ترند", font=f_lbl, fill=ACCENT, anchor="ra",
           direction="rtl", language="ar")
    by = H - 76
    bx = W - pad
    filled = min(n, 10)
    for i in range(10):
        x0 = bx - 26 * (i + 1)
        color = GOOD if i < filled else (60, 76, 100)
        d.rounded_rectangle([x0, by - 22, x0 + 18, by - 4], radius=3, fill=color)
    label = "مصدر واحد" if n < 2 else "%d مصادر" % n
    d.text((bx - 26 * 10 - 18, by - 26), label, font=f_lbl, fill=MUTED, anchor="ra",
           direction="rtl", language="ar")

    age = it.get("age_hours_true")
    if age is None:
        age = it.get("story_age_hours")
    left = "عمر الخبر %d ساعة" % round(age) if isinstance(age, (int, float)) else "عمر الخبر غير معروف"
    if it.get("freshness") == "followup":
        left = "متابعة · " + left
    d.text((pad, by - 26), left, font=f_lbl, fill=MUTED, anchor="la", direction="rtl", language="ar")

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    img.save(out_path, "PNG", optimize=True)
    return out_path


def main():
    import glob
    import json
    import sys
    feed_path = sys.argv[1]
    feed = json.load(open(feed_path, encoding="utf-8"))
    outdir = sys.argv[2]
    made = 0
    for it in feed.get("items") or []:
        slug = (it.get("page_slug") or it.get("slug") or "").strip()
        if not slug:
            slug = re.sub(r"[^\w\u0600-\u06FF]+", "-", it.get("title_ar") or "").strip("-")[:70]
        if not slug:
            continue
        # a card is a picture of a page, not a page: never create the directory without one
        if not os.path.exists(os.path.join(outdir, slug, "index.html")):
            print("trends-card: no page for %s - no card" % slug[:40])
            continue
        draw_card(it, os.path.join(outdir, slug, "card.png"))
        made += 1
    # 2026-12-31 (main): a page born from data/trends/written/<slug>.json is not in feed["items"], so
    # it never got a card. Measured on the served tree: aswan-water-collectors-jobs-jan-2027 and
    # minya-children-heart-committee-returns-weekly carried <img src="card.png"> and no file - a broken
    # picture on a page that is otherwise fine. The written queue is walked too, under the same rule:
    # a card only where a page already exists, and a card that exists is never redrawn.
    written_dir = os.path.join(os.path.dirname(os.path.abspath(feed_path)), "written")
    for path in sorted(glob.glob(os.path.join(written_dir, "*.json"))):
        try:
            rec = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        slug = (rec.get("page_slug") or rec.get("slug") or os.path.basename(path)[:-len(".json")]).strip()
        if not slug:
            continue
        page = os.path.join(outdir, slug, "index.html")
        card = os.path.join(outdir, slug, "card.png")
        if not os.path.exists(page):
            print("trends-card: no page for %s - no card" % slug[:40])
            continue
        if os.path.exists(card):
            continue
        # the written record carries paragraphs, not a headline: the headline is the page's own h1
        try:
            html = open(page, encoding="utf-8").read()
            m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
            title = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(1))).strip() if m else ""
        except OSError:
            title = ""
        draw_card({"title_ar": title or slug, "slug": slug}, card)
        made += 1
    print("trends-card: %d cards" % made)


if __name__ == "__main__":
    main()
