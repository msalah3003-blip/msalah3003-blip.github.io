#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_page_requirements.py — صفحة تنشر لازم فيها إعلان وصوت.

قاعدة main (31/12 14:25): كل صفحة تنشر لازم يبقى فيها وحدة إعلانية واحدة على الأقل
(شبكة واحدة) ومشغل صوت. لو الصوت فشل يتولّد، الصفحة تستنى الدورة الجاية بدل ما تنشر ناقصة.

الدفعة: من `GATE_SLUGS` لو موجودة، وإلا من `git status` (ملفات الدفعة وقت الدفع).
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SITE = os.path.join(ROOT, "..", "ala-ras-kol-daqiqa")

AD_MARKERS = ("adsbygoogle", "data-ad-slot", 'class="ad-slot', "ad-unit", "googlesyndication")


def batch_slugs():
    env = (os.environ.get("GATE_SLUGS") or "").strip()
    if env:
        return [s.strip() for s in env.split(",") if s.strip()]
    mp = (os.environ.get("PUSH_MAP") or "").strip()
    if mp:
        try:
            slugs = set()
            for line in open(mp, encoding="utf-8").read().splitlines():
                if "=" not in line:
                    continue
                repo = line.split("=", 1)[1].strip()
                m = re.match(r"ala-ras-kol-daqiqa/([^/]+)/index\.html$", repo)
                if m:
                    slugs.add(m.group(1))
            return sorted(slugs)
        except OSError:
            pass
    try:
        out = subprocess.run(["git", "-C", ROOT, "status", "--porcelain", "-uall"],
                             capture_output=True, text=True, timeout=30).stdout
    except Exception:
        return []
    slugs = set()
    for line in out.splitlines():
        p = line[3:].strip() if len(line) > 3 else ""
        m = re.match(r"ala-ras-kol-daqiqa/([^/]+)/index\.html$", p)
        if m:
            slugs.add(m.group(1))
    return sorted(slugs)


def main():
    slugs = batch_slugs()
    if not slugs:
        print("gate_page_requirements: مفيش صفحات في الدفعة — اتخطّى")
        return 0
    problems = []
    for s in slugs:
        p = os.path.join(SITE, s, "index.html")
        if not os.path.isfile(p):
            continue
        with open(p, encoding="utf-8", errors="ignore") as f:
            h = f.read()
        # 2026-12-31 15:08: القاعدة على المقالات بس. صفحات الفهرس/الأدوات
        # (`search` · `all-pages` · `trends` …) مش مقالات ومش مضروب لها صوت ولا إعلان.
        if '"NewsArticle"' not in h:
            continue
        no_ad = not any(m in h for m in AD_MARKERS)
        no_audio = "<audio" not in h
        if no_ad or no_audio:
            problems.append((s, "مفيش إعلان" if no_ad else "", "مفيش صوت" if no_audio else ""))
    for s, a, b in problems:
        print("  ✗ %-50s %s" % (s[:50], " · ".join(x for x in (a, b) if x)))
    if problems:
        print("gate_page_requirements: %d صفحة ناقصة من %d — مش هتتنشر" % (len(problems), len(slugs)))
        return 1
    print("gate_page_requirements: %d صفحة كلها فيها إعلان وصوت" % len(slugs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
