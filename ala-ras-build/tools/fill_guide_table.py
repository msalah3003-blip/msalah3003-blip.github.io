#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""بيملا جدول العناوين والأوصاف في دليل السيو من الملفات المبنية نفسها."""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "..", "ala-ras")
GUIDE = os.path.join(HERE, "..", "docs", "دليل-السيو.html")

LABELS = {
    "index.html": "الرئيسية",
    "about.html": "من نحن",
    "contact.html": "اتصل بنا",
    "privacy.html": "الخصوصية",
    "search.html": "بحث",
    "author/mohamed-salah/index.html": "صفحة الكاتب",
}


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def rows():
    out = []
    for root, dirs, files in os.walk(SITE):
        dirs[:] = [d for d in dirs if d not in ("img", "fonts")]
        for f in files:
            if not f.endswith(".html"):
                continue
            rel = os.path.relpath(os.path.join(root, f), SITE).replace(os.sep, "/")
            html = read(os.path.join(SITE, rel))
            head = html.split("</head>")[0]
            t = re.search(r"<title>(.*?)</title>", head, re.S)
            d = re.search(r'<meta name="description" content="(.*?)">', head, re.S)
            noindex = 'content="noindex' in head
            is_article = "NewsArticle" in head
            label = LABELS.get(rel)
            if not label:
                if rel.startswith("qism/"):
                    label = "قسم · " + (t.group(1).split("·")[0].strip() if t else rel)
                else:
                    label = rel.split("/")[0]
            out.append({
                "rel": rel,
                "label": label,
                "title": t.group(1).strip() if t else "",
                "desc": d.group(1).strip() if d else "",
                "noindex": noindex,
                "article": is_article,
            })
    return out


def table(items):
    head = (
        "<table>\n<tr><th>الصفحة</th><th>العنوان (يظهر في جوجل)</th><th>الوصف</th></tr>\n"
    )
    body = []
    for it in items:
        tag = ""
        if it["noindex"]:
            tag = ' <span class="tag grey">مش متفهرسة</span>'
        body.append(
            "<tr><td class=\"n\">{label}{tag}</td>"
            "<td>{title}<br><span style=\"color:#5f5a4e;font-size:12px\">{tl} حرف</span></td>"
            "<td>{desc}<br><span style=\"color:#5f5a4e;font-size:12px\">{dl} حرف</span></td></tr>".format(
                label=it["label"], tag=tag, title=it["title"], tl=len(it["title"]),
                desc=it["desc"], dl=len(it["desc"]),
            )
        )
    return head + "\n".join(body) + "\n</table>\n"


def main():
    items = rows()
    order = {"index.html": 0, "about.html": 1, "contact.html": 2, "author/mohamed-salah/index.html": 3,
             "privacy.html": 4, "search.html": 5}
    statics = sorted([i for i in items if not i["article"] and not i["rel"].startswith("qism/")],
                     key=lambda i: order.get(i["rel"], 9))
    qisms = sorted([i for i in items if i["rel"].startswith("qism/")], key=lambda i: i["label"])
    arts = [i for i in items if i["article"]]
    arts.sort(key=lambda i: i["rel"])

    html = "<h3>الصفحات الثابتة</h3>\n" + table(statics)
    html += "<h3>الأقسام</h3>\n" + table(qisms)
    html += "<h3>المقالات (%d)</h3>\n" % len(arts) + table(arts)

    guide = read(GUIDE)
    if "<!--TABLE-->" not in guide:
        print("مفيش ماركر TABLE في الدليل", file=sys.stderr)
        return 1
    guide = guide.replace("<!--TABLE-->", html)
    with open(GUIDE, "w", encoding="utf-8") as f:
        f.write(guide)
    print("اتملا الجدول: %d صفحة" % len(items))
    return 0


if __name__ == "__main__":
    sys.exit(main())
