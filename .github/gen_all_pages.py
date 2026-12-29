#!/usr/bin/env python3
"""يبني all-pages.html من سايتماب الموقع نفسه (نفس المصدر، رقم واحد).

المصدر: sitemap.xml (كل <loc>). العنوان من search-index.json لو موجود،
وإلا من مسار الصفحة. لا يقرأ ولا يعدّل أي صفحة أخرى.
"""
import json, os, re, html, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://msalah3003-blip.github.io"

def load_titles():
    p = os.path.join(ROOT, "search-index.json")
    t = {}
    if os.path.exists(p):
        for e in json.load(open(p, encoding="utf-8")):
            u = (e.get("u") or "").rstrip("/")
            if u: t[u] = e.get("t") or ""
    return t

def section_of(path):
    seg = path.strip("/").split("/")
    if len(seg) == 1:
        return "الصفحات الرئيسية"
    return seg[0]

def main():
    sm = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
    locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sm)
    titles = load_titles()
    seen, rows = set(), []
    for u in locs:
        p = re.sub(r"^https?://[^/]+", "", u).lstrip("/")
        if not p or p in seen: continue
        seen.add(p)
        rows.append((p, titles.get(u.rstrip("/"), "")))
    groups = collections.OrderedDict()
    for p, t in rows:
        groups.setdefault(section_of(p), []).append((p, t))
    out = ['<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width,initial-scale=1">',
           '<title>فهرس كل الصفحات — %d صفحة</title>' % len(rows),
           '<meta name="description" content="كل صفحات الموقع في صفحة واحدة، مقسّمة بالأقسام: %d صفحة.">' % len(rows),
           '<style>body{font-family:system-ui,"Segoe UI",Tahoma,sans-serif;margin:0;padding:16px;line-height:1.7;'
           'background:#fff;color:#111}h1{font-size:22px;margin:.2rem 0}h2{font-size:17px;margin:1.4rem 0 .4rem;'
           'border-bottom:1px solid #ddd;padding-bottom:.2rem}ul{margin:0;padding-inline-start:1.1rem}'
           'li{margin:.15rem 0;font-size:14px}a{color:#0b57d0;text-decoration:none}a:hover{text-decoration:underline}'
           '.n{color:#666;font-size:13px}</style></head><body>',
           '<h1>فهرس كل الصفحات</h1>',
           '<p class="n">%d صفحة — مولّد من سايتماب الموقع. '
           '<a href="/molakhas-all.html">فهرس الملخصات الكامل</a> · <a href="/">الرئيسية</a></p>' % len(rows)]
    for sec, items in groups.items():
        out.append('<h2 id="%s">%s <span class="n">(%d)</span></h2><ul>' % (
            html.escape(sec), html.escape(sec), len(items)))
        for p, t in sorted(items):
            out.append('<li><a href="/%s">%s</a></li>' % (html.escape(p), html.escape(t or p)))
        out.append('</ul>')
    out.append('</body></html>')
    dest = os.path.join(ROOT, "all-pages.html")
    open(dest, "w", encoding="utf-8").write("\n".join(out))
    print(json.dumps({"pages": len(rows), "sections": len(groups), "hrefs": sum(1 for p, _ in rows),
                      "out": dest, "bytes": os.path.getsize(dest)}, ensure_ascii=False))

if __name__ == "__main__":
    main()
