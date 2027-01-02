#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""images.py — مكتب الصور: صورة مرخّصة من ويكيميديا كومنز لكل خبر، أو البديل المصمم.

    python3 tools/images.py --story src/stories/<slug>.json --site site

القواعد: CC0 / ملك عام / CC BY / CC BY-SA بس. أي NC أو ND أو «استخدام عادل» بيتسقط.
المخرجات: img/<slug>-400/800/1200.webp + img/credits.json + بيانات الحقوق في ملف القصة.
لو مفيش صورة نضيفة، مفيش صورة بتتحط — القالب بيرسم لوحة البديل بنفسه.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

import subprocess

from PIL import Image, ImageFilter, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
API = "https://commons.wikimedia.org/w/api.php"
UA = "AlaRasPictureDesk/1.0 (https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/)"
WIDTHS = (1200, 800, 400)
RATIO = 3 / 2

GOOD_PREFIX = ("cc0", "cc by", "cc-by", "attribution", "public domain", "pd-", "pd ",
               "no restrictions", "no known copyright", "copyrighted free use", "pd")
BAD = re.compile(r"(\bnc\b|-nc|non[- ]?commercial|\bnd\b|-nd|no ?deriv|fair use|non[- ]free)", re.I)


def licence_ok(lic):
    if not lic or BAD.search(lic):
        return False
    return lic.lower().strip().startswith(GOOD_PREFIX)


def api(params, tries=4):
    params = dict(params)
    params.setdefault("format", "json")
    url = API + "?" + urllib.parse.urlencode(params)
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            return json.load(urllib.request.urlopen(req, timeout=40))
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 * (i + 1))
    raise last


def clean(html):
    if not html:
        return ""
    txt = re.sub(r"<[^>]+>", "", html)
    txt = (txt.replace("&amp;", "&").replace("&quot;", '"').replace("&#039;", "'")
              .replace("&nbsp;", " ").replace("&lt;", "<").replace("&gt;", ">"))
    return re.sub(r"\s+", " ", txt).strip()


