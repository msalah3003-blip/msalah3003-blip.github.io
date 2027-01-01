#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_seo.py — فحص سريع لطبقة السيو بعد البناء.

    python3 check_seo.py --site ../ala-ras --base-url https://.../

بيتأكد من: عنوان ووصف لكل صفحة، مفيش تكرار، الأطوال في الحدود،
canonical صح، JSON-LD بيفك، الصور موجودة، h1 واحد، والأرقام متسقة.
"""

import argparse

import json
import os
import re
import sys
import xml.etree.ElementTree as ET

# 2026-12-29 (A-14, main 17:37): a page that duplicates another points its canonical at it.
# seo.json carries that override per page, and build_seo.py already reads it - but this check
# computed the expected canonical from the path alone, so the correct canonical failed the build.
# Same file, same rule, or the gate fights the builder.
def _overrides():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'seo.json')
    try:
        with open(path, encoding='utf-8') as f:
            pages = json.load(f).get('pages', {})
    except Exception:
        return {}
    return {k: v['canonical'] for k, v in pages.items() if isinstance(v, dict) and v.get('canonical')}

OVERRIDES = _overrides()

TITLE_MAX = 62
DESC_MAX = 165
DESC_MIN = 90


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def discover(site):
    rels = []
    for root, dirs, files in os.walk(site):
        dirs[:] = [d for d in dirs if d not in ("img", "fonts", "tools", "docs", ".git")]
        for f in files:
            if f.endswith(".html"):
                rels.append(os.path.relpath(os.path.join(root, f), site).replace(os.sep, "/"))
    return sorted(rels)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--base-url", required=True)
    args = ap.parse_args()
    site = os.path.abspath(args.site)
    base = args.base_url.rstrip("/") + "/"

    problems = []
    warnings = []
    titles = {}
    descs = {}

    pages = discover(site)
    for rel in pages:
        html = read(os.path.join(site, rel))
        head = html.split("</head>")[0]

        t = re.search(r"<title>(.*?)</title>", head, re.S)
        d = re.search(r'<meta name="description" content="(.*?)">', head, re.S)
        c = re.search(r'<link rel="canonical" href="(.*?)">', head)
        noindex = 'name="robots" content="noindex' in head

        if not t:
            problems.append(f"{rel}: مفيش title")
        else:
            title = t.group(1).strip()
            if title in titles and not noindex and titles[title][1] is False:
                problems.append(f"{rel}: عنوان مكرر مع {titles[title][0]}")
            titles.setdefault(title, (rel, noindex))
            if len(title) > TITLE_MAX:
                warnings.append(f"{rel}: العنوان {len(title)} حرف (الحد {TITLE_MAX})")

        # 2026-12-31 11:13 (pass التحسين اليومي): صفحة `noindex` مش محتاجة description
        # ولا canonical — مش هتتفهرس أصلًا. كانوا بيتحسبوا «مشاكل»، و6 من 40 مشكلة كانت
        # على صفحات noindex (منها search/index.html ×2) — رقم بيقول 40 وفيه 6 مش حقيقية،
        # وده بيخلي الحارس يفتح الملف ويقفل عشان حاجة مش عيب. القاعدة: الشرط يخص الصفحات
        # اللي بتتفهرس. canonical غلط على noindex بقى تحذير بالاسم، مش مشكلة.
        if not d and not noindex:
            problems.append(f"{rel}: مفيش meta description")
        elif d:
            desc = d.group(1).strip()
            if desc in descs and not noindex and descs[desc][1] is False:
                problems.append(f"{rel}: وصف مكرر مع {descs[desc][0]}")
            descs.setdefault(desc, (rel, noindex))
            if len(desc) > DESC_MAX:
                warnings.append(f"{rel}: الوصف {len(desc)} حرف (الحد {DESC_MAX})")
            if len(desc) < DESC_MIN:
                warnings.append(f"{rel}: الوصف قصير ({len(desc)} حرف)")

        if not c:
            if not noindex:
                problems.append(f"{rel}: مفيش canonical")
        else:
            want = base if rel == "index.html" else (base + rel[: -len("index.html")] if rel.endswith("/index.html") else base + rel)
            want = OVERRIDES.get(rel, want)
            if c.group(1) != want:
                if noindex:
                    warnings.append(f"{rel}: canonical غلط على صفحة noindex (مش حاجز)")
                else:
                    problems.append(f"{rel}: canonical غلط\n    عندنا: {c.group(1)}\n    المتوقع: {want}")

        if not noindex:
            for m in re.findall(r'<meta property="og:image" content="(.*?)">', head):
                if not m.startswith(base):
                    problems.append(f"{rel}: og:image مش على نفس الأساس ({m})")
                local = m[len(base):]
                if not os.path.exists(os.path.join(site, local)):
                    problems.append(f"{rel}: og:image مش موجود في الملفات ({local})")

        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', head, re.S):
            try:
                obj = json.loads(block)
            except json.JSONDecodeError as e:
                problems.append(f"{rel}: JSON-LD بيفشل في القراءة ({e})")
                continue
            nodes = obj.get("@graph", [obj])
            types = []
            for n in nodes:
                ty = n.get("@type")
                types += ty if isinstance(ty, list) else [ty]
            if '"NewsArticle"' in block and not {"NewsArticle", "BreadcrumbList"} & set(types):
                problems.append(f"{rel}: NewsArticle ناقص")
            if "NewsArticle" in types:
                na = [n for n in nodes if n.get("@type") == "NewsArticle"][0]
                for field in ("headline", "image", "datePublished", "dateModified", "author", "publisher", "inLanguage", "description"):
                    if not na.get(field):
                        problems.append(f"{rel}: NewsArticle ناقصه {field}")
                if na.get("inLanguage") != "ar":
                    problems.append(f"{rel}: inLanguage مش ar")
                if len(na.get("headline", "")) > 110:
                    warnings.append(f"{rel}: headline أطول من 110 حرف")

        h1s = re.findall(r"<h1[^>]*>", html)
        # 26/12 (main): صفحة noindex مش صفحة محتوى — مش بنقيس h1 ولا الوصف عليها، وبنقول إننا خطيناها.
        if len(h1s) != 1 and not noindex:
            problems.append(f"{rel}: عدد h1 = {len(h1s)}")

        for src in re.findall(r'<img[^>]+src="([^"]+)"', html):
            if src.startswith(("http", "data:")):
                continue
            local = os.path.normpath(os.path.join(os.path.dirname(os.path.join(site, rel)), src))
            if not os.path.exists(local):
                problems.append(f"{rel}: صورة مش موجودة ({src})")

    # sitemap
    sm_path = os.path.join(site, "sitemap.xml")
    if os.path.exists(sm_path):
        try:
            tree = ET.parse(sm_path)
            locs = [e.text for e in tree.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
            # 2026-12-27: <loc> لازم يكون مُرمَّز (العنوان العربي الخام بيرجع 400 من Pages)،
            # فالمقارنة بمسار الملف الخام لازم تفك الترميز الأول. من غير كده كل صفحة اسمها
            # عربي بتطلع «ناقصة من الخريطة» وهي موجودة فيها — قياس 27/12: ٥ صفحات trend
            # عربية اتظنّت ناقصة، و14/14 موجودين مُرمَّزين. نفس مرض gate_live_images:
            # اللي بيتطلب على الشبكة مش هو المسار الخام.
            from urllib.parse import unquote as _unq
            locs_cmp = set(locs) | {_unq(l or "") for l in locs}
            if not all(l.startswith(base) for l in locs):
                problems.append("sitemap.xml: فيه روابط على أساس تاني")
            noindex_pages = set()
            for _r in pages:
                _h = read(os.path.join(site, _r)).split("</head>")[0]
                if 'name="robots" content="noindex' in _h:
                    noindex_pages.add(_r)
            # 2026-12-31 14:06: نفس قاعدة الخريطة: صفحة `canonical` بتاعها بيشاور على صفحة
            # تانية مش «ناقصة» — مكانها مش في الخريطة أصلًا.
            canon_away_pages = set()
            for _r in pages:
                _h = read(os.path.join(site, _r)).split("</head>")[0]
                _c = re.search(r'<link rel="canonical" href="(.*?)"', _h)
                if not _c:
                    continue
                _want = base if _r == "index.html" else (base + _r[: -len("index.html")] if _r.endswith("/index.html") else base + _r)
                if _c.group(1) != _want:
                    canon_away_pages.add(_r)
            missing = [r for r in pages if r not in ("search.html",) and r not in noindex_pages and r not in canon_away_pages and
                       (base if r == "index.html" else (base + r[: -len("index.html")] if r.endswith("/index.html") else base + r)) not in locs_cmp]
            if missing:
                problems.append("sitemap.xml: ناقص صفحات: " + ", ".join(missing[:5]))
            if len(set(locs)) != len(locs):
                problems.append("sitemap.xml: فيه تكرار")
        except ET.ParseError as e:
            problems.append(f"sitemap.xml مش XML سليم ({e})")
    else:
        problems.append("مفيش sitemap.xml")

    rb = os.path.join(site, "robots.txt")
    if not os.path.exists(rb):
        problems.append("مفيش robots.txt")
    else:
        robots = read(rb)
        if f"Sitemap: {base}sitemap.xml" not in robots:
            problems.append("robots.txt: سطر السايت ماب مش مطابق للأساس")

    print(f"· {len(pages)} صفحة · {len(problems)} مشكلة · {len(warnings)} تحذير")
    for p in problems:
        print("  ✗ " + p)
    for w in warnings:
        print("  · " + w)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
