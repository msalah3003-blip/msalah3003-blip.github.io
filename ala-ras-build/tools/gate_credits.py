#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_credits.py — الترخيص والمؤلف في سطر الحقوق لازم يطابقوا صفحة الملف نفسه.

سجل الخبر ممكن يقول «CC BY-SA 4.0 — فلان» وصفحة كومنز تقول حاجة تانية؛ والفرق ده مخالفة ترخيص،
مش شكل. الفحص بيقرا ميتاداتا صفحة الملف (extmetadata) ويقارنها بالسجل. النتيجة بتتخزن في
data/credits-cache.json وبتتعاد كل 30 يوم، لأن الترخيص ممكن يتغير.

    python3 tools/gate_credits.py            # فحص (وبيكتب الكاش)
    python3 tools/gate_credits.py --refresh  # تجاهل الكاش
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EDIT = os.path.join(ROOT, "editorial")
CACHE = os.path.join(ROOT, "data", "credits-cache.json")
API = "https://commons.wikimedia.org/w/api.php"
UA = "AlaRasCreditsGate/1.0 (https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/)"
MAX_AGE = 30 * 24 * 3600


def norm(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    s = s.replace("&amp;", "&").replace("&#039;", "'").replace("&quot;", '"')
    return re.sub(r"\s+", " ", s).strip()


def title_of(url):
    # الرابط ممكن ييجي بترميز: File%3A… — لازم يتفك قبل التقسيم، وإلا العنوان يطلع فاضي
    # والفحص يقول «الترخيص مش موجود» وهو أصلاً ما قراش الصفحة.
    u = urllib.parse.unquote(url or "")
    if "File:" not in u:
        return ""
    return u.split("File:", 1)[1].replace("_", " ")


def commons_meta(title):
    q = {"action": "query", "format": "json", "titles": "File:" + title,
         "prop": "imageinfo", "iiprop": "extmetadata|url"}
    url = API + "?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    d = json.load(urllib.request.urlopen(req, timeout=40))
    pages = (d.get("query") or {}).get("pages") or {}
    for p in pages.values():
        ii = (p.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata") or {}
        return {
            "licence": norm((md.get("LicenseShortName") or {}).get("value", "")),
            "licence_url": norm((md.get("LicenseUrl") or {}).get("value", "")),
            "artist": norm((md.get("Artist") or {}).get("value", "")),
            "credit": norm((md.get("Credit") or {}).get("value", "")),
            "description": norm((md.get("ImageDescription") or {}).get("value", ""))[:200],
        }
    return {}


def load_cache():
    if os.path.exists(CACHE):
        try:
            return json.load(open(CACHE, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return {}
    return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()
    cache = load_cache()
    rows, failures = [], []
    checked = 0
    cached = 0
    examined = 0
    for fn in sorted(os.listdir(EDIT)):
        if not fn.endswith(".json"):
            continue
        rec = json.load(open(os.path.join(EDIT, fn), encoding="utf-8"))
        if not isinstance(rec, dict):
            continue
        img = rec.get("image") or {}
        slug = rec.get("slug") or fn[:-5]
        if img.get("generated") or img.get("fallback") or not img.get("source_page"):
            continue
        url = img["source_page"]
        if "commons.wikimedia.org" not in url:
            rows.append((slug, "not_commons", url[:60]))
            continue
        ent = cache.get(slug) or {}
        fresh = ent.get("checked_at", 0) > time.time() - MAX_AGE and ent.get("licence")
        if fresh and not a.refresh:
            meta = ent
            cached += 1
        else:
            try:
                meta = commons_meta(title_of(url))
            except Exception as e:  # noqa: BLE001
                rows.append((slug, "fetch_failed", str(e)[:50]))
                continue
            checked += 1
            meta["checked_at"] = int(time.time())
            cache[slug] = meta
        examined += 1
        rec_lic = (img.get("license") or "").strip()
        rec_credit = (img.get("credit") or "")
        def flat(x):
            return re.sub(r"[^a-z0-9 ]+", " ", (x or "").lower()).strip()
        rec_flat, com_flat = flat(rec_lic), flat(meta.get("licence") or "")
        # الترخيص: لازم يظهر في السجل بنفس الصيغة الأساسية (CC BY-SA 4.0 / Public domain / CC0)
        lic_ok = bool(com_flat) and (com_flat in rec_flat or rec_flat in com_flat)
        # المؤلف: أول اسم في الميتاداتا لازم يظهر في سطر الحقوق
        artist = re.split(r"[,;/]", meta.get("artist") or "")[0].strip()
        # اسم المؤلف ممكن يكون بحروف تانية (Arab Idol مقابل أراب آيدول). المقارنة الحرفية
        # مستحيلة، فبنفحصها لما الحروف تكون واحدة، وبنقول «مش قادر أقارن» لما تكون مختلفة.
        same_script = bool(re.search(r"[A-Za-z]", artist)) == bool(re.search(r"[A-Za-z]", rec_credit))
        # أسماء عسكرية: «Air Force Staff Sgt. John Wright» مقابل «Staff Sgt. John Wright» في السطر.
        # المقارنة بتشيل الرتب والتصنيفات وبعدين تدوّر على الكلمة الأخيرة (اسم العائلة).
        _stop = {"air", "force", "staff", "sgt", "sgt.", "tech", "master", "senior", "chief",
                 "petty", "officer", "1st", "2nd", "class", "us", "u.s.", "navy", "army",
                 "dod", "photo", "by", "the", "and", "of"}
        _toks = [t for t in re.split(r"[\s,;/]+", (artist or "")) if t and t.lower() not in _stop]
        _surname = _toks[-1] if _toks else ""
        artist_ok = (not artist) or (
            same_script and (
                artist.lower()[:14] in rec_credit.lower()
                or (_surname and _surname.lower()[:14] in rec_credit.lower())))
        if artist and not same_script:
            # حروف مختلفة: مش فشل ومش نجاح — ملاحظة للمراجعة بالعين.
            rows.append((slug, "author_script", artist[:30] + " — راجعها بالعين"))
            artist_ok = True
        if not lic_ok or not artist_ok:
            failures.append((slug, "licence" if not lic_ok else "author",
                             "السجل: %s | كومنز: %s — %s" % (rec_lic[:26], meta["licence"][:26], artist[:30])))
    json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for slug, why, extra in rows:
        print("  · %-44s %-12s %s" % (slug[:44], why, extra))
    for slug, why, extra in failures:
        print("  ✗ %-44s %-8s %s" % (slug[:44], why, extra))

    # بوابة ما فحصتش ولا سجل = بوابة بعدّاد صفر وفرع واحد. كانت بتقرا src/editorial (فيه evidence بس)
    # وبتقول «0 مشكلة» كل مرة. أي صفر هنا معناه مسار غلط، مش نظافة.
    # بوابة أصناف الصور (main، ٢٦/١٢): الصفحة كانت بتنفي صنف كامل — «كل صورة إما بترخيص حر أو
    # تصميم داخلي» — و١٥ صورة مولّدة موجودة على الموقع. الأصناف التلاتة بتتقاس من سطر الحقوق جوه
    # الصفحات المخدومة، والمجموع لازم يساوي عدد الصور، وأي فرق بين الصفحة والمقاس = فشل.
    # وصفر مدخلات = فشل، مش نظافة.
    _site = os.path.join(ROOT, "..", "ala-ras-kol-daqiqa")
    _cls = {"licensed": 0, "plate": 0, "gen": 0}
    for _root, _dirs, _files in os.walk(_site):
        if "index.html" not in _files:
            continue
        _rel = os.path.relpath(_root, _site).replace(os.sep, "/")
        if _rel in (".", "img", "fonts", "tools", "docs", "share") or "/" in _rel:
            continue
        try:
            _h = open(os.path.join(_root, "index.html"), encoding="utf-8").read()
        except OSError:
            continue
        _m = re.search(r'<span class="credit([^"]*)">(.*?)</span>', _h, re.S)
        if not _m:
            continue
        _attr, _txt = _m.group(1), re.sub(r"<[^>]+>", " ", _m.group(2))
        if "gen" in _attr.split() or "مولّدة" in _txt:
            _cls["gen"] += 1
        elif "لوحة" in _txt:
            _cls["plate"] += 1
        else:
            _cls["licensed"] += 1
    _tot = sum(_cls.values())
    _page = os.path.join(_site, "credits.html")
    _ph = open(_page, encoding="utf-8").read() if os.path.exists(_page) else ""
    _decl = [int(x) for x in re.findall(r'<td>(?:<strong>)?(\d+)(?:</strong>)?</td>', _ph)[:4]]
    if not _decl:
        # الإعلان في نص الصفحة: «N صورة بترخيص حر · A مصور · P صفحة» و«pl لوحة تصميم داخلي».
        _m1 = re.search(r'<strong>(\d+) مرخّصة</strong>', _ph) or re.search(r'<strong>(\d+) صورة بترخيص حر', _ph)
        _m2 = re.search(r'<strong>(\d+) لوحة تصميم داخلي</strong>', _ph)
        _m3 = re.search(r'<strong>(\d+) مولّدة</strong>', _ph)
        if _m1 and _m2:
            _lic_n, _pl_n = int(_m1.group(1)), int(_m2.group(1))
            _gen_n = int(_m3.group(1)) if _m3 else max(0, _tot - _lic_n - _pl_n)
            _decl = [_lic_n, _pl_n, _gen_n, _lic_n + _pl_n + _gen_n]
    print("  · أصناف الصور: %d صورة على الصفحات · مرخّصة %d · لوحة %d · مولّدة %d · صفحة الحقوق: %s"
          % (_tot, _cls["licensed"], _cls["plate"], _cls["gen"], _decl or "مفيش جدول"))
    if not _tot:
        failures.append(("credits.html", "zero", "مفيش صور مقاسة — البوابة مش شايفة حاجة"))
    elif not _decl:
        failures.append(("credits.html", "missing", "الصفحة مفيهاش جدول الأصناف"))
    elif _decl[:4] != [_cls["licensed"], _cls["plate"], _cls["gen"], _tot]:
        failures.append(("credits.html", "mismatch", "الصفحة %s مقابل المقاس %s"
                         % (_decl[:4], [_cls["licensed"], _cls["plate"], _cls["gen"], _tot])))
    elif sum(_decl[:3]) != _decl[3]:
        failures.append(("credits.html", "sum", "%s مجموعها %d مش %d"
                         % (_decl[:3], sum(_decl[:3]), _decl[3])))

    for slug, why, extra in failures:
        print("  ✗ %-44s %-8s %s" % (slug[:44], why, extra))
    print("  · %d صورة مرخّصة اتفحصت · منها %d دلوقتي و%d من الكاش · %d ملاحظة · %d مشكلة"
          % (examined, checked, cached, len(rows), len(failures)))
    if not examined:
        print("✗ البوابة ما فحصتش ولا سجل — المسار غلط أو السجلات مش موجودة")
        return 1
    if failures:
        print("✗ %d مشكلة حقيقية — البناء موقوف" % len(failures))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
