#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gates_push.py — البوابات تقيس الدفعة، مش الشجرة (أمر main، ٢٩/١٢ ٠١:١٩).

القاعدة:
  - اللي بيتدفع: حاجز. يوقف الدفع.
  - الشجرة كلها: تقرير، تحذير، مش حاجز.

السبب: وكيل ما يقدرش يوقف وكيل تاني بملف كتبه هو (نفس درس سجل التريند و#1581).

الاستخدام:
    python3 tools/gates_push.py --map /tmp/map.txt        # من جوه ala-ras-build
خروج 0 = مفيش حاجز في الدفعة. خروج 1 = فيه حاجز في الدفعة.
"""
import argparse
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

GATES = [
    ("quotes", ["python3", "tools/gate_quotes.py"]),
    ("images", ["python3", "tools/gate_images.py"]),
    ("seo", ["python3", "tools/check_seo.py", "--site", "../ala-ras-kol-daqiqa",
             "--base-url", "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa"]),
    # gate_sitemap بيلزق الأساس على السلاج من غير سلاش، فبيدّي URL مكسور و«مش في الخريطة»
    # لصفحة موجودة في الخريطة فعلًا. الأساس هنا بسلاش، مقيس ٢٩/١٢ ٠١:٢١.
    ("sitemap", ["python3", "tools/gate_sitemap.py",
                 "--site", "../ala-ras-kol-daqiqa",
                 "--base-url", "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/"]),
    ("verify_site", ["python3", "tools/verify_site.py", "--site", "../ala-ras-kol-daqiqa"]),
]


def batch_keys(map_file):
    """مفاتيح الدفعة: السلاجات وأسماء الملفات، عشان أي سطر بوابة نعرف ننسبه للدفعة ولا لأ."""
    slugs, paths = set(), []
    try:
        lines = open(map_file, encoding="utf-8").read().splitlines()
    except Exception:
        return slugs, paths
    for ln in lines:
        ln = ln.strip()
        if not ln or "=" not in ln:
            continue
        _, repo = ln.split("=", 1)
        paths.append(repo)
        m = re.match(r"ala-ras-build/editorial/(.+)\.json$", repo)
        if m:
            slugs.add(m.group(1))
        m = re.match(r"ala-ras-kol-daqiqa/([^/]+)/index\.html$", repo)
        if m:
            slugs.add(m.group(1))
    return slugs, paths


def in_batch(line, slugs, paths):
    for s in slugs:
        if s and s in line:
            return True
    for p in paths:
        if p and p in line:
            return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--map", required=True)
    ap.add_argument("--max-report", type=int, default=12)
    a = ap.parse_args()
    slugs, paths = batch_keys(a.map)
    if not slugs and not paths:
        print("gates_push: خريطة الدفعة فاضية — مفيش حاجة تتقاس، ومفيش دفعة أصلاً")
        return 1
    blockers, report = [], []
    for name, cmd in GATES:
        if not os.path.exists(os.path.join(ROOT, cmd[1])):
            report.append((name, "البوابة مش موجودة: %s" % cmd[1]))
            continue
        try:
            out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=420).stdout
        except subprocess.TimeoutExpired:
            blockers.append((name, "البوابة عدّت المهلة — قياس ناقص ومش حكم"))
            continue
        for ln in out.splitlines():
            s = ln.strip()
            if not s or not re.search(r"✗|FAIL|مشكلة|problems|NOT_FOUND|BODY_OVERLAP|unverified", s):
                continue
            if in_batch(s, slugs, paths):
                blockers.append((name, s))
            elif s not in [r for _, r in report]:
                report.append((name, s))
    print("gates_push: الدفعة %d سلاج · %d ملف" % (len(slugs), len(paths)))
    if blockers:
        print("\n== حاجز (جوه الدفعة — يوقف الدفع) ==")
        for n, s in blockers[:40]:
            print("  [%s] %s" % (n, s[:180]))
    if report:
        print("\n== تقرير (الشجرة، مش حاجز) — %d سطر ==" % len(report))
        for n, s in report[:a.max_report]:
            print("  [%s] %s" % (n, s[:180]))
        if len(report) > a.max_report:
            print("  … و%d سطر كمان" % (len(report) - a.max_report))
    if blockers:
        print("\ngates_push: %d حاجز في الدفعة — مفيش دفع" % len(blockers))
        return 1
    print("\ngates_push: 0 حاجز في الدفعة · %d سطر تقرير على الشجرة (مش حاجز)" % len(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
