#!/usr/bin/env python3
"""فحص واحد لمرحلة «موقع/مدونة → مشترك»: الرقم، والـ٣ صفحات الكبيرة، وهل العدّاد بيعدّ.

الرقم الأساس (٢٦/١٢ ٠١:٢٩): ١٣٢ لينك على المواقع + ٣٢ على المدونات = **١٦٤**.
نفس أمر القياس بالظبط هو اللي بيعيد الرقم ده، عشان المقارنة تبقى على نفس الأساس:
  - المواقع: كل ملفات *.html في الريبو (tools/audience_sub_links.py)
  - المدونات: صفحة كل مدونة من book/all-channels.html (tools/audience_blogs.py)

  python3 tools/audience_verify.py <repo_root> [YYYY-MM-DD]

بيطلّع JSON: الرقمين، والمجموع، والفرق عن الأساس، وحالة كل صفحة اشتراك من الـ٣ الكبار
(الصفحة ٢٠٠ · العدّاد موجود في الـHTML · قيمة المفتاح دلوقتي).
قيمة المفتاح لوحدها مش «بيعدّ» — «بيعدّ» بتتأكد بمقارنة قيمتين بينهم وقت.
"""
import datetime
import json
import os
import re
import subprocess
import sys

BASE_SITE, BASE_BLOG = 132, 32
TARGETS = ["@ArchitectureEngineer", "@AlAqeedahBilDalil", "@TarikhHikaya"]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")
SITE = "https://msalah3003-blip.github.io"


def run_json(args):
    p = subprocess.run([sys.executable] + args, capture_output=True, text=True)
    if p.returncode != 0:
        return {"error": (p.stderr or "")[-400:]}
    try:
        return json.loads(p.stdout)
    except Exception:
        return {"error": "unparsable output"}


def curl(url):
    p = subprocess.run(["curl", "-s", "-m", "25", "-A", UA, "-w", "\n%{http_code}", url],
                       capture_output=True, text=True)
    body, _, code = (p.stdout or "").rpartition("\n")
    return body, code.strip()


def gosub_slug(repo_root, handle):
    base = os.path.join(repo_root, "go", "sub")
    if not os.path.isdir(base):
        return None
    for slug in sorted(os.listdir(base)):
        p = os.path.join(base, slug, "index.html")
        if not os.path.isfile(p):
            continue
        body = open(p, encoding="utf-8", errors="replace").read()
        if handle.lower() in body.lower():
            return slug
    return None


def main():
    root = sys.argv[1]
    day = sys.argv[2] if len(sys.argv) > 2 else datetime.date.today().isoformat()
    here = os.path.dirname(os.path.abspath(__file__))

    site = run_json([os.path.join(here, "audience_sub_links.py"), root, day])
    blogs = run_json([os.path.join(here, "audience_blogs.py"), day])

    site_links = (site.get("totals") or {}).get("links")
    blog_links = (blogs.get("totals") or {}).get("with_sub_link")
    total = None
    if isinstance(site_links, int) and isinstance(blog_links, int):
        total = site_links + blog_links

    targets = []
    for h in TARGETS:
        slug = gosub_slug(root, h)
        row = {"handle": h, "slug": slug}
        if slug:
            url = "%s/go/sub/%s/" % (SITE, slug)
            body, code = curl(url)
            row["url"] = url
            row["http"] = code
            m = re.search(r"abacus\.jasoncameron\.dev/hit/oneworld-evo/([A-Za-z0-9_-]+)", body)
            row["counter_key"] = m.group(1) if m else None
            row["beacon_in_html"] = bool(m)
            if m:
                kb, kc = curl("https://abacus.jasoncameron.dev/get/oneworld-evo/" + m.group(1))
                row["key_http"] = kc
                try:
                    row["key_value"] = json.loads(kb).get("value")
                except Exception:
                    row["key_value"] = None
        else:
            row["status"] = "page_missing"
        targets.append(row)

    out = {
        "schema": "audience/verify/1", "date": day,
        "basis": "site = كل *.html في الريبو · blogs = صفحة كل مدونة · الأساس ٢٦/١٢ ٠١:٢٩",
        "baseline": {"site": BASE_SITE, "blog": BASE_BLOG, "total": BASE_SITE + BASE_BLOG},
        "now": {"site": site_links, "blog": blog_links, "total": total},
        "delta": None if total is None else total - (BASE_SITE + BASE_BLOG),
        "errors": {k: v for k, v in (("site", site.get("error")), ("blogs", blogs.get("error"))) if v},
        "targets": targets,
        "note": "key_value مش دليل عدّ لوحده: لازم قيمتين بينهم وقت. page_missing = الصفحة لسه ما اتعملتش.",
    }
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
