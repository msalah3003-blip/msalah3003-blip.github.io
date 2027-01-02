#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""story_card.py — لوحة «بدون صورة» للخبر اللي مفيش له صورة مرخّصة.

    python3 tools/story_card.py --story src/editorial/<slug>.json --site site
    python3 tools/story_card.py --all-panels --site site
    python3 tools/story_card.py --slugs a,b --site site

اللوحة مقفولة على نفسها: إطار مزدوج، هاتش بيملا المساحة، علامة «ع» كبيرة في النص،
القسم والتاريخ. مفيش أي كلام من الخبر — العنوان مطبوع في الصفحة أصلاً، ولو اتكتب
هنا بيتكرر وبيبقى مش مقروء في الكروت الصغيرة.
"""
import argparse
import json
import os
import re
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
body{{width:1200px;height:800px;background:#f5efe1}}
.plate{{position:relative;width:1200px;height:800px;background:#f5efe1;overflow:hidden}}
.fill{{position:absolute;inset:0;background:
  repeating-linear-gradient(-45deg, rgba(28,28,24,.075) 0 1px, rgba(0,0,0,0) 1px 13px),
  radial-gradient(120% 90% at 50% 42%, #fbf7ec 0%, #efe6d2 100%)}}
.frame{{position:absolute;inset:44px;border:3px solid #1c1c18}}
.frame2{{position:absolute;inset:58px;border:1px solid #1c1c18;opacity:.55}}
.mark{{position:absolute;inset:0;display:grid;place-items:center;
  font-family:'Naskh',serif;font-size:430px;line-height:.9;color:#8a1c1c;opacity:.30}}
.top{{position:absolute;top:76px;inset-inline:86px;display:flex;justify-content:space-between;
  align-items:baseline;font-family:'PlexAr',sans-serif}}
.brand{{font-weight:700;font-size:27px;color:#1c1c18}}
.kicker{{font-weight:700;font-size:25px;color:#8a1c1c;letter-spacing:1px}}
.bottom{{position:absolute;bottom:74px;inset-inline:86px;display:flex;justify-content:space-between;
  align-items:baseline;font-family:'PlexAr',sans-serif;border-top:1px solid #1c1c18;padding-top:14px}}
.date{{font-weight:400;font-size:22px;color:#4a4a42}}
.note{{font-weight:400;font-size:18px;color:#6f6a60}}
</style></head><body><div class="plate">
<div class="fill"></div>
<div class="mark">ع</div>
<div class="frame"></div><div class="frame2"></div>
<div class="top"><span class="kicker">{kicker}</span><span class="brand">على رأس كل دقيقة</span></div>
<div class="bottom"><span class="note">لوحة مصممة — بدون صورة مرخّصة</span></div>
</div></body></html>"""


ALT_MAX = 125
# علامات تنصيص بتتشال من الألت خالص. الاقتباس المزدوج بس — مش الأبوستروف،
# لأن «L'interrupteur» و«Canva'nın» محتاجينها.
_QUOTES = ("\u00ab", "\u00bb", "\u201c", "\u201d", '"', "\u00ab", "\u00bb")


def _clean_alt(s):
    """نص واحد، بلا علامات تنصيص، وبيبدأ بحرف أو رقم.

    main ٢/١: الألت كان بيبدأ بـ`»` مقفولة من غير فتح، لأن العنوان نفسه فيه «…»
    والمولّد القديم كان بيحط العنوان في الأول. الحل: التنصيص بيتشال من **كل**
    النص مش من أوله بس — `»` ملهاش `«` قبلها مش بتنضف لو شيلنا الأول بس.
    """
    s = re.sub(r"\s+", " ", (s or "")).strip()
    for q in _QUOTES:
        s = s.replace(q, "")
    s = s.lstrip("\u2026\u2014\u2013-:\u060c,\u061b. \u2018\u2019'")
    return re.sub(r"\s+", " ", s).strip()


def _clip_alt(s):
    """قص على ١٢٥ حرف على حد كلمة كاملة — وأقصر أحسن من مقطوع في نص جملة."""
    if len(s) <= ALT_MAX:
        return s
    cut = s[:ALT_MAX]
    m = max(cut.rfind("\u060c"), cut.rfind("\u061b"), cut.rfind(","), cut.rfind(": "))
    if m >= 60:
        return _clean_alt(cut[:m])
    sp = cut.rfind(" ")
    return _clean_alt(cut[:sp] if sp >= 60 else cut)


