#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_root_link.py — الجذر `msalah3003-blip.github.io` مينفعش يتنشر كرابط للزائر.

قانون محمد (٢٧/١٢، منشور في الذاكرة، بالنص):
  «https://msalah3003-blip.github.io مينفعش حد ينزل اللينك بتاع المشروع الرئيسي في اي
   مكان علشان ده خاص بيا انا بس»
**الجذري بس. المسارات الفرعية مسموحة.**

اتنفّذ ٢٧/١٢ (١٦ موضع اتشالوا) ورجع تاني: `checklist/index.html` سطر ٦٨ كان بيعرض
`msalah3003-blip.github.io` كنص ظاهر جوّه لينك لصفحة فرعية — الـhref صح والنص غلط.
البوابة دي بتمنع الرجوع الرابع.

الممنوع:
  · النص الظاهر للزائر = الدومين الجذري (مهما كان الـhref).
  · `href`/`target` قيمته الجذر بلا مسار (`https://msalah3003-blip.github.io/` أو `//…`).
المسموح:
  · أي مسار فرعي (`/checklist/` · `/ala-ras-kol-daqiqa/…` · `/book/…`).
  · الميتاداتا اللي بتشاور على الصفحة نفسها: canonical · hreflang · og:url · JSON-LD.
  · `owners.d/` · `data/**` · `results/**` · `*.md` · أي ملف مش بيتخدم كصفحة.

    python3 tools/gate_root_link.py            # يفحص الموقع المخدوم ويفشل لو فيه مخالفة
    python3 tools/gate_root_link.py --list     # كل الملفات المفحوصة

الخروج: 0 = مفيش مخالفة · 1 = فيه (حاجز) · 2 = الموقع مش موجود (مش قياس)
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                       # ala-ras-build/
REPO = os.path.dirname(ROOT)
DOMAIN = "msalah3003-blip.github.io"
SKIP_DIRS = ("owners.d", "data", "results", "node_modules", ".git")
META_OK = re.compile(r'(rel=["\'](?:canonical|alternate)["\']|property=["\']og:|"url"\s*:|"@id"\s*:)', re.I)
BARE = re.compile(r'^(?:https?:)?//' + re.escape(DOMAIN) + r'/?$', re.I)


def site_dir():
    for c in (os.path.join(REPO, "ala-ras-kol-daqiqa"), os.path.join(ROOT, "site")):
        if os.path.isdir(c):
            return c
    return None


def served_files(site):
    out = []
    for d, dirs, files in os.walk(site):
        rel = os.path.relpath(d, site)
        if any(part in SKIP_DIRS for part in rel.split(os.sep) if part not in (".", "")):
            continue
        for f in files:
            if f.endswith((".html", ".htm", ".js")):
                out.append(os.path.join(d, f))
    return sorted(out)


def check(path):
    """مخالفات الملف: [(سطر, النوع, المقتطف)]."""
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return []
    bad = []
    # ١/١ ٠٨:٢٦ — JSON-LD و<any script> ميتاداتا مش نص للزائر، وبتتكتب في سطر واحد
    # طويل من غير وسوم حوالين الروابط. مسحها الأول (بمسافات عشان أرقام السطور تفضل صح)
    # هو الفرق بين بوابة و٩٣٧٠ إنذار كاذب.
    text = re.sub(r"(?is)<script\b.*?</script\s*>",
                  lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
    for m in re.finditer(re.escape(DOMAIN), text):
        line = text.count("\n", 0, m.start()) + 1
        before = text[max(0, m.start() - 260):m.start()]
        after = text[m.end():m.end() + 120]
        # الميتاداتا اللي بتشاور على الصفحة نفسها: مسموحة
        tag_start = before.rfind("<")
        tag_end = before.rfind(">")
        in_tag = tag_start > tag_end
        if in_tag and META_OK.search(before[tag_start:]):
            continue
        if in_tag:
            # جوه وسم: نشوف لو ده href/target قيمته الجذر
            attr = re.search(r'(?:href|target|content)=["\']([^"\']*)$', before)
            if attr:
                val = attr.group(1) + DOMAIN + after.split('"')[0].split("'")[0]
                if BARE.match(val.strip()):
                    bad.append((line, "href للجذر", val.strip()[:80]))
                continue
            continue
        # برّه أي وسم = نص ظاهر للزائر. القانون على **الجذر** بس: لو بعده مسار فرعي
        # (`/ala-ras-kol-daqiqa/...` · `/checklist/`) فده مسموح حتى لو ظاهر كلام.
        tail = re.match(r"[^\s\"'<>\\]*", after).group(0)
        path = tail.split("?")[0].split("#")[0]
        if path not in ("", "/"):
            continue
        snippet = (before[-40:] + DOMAIN + after[:40]).replace("\n", " ").strip()
        bad.append((line, "نص ظاهر للجذر", snippet[:100]))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    site = site_dir()
    if not site:
        print("gate_root_link: مفيش مجلد موقع مخدوم — القياس مالوش موضوع (مش «٠ مخالفة»)")
        return 2
    files = served_files(site)
    total = 0
    hits = []
    for f in files:
        b = check(f)
        total += len(b)
        for line, kind, snip in b:
            hits.append((os.path.relpath(f, site), line, kind, snip))
    print("gate_root_link: %d ملف مخدوم (%s) · القانون: الجذر ممنوع، المسارات الفرعية مسموحة"
          % (len(files), os.path.relpath(site, REPO)))
    for rel, line, kind, snip in hits:
        print("✗ root_link %s:%d — %s — %s" % (rel, line, kind, snip))
    if not hits:
        print("✓ مفيش ملف مخدوم بيعرض الجذر — %d ملف اتفحص" % len(files))
        return 0
    print("gate_root_link: %d مخالفة — مرفوض" % total)
    return 1


if __name__ == "__main__":
    sys.exit(main())
