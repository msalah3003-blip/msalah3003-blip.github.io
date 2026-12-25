#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
حارس إعلانات al-aqeedah.

المشكلة اللي بيحلها: صفحات al-aqeedah بتتكتب من برّه الريبو (وكيل/بوت بينشر بـpush
مباشر). بعض الصفحات بتتنشر من غير إعلانات، أو بتاخد إعلاناتها في باس تاني بعدها.
النتيجة: صفحة بتاخد زيارات وصفر عائد، أو بلوكات متكررة.

القاعدة: القالب .github/page-skeleton-al-aqeedah.html هو المصدر الوحيد للحقيقة.
أي زون/مفتاح موجود في القالب لازم يكون موجود في كل صفحة al-aqeedah بنفس العدد.

الشروط:
- Idempotent: كل حقن بيتلف بـmarker، والحارس بيعدّ المفاتيح الموجودة الأول.
- ممنوع تكرار: لو الصفحة فيها المفتاح بالعدد المطلوب، مفيش حقن.
- الزيادة بتتسجل DUPLICATE وبتخلي الخروج 1 (تقرير، مش حذف تلقائي).
- المواضع زي القالب: 2 Monetag في الـhead و2 قبل </body>؛
  728×90 بعد فقرة العنوان، 300×250 قبل </article>، 728×90 قبل </main>، 728×90 قبل </body>.

الاستخدام:
    python3 .github/tools/al_aqeedah_ads.py            # فحص فقط
    python3 .github/tools/al_aqeedah_ads.py --fix      # حقن الناقص