def search(query, limit=12):
    d = api({
        "action": "query", "generator": "search", "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": 6, "gsrlimit": limit, "prop": "imageinfo",
        "iiprop": "url|size|extmetadata|mime", "iiurlwidth": 1800,
    })
    out = []
    for page in (d.get("query", {}).get("pages") or {}).values():
        ii = (page.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata") or {}
        lic = clean(md.get("LicenseShortName", {}).get("value", "")) or \
              clean(md.get("License", {}).get("value", ""))
        if not licence_ok(lic):
            continue
        w, h = ii.get("width") or 0, ii.get("height") or 0
        if w < 700 or h < 400:
            continue
        if w / max(1, h) > 3.2 or h / max(1, w) > 2.2:
            continue
        out.append({
            "title": page.get("title", ""),
            "page": ii.get("descriptionurl") or "",
            "url": ii.get("thumburl") or ii.get("url"),
            "full": ii.get("url"),
            "width": w, "height": h,
            "license": lic,
            "artist": clean(md.get("Artist", {}).get("value", ""))[:120],
            "credit": clean(md.get("Credit", {}).get("value", ""))[:160],
            "date": clean(md.get("DateTimeOriginal", {}).get("value", "")) or
                    clean(md.get("DateTime", {}).get("value", "")),
        })
    return out


def shot_date(cand):
    """تاريخ التقاط الصورة: من الميتاداتا، وإلا من تصنيفات كومنز (YYYY in ...)."""
    raw = (cand.get("date") or "").strip()
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", raw) or re.search(r"(\d{4})-(\d{2})", raw)
    if m:
        parts = [int(x) for x in m.groups()] + [1] * (3 - len(m.groups()))
        try:
            return __import__("datetime").date(parts[0], parts[1], parts[2])
        except ValueError:
            pass
    for c in cand.get("categories") or []:
        mm = re.search(r"(\d{4}) in ", c)
        if mm:
            try:
                return __import__("datetime").date(int(mm.group(1)), 1, 1)
            except ValueError:
                pass
    return None


def caption_from(cand):
    """التعليق من موضوع الصورة نفسها. لو الموضوع مش معروف، مفيش تعليق — مش وسم الخبر."""
    title = (cand.get("title") or "")
    name = re.sub(r"^File:", "", title)
    name = re.sub(r"\.(jpe?g|png|webp|tiff?|gif)$", "", name, flags=re.I).replace("_", " ").strip()
    who = (cand.get("artist") or "").strip()
    if not name and not who:
        return "", ""
    when = date_human(shot_date(cand)) if name else ""
    head = ("صورة: " + name + (("، " + when) if when else "")) if name else ""
    tail = " — ".join([p for p in (who, cand.get("license") or "") if p])
    cap = (head + (" — " + tail if tail else "")).strip(" ،—")
    alt = ("صورة: " + name) if name else ""
    return cap, alt


def date_human(d):
    if not d:
        return ""
    months = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
              "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
    return f"{months[d.month-1]} {d.year}"


# ---------------------------------------------------------------- كشف العلامات المطبوعة

BAD_META = re.compile(
    r"(al[- ]?manar|al[- ]?arabiya|aljazeera|al jazeera|russia today|sky news|cnn|bbc|mbc|"
    r"farsnews|tasnim|irna|isna|mehrnews|mehr news|press tv|al[- ]?alam|"
    r"watermark|logo|screenshot|screen shot|television|tv channel|broadcast|"
    r"قناة|المنار|العربية|الجزيرة|فارس|تسنيم|إرنا|روسيا اليوم|سكاي نيوز|شعار|علامة مائية|لقطة شاشة|تلفزيون)", re.I)


def categories_of(title):
    d = api({"action": "query", "titles": title, "prop": "categories", "cllimit": 50})
    out = []
    for page in (d.get("query", {}).get("pages") or {}).values():
        for c in page.get("categories") or []:
            out.append(c.get("title", "").replace("Category:", ""))
    return out


def overlay_meta(cand):
    """علامة من ناحية الوصف/التصنيفات على كومنز."""
    blob = " ".join([cand.get("title", ""), cand.get("credit", ""), cand.get("artist", "")] +
                    cand.get("categories", []))
    m = BAD_META.search(blob)
    return f"metadata:{m.group(0)}" if m else None


def _corner_boxes(w, h):
    cw, ch = int(w * 0.40), int(h * 0.22)
    return {
        "tl": (0, 0, cw, ch),
        "tr": (w - cw, 0, w, ch),
        "bl": (0, h - ch, cw, h),
        "br": (w - cw, h - ch, w, h),
    }


def _ocr_words(path, psm="11"):
    """كلمات لاتينية بثقة عالية — النص المطبوع على الصورة بيتكشف كده."""
    try:
        out = subprocess.run(["tesseract", path, "stdout", "-l", "eng", "--psm", psm, "tsv"],
                             capture_output=True, text=True, timeout=25).stdout
    except Exception:
        return []
    words = []
    for row in out.strip().splitlines()[1:]:
        r = row.split("\t")
        if len(r) > 11 and r[11].strip() and r[11].isascii() and len(r[11]) >= 3:
            try:
                conf = float(r[10])
            except ValueError:
                conf = 0
            if conf > 60:
                words.append(r[11])
    return words


def overlay_pixels(im):
    """علامة محروقة: لوجو أو نص في ركن الصورة (OCR لاتيني + كثافة حدود)."""
    g = im.convert("L")
    edges = g.filter(ImageFilter.FIND_EDGES)
    small = list(edges.resize((80, 80)).getdata())
    global_mean = (sum(small) / len(small)) or 1.0
    reasons = []
    for name, box in _corner_boxes(g.width, g.height).items():
        reg = edges.crop(box)
        px = list(reg.getdata())
        mean = sum(px) / max(1, len(px))
        crop = g.crop(box)
        gpx = list(crop.getdata())
        gm = sum(gpx) / max(1, len(gpx))
        var = (sum((x - gm) ** 2 for x in gpx) / max(1, len(gpx))) ** 0.5
        crop = crop.resize((crop.width * 2, crop.height * 2), Image.LANCZOS)
        tmp = f"/tmp/ocr_{name}.png"
        crop.save(tmp)
        words = _ocr_words(tmp)
        if words:
            reasons.append(f"corner_text:{name}:{' '.join(words[:3])}")
        elif mean > global_mean * 2.4 and var > 26:
            reasons.append(f"corner_edge:{name}:{mean:.1f}/{global_mean:.1f}")
    return "; ".join(reasons) if reasons else None


def _ocr_full(path):
    """OCR على الصورة كلها: بيرجّع (عدد الكلمات، نسبة مساحة النص)."""
    try:
        out = subprocess.run(["tesseract", path, "stdout", "-l", "eng", "--psm", "3", "tsv"],
                             capture_output=True, text=True, timeout=40).stdout
    except Exception:  # noqa: BLE001
        return 0, 0.0
    words, area = 0, 0
    for row in out.strip().splitlines()[1:]:
        r = row.split("\t")
        if len(r) < 12 or not r[11].strip():
            continue
        try:
            conf = float(r[10])
            w, h = int(r[8]), int(r[9])
        except ValueError:
            continue
        if conf > 60:
            words += 1
            area += w * h
    return words, area


def poster_signals(im):
    """إشارات إن الصورة تصميم/بوستر مش صورة فوتوغرافية.

    القاعدة: إشارتين مع بعض = رفض، أو بلوك نص كبير لوحده = رفض.
    """
    signals = []
    w, h = im.size
    total = float(w * h)

    # 1) مساحات لون مسطحة كبيرة (جرافيك مصمم)
    small = im.convert("RGB").resize((160, 160))
    q = small.quantize(colors=8)
    palette = q.getpalette() or []
    counts = sorted(q.getcolors() or [], reverse=True)
    if counts:
        top_share = counts[0][0] / 25600.0
        if top_share > 0.38:
            signals.append(f"flat_regions:{top_share:.2f}")

    # 2) نص على مستوى الصورة (عنوان كبير في أي مكان، مش في الركن بس)
    tmp = "/tmp/poster_ocr.png"
    im.convert("L").save(tmp)
    words, area = _ocr_full(tmp)
    text_ratio = area / total
    if words >= 8 and text_ratio > 0.015:
        signals.append(f"text_block:{words}w/{text_ratio:.3f}")
    elif words >= 14:
        signals.append(f"text_heavy:{words}w")

    # 3) تشبّع عالي مع مساحات مسطحة = بوستر
    hsv = im.convert("HSV").resize((120, 120))
    px = list(hsv.getdata())
    mean_s = sum(p[1] for p in px) / max(1, len(px))
    if mean_s > 115 and any(x.startswith("flat_regions") for x in signals):
        signals.append(f"saturation:{mean_s:.0f}")

    # 4) مقاسات كروت السوشيال
    ratio = w / float(h)
    social = {(1200, 630), (1080, 1080), (1080, 1920), (1200, 1200), (1280, 720), (1920, 1080)}
    if (w, h) in social or abs(ratio - 1200 / 630.0) < 0.02:
        signals.append(f"social_dims:{w}x{h}")

    return signals


def is_photograph(im):
    """بترجّع سبب الرفض لو الصورة مش فوتوغرافية، وإلا None."""
    sig = poster_signals(im)
    if not sig:
        return None
    hard = [x for x in sig if x.startswith(("text_block", "text_heavy"))]
    if hard or len(sig) >= 2:
        return "not_a_photograph:" + ";".join(sig)
    return None


def crop_3x2(im, focus=0.5):
    w, h = im.size
    if w / h > RATIO:
        nw = int(round(h * RATIO))
        left = (w - nw) // 2
        box = (left, 0, left + nw, h)
    else:
        nh = int(round(w / RATIO))
        top = int(round((h - nh) * focus))
        box = (0, top, w, top + nh)
    return im.crop(box)


def build(story, site, chars=0):
    slug = story["slug"]
    if "langs" in story:
        story.setdefault("title", ((story.get("langs") or {}).get("ar") or {}).get("title", slug))
    imgdir = os.path.join(site, "img")
    os.makedirs(imgdir, exist_ok=True)
    cred_path = os.path.join(imgdir, "credits.json")
    credits = json.load(open(cred_path, encoding="utf-8")) if os.path.exists(cred_path) else {}

    if story.get("_force_fallback"):
        queries, place_queries = [], []
    else:
        queries = story.get("img_queries") or []
        place_queries = story.get("img_place_queries") or []
    place_name = story.get("img_place") or ""
    if not queries and not story.get("_force_fallback"):
        queries = [story["title"]]
    try:
        pub = __import__("datetime").date.fromisoformat((story.get("published_at") or "")[:10])
    except ValueError:
        pub = __import__("datetime").date.today()
    same_event_days = int(story.get("img_same_event_days", 21))
    lum_floor = float(story.get("img_lum_floor", 70))

    rejected_path = os.path.join(ROOT, "data", "image-rejections.jsonl")
    picked, rejected, tier = None, [], None

    def luminance(im):
        g = im.convert("L").resize((64, 64))
        px = list(g.getdata())
        return sum(px) / max(1, len(px))

    def try_query(q, want=3):
        """بيرجّع مرشحين نضيفين (علامة + نص) ومعاهم سطوع الصورة."""
        clean = []
        for cand in search(q):
            cand["categories"] = categories_of(cand["title"])
            why = overlay_meta(cand)
            if why:
                rejected.append({"slug": slug, "title": cand["title"], "why": why})
                continue
            try:
                req = urllib.request.Request(cand["url"], headers={"User-Agent": UA})
                probe = f"/tmp/probe_{slug}.jpg"
                open(probe, "wb").write(urllib.request.urlopen(req, timeout=60).read())
                im = Image.open(probe).convert("RGB")
                why = overlay_pixels(im) or is_photograph(im)
                lum = luminance(im)
            except Exception as e:  # noqa: BLE001
                why, lum = f"probe_failed:{str(e)[:40]}", 0
            if why:
                rejected.append({"slug": slug, "title": cand["title"], "why": why})
                continue
            cand["lum"] = round(lum, 1)
            clean.append(cand)
            if len(clean) >= want:
                break
        return clean

    def pick_best(cands):
        """أرضية سطوع: صورة نضيفة ومضيئة بتغلب صورة نضيفة ومظلمة."""
        if not cands:
            return None
        bright = [c for c in cands if c.get("lum", 0) >= lum_floor]
        pool = bright or cands
        pool.sort(key=lambda c: (c.get("lum", 0), c.get("width", 0)), reverse=True)
        if not bright:
            rejected.append({"slug": slug, "title": pool[0]["title"],
                             "why": f"below_brightness_floor:{pool[0].get('lum')} < {lum_floor} (used as last resort)"})
        return pool[0]

    # 1) صورة نظيفة لنفس الحدث، في نفس الأسبوع
    for q in queries:
        for cand in try_query(q):
            d = shot_date(cand)
            if d and abs((d - pub).days) <= same_event_days:
                picked, tier = cand, "same_event"
                break
            rejected.append({"slug": slug, "title": cand["title"],
                             "why": f"not_same_event:{d or 'undated'} vs {pub}"})
        if picked:
            break

    # 2) إطار محايد للمكان/المؤسسة — بشرط إنه يخص المكان فعلاً
    def relevant(cand, q):
        words = [w for w in re.split(r"\W+", q.lower()) if len(w) > 3]
        blob = (cand.get("title", "") + " " + " ".join(cand.get("categories") or [])).lower()
        return any(w in blob for w in words)

    if not picked:
        for q in place_queries:
            cand = pick_best(try_query(q))
            if not cand:
                continue
            if not relevant(cand, q):
                rejected.append({"slug": slug, "title": cand["title"],
                                 "why": f"off_topic_place_frame:{q}"})
                continue
            picked, tier = cand, "place"
            break

    if rejected:
        os.makedirs(os.path.dirname(rejected_path), exist_ok=True)
        with open(rejected_path, "a", encoding="utf-8") as f:
            for r in rejected:
                f.write(json.dumps(dict(r, at=__import__("datetime").datetime.now().isoformat(timespec="seconds")),
                                   ensure_ascii=False) + "\n")
        print(f"  · {slug}: رفضت {len(rejected)} صورة — مسجّلة في data/image-rejections.jsonl")

    if not picked:
        # مفيش صورة نضيفة: بطاقة طباعية خاصة بالخبر (وأحسن من لوحة عامة)
        try:
            import story_card
            _bin = story_card.chrome()
            if _bin and story_card.build(story, site, _bin):
                print(f"  ✓ {slug}: بطاقة مصممة بعنوان الخبر")
                return story
        except Exception as e:  # noqa: BLE001
            print(f"  · {slug}: تعذّر رسم البطاقة ({str(e)[:40]}) — اللوحة العامة")
        panel = os.path.join(imgdir, "fallback-panel-1200.webp")
        if not os.path.exists(panel):
            print(f"  ! {slug}: لوحة البديل مش موجودة — شغّل tools/make_fallback.py")
        else:
            for w in WIDTHS:
                srcf = os.path.join(imgdir, f"fallback-panel-{w}.webp")
                if os.path.exists(srcf):
                    open(os.path.join(imgdir, f"{slug}-{w}.webp"), "wb").write(open(srcf, "rb").read())
            files = {str(w): f"{slug}-{w}.webp" for w in WIDTHS
                     if os.path.exists(os.path.join(imgdir, f"fallback-panel-{w}.webp"))}
            credits[slug] = {"license": "لوحة بديلة من تصميم الموقع", "page": "",
                             "artist": "على رأس كل دقيقة", "credit": "لوحة بديلة من تصميم الموقع",
                             "widths": sorted(int(w) for w in files), "files": files}
            json.dump(credits, open(cred_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            alt = "لوحة بديلة: لا توجد صورة مرخّصة لهذا الخبر"
            if "langs" in story:
                story["image"] = {"src": f"img/{slug}-1200.webp", "alt": alt,
                                  "credit": "لوحة بديلة من تصميم الموقع — لا توجد صورة مرخّصة لهذا الخبر",
                                  "license": "لوحة بديلة من تصميم الموقع", "source_page": "",
                                  "fallback": True}
            else:
                story["caption"] = "لوحة بديلة من تصميم الموقع — لا توجد صورة مرخّصة لهذا الخبر"
                story["caption_url"] = ""
                story["alt"] = alt
            print(f"  ✓ {slug}: لوحة البديل المصممة")
            return story

    raw = f"/tmp/pd_{slug}"
    req = urllib.request.Request(picked["url"], headers={"User-Agent": UA})
    open(raw, "wb").write(urllib.request.urlopen(req, timeout=120).read())
    im = Image.open(raw)
    im = ImageOps.exif_transpose(im)
    im = im.convert("RGB")
    import treat as _treat
    im = _treat.treat(im, picked["license"], story.get("img_focus", 0.5))

    files = {}
    for w in WIDTHS:
        if im.width < w and w != WIDTHS[0]:
            continue
        h = int(round(w / RATIO))
        r = im.resize((w, h), Image.LANCZOS) if im.width != w else im.resize((w, h), Image.LANCZOS)
        name = f"{slug}-{w}.webp"
        # 800 هو اللي المتصفح بيختاره على موبايل DPR 2، وهو عنصر الـLCP: ترميز أخف ليه
        _q = 82 if w <= 400 else (50 if w == 800 else 82)
        r.save(os.path.join(imgdir, name), "WEBP", quality=_q, method=6)
        files[str(w)] = name
    # ضمان وجود 1200 حتى لو المصدر أصغر (بس من غير ما نكبّر أكتر من اللازم)
    if "1200" not in files:
        h = int(round(1200 / RATIO))
        im.resize((1200, h), Image.LANCZOS).save(os.path.join(imgdir, f"{slug}-1200.webp"),
                                                "WEBP", quality=82, method=5)
        files["1200"] = f"{slug}-1200.webp"

    credits[slug] = {
        "license": picked["license"],
        "page": picked["page"],
        "artist": picked["artist"],
        "credit": picked["credit"],
        "widths": [int(w) for w in files],
        "files": files,
    }
    json.dump(credits, open(cred_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    who = picked["artist"] or picked["credit"] or "ويكيميديا كومنز"
    cap_from_image, alt_from_image = caption_from(picked)
    cap = story.get("caption") or cap_from_image
    default_alt = alt_from_image
    alt = story.get("alt") or story.get("img_alt") or default_alt
    # ٢/١ (main): ألت فاضي على ٣ بوستات النهاردة (منهم 40-250-200) — صورة بلا وصف خالص.
    # الصورة اللي مالهاش اسم في المصدر كانت بترجع ألت ""، والقارئ بيسمع «صورة» وبس.
    # لما الألت يفضل فاضي، بيتكتب من المقال نفسه: العنوان + أول جملة من المتن.
    if not (alt or "").strip():
        try:
            from story_card import alt_from as _alt_from
            alt = _alt_from(story)
        except Exception:
            _ar = (story.get("langs") or {}).get("ar") or {}
            _t = (_ar.get("title") or story.get("title") or "").strip()
            _first = next((x.strip() for x in (_ar.get("body") or []) if len((x or "").strip()) >= 60), "")
            alt = (_t + (": " + _first if _first else "")).strip()[:220]
    if "langs" in story:
        story["image"] = {"src": f"img/{slug}-1200.webp", "alt": alt, "credit": cap,
                          "license": picked["license"], "source_page": picked["page"]}
    else:
        story["caption"] = cap
        story["caption_url"] = picked["page"]
        story["alt"] = alt
    print(f"  ✓ {slug}: {picked['title'][:60]} · {picked['license']} · {files}")
    return story


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--story", required=True)
    ap.add_argument("--site", default=os.path.join(ROOT, "site"))
    ap.add_argument("--force-fallback", action="store_true", help="استخدم اللوحة المصممة من غير بحث")
    args = ap.parse_args()
    story = json.load(open(args.story, encoding="utf-8"))
    if args.force_fallback:
        story["img_queries"] = []
        story["img_place_queries"] = []
        story["_force_fallback"] = True
    story = build(story, args.site)
    json.dump(story, open(args.story, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
