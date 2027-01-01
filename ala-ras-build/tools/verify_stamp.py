#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_stamp.py — بوّابة النشر: بتتأكد إن كل صفحة اتشغّل عليها السيو بعد آخر تعديل.

    python3 verify_stamp.py --site ala-ras --stamp .seo-stamp.json

لو فيه صفحة اتغيّرت أو اتضافت بعد آخر بناء للسيو، بيخرج بكود 1
وبيقول اسم الصفحة — يعني النشر بيتوقف لحد ما build_seo.py يتشغّل تاني.
"""

import argparse
import hashlib
import json
import os
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--stamp", default=None, help="مكان ملف بصمة البناء (افتراضي: جنب فولدر الموقع، زي build_seo)")
    args = ap.parse_args()

    site = os.path.abspath(args.site)
    if not args.stamp:
        # نفس المسار اللي build_seo.py بيكتب فيه: جنب فولدر الموقع، مش في فولدر الشغل.
        args.stamp = os.path.join(os.path.dirname(site), ".seo-stamp.json")
    if not os.path.exists(args.stamp):
        print(f"✗ مفيش بصمة بناء ({args.stamp}) — شغّل build_seo.py الأول")
        return 1

    with open(args.stamp, encoding="utf-8") as f:
        stamp = json.load(f)

    current = {}
    for root, dirs, files in os.walk(site):
        dirs[:] = [d for d in dirs if d not in ("img", "fonts", ".git", "tools", "docs", "audio")]
        for name in files:
            if not name.endswith(".html"):
                continue
            path = os.path.join(root, name)
            rel = os.path.relpath(path, site).replace(os.sep, "/")
            with open(path, "rb") as fh:
                current[rel] = hashlib.sha256(fh.read()).hexdigest()

    old = stamp.get("pages", {})

    # بوابة العمر (2026-12-26، CYC23): بصمة أقدم من آخر تعديل صفحة = البوابة بتقرا ملف مش اللي اتكتب.
    # البصمة القديمة مش نجاح، حتى لو الصفحات مطابقة للنسخة القديمة.
    _newest = max((os.path.getmtime(os.path.join(site, rel)) for rel in current), default=0)
    if _newest and os.path.getmtime(args.stamp) + 1 < _newest:
        print("✗ البصمة أقدم من آخر تعديل صفحة — البوابة بتقرا بصمة مش اللي اتكتبت")
        print("   البصمة: %s · آخر تعديل صفحة أحدث منها" % args.stamp)
        print("   الحل: python3 tools/build_seo.py --site ala-ras --base-url <الأساس>")
        return 1
    added = sorted(set(current) - set(old))
    changed = sorted(k for k in current if k in old and current[k] != old[k])
    removed = sorted(set(old) - set(current))

    if added or changed:
        print("✗ النشر موقوف: فيه صفحات لسه ماعدّتش على طبقة السيو")
        for a in added:
            print("   + صفحة جديدة: " + a)
        for c in changed:
            print("   ~ صفحة اتغيّرت: " + c)
        print("   الحل: python3 tools/build_seo.py --site ala-ras --base-url <الأساس>")
        return 1

    note = f" (اتشالت {len(removed)} صفحة من البصمة)" if removed else ""
    print(f"✓ البصمة مطابقة: {len(current)} صفحة، كلها بنفس آخر بناء سيو{note}")
    print(f"  آخر بناء: {stamp.get('built_at')} · الأساس: {stamp.get('base_url')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
