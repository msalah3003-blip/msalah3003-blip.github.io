#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_untracked.py — مفيش ملف غير متتبَّع يفضل أكتر من دورة.

main، ٣١/١٢ ٠٤:٣٩: «أي ملف مش متتبَّع في نهاية الدورة يتشال أو يتدفع. وضيف فحص في نهاية
الدورة يعدّهم ويطبع الرقم — لو زاد عن ٠، ده إشارة مش سطر في تقرير.»

الاستخدام:
    python3 tools/gate_untracked.py            # عدّ وطباعة (خرج 1 لو فيه حاجة)
    python3 tools/gate_untracked.py --json     # للدفع في التقرير

ملفات مش بتاعتنا (ملك وكلاء تانيين) بتتسجل كـ`foreign` ومش بتحرّك الخرج، بس بتتطبع
عشان تفضل مرئية.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)          # ala-ras-build
REPO = os.path.dirname(ROOT)          # جذر الريبو
PREFIX = "ala-ras-kol-daqiqa/"

# ملفات في نطاق الريبو لكن ملك وكلاء تانيين — مش شغلي أدفعها ولا أمسحها
FOREIGN = (
    "ala-ras-kol-daqiqa/sitemap-trends.xml",
    "ala-ras-kol-daqiqa/sitemap.xml",
    "ala-ras-kol-daqiqa/robots.txt",
)


def untracked():
    out = subprocess.run(["git", "status", "--porcelain", "-z", "-uall", "--", PREFIX],
                         cwd=REPO, capture_output=True, text=True).stdout
    return [p[3:] for p in out.split("\0") if p.startswith("?? ")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    paths = untracked()
    mine = [p for p in paths if p not in FOREIGN]
    foreign = [p for p in paths if p in FOREIGN]

    if args.json:
        print(json.dumps({"untracked": len(mine), "foreign": foreign,
                          "sample": mine[:10]}, ensure_ascii=False))
    else:
        print("gate_untracked: %d ملف غير متتبَّع في نطاقي · %d ملف مش بتاعي"
              % (len(mine), len(foreign)))
        for p in mine[:10]:
            print("  ✗ " + p)
        if len(mine) > 10:
            print("  … و%d كمان" % (len(mine) - 10))
        for p in foreign:
            print("  · ملك وكيل تاني: " + p)
    return 1 if mine else 0


if __name__ == "__main__":
    sys.exit(main())
