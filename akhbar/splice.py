#!/usr/bin/env python3
"""يدمج مخرَج build.py من dist/index.html في الصفحة الحيّة index.html.

build.py يكتب dist/index.html، وهي نسخة كاملة من الصفحة لكن بلا وسوم الرأس الخاصة
بالنسخة الحيّة (canonical، hreflang، JSON-LD). هذا السكربت يأخذ من dist كتلة
الأخبار فقط (من <p class="lead"> إلى ما قبل صندوق «إزاي بنكتب») ويضعها في
index.html، ثم يضبط ختم آخر تحديث، ثم يعيد كتابة عنوان كل خبر ورابط صفحته
من content/news.json حتى لا يبقى رابط قديم بعد تغيير عنوان.

الترتيب: python3 build.py && python3 splice.py && python3 build_stories.py
"""
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
START = '<p class="lead">'
END = '<div class="box" id="how">'


def main():
    dist = open(os.path.join(ROOT, "dist", "index.html"), encoding="utf-8").read()
    live = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    news = json.load(open(os.path.join(ROOT, "content", "news.json"), encoding="utf-8"))

    block = dist[dist.index(START):dist.index(END)]
    live = live[:live.index(START)] + block + live[live.index(END):]

    # ختم آخر تحديث في الفوتر يتبع تاريخ المحتوى
    m = re.search(r'<span class="spacer">آخر تحديث: [^<]*</span>', dist)
    if m:
        live = re.sub(r'<span class="spacer">آخر تحديث: [^<]*</span>', m.group(0), live)

    # عنوان كل خبر ورابط صفحته من news.json، والتاريخ من تاريخ قراءة الخبر
    fixed = 0
    for n in news["items"]:
        slug = "%s-%s.html" % (n.get("date") or news["updated"], n["id"])
        title = html.escape(n["title"], quote=False)
        cat = html.escape(n["cat"], quote=False)
        pat = re.compile(r'(<article class="item" id="%s">)<h2>.*?</h2>' % re.escape(n["id"]), re.S)
        new = r'\g<1><h2><a href="%s">%s</a><span class="cat">%s</span></h2>' % (slug, title, cat)
        live, k = pat.subn(new, live, count=1)
        fixed += k

    open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write(live)
    print("spliced | headlines rebuilt:", fixed)


if __name__ == "__main__":
    main()
