#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يبني shop/sitemap.xml من الشجرة الفعلية بعد البناء.

مستثنى:
- shop/eg/ (صفحات تحويل noindex للنسخة العربية الموحدة)
- صفحات عربية لمنتجات لسه من غير سعر ومصدر حقيقي (تتضاف تاني لما يبقى ليها سعر)
- صفحات مقارنة الأسعار اللي فيها متجر واحد (noindex لحد ما يبقى متجرين)

lastmod: تاريخ التغيير الحقيقي من git لو الملف متتبَّع، وإلا تاريخ النهاردة.
"""
import os, re, subprocess, datetime, sys

BASE = "https://msalah3003-blip.github.io/shop/"
SKIP_DIRS = {"img", "_src", "eg"}
SKIP_FILES = {
    "ar/photomizer-3-premium.html", "ar/helix-one-pc.html", "ar/onlinetv-20.html",
    "ar/myformatconverter-11.html", "ar/record-online-lectures.html", "ar/guide-old-photos.html",
}
TODAY = datetime.date.today().isoformat()


def git_lastmod(rel):
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%cs", "--", os.path.join("shop", rel)],
                             capture_output=True, text=True, check=True).stdout.strip()
        return out or TODAY
    except Exception:
        return TODAY


def url(rel):
    if rel == "index.html":
        return BASE
    if rel.endswith("/index.html"):
        return BASE + rel[: -len("index.html")]
    return BASE + rel


def main():
    pages = []
    for root, dirs, files in os.walk("shop"):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            if not f.endswith(".html"):
                continue
            rel = os.path.relpath(os.path.join(root, f), "shop").replace(os.sep, "/")
            if rel in SKIP_FILES:
                continue
            head = open(os.path.join(root, f), encoding="utf-8", errors="ignore").read(4000)
            if 'content="noindex' in head:  # صفحات التحويل وقالب المقارنة
                continue
            pages.append(rel)
    rows = sorted(((url(r), git_lastmod(r)) for r in pages))
    out = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
    out += "".join('  <url><loc>%s</loc><lastmod>%s</lastmod></url>\n' % (u, d) for u, d in rows)
    out += "</urlset>\n"
    open(os.path.join("shop", "sitemap.xml"), "w", encoding="utf-8").write(out)
    print("shop/sitemap.xml:", len(rows), "urls")


if __name__ == "__main__":
    sys.exit(main())
