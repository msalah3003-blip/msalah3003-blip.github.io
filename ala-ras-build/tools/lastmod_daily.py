#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lastmod_daily.py — سجل يومي لـlastmod كل صفحة مخدومة، عشان إعادة الكتابة تبقى قابلة للإثبات.

main، ٣١/١٢ ٠٩:٤٨ (بند ٣): المراجع مش قادر يثبت إن الصفحة ما اتغيرتش بعد النشر من غير
سجل يوم بيوم. `data/lastmod.json` بيتكتب من build_seo وبيمسك الصفحات اللي محتواها اتغيّر بس
(٤٤ مدخل)، فهو مش سجل كامل.

الملف الناتج: `data/lastmod-daily/<YYYY-MM-DD>.json`
  {"at": "<UTC>", "pages": {"<slug>": {"lastmod": "YYYY-MM-DD", "hash": "<12 hex>",
                                        "published": "YYYY-MM-DD" | null, "bytes": N}}}
- `lastmod`: من JSON-LD (`dateModified`) لو موجود، وإلا تاريخ آخر تعديل للملف.
- `hash`: sha256 للمحتوى كامل — أي إعادة كتابة بتغيّر الهاش حتى لو التاريخ اتزوّر.
- المقارنة بين ملفين متتاليين بتقول أي صفحة اتغير محتواها في اليوم ده.

    python3 tools/lastmod_daily.py            # يكتب ملف النهاردة
    python3 tools/lastmod_daily.py --check    # يقارن بآخر ملف ويطبع اللي اتغيّر
"""
import argparse
import datetime
import glob
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SITE = os.path.abspath(os.path.join(ROOT, "..", "ala-ras-kol-daqiqa"))
OUT = os.path.join(ROOT, "data", "lastmod-daily")


def pages():
    for d in sorted(os.listdir(SITE)):
        p = os.path.join(SITE, d, "index.html")
        if os.path.isdir(os.path.join(SITE, d)) and os.path.exists(p):
            yield d, p
    en = os.path.join(SITE, "en")
    if os.path.isdir(en):
        for d in sorted(os.listdir(en)):
            p = os.path.join(en, d, "index.html")
            if os.path.exists(p):
                yield "en/" + d, p


def meta(html, path):
    m = re.search(r'"dateModified"\s*:\s*"([0-9]{4}-[0-9]{2}-[0-9]{2})', html)
    if not m:
        m = re.search(r'"datePublished"\s*:\s*"([0-9]{4}-[0-9]{2}-[0-9]{2})', html)
    lastmod = m.group(1) if m else datetime.date.fromtimestamp(
        os.path.getmtime(path)).isoformat()
    mp = re.search(r'"datePublished"\s*:\s*"([0-9]{4}-[0-9]{2}-[0-9]{2})', html)
    return lastmod, (mp.group(1) if mp else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if not os.path.isdir(SITE):
        print("lastmod_daily: المسار مش موجود — %s" % SITE)
        return 2
    today = datetime.date.today().isoformat()
    rows = {}
    for slug, path in pages():
        raw = open(path, "rb").read()
        html = raw.decode("utf-8", "replace")
        lm, pub = meta(html, path)
        rows[slug] = {"lastmod": lm, "hash": hashlib.sha256(raw).hexdigest()[:12],
                      "published": pub, "bytes": len(raw)}
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, today + ".json")
    if a.check:
        prev = sorted(glob.glob(os.path.join(OUT, "*.json")))
        prev = [p for p in prev if os.path.basename(p)[:10] < today]
        if not prev:
            print("lastmod_daily: مفيش ملف سابق — أول يوم، مفيش مقارنة")
            return 0
        old = json.load(open(prev[-1], encoding="utf-8")).get("pages") or {}
        changed = [s for s, v in rows.items() if s in old and old[s].get("hash") != v["hash"]]
        new = [s for s in rows if s not in old]
        gone = [s for s in old if s not in rows]
        print("lastmod_daily: مقارنة بـ%s · %d صفحة · متغيّرة %d · جديدة %d · اختفت %d"
              % (os.path.basename(prev[-1]), len(rows), len(changed), len(new), len(gone)))
        for s in changed[:10]:
            print("  ~ %s" % s)
        return 0
    json.dump({"at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "pages": rows}, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("lastmod_daily: %d صفحة → %s" % (len(rows), os.path.relpath(path, ROOT)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
