#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""all-pages.html من نفس مصدر السايتماب (أمر main ٢٩/١٢ ٠٩:٢٥).

الصفحة كانت ١,١٤٨ لينك والسايتماب ٣,٣١٣، فبقى فيه رقمين للحقيقة نفسها. المولّد ده
بيقرا `search-index.json` (نفس الفهرس اللي بيتولّد منه البحث والسايتماب) وبيكتب
الصفحة كاملة: كل عنوان، مقسّم بأقسامه، مع لينك واضح لـ`molakhas-all.html` اللي كان
محبوس ومش متوصّل من أي مكان.

    python3 .github/gen_all_pages.py            # يكتب all-pages.html
"""
import json
import os
import re
import sys
from collections import OrderedDict
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://msalah3003-blip.github.io/"
SECTION_NAMES = {
    "": "صفحات الموقع الرئيسية", "market": "السوق", "shop": "المتجر", "en": "النسخة الإنجليزية",
    "es": "النسخة الإسبانية", "fr": "النسخة الفرنسية", "de": "النسخة الألمانية", "tr": "النسخة التركية",
    "pt": "النسخة البرتغالية", "it": "النسخة الإيطالية", "ar": "النسخة العربية",
}


def norm(u):
    p = u[len(BASE):] if u.startswith(BASE) else u.lstrip("/")
    return "/" + p if not p.startswith("/") else p


def main():
    idx = json.load(open(os.path.join(ROOT, "search-index.json"), encoding="utf-8"))
    groups = OrderedDict()
    seen = set()
    for it in idx:
        u = (it.get("u") or "").strip()
        t = (it.get("t") or "").strip()
        if not u or not t:
            continue
        p = norm(u)
        if p in seen:
            continue
        seen.add(p)
        seg = p.strip("/").split("/")[0]
        if seg.endswith(".html"):
            seg = ""
        groups.setdefault(seg, []).append((p, t))
    for k in groups:
        groups[k].sort(key=lambda x: x[1])
    order = [""] + sorted([k for k in groups if k], key=lambda k: -len(groups[k]))
    total = sum(len(v) for v in groups.values())
    stamp = datetime.now(timezone.utc).strftime("%d %B %Y").replace("December", "ديسمبر")
    style = open(os.path.join(ROOT, "all-pages.html"), encoding="utf-8").read()
    style = re.search(r"(?s)<style>.*?</style>", style).group(0)

    out = ['<!doctype html>', '<html lang="ar" dir="rtl">', '<head>', '<meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width, initial-scale=1">',
           '<title>كل صفحات عالم واحد: فهرس كامل لكل صفحة على الموقع · عالم واحد</title>',
           '<meta name="description" content="فهرس كامل لكل صفحات عالم واحد: %d صفحة في %d قسمًا، مرتبة بالاسم لا بالرابط، مع فهرس الملخصات.">'
           % (total, len([k for k in groups if k])),
           '<link rel="canonical" href="https://msalah3003-blip.github.io/all-pages.html">',
           '<link rel="alternate" hreflang="ar" href="https://msalah3003-blip.github.io/all-pages.html">',
           '<link rel="alternate" hreflang="x-default" href="https://msalah3003-blip.github.io/all-pages.html">',
           '<meta property="og:title" content="كل صفحات عالم واحد">',
           '<meta property="og:description" content="فهرس كامل: %d صفحة.">' % total,
           '<meta property="og:type" content="website">', style, '</head>', '<body>', '<main>',
           '<h1>كل صفحات عالم واحد</h1>',
           '<p class="lead">فهرس كامل: <b>%d صفحة</b> في %d قسمًا، مبنية من نفس فهرس البحث اللي '
           'بيتبني منه السايتماب — رقم واحد للحقيقة. ومفيش صفحة محبوسة: فهرس الملخصات '
           '<a href="/molakhas-all.html">molakhas-all</a> متوصّل من هنا ومن الرئيسية.</p>'
           % (total, len([k for k in groups if k]))]
    toc = ''.join('<a href="#s-%s">%s <span class="n">%d</span></a>'
                  % (k or "root", SECTION_NAMES.get(k, k), len(groups[k])) for k in order)
    out.append('<nav class="toc">%s</nav>' % toc)
    for k in order:
        out.append('<section id="s-%s"><h2>%s <span class="n">%d</span></h2><ul>'
                   % (k or "root", SECTION_NAMES.get(k, k or "الجذر"), len(groups[k])))
        out.extend('<li><a href="%s">%s</a></li>' % (p, t.replace("<", "&lt;")) for p, t in groups[k])
        out.append('</ul></section>')
    out.append('<p class="top"><a href="/book/all-channels.html">الصفحة الرئيسية</a> · '
               '<a href="/molakhas-all.html">فهرس الملخصات الكامل</a> · '
               '<a href="/properties/">فهرس المواقع</a> · <a href="/about/">من نحن</a> · '
               '<a href="/privacy-site.html">الخصوصية</a></p>')
    out += ['</main>', '<script src="/assets/search.js" defer></script>', '<script src="/i18n.js" defer></script>',
            '</body>', '</html>']
    html = "\n".join(out)
    open(os.path.join(ROOT, "all-pages.html"), "w", encoding="utf-8").write(html)
    print("all-pages.html: %d صفحة في %d قسم" % (total, len([k for k in groups if k])))


if __name__ == "__main__":
    main()
