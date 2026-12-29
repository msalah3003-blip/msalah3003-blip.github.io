#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_sitemap_live.py — السايتماب مقابل المخدوم فعلًا (أمر main ٢٩/١٢ ٠٦:٣٥).

البوابة دي **تقارير مش حاجز**:
  - HEAD على كل رابط في الخريطة، ٨ في نفس الوقت، مهلة ٥ ثواني للرابط.
  - 405/403 → إعادة محاولة واحدة بـGET قبل الحكم (فيه سيرفرات بترفض HEAD).
  - 404 → الرابط بيتشال من الخريطة أوتوماتيك، والصف بيتكتب في التقرير.
  - أي كود تاني مش 200 → صف في التقرير، مفيش حذف.
  - شبكة واقعة أو مهلة عامة → «مش متاح»، مش «نضيف».

الاستخدام:
  python3 tools/gate_sitemap_live.py --site ../ala-ras-kol-daqiqa \
      --base-url https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/
خروج: 0 دايمًا (تقرير)، 2 لو الخريطة نفسها مش مقروءة، 3 لو الشبكة مش متاحة.
"""
import argparse
import concurrent.futures as cf
import os
import re
import sys
import urllib.error
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (compatible; ala-ras-sitemap-check/1.0)"}
TIMEOUT = 5
WORKERS = 8


def _code(url, method):
    req = urllib.request.Request(url, headers=UA, method=method)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception as e:  # noqa: BLE001
        return "ERR:%s" % type(e).__name__


def check(url):
    c = _code(url, "HEAD")
    if c in (405, 403):
        c = _code(url, "GET")   # سيرفرات بترفض HEAD — الحكم بعد GET واحد
    return url, c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="../ala-ras-kol-daqiqa")
    ap.add_argument("--base-url", default="https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/")
    ap.add_argument("--sitemap", default="sitemap.xml")
    ap.add_argument("--limit", type=int, default=0, help="اختبر أول N رابط بس (تشخيص سريع)")
    args = ap.parse_args()

    path = os.path.join(args.site, args.sitemap)
    try:
        xml = open(path, encoding="utf-8").read()
    except OSError as e:
        print("✗ الخريطة مش مقروءة: %s" % e)
        return 2
    locs = re.findall(r"<loc>\s*([^<]+?)\s*</loc>", xml)
    if args.limit:
        locs = locs[:args.limit]
    if not locs:
        print("✗ الخريطة فيها 0 رابط — مدخل فاضي مش نجاح")
        return 2

    results = []
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as ex:
        for url, code in ex.map(check, locs):
            results.append((url, code))

    dead = [u for u, c in results if c == 404]
    other = [(u, c) for u, c in results if c != 200 and c != 404]
    unavailable = [u for u, c in results if isinstance(c, str)]

    print("· %d رابط في الخريطة · %d اتفحصوا · %d نضيف · %d 404 · %d كود تاني · %d مش متاح"
          % (len(locs), len(results), len(results) - len(dead) - len(other),
             len(dead), len(other), len(unavailable)))
    for u, c in other[:20]:
        print("  ✗ %-6s %s" % (c, u))
    for u in dead[:20]:
        print("  ✗ 404    %s" % u)

    if dead:
        # الحذف الأوتوماتيك: الرابط اللي بيرجع 404 مش بيتعلن لجوجل.
        out = xml
        for u in dead:
            out = re.sub(r"(?s)<url>\s*<loc>\s*%s\s*</loc>.*?</url>" % re.escape(u), "", out)
        if out != xml:
            open(path, "w", encoding="utf-8").write(out)
            print("  → اتشالوا من الخريطة: %d" % len(dead))

    if len(unavailable) >= max(5, len(results) // 2):
        print("✗ مش متاح: %d من %d رابط ما اتقاسوش (شبكة أو مهلة) — دي مش نتيجة نضيفة"
              % (len(unavailable), len(results)))
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
