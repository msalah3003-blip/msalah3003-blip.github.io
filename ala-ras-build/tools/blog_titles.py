#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""blog_titles.py — كتالوج عناوين كامل لكل مدونة عندنا، ملف لكل مدونة.

    python3 tools/blog_titles.py                # يقرا كل المدونات ويكتب data/blog-titles/<blog>.json
    python3 tools/blog_titles.py --only simple-science,future-world

السبب (main، ٢٦/١٢): `dup_check` كان بيعتمد على فيدات وصفحات فهارس، وطلعت ١٩٣ عنوان من ١٠ مدونات —
تغطية ناقصة، والفجوة دي بالظبط اللي بتخلّي مقال مكرر يعدّي. الفيد نفسه بيقول إن ١٧ من ١٨ صف CHECK
عنوانهم منشور فعلًا، فالمدونات فيها كتالوج أكبر بكتير من اللي كنا بنقارن بيه.

الطريقة: شجرة الريبو من GitHub API (كل صفحات .html)، وبعدين عنوان كل صفحة من raw.githubusercontent
(<title> مع شيل اسم الموقع، و<h1> كاحتياطي). صفحة مش بتفتح = بتتسجل في errors، ومش بتتحسب عنوان.

ملف واحد لكل مدونة: data/blog-titles/<blog>.json
  {"blog": "...", "updated_at": "...", "pages": 119, "titles": 116, "errors": [], "items": [{"path","url","title"}]}
"""
import argparse
import concurrent.futures
import json
import os
import re
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "data", "blog-titles")
OWNER = "msalah3003-blip"
BLOGS = ["simple-science", "future-world", "little-hearts-world", "history-civilizations",
         "mystery-puzzles", "architecture-engineer", "thikaa", "oneworld-explained",
         "simple-explainers", "star-stories"]
PROPS = "https://msalah3003-blip.github.io/properties/"
SKIP = re.compile(r"(^|/)(about|contact|privacy|terms|disclaimer|404|search|index|sitemap|"
                  r"editorial-method|credits|share-cards|data)\.html$", re.I)
UA = {"User-Agent": "Mozilla/5.0 (ala-ras blog title index)"}


def get(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "replace")


def tree_paths(blog):
    for branch in ("main", "master"):
        try:
            d = json.loads(get("https://api.github.com/repos/%s/%s/git/trees/%s?recursive=1"
                               % (OWNER, blog, branch)))
        except Exception:
            continue
        t = d.get("tree") or []
        if t:
            return [p["path"] for p in t if p.get("type") == "blob"]
    return []


def clean_title(raw):
    t = re.sub(r"<[^>]+>", " ", raw or "")
    t = re.sub(r"\s+", " ", t).strip()
    for sep in (" | ", " — ", " – ", " - "):
        if sep in t:
            head = t.split(sep)[0].strip()
            if len(head) > 12:
                t = head
    return t


def page_title(blog, path):
    url = "https://raw.githubusercontent.com/%s/%s/main/%s" % (OWNER, blog, path)
    try:
        h = get(url, timeout=20)
    except Exception as e:  # noqa: BLE001
        return path, None, str(e)[:60]
    m = re.search(r"<title[^>]*>(.*?)</title>", h, re.S | re.I)
    title = clean_title(m.group(1)) if m else ""
    if len(title) < 8:
        m2 = re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S | re.I)
        title = clean_title(m2.group(1)) if m2 else ""
    if len(title) < 8:
        return path, None, "no_title"
    return path, title, None


def blogspot_blogs():
    """كل المدونات على Blogspot من فهرس المواقع — دي اللي فيها المقالات فعلًا.

    26/12 (main): كتالوج جيت هب طلع ٣٩٣ عنوان من ١٠ مدونات، والمدونات الحقيقية ٣٦ مدونة على Blogspot
    فيها ٩٧٥ عنوان. الفرق هو الفجوة اللي كانت هتخلّي مقال مكرر يعدّي.
    """
    try:
        h = get(PROPS)
    except Exception:
        return []
    return sorted(set(re.findall(r"https://([a-z0-9-]+)\.blogspot\.com", h)))


def build_blogspot(blog):
    url = "https://%s.blogspot.com/feeds/posts/default?alt=json&max-results=500" % blog
    items, errors = [], []
    try:
        d = json.loads(get(url, timeout=30))
    except Exception as e:  # noqa: BLE001
        return {"blog": blog, "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "pages": 0, "titles": 0, "errors": [{"path": url, "error": str(e)[:80]}], "items": []}
    for e in ((d.get("feed") or {}).get("entry") or []):
        t = ((e.get("title") or {}).get("$t") or "").strip()
        link = ""
        for l in (e.get("link") or []):
            if l.get("rel") == "alternate":
                link = l.get("href") or ""
                break
        if t:
            items.append({"path": link, "url": link, "title": t})
    return {"blog": blog, "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "pages": len(items), "titles": len(items), "errors": errors, "items": items}


def build(blog):
    paths = tree_paths(blog)
    pages = [p for p in paths if p.endswith(".html") and not SKIP.search(p)]
    items, errors = [], []
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        for path, title, err in pool.map(lambda p: page_title(blog, p), pages):
            if title:
                items.append({"path": path, "url": "https://msalah3003-blip.github.io/%s/%s" % (blog, path),
                              "title": title})
            elif err:
                errors.append({"path": path, "error": err})
    data = {"blog": blog, "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "pages": len(pages), "titles": len(items), "errors": errors[:20], "items": items}
    os.makedirs(OUT, exist_ok=True)
    json.dump(data, open(os.path.join(OUT, blog + ".json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--github", action="store_true", help="اقرا صفحات جيت هب بدل فيد Blogspot")
    args = ap.parse_args()
    blogs = [b.strip() for b in args.only.split(",") if b.strip()]
    if not blogs:
        blogs = blogspot_blogs() or BLOGS
    total_pages = total_titles = 0
    os.makedirs(OUT, exist_ok=True)
    for b in blogs:
        d = build_blogspot(b) if not args.github else build(b)
        if not args.github:
            json.dump(d, open(os.path.join(OUT, b + ".json"), "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)
        total_pages += d["pages"]
        total_titles += d["titles"]
        print("· %-24s %3d صفحة · %3d عنوان · %d خطأ" % (b, d["pages"], d["titles"], len(d["errors"])))
    print("· الإجمالي: %d صفحة · %d عنوان · ملف لكل مدونة في data/blog-titles/" % (total_pages, total_titles))
    if not total_titles:
        print("✗ صفر عنوان = مسار غلط، مش كتالوج فاضي")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
