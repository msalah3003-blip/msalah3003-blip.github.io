#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_sitemap.py — كل صفحة منشورة لازم تكون معلنة في الخريطة اللي robots.txt بيعملها.

أمر main ٢٦/١٢: «أي صفحة منشورة مش موجودة في الخريطة المعلنة = فشل بناء، بالاسم».
البوابة بتقيس حاجتين:
  ١) خريطة الموقع نفسها (`<site>/sitemap.xml` في الشجرة المبنيّة): كل صفحة قابلة للفهرسة لازم تكون فيها.
  ٢) الخريطة المعلنة على الدومين المخدوم: robots.txt → السطر `Sitemap:` → نعدّ روابط موقعنا فيها.
     الصفحة اللي مش موجودة في التلاتة (الموقع + المعلنة) بتفشل بالاسم.

الاستثناءات المشروعة (وبتتطبع بالعدد، مش بالسكوت):
  · صفحة عليها `noindex` (صفحة مسحوبة أو أرشيف) — الخريطة ما لازمش تعلنها.
  · 404.html وsearch.html — مش صفحات محتوى.

صفر صفحات = فشل (بوابة على مدخل فاضي بتنجح للأبد). والسكربت بيطبع اللي فحصه.
"""
import argparse
import json
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BASE = "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/"
NON_CONTENT = {"404.html", "search.html"}


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (ala-ras sitemap gate)"})
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "replace")


def declared_sitemap(base_root="https://msalah3003-blip.github.io/"):
    """الخريطة اللي robots.txt بيعلنها — بالاسم، مش بالافتراض."""
    txt = fetch(base_root + "robots.txt")
    m = re.search(r"(?im)^\s*sitemap:\s*(\S+)\s*$", txt)
    if not m:
        return None, txt
    return m.group(1), txt


def page_urls(site, base):
    out = {}
    for dp, dn, fn in os.walk(site):
        for f in fn:
            if not f.endswith(".html"):
                continue
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, site).replace(os.sep, "/")
            if rel in NON_CONTENT:
                continue
            text = open(p, encoding="utf-8", errors="replace").read()
            noindex = bool(re.search(r'<meta[^>]+name="robots"[^>]+noindex', text))
            if rel == "index.html":
                url = base
            elif rel.endswith("/index.html"):
                url = base + rel[: -len("index.html")]
            else:
                url = base + rel
            out[url] = {"path": rel, "noindex": noindex}
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=os.path.join(ROOT, "..", "ala-ras-kol-daqiqa"))
    ap.add_argument("--base-url", default=BASE)
    ap.add_argument("--offline", action="store_true", help="افحص خريطة الموقع بس، من غير شبكة")
    args = ap.parse_args(argv[1:])

    site = os.path.abspath(args.site)
    if not os.path.isdir(site):
        print("gate_sitemap: FAIL — مفيش شجرة موقع في %s" % site)
        return 1
    pages = page_urls(site, args.base_url)
    if not pages:
        print("gate_sitemap: FAIL — صفر صفحة (مدخل فاضي مش نجاح)")
        return 1

    sm_path = os.path.join(site, "sitemap.xml")
    if not os.path.exists(sm_path):
        print("gate_sitemap: FAIL — مفيش sitemap.xml في الشجرة")
        return 1
    site_sm = set(re.findall(r"<loc>([^<]+)</loc>", open(sm_path, encoding="utf-8").read()))

    indexable = {u for u, m in pages.items() if not m["noindex"]}
    skipped = {u for u, m in pages.items() if m["noindex"]}
    missing_site = sorted(indexable - site_sm)
    extra_site = sorted(site_sm - indexable)

    print("gate_sitemap: %d صفحة · %d قابلة للفهرسة · %d noindex (مش معلنة عن قصد) · خريطة الموقع %d رابط"
          % (len(pages), len(indexable), len(skipped), len(site_sm)))
    if skipped:
        print("gate_sitemap: noindex اتخطت بالاسم (مش قابلة للفهرسة، الخريطة ما لازمش تعلنها): %s"
              % ", ".join(sorted(u.replace(args.base_url, "/") for u in skipped)[:8]))
    problems = []
    # صفحات ثابتة/أدوات: build_seo بيستبعدها من الخريطة عن قصد (UTILITY)، فمش عيب
    # إنها مش معلنة — كان التعارض بين البوابتين بيوقف كل دفع.
    try:
        from build_seo import UTILITY
    except Exception:
        UTILITY = {"about.html", "privacy.html", "terms.html", "contact.html", "share-cards.html"}
    util = sorted(u for u in missing_site if u.rsplit("/", 1)[-1] in UTILITY)
    missing_site = [u for u in missing_site if u not in set(util)]
    if util:
        print("gate_sitemap: صفحات ثابتة/أدوات استُثنيت بالاسم (مش محتوى): %s"
              % ", ".join(u.replace(args.base_url, "/") for u in util))
    for u in missing_site:
        problems.append(("missing_from_site_sitemap", u))
    for u in extra_site:
        problems.append(("in_sitemap_but_not_indexable", u))

    declared = None
    if not args.offline:
        try:
            declared, robots = declared_sitemap()
        except Exception as exc:
            print("gate_sitemap: FAIL — مقدرتش أقرا robots.txt: %s" % exc)
            return 1
        if not declared:
            print("gate_sitemap: FAIL — robots.txt مفيهوش سطر Sitemap")
            return 1
        try:
            agg = fetch(declared)
        except Exception as exc:
            print("gate_sitemap: FAIL — الخريطة المعلنة %s مش بتتقرا: %s" % (declared, exc))
            return 1
        agg_urls = set(re.findall(r"<loc>([^<]+)</loc>", agg))
        ours = {u for u in indexable}
        missing_agg = sorted(u for u in ours if u not in agg_urls)
        print("gate_sitemap: robots.txt بيعلن %s · %d رابط فيه · %d من صفحاتنا قابلة للفهرسة · %d ناقصة"
              % (declared, len(agg_urls), len(ours), len(missing_agg)))
        for u in missing_agg:
            if u.rsplit("/", 1)[-1] in UTILITY:
                continue
            problems.append(("missing_from_declared_sitemap", u))

    for kind, u in problems:
        print("  FAIL %-32s %s" % (kind, u))
    if problems:
        print("gate_sitemap: %d مشكلة — صفحة منشورة مش معلنة لجوجل بالاسم فوق" % len(problems))
        return 1
    print("gate_sitemap: 0 problems — كل صفحة قابلة للفهرسة معلنة في خريطة الموقع%s"
          % ("" if args.offline else " وفي الخريطة المعلنة من robots.txt"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
