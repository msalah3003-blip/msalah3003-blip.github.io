#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""story_card.py — بطاقة طباعية لكل خبر، بدل لوحة البديل العامة.

    python3 tools/story_card.py --story src/editorial/<slug>.json --site site
    python3 tools/story_card.py --all-panels --site site      # كل اللي على لوحة البديل

بتولّد img/<slug>-1200/800/400.webp بنفس أسماء الملفات اللي القالب بيطلبها، فالكروت
وصور المشاركة والـog بتاخدها تلقائي. البطاقة: القسم، العنوان بخط الموقع، التاريخ،
علامة «ع»، وسطر صغير بيقول إنها بطاقة مصممة لأن مفيش صورة مرخّصة.
"""
import argparse
import json
import os
import subprocess
import tempfile
from datetime import datetime

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو',
          'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
AR = {"tech": "تقنية", "money": "اقتصاد", "science": "علوم", "world": "عالم",
      "egypt": "مصر", "culture": "ثقافة", "sport": "رياضة"}

HTML = """<!doctype html><html dir="rtl" lang="ar"><head><meta charset="utf-8">
<style>
@font-face{{font-family:'PlexAr';src:url('file://{fonts}/plex-ar-700.woff2') format('woff2');font-weight:700}}
@font-face{{font-family:'PlexAr';src:url('file://{fonts}/plex-ar-400.woff2') format('woff2');font-weight:400}}
@font-face{{font-family:'Naskh';src:url('file://{fonts}/naskh-ar-400.woff2') format('woff2')}}
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1200px;height:800px;background:#faf7f0;color:#1c1c18;font-family:'PlexAr',sans-serif}}
.card{{width:1200px;height:800px;padding:64px 72px;display:flex;flex-direction:column;
  justify-content:space-between;position:relative;overflow:hidden}}
.mark{{position:absolute;left:-40px;bottom:-150px;font-family:'Naskh',serif;font-size:520px;
  color:#8a1c1c;opacity:.07;line-height:1}}
.top{{display:flex;justify-content:space-between;align-items:center;
  border-bottom:2px solid #1c1c18;padding-bottom:18px}}
.brand{{font-weight:700;font-size:26px}}
.kicker{{font-weight:700;font-size:22px;color:#8a1c1c;letter-spacing:.5px}}
h1{{font-weight:700;font-size:{size}px;line-height:1.28;letter-spacing:-.5px;max-width:1040px}}
.dek{{font-weight:400;font-size:24px;line-height:1.7;color:#4a4a42;max-width:960px;margin-top:18px}}
.bottom{{display:flex;justify-content:space-between;align-items:flex-end;
  border-top:2px solid #1c1c18;padding-top:16px}}
.date{{font-weight:400;font-size:20px;color:#5a5a52}}
.note{{font-weight:400;font-size:16px;color:#8a8a80;max-width:620px;text-align:left;direction:rtl}}
</style></head><body><div class="card">
<div class="mark">ع</div>
<div class="top"><span class="kicker">{kicker}</span><span class="brand">على رأس كل دقيقة</span></div>
<div><h1>{title}</h1><p class="dek">{dek}</p></div>
<div class="bottom"><span class="date">{date}</span>
<span class="note">بطاقة مصممة: مفيش صورة مرخّصة متاحة لهذا الخبر</span></div>
</div></body></html>"""


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def size_for(title):
    n = len(title or "")
    if n <= 58:
        return 68
    if n <= 80:
        return 58
    if n <= 105:
        return 50
    return 44


def human(iso):
    try:
        d = datetime.fromisoformat(iso)
        return f"{d.day} {MONTHS[d.month-1]} {d.year}"
    except Exception:  # noqa: BLE001
        return ""


def chrome():
    from shutil import which
    for c in ("google-chrome", "chromium", "chromium-browser"):
        p = which(c)
        if p:
            return p
    return None


def build(rec, site, binary):
    ar = (rec.get("langs") or {}).get("ar") or {}
    slug = rec["slug"]
    imgdir = os.path.join(site, "img")
    fonts = os.path.join(site, "fonts")
    html = HTML.format(fonts=fonts, kicker=esc(AR.get(rec.get("field"), "عالم")),
                       title=esc(ar.get("title", "")), dek=esc(ar.get("dek", "")),
                       date=esc(human(rec.get("published_at"))), size=size_for(ar.get("title", "")))
    tmp = tempfile.mkdtemp()
    hp = os.path.join(tmp, "card.html")
    open(hp, "w", encoding="utf-8").write(html)
    png = os.path.join(tmp, "card.png")
    subprocess.run([binary, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                    "--force-device-scale-factor=1", "--window-size=1200,800",
                    f"--screenshot={png}", f"file://{hp}"], capture_output=True, timeout=120)
    if not os.path.exists(png):
        return False
    im = Image.open(png).convert("RGB")
    files = {}
    for w in (1200, 800, 400):
        h = int(round(w * 2 / 3))
        name = f"{slug}-{w}.webp"
        im.resize((w, h), Image.LANCZOS).save(os.path.join(imgdir, name), "WEBP", quality=86, method=5)
        files[str(w)] = name
    credits_path = os.path.join(imgdir, "credits.json")
    credits = json.load(open(credits_path, encoding="utf-8")) if os.path.exists(credits_path) else {}
    credits[slug] = {"license": "بطاقة مصممة من الموقع", "page": "",
                     "artist": "على رأس كل دقيقة",
                     "credit": "بطاقة مصممة: مفيش صورة مرخّصة متاحة لهذا الخبر",
                     "widths": [1200, 800, 400], "files": files, "designed": True}
    json.dump(credits, open(credits_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    img = rec.get("image") or {}
    img.update({"src": f"img/{slug}-1200.webp",
                "alt": f"بطاقة مصممة بعنوان الخبر: {ar.get('title','')[:90]}",
                "credit": "بطاقة مصممة: مفيش صورة مرخّصة متاحة لهذا الخبر",
                "license": "بطاقة مصممة من الموقع", "source_page": "", "fallback": True})
    rec["image"] = img
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--story", default=None)
    ap.add_argument("--all-panels", action="store_true")
    ap.add_argument("--site", default=os.path.join(ROOT, "site"))
    args = ap.parse_args()
    site = os.path.abspath(args.site)
    binary = chrome()
    if not binary:
        print("  ! مفيش Chrome — مش هينفع أرسم البطاقات")
        return 1

    paths = []
    ed = os.path.join(ROOT, "src", "editorial")
    if args.story:
        paths = [args.story]
    elif args.all_panels:
        for fn in sorted(os.listdir(ed)):
            if not fn.endswith(".json"):
                continue
            rec = json.load(open(os.path.join(ed, fn), encoding="utf-8"))
            if (rec.get("image") or {}).get("fallback"):
                paths.append(os.path.join(ed, fn))
    if not paths:
        print("مفيش سجلات")
        return 2

    done = 0
    for path in paths:
        rec = json.load(open(path, encoding="utf-8"))
        if build(rec, site, binary):
            json.dump(rec, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            done += 1
            print(f"  ✓ {rec['slug']}")
        else:
            print(f"  ✗ {rec['slug']}: الرسم فشل")
    print(f"بطاقات مصممة: {done}/{len(paths)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
