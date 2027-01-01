#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Write empire-app/data/articles.json from the Pages sites' own sitemaps.

2026-12-13: this file used to say, in its own note, "add a row here with every new article on
Pages". Nothing wrote it, so it measured who last read the note: its last row was 10 December
while the sites kept serving. The sitemaps are the sites' own statement of what they publish,
so they are the source and this script is the writer.

Merge, never replace: a row already in the file keeps its title, because a sitemap carries a URL
and a date but no headline. A URL the file has not seen is added, and its title is read from the
page itself; if that read fails the row is written with the slug and marked title_source=slug
rather than invented.
"""
import json, os, re, sys, urllib.request, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "empire-app", "data", "articles.json")
SITE = "https://msalah3003-blip.github.io/"
SITEMAPS = ["sitemap.xml", "preipo/sitemap.xml", "ashum/sitemap.xml", "properties/sitemap.xml",
            "portfolio/sitemap.xml", "about/sitemap.xml", "en/sitemap.xml", "de/sitemap.xml"]
UA = {"User-Agent": "Mozilla/5.0 (compatible; one-world-ledger/1.0)"}
TITLE_BUDGET = 12


def get(url, timeout=25):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read().decode("utf-8", "replace")


def site_of(url):
    path = url[len(SITE):] if url.startswith(SITE) else url
    seg = path.strip("/").split("/")
    return seg[0] if seg and seg[0] else "root"


def page_title(url):
    try:
        html = get(url)
        m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
        if m:
            t = re.sub(r"\s+", " ", m.group(1)).strip()
            return t[:160] or None
    except Exception:
        return None
    return None


def main(out_path=OUT):
    try:
        existing = json.load(open(out_path, encoding="utf-8"))
    except Exception:
        existing = {}
    rows = list(existing.get("articles") or [])
    by_link = {r.get("link"): r for r in rows if r.get("link")}

    found, errors = [], []
    for sm in SITEMAPS:
        url = SITE + sm
        try:
            xml = get(url)
        except Exception as exc:
            errors.append({"sitemap": url, "error": type(exc).__name__})
            continue
        for loc, lastmod in re.findall(r"<loc>([^<]+)</loc>\s*(?:<lastmod>([^<]+)</lastmod>)?", xml):
            loc = loc.strip()
            if not loc.startswith(SITE) or loc.endswith(".xml"):
                continue
            found.append((loc, (lastmod or "").strip()[:10] or None))

    added = 0
    titles_read = 0
    for loc, lastmod in found:
        if loc in by_link:
            row = by_link[loc]
            if lastmod and not row.get("published_at"):
                row["published_at"] = lastmod
            continue
        title = None
        if titles_read < TITLE_BUDGET:
            title = page_title(loc)
            titles_read += 1
        row = {"site": site_of(loc), "title": title or loc.rstrip("/").split("/")[-1],
               "link": loc, "published_at": lastmod, "blog_id": None}
        if not title:
            row["title_source"] = "slug"
        rows.append(row)
        by_link[loc] = row
        added += 1

    rows.sort(key=lambda r: str(r.get("published_at") or ""), reverse=True)
    out = {
        "schema": existing.get("schema") or "empire.articles/1",
        "updated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generated_by": "tools/build_articles_ledger.py, from the Pages sitemaps",
        "note": "سجل مقالات GitHub Pages. بيتولّد من خرائط الموقع (sitemap) لكل موقع، مش بيتكتب بإيد. الصف اللي موجود بيحتفظ بعنوانه؛ الصفحة الجديدة بيتقرا عنوانها من الصفحة نفسها، ولو القراءة فشلت بيتكتب العنوان من الرابط ومعلَّم title_source=slug.",
        "sitemaps_read": len(SITEMAPS) - len(errors),
        "sitemaps_failed": errors,
        "count": len(rows),
        "added_this_run": added,
        "articles": rows,
    }
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote %s: %d rows (%d added, %d titles read, %d sitemaps failed)"
          % (out_path, len(rows), added, titles_read, len(errors)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else OUT))
