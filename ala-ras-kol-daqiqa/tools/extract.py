#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract.py — بيقرأ صفحات الموقع المنشورة وبيحوّلها لسجل محتوى (content.json).

الغرض: المحرّك اليومي بيبني على البناء الحالي (فولدر الموقع هو مصدر الحقيقة)،
فبنستخرج القصص الموجودة مرة واحدة عشان نضيف عليها بدل ما نعيد التوليد من الصفر.

    python3 tools/extract.py --site site --out src/content.json
"""
import argparse
import json
import os
import re
import sys

from bs4 import BeautifulSoup

MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو',
          'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']


def txt(el):
    return " ".join(el.get_text(" ").split()) if el else ""


def parse_article(site, slug):
    path = os.path.join(site, slug, "index.html")
    html = open(path, encoding="utf-8").read()
    s = BeautifulSoup(html, "html.parser")
    art = s.select_one("article.post")
    if not art:
        return None

    head = html.split("</head>")[0]
    published = None
    section = ""
    sources_ld = []
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', head, re.S):
        try:
            obj = json.loads(block)
        except json.JSONDecodeError:
            continue
        nodes = obj.get("@graph", [obj])
        for n in nodes:
            if n.get("@type") == "NewsArticle":
                published = n.get("datePublished")
                section = n.get("articleSection") or ""
                sources_ld = n.get("isBasedOn") or []

    title = txt(art.select_one("h1"))
    dek = txt(art.select_one("p.dek"))
    kicker = txt(art.select_one("span.kicker"))
    section = section or kicker

    meta_spans = [txt(x) for x in art.select(".postmeta .mi")]
    date_line = meta_spans[0] if meta_spans else ""

    paras = [txt(p) for p in art.select(".prose > p")]
    paras = [p for p in paras if p]

    numbers = []
    for tr in art.select(".numbers tr"):
        th, td = tr.find("th"), tr.find("td")
        if th and td:
            numbers.append([txt(th), txt(td)])

    quote = None
    qbox = art.select_one(".quote")
    if qbox:
        cite = qbox.select_one("cite")
        cite_a = cite.find("a") if cite else None
        quote = {
            "qlead": txt(qbox.select_one("p.qlead")),
            "text": txt(qbox.select_one("blockquote")),
            "cite_text": (txt(cite).split("—")[0].strip() if cite else ""),
            "cite_outlet": txt(cite_a) if cite_a else "",
            "cite_url": cite_a.get("href") if cite_a else "",
            "qmean": txt(qbox.select_one("p.qmean")),
        }

    angle_el = art.select_one(".box.angle p")
    angle = txt(angle_el)

    context = [txt(li) for li in art.select(".box.context li")]

    sources = []
    for li in art.select(".sources ol li"):
        a = li.find("a")
        if not a:
            continue
        sources.append({
            "url": a.get("href"),
            "title": txt(a),
            "outlet": txt(li.select_one(".out")),
        })

    fig = art.select_one("figure.hero")
    caption, alt, caption_url = "", "", ""
    if fig:
        img = fig.find("img")
        alt = img.get("alt", "") if img else ""
        cap = fig.find("figcaption")
        cap_a = cap.find("a") if cap else None
        caption_url = cap_a.get("href") if cap_a else ""
        if cap:
            c = txt(cap)
            c = re.sub(r"\s*·\s*صفحة المصدر\s*$", "", c).strip()
            caption = c

    body_html = str(s.body)
    sensitive = ('data-sensitive="true"' in body_html) or ('name="article-sensitivity"' in head)

    meta = []
    if date_line:
        meta.append(date_line.split("·")[0].strip())
    rd = next((m for m in meta_spans if "دقايق" in m or "دقيقة" in m), "")
    if rd:
        meta.append(rd)

    return {
        "slug": slug,
        "section": section,
        "title": title,
        "dek": dek,
        "published": published,
        "dateline": "",
        "meta": meta,
        "hero": False,
        "caption": caption,
        "caption_url": caption_url,
        "alt": alt,
        "paras": paras,
        "numbers": numbers,
        "quote": quote,
        "angle": angle,
        "context": context,
        "sources": sources,
        "sources_ld": sources_ld,
        "sensitive": sensitive,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="site")
    ap.add_argument("--out", default="src/content.json")
    args = ap.parse_args()

    site = os.path.abspath(args.site)
    stories = []
    for name in sorted(os.listdir(site)):
        if not os.path.isdir(os.path.join(site, name)):
            continue
        if name in ("img", "fonts", "share", "qism", "tools", "assets"):
            continue
        if not os.path.exists(os.path.join(site, name, "index.html")):
            continue
        st = parse_article(site, name)
        if st:
            stories.append(st)

    stories.sort(key=lambda a: a["published"] or "")
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(stories, f, ensure_ascii=False, indent=1)

    print(f"استخرجت {len(stories)} قصة → {args.out}")
    for st in stories:
        print(f"  {st['published']}  {st['section']:<8} {len(st['paras'])}¶ {len(st['sources'])}مصدر  {st['title'][:50]}")


if __name__ == "__main__":
    sys.exit(main())
