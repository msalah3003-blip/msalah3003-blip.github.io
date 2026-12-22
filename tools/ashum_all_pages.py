#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rebuild ashum's "all pages in this section" list from the section sitemap.

The list had drifted: the heading said 36 and the list rendered 17, so a reader
could not reach two thirds of the section from its own index. The sitemap is the
one place that says which pages this section publishes, so the list is built
from it, and the heading counts what the list actually holds.

  python3 tools/ashum_all_pages.py            # rewrite
  python3 tools/ashum_all_pages.py --check    # exit 1 if the page disagrees with the sitemap
"""
import html, os, re, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "ashum", "index.html")
MAP = os.path.join(ROOT, "ashum", "sitemap.xml")


def titles(locs):
    out = []
    for u in locs:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "ashum-index/1.0"})
            h = urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "ignore")
            m = re.search(r"<title[^>]*>(.*?)</title>", h, re.S | re.I)
            t = html.unescape(re.sub(r"\s+", " ", m.group(1)).strip()) if m else u
        except Exception:
            t = u
        out.append((u, t))
    return out


def main():
    check = "--check" in sys.argv
    locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", open(MAP, encoding="utf-8").read())
    # The section root is not a page in its own list.
    self_url = "https://msalah3003-blip.github.io/ashum/"
    locs = [u for u in locs if u.rstrip("/") + "/" != self_url]
    rows = titles(locs)
    items = "".join(f'<li><a href="{u}">{html.escape(t)}</a></li>' for u, t in rows)
    new_ul = f'<ul style="line-height:1.9;padding-inline-start:22px">{items}</ul>'
    s = open(PAGE, encoding="utf-8").read()
    m = re.search(r'(<section id="all-pages".*?<h2[^>]*>)([^<]*)(</h2>)', s, re.S)
    if not m:
        print("no #all-pages section", file=sys.stderr)
        return 1
    s2 = s[: m.start(2)] + f"كل صفحات القسم ({len(rows)})" + s[m.end(2):]
    m2 = re.search(r'<ul style="line-height:1\.9;padding-inline-start:22px">.*?</ul>', s2, re.S)
    if not m2:
        print("no all-pages list", file=sys.stderr)
        return 1
    s3 = s2[: m2.start()] + new_ul + s2[m2.end():]
    same = s3 == s
    print(f"sitemap lists {len(rows)} pages; the page lists {m2.group(0).count('<li>')}; heading said {m.group(2)!r}")
    if check:
        return 0 if same else 1
    if not same:
        open(PAGE, "w", encoding="utf-8").write(s3)
        print("rewritten")
    return 0


if __name__ == "__main__":
    sys.exit(main())