"""

# 2026-12-25 (main): الإعلانات اتشالت من الدومين بقرار main بعد scareware على الموبايل.
# الأداة دي كانت بترجّع بلوكات Adsterra/Monetag الناقصة — بقت no-op لحد قرار جديد.
if __name__ == '__main__':
    import sys
    print('al_aqeedah_ads: disabled — third-party ads were removed from the domain on 2026-12-25')
    sys.exit(0)


import argparse
import glob
import os
import re
import sys

SKELETON = os.path.join(".github", "page-skeleton-al-aqeedah.html")
SITE_DIR = "al-aqeedah"
SKIP = {"credits.html"}
SLOTS = ["a", "in-article", "b", "footer"]

MONETAG_RE = re.compile(r"<script>\(function\(s\)\{s\.dataset\.zone='(\d+)'[^<]*?</script>")
ADSTERRA_RE = re.compile(
    r"atOptions = \{ 'key' : '([0-9a-f]+)', 'format' : 'iframe', 'height' : (\d+), 'width' : (\d+)"
)
ADSTERRA_FULL = (
    '<div class="ad"><script>\n'
    "  atOptions = {{ 'key' : '{key}', 'format' : 'iframe', 'height' : {h}, 'width' : {w}, 'params' : {{}} }};\n"
    "</script>\n"
    '<script data-cfasync="false" src="https://bauval.org/22/{key}"></script></div>'
)
MONETAG_TAG = ("<script>(function(s){{s.dataset.zone='{z}',s.src='https://nap5k.com/tag.min.js'}})"
               "([document.documentElement, document.body].filter(Boolean).pop().appendChild("
               "document.createElement('script')))</script>")


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def write(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def skeleton_requirements(root):
    html = read(os.path.join(root, SKELETON))
    zones = MONETAG_RE.findall(html)
    blocks = ADSTERRA_RE.findall(html)  # [(key, h, w), ...] بترتيب القالب
    return zones, blocks


def count_key(html, key, h, w):
    pat = re.compile(r"'key'\s*:\s*'" + re.escape(key) +
                     r"',\s*'format'\s*:\s*'iframe',\s*'height'\s*:\s*" + h +
                     r",\s*'width'\s*:\s*" + w)
    return len(pat.findall(html))


def insert_before(html, marker, block):
    idx = html.find(marker)
    if idx < 0:
        return html, False
    return html[:idx] + block + "\n" + html[idx:], True


def insert_after(html, marker, block):
    idx = html.find(marker)
    if idx < 0:
        return html, False
    at = idx + len(marker)
    return html[:at] + "\n" + block + html[at:], True


def lead_anchor(html):
    h1 = html.find("<h1")
    if h1 < 0:
        return None
    p = html.find("</p>", h1)
    return html[p:p + 4] if p >= 0 else None


def inject(html, slot, block):
    if slot == "a":
        anchor = lead_anchor(html)
        if anchor:
            out, ok = insert_after(html, anchor, block)
            if ok:
                return out, True
    elif slot == "in-article":
        out, ok = insert_before(html, "</article>", block)
        if ok:
            return out, True
    elif slot == "b":
        out, ok = insert_before(html, "</main>", block)
        if ok:
            return out, True
    return insert_before(html, "</body>", block)


def fix_page(path, zones, blocks, do_fix):
    html = read(path)
    original = html
    log = []

    present = set(re.findall(r"dataset\.zone='(\d+)'", html))
    missing = [z for z in zones if z not in present]
    for z in missing:
        log.append("missing monetag %s" % z)
    if do_fix and missing:
        for i, zone in enumerate(missing):
            tag = MONETAG_TAG.format(z=zone)
            marker = "</head>" if i < 2 else "</body>"
            html, ok = insert_before(html, marker, tag)
            if not ok:
                html, ok = insert_before(html, "</body>", tag)
            if ok:
                log.append("+ monetag %s (before %s)" % (zone, marker))

    # مجموعة كل مفتاح مع مواضعه من القالب
    groups = {}
    for i, (key, h, w) in enumerate(blocks):
        groups.setdefault((key, h, w), []).append(SLOTS[i] if i < len(SLOTS) else "footer")

    for (key, h, w), slots in groups.items():
        want = len(slots)
        have = count_key(html, key, h, w)
        if have > want:
            log.append("DUPLICATE %s %sx%s: %d found, %d expected" % (key[:8], h, w, have, want))
            continue
        if have == want:
            continue
        for slot in slots[have:]:
            log.append("missing adsterra %s %sx%s (slot %s)" % (key[:8], h, w, slot))
            if not do_fix:
                continue
            block = "<!-- ow-ad-guard:%s -->\n" % slot + ADSTERRA_FULL.format(key=key, h=h, w=w)
            html, ok = inject(html, slot, block)
            if ok:
                log.append("+ adsterra %s %sx%s (slot %s)" % (key[:8], h, w, slot))
            else:
                log.append("! could not place %s %sx%s (slot %s)" % (key[:8], h, w, slot))

    changed = html != original
    if changed and do_fix:
        write(path, html)
    dup = any(l.startswith("DUPLICATE") for l in log)
    return changed, log, dup


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--fix", action="store_true")
    ap.add_argument("pages", nargs="*")
    args = ap.parse_args()
    root = args.root

    zones, blocks = skeleton_requirements(root)
    if not zones or not blocks:
        print("ad-guard: the skeleton has no ad blocks - refusing to run")
        return 2
    print("ad-guard: skeleton = %d monetag zone(s) + %d adsterra block(s)"
          % (len(zones), len(blocks)))

    pages = args.pages or sorted(
        p for p in glob.glob(os.path.join(root, SITE_DIR, "*.html"))
        if os.path.basename(p) not in SKIP and os.path.getsize(p) > 1500
    )
    fixed = dupes = 0
    for page in pages:
        changed, log, dup = fix_page(page, zones, blocks, args.fix)
        rel = os.path.relpath(page, root)
        if not log:
            print("%s: ok" % rel)
            continue
        print("%s: %s" % (rel, "FIXED" if changed else "REPORT"))
        for line in log:
            print("   " + line)
        fixed += 1 if changed else 0
        dupes += 1 if dup else 0

    print("ad-guard: %d page(s), %d fixed, %d with duplicates" % (len(pages), fixed, dupes))
    return 1 if dupes else 0


if __name__ == "__main__":
    sys.exit(main())