def alt_from(rec):
    """ألت الصورة من المقال نفسه — وصف، مش عنوان مكرر، وبحد ١٢٥ حرف.

    main ٢/١: (١) العنوان بيتقرا في الـH1، فالألت يوصف الصورة. (٢) الألت الطويل
    بيتقص على حد كلمة. (٣) التنصيص بيتشال كله. (٤) مفيش ألت بيبدأ بعنوان المقال.
    """
    ar = (rec.get("langs") or {}).get("ar") or {}
    title = _clean_alt(ar.get("title") or rec.get("title") or "")
    body = ar.get("body") or []
    cand = ""
    for para in body:
        p = _clean_alt(para)
        if len(p) >= 60:
            cand = p
            break
    if not cand:
        cand = title
    out = ""
    for sen in re.split(r"(?<=[.!\u061f])\s+", cand)[:3]:
        sen = _clean_alt(sen)
        if title and sen.startswith(title):
            sen = _clean_alt(sen[len(title):].lstrip(":\u060c \u2014-"))
        if len(sen) >= 40:
            out = sen
            break
        if not out:
            out = sen
    if not out or out == title:
        for para in body[1:4]:
            p = _clean_alt(para)
            if len(p) >= 60 and not p.startswith(title):
                out = _clean_alt(re.split(r"(?<=[.!\u061f])\s+", p)[0])
                break
    return _clip_alt(out) or title


PLATE_VERSION = "v2"


def template_fingerprint():
    import hashlib
    h = hashlib.sha1()
    h.update(PLATE_VERSION.encode("utf-8"))
    h.update(HTML.encode("utf-8"))
    return h.hexdigest()[:12]


def needs_redraw(rec, site):
    """True لو اللوحة على القرص اتولدت بنسخة قالب غير الحالية."""
    slug = (rec or {}).get("slug") or ""
    if not slug:
        return False
    try:
        c = json.load(open(os.path.join(site, "img", "credits.json"), encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return False
    e = c.get(slug) or {}
    # ٢/١: «designed» لوحده مش دليل — ١٠ سجلات شايلة designed:true وصورتها الحقيقية
    # من ويكيميديا (license CC + page commons). الدليل هو تعليق اللوحة نفسها.
    if not ((e.get("credit") or "").startswith("لوحة مصممة")
            or (e.get("license") or "") == "لوحة مصممة من الموقع"):
        return False
    return e.get("plate_fp") != template_fingerprint()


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
    """يرسم اللوحة ويحدّث سجل الخبر. نفس توقيع images.py القديم."""
    slug = rec["slug"]
    imgdir = os.path.join(site, "img")
    fonts = os.path.join(site, "fonts")
    # ٢/١ (main): التاريخ اتشال من اللوحة. لوحة القسم بتتستخدم على مقالات من أيام مختلفة،
    # فأي تاريخ مطبوع عليها غلط بالتعريف — وبعد شهر بيبقى تاريخ قديم على مقال جديد.
    html = HTML.format(fonts=fonts, kicker=AR.get(rec.get("field"), "عالم"))
    tmp = tempfile.mkdtemp()
    hp = os.path.join(tmp, "plate.html")
    open(hp, "w", encoding="utf-8").write(html)
    png = os.path.join(tmp, "plate.png")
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
    credits[slug] = {"license": "لوحة مصممة من الموقع", "page": "",
                     "plate_fp": template_fingerprint(), "plate_version": PLATE_VERSION,
                     "artist": "على رأس كل دقيقة",
                     "credit": "لوحة مصممة — بدون صورة مرخّصة",
                     "widths": [1200, 800, 400], "files": files, "designed": True}
    json.dump(credits, open(credits_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    img = rec.get("image") or {}
    img.update({"src": f"img/{slug}-1200.webp",
                "alt": alt_from(rec),
                "credit": "لوحة مصممة — بدون صورة مرخّصة",
                "license": "لوحة مصممة من الموقع", "source_page": "", "fallback": True})
    rec["image"] = img
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--story", default=None)
    ap.add_argument("--all-panels", action="store_true")
    ap.add_argument("--slugs", default=None, help="comma separated")
    ap.add_argument("--site", default=os.path.join(ROOT, "site"))
    args = ap.parse_args()
    site = os.path.abspath(args.site)
    binary = chrome()
    if not binary:
        print("  ! مفيش Chrome — مش هينفع أرسم اللوحات")
        return 1

    ed = os.path.join(ROOT, "src", "editorial")
    paths = []
    if args.story:
        paths = [args.story]
    elif args.slugs:
        want = [x.strip() for x in args.slugs.split(",")]
        for fn in sorted(os.listdir(ed)):
            if fn.endswith(".json") and json.load(open(os.path.join(ed, fn), encoding="utf-8")).get("slug") in want:
                paths.append(os.path.join(ed, fn))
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
    print(f"لوحات مرسومة: {done}/{len(paths)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
