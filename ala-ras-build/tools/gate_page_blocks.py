#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_page_blocks.py — بوابة على الصفحات المخدومة: عناصر مكسورة بتعمل فراغ.

    python3 tools/gate_page_blocks.py --site ../ala-ras-kol-daqiqa
    python3 tools/gate_page_blocks.py --site ../ala-ras-kol-daqiqa --heights /tmp/heights.json

السبب في القاعدتين: فقرة «الخلفية» في أربع سجلات كانت **نص** مش ليست، والقوالب بتلف عليها
بـ `for c in context` — فكل حرف بقى `<li>`. النتيجة ٢٠٧ عناصر × ٣٠ بكسل = ٧٦٤٢ بكسل فراغ في
نص صفحة طولها ١٥٠٢٨. كل الفحوص القديمة كانت بتقيس الملفات المصدر مش الصفحة اللي القارئ بيشوفها.

B1  أي `<li>` نصه بعد التشذيب حرف واحد أو أقل = **فشل** للصفحة.
B2  أي عنصر ارتفاعه أكبر من **٣ أضعاف** متوسط ارتفاع عناصر الصفحة = **تحذير** بالاسم.
    بتحتاج قياس في متصفح، فبتقرا ملف `--heights`:
      {"pages": {"<slug>": {"h": 14614, "mean": 184,
                            "blocks": [["div.context", 6873, 99, 193], ...]}}}
    شكل البلوك: ["<selector>", <ارتفاع px>, <تغطية الأبناء %>, <عدد حروف النص>, <عدد الصور>].
    الحكم مش على الارتفاع لوحده — `main` دايمًا أطول من ٣× المتوسط ومش عيب. العيب هو **الفراغ**:
    بلوك طويل ونصه قليل. فبنتحذّر لو h > ٣× المتوسط وكمان:
      · عنده نص ≥ ٢٠ حرف وكثافته أسوأ من ١٠ بكسل لكل حرف (الصفحات السليمة ٠.٩–٣.٥)، أو
      · نصه أقل من ٢٠ حرف ومفيهوش صورة (بلوك فاضي).
    من غير `--heights` بتشتغل B1 بس وبتقول كده صريح.

خروج 1 لو فيه فشل B1 أو مفيش صفحة اتفحصت. تحذيرات B2 ما بتوقفش البناء.
"""
import argparse
import json
import os
import re
import sys

SKIP_DIRS = {"img", "fonts", "tools", "docs", "share"}


def strip_tags(html):
    return re.sub(r"<[^>]+>", "", html)


def scan_page(path):
    html = open(path, encoding="utf-8", errors="replace").read()
    # 26/12 (main): صفحة noindex مش صفحة محتوى — البوابة بتخطيها وبتقول العدد.
    if re.search(r'<meta[^>]+name="robots"[^>]+noindex', html):
        return {"li": 0, "tiny": 0, "sample": [], "noindex": True}
    lis = re.findall(r"(?is)<li\b[^>]*>(.*?)</li>", html)
    tiny = []
    for raw in lis:
        txt = re.sub(r"\s+", " ", strip_tags(raw)).strip()
        if len(txt) <= 1:
            tiny.append(txt)
    return {"li": len(lis), "tiny": len(tiny), "sample": tiny[:5]}


def collect_pages(site):
    pages = []
    for root, dirs, files in os.walk(site):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        if "index.html" in files:
            full = os.path.join(root, "index.html")
            rel = os.path.relpath(full, site).replace(os.sep, "/")
            label = "(home)" if rel == "index.html" else rel[: -len("/index.html")]
            pages.append((label, full))
        for name in sorted(files):
            if name.endswith(".html") and name != "index.html":
                full = os.path.join(root, name)
                pages.append((os.path.relpath(full, site).replace(os.sep, "/"), full))
    pages.sort(key=lambda p: p[0])
    return pages


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--heights", default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    site = os.path.abspath(a.site)
    if not os.path.isdir(site):
        print("بناء مرفوض: المسار مش موجود — %s" % site)
        return 1
    pages = collect_pages(site)
    if not pages:
        print("بناء مرفوض: مفيش صفحة اتفحصت — المسار غلط أو الشجرة فاضية")
        return 1

    heights = {}
    if a.heights:
        if not os.path.exists(a.heights):
            print("بناء مرفوض: ملف --heights مش موجود — %s" % a.heights)
            return 1
        heights = (json.load(open(a.heights, encoding="utf-8")) or {}).get("pages") or {}

    bad, warn = [], []
    total_li = total_tiny = 0
    skipped_noindex = []
    for slug, idx in pages:
        r = scan_page(idx)
        if r.get("noindex"):
            skipped_noindex.append(slug)
            continue
        total_li += r["li"]
        total_tiny += r["tiny"]
        if r["tiny"]:
            bad.append((slug, r["tiny"], r["sample"]))

    measured = 0
    for slug, info in heights.items():
        mean = info.get("mean") or 0
        blocks = info.get("blocks") or []
        if not mean or not blocks:
            continue
        measured += 1
        for b in blocks:
            sel, h = b[0], b[1]
            cover = b[2] if len(b) > 2 else None
            txt = b[3] if len(b) > 3 else None
            imgs = b[4] if len(b) > 4 else None
            if h <= 3 * mean:
                continue
            if txt is None:
                continue
            if txt >= 20:
                if h / max(1, txt) <= 10:
                    continue
                kind = "فراغ"
            else:
                if imgs:
                    continue
                kind = "فاضي"
            warn.append((slug, sel, int(h), round(h / mean, 1), cover, txt, kind))

    if skipped_noindex:
        print("· %d صفحة noindex اتخطت (مش محتوى، مش قابلة للفهرسة): %s"
              % (len(skipped_noindex), ", ".join(skipped_noindex[:6])))
    print("· %d صفحة مخدومة · %d عنصر <li> · %d عنصر بحرف واحد أو أقل"
          % (len(pages), total_li, total_tiny))
    for slug, n, sample in bad[:20]:
        print("  ✗ %-44s %d <li> بحرف واحد/أقل  مثال: %s"
              % (slug, n, " ".join(repr(x) for x in sample)))
    if measured:
        for slug, sel, h, ratio, cover, txt, kind in warn[:25]:
            dens = (h / max(1, txt)) if txt else 0
            print("  ! %-40s %-20s %dpx = %.1f× المتوسط · %d حرف = %.1f بكسل/حرف · %s"
                  % (slug[:40], sel[:20], h, ratio, txt, dens, kind))
        print("· قاعدة ٣× المتوسط: %d تحذير على %d صفحة مقيسة" % (len(warn), measured))
    else:
        print("· قاعدة ٣× المتوسط: ما اتقاستش — مفيش --heights (B2 محتاجة متصفح)")
    if a.json:
        print(json.dumps({"pages": len(pages), "li": total_li, "tiny": total_tiny,
                          "bad_pages": [b[0] for b in bad], "warn": warn,
                          "measured": measured}, ensure_ascii=False))
    if bad:
        raise SystemExit("بناء مرفوض: صفحة مخدومة فيها عناصر قائمة بحرف واحد — ده فراغ مش محتوى")
    return 0


if __name__ == "__main__":
    sys.exit(main())
