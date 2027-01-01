#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
حارس إعلانات الموقع كله — بيشيل كود الشبكات، مش بيحقن.

2026-12-26 (main): Adsterra وMonetag موقوفين على GitHub Pages (جسم #233). الملف ده كان
بياخد زونات Monetag ومفاتيح Adsterra من القالب .github/page-skeleton-al-aqeedah.html
وبيحقنهم في أي صفحة ناقصة. القوالب والمفاتيح اتشالوا، والقالب نفسه اتنضّف، فمبقاش فيه
مصدر إعلان في al-aqeedah.

الخروج: 0 لو الصفحات نضيفة، 1 لو أي كود شبكة إعلانات لسه فيها.

الاستخدام:
    python3 .github/tools/al_aqeedah_ads.py            # فحص al-aqeedah فقط
    python3 .github/tools/al_aqeedah_ads.py --fix      # ينضّف al-aqeedah ويكتب
    python3 .github/tools/al_aqeedah_ads.py --all      # فحص الموقع كله
    python3 .github/tools/al_aqeedah_ads.py --all --fix  # ينضّف الموقع كله ويكتب

2026-12-26 (main): اتوسّع ليشمل الموقع كله بعد ما أدستيرا رجعت على ٩١٣ صفحة
بكوميت b5173f1. الحارس ده هو الجهة الوحيدة المسموح لها تلمس كود الإعلانات.
"""

import argparse
import glob
import os
import re
import sys

SITE_DIR = "al-aqeedah"
SKIP = {"credits.html"}
# فولدرات مبيتلمسش: القوالب (.github) بتتنضّف بإيد من جلسة المالك، والـbuild والـassets مش صفحات.
EXCLUDE = {".git", "_site", "node_modules", ".github", "assets"}
NET = r"nap5k|bauval|atOptions|highperformanceformat|effectivegatecpm|monetag|adsterra"
FP = re.compile(NET, re.I)
SCR = re.compile(r"<script\b[^>]*>(?:(?!</script>).)*?(?:%s)(?:(?!</script>).)*?</script>[ \t]*\n?" % NET, re.S | re.I)
SRC = re.compile(r"<script\b[^>]*\bsrc=\"[^\"]*(?:%s)[^\"]*\"[^>]*>\s*</script>[ \t]*\n?" % NET, re.S | re.I)
ELEM = re.compile(r"<(div|aside|section)\b[^>]*\bclass=\"[^\"]*\bad-slot\b[^\"]*\"[^>]*>.*?</\1>[ \t]*\n?", re.S | re.I)
LIVE = re.compile(r"<script\b[^>]*\bsrc=\"[^\"]*(?:%s)[^\"]*\"|atOptions\s*=|nap5k\.com|bauval\.org|highperformanceformat\.com|effectivegatecpm\.com|monetag\.com" % NET, re.I)


def clean(text):
    for _ in range(3):
        text = SCR.sub("", text)
        text = SRC.sub("", text)
        text = ELEM.sub("", text)
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--fix", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("pages", nargs="*")
    args = ap.parse_args()
    root = args.root

    if args.pages:
        pages = args.pages
    elif args.all:
        pages = sorted(
            p for p in glob.glob(os.path.join(root, "**", "*.html"), recursive=True)
            if not (set(os.path.normpath(p).split(os.sep)) & EXCLUDE)
            and os.path.basename(p) not in SKIP
            and os.path.getsize(p) > 1500
        )
    else:
        pages = sorted(
            p for p in glob.glob(os.path.join(root, SITE_DIR, "*.html"))
            if os.path.basename(p) not in SKIP and os.path.getsize(p) > 1500
        )
    dirty = fixed = 0
    for page in pages:
        with open(page, encoding="utf-8", errors="surrogateescape") as fh:
            html = fh.read()
        if not FP.search(html):
            print("%s: clean" % os.path.relpath(page, root))
            continue
        dirty += 1
        out = clean(html)
        left = LIVE.search(out)
        if args.fix and out != html:
            with open(page, "w", encoding="utf-8", errors="surrogateescape") as fh:
                fh.write(out)
            fixed += 1
        print("%s: %s%s" % (os.path.relpath(page, root),
                            "stripped" if args.fix else "carries ad code",
                            (" - executable code left: " + left.group(0)[:60]) if left else ""))
    print("ad-guard: %d page(s), %d with ad code, %d cleaned" % (len(pages), dirty, fixed))
    if not args.fix:
        return 1 if dirty else 0
    left = [p for p in pages if LIVE.search(open(p, encoding="utf-8", errors="surrogateescape").read())]
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main())
