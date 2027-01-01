#!/usr/bin/env python3
"""يبني sitemap-full.xml من الشجرة نفسها + search-index.json.

خريطة كاملة جانب sitemap.xml اللي بيكتبه وكيل تاني: نفس صيغة الروابط
(المجلد اللي فيه index.html بيبقى /dir/)، وتستبعد اللي مش صفحات:
_src/fragments/ وandroid/ وnode_modules والمستودعات الشقيقة، وأي ملف
فيه meta robots noindex.

    python3 .github/gen_sitemap_full.py            # يولّد sitemap-full.xml
    python3 .github/gen_sitemap_full.py --check    # + يقيس كام <loc> بيرد 200
"""
import json, os, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://msalah3003-blip.github.io"
SKIP_DIRS = {".git", "node_modules", "_site", "_src", "android", "ala-ras-build",
             "ala-ras-kol-daqiqa", ".github", "img", "assets", "fonts"}
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]*content=["\'][^"\']*noindex', re.I)


def walk_pages():
    out = []
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in SKIP_DIRS and not d.startswith(".")]
        for f in fn:
            if not f.endswith(".html"):
                continue
            full = os.path.join(dp, f)
            rel = os.path.relpath(full, ROOT).replace(os.sep, "/")
            if "/_src/" in rel or rel.startswith(("android/", "_src/")):
                continue
            try:
                head = open(full, encoding="utf-8", errors="ignore").read(4000)
            except Exception:
                continue
            if NOINDEX.search(head):
                continue
            out.append(rel)
    return sorted(set(out))


def to_url(rel):
    if rel.endswith("/index.html"):
        return SITE + "/" + rel[: -len("index.html")]
    if rel == "index.html":
        return SITE + "/"
    return SITE + "/" + rel


def head_ok(url):
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, method=method, headers={"User-Agent": "sitemap-full/1.0"})
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status == 200
        except Exception:
            continue
    return False


def main():
    pages = walk_pages()
    urls = [to_url(p) for p in pages]
    # الاتحاد: كل اللي في سايتماب الموقع (بيغطي مستودعات شقيقة على نفس الهوست)
    # + كل صفحة في الشجرة مش موجودة فيه. الرقم واحد، مفيش خريطتين متعارضتين.
    base = os.path.join(ROOT, "sitemap.xml")
    if os.path.exists(base):
        have = set(re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", open(base, encoding="utf-8").read()))
        seen = set(urls)
        for u in sorted(have):
            if u not in seen:
                urls.append(u); seen.add(u)
    urls = sorted(set(urls))
    body = ['<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    body += ["  <url><loc>%s</loc></url>" % u for u in urls]
    body.append("</urlset>")
    dest = os.path.join(ROOT, "sitemap-full.xml")
    open(dest, "w", encoding="utf-8").write("\n".join(body) + "\n")
    report = {"locs": len(urls), "bytes": os.path.getsize(dest), "out": dest}
    if "--check" in sys.argv:
        with ThreadPoolExecutor(max_workers=8) as ex:
            res = list(ex.map(head_ok, urls))
        ok = sum(1 for r in res if r)
        report["serve_200"] = ok
        report["not_200"] = len(urls) - ok
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
