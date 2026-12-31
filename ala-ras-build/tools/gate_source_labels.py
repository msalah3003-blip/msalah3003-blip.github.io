#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_source_labels.py — كل رابط في بلوك المصادر لازم يكون له نص ظاهر.

main، ٣١/١٢ ٠٩:٤٨: المراجع المستقل لقى ١٨ من ٦٠ رابط مصدر في الـ٢٤ صفحة الجديدة بلا نص،
و٧ صفحات كل مصادرها كده. السبب في القالب مش في البيانات: `%s` كان بيتاخد من
`title or outlet` وبيفضل فاضي لو الاتنين مش موجودين. النتيجة رابط <a></a> — القارئ
وجوجل بيشوفوا رابط من غير جهة، وده انطباع «محتوى منسوخ».

الإصلاح في gen.py بيدّي النطاق كآخر حل. البوابة دي بتقيس الناتج المخدوم مش النية:
أي <a> جوه <div class="srcs"> نصه فاضي = حاجز للصفحة اللي في الدفعة، وتقرير لغيره.

    python3 tools/gate_source_labels.py [--site ../ala-ras-kol-daqiqa]

خروج 0 = كل روابط المصادر ليها نص · خروج 1 = فيه رابط بلا نص.
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def pages(site):
    out = []
    for name in sorted(os.listdir(site)):
        p = os.path.join(site, name, "index.html")
        if os.path.isdir(os.path.join(site, name)) and os.path.exists(p):
            out.append((name + "/index.html", p))
    en = os.path.join(site, "en")
    if os.path.isdir(en):
        for name in sorted(os.listdir(en)):
            p = os.path.join(en, name, "index.html")
            if os.path.exists(p):
                out.append(("en/" + name + "/index.html", p))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=os.path.join(ROOT, "..", "ala-ras-kol-daqiqa"))
    a = ap.parse_args()
    site = os.path.abspath(a.site)
    if not os.path.isdir(site):
        print("gate_source_labels: المسار مش موجود — %s" % site)
        return 2
    bad = 0
    checked = 0
    for rel, path in pages(site):
        try:
            html = open(path, encoding="utf-8").read()
        except OSError:
            continue
        # ماركبين في القالب، والبوابة لازم تغطي الاتنين:
        #   <div class="srcs"><h4>المصادر …</h4><ol>…</ol></div>   (tools/render_design.py)
        #   <section class="sources"><h2>المصادر</h2><ul>…</ul></section>  (gen.py: صفحة المقال
        #   القديمة وصفحات الراوند أب) — اتضافت 31/12 بعد ما main دخل gen.py في صلاحيتي.
        m = re.search(r'<div class="srcs">(.*?)</ol>', html, re.S) or \
            re.search(r'<section class="sources">(.*?)</section>', html, re.S)
        if not m:
            continue
        links = re.findall(r'<a\b[^>]*>(.*?)</a>', m.group(1), re.S)
        if not links:
            continue
        checked += 1
        empty = [t for t in links if not re.sub(r"<[^>]+>|\s|&nbsp;", "", t)]
        if empty:
            bad += 1
            print("✗ %s: رابط مصدر بلا نص (%d من %d)" % (rel, len(empty), len(links)))
    print("· %d صفحة فيها بلوك مصادر · %d فيها رابط بلا نص" % (checked, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
