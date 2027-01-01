#!/usr/bin/env python3
"""Build sitemaps/main.xml as an index of the estate's sitemaps.

26 Dec (main): main.xml used to merge every section sitemap into one urlset, so every URL
lived in two files — 3,067 duplicate lines, 1,300 URLs listed twice or more. A URL in three
sitemaps is three signals for one page and it spends crawl budget on a page Google already
has. main.xml is now an index of the sitemaps themselves: it still covers the whole estate
(robots.txt points at it), and it lists no URL twice.

Run from the repository root:  python3 .github/gen_main_sitemap.py
"""
import os
import re
import sys
import urllib.request

BASE = "https://msalah3003-blip.github.io"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LOC = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>")
URL_BLOCK = re.compile(r"<url>(.*?)</url>", re.S)
LASTMOD = re.compile(r"<lastmod>\s*([^<\s]+)\s*</lastmod>")


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": "sitemap-merge/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def entries_from(xml):
    out = {}
    for block in URL_BLOCK.findall(xml):
        m = LOC.search(block)
        if not m:
            continue
        lm = LASTMOD.search(block)
        out[m.group(1)] = lm.group(1) if lm else ""
    return out


def main():
    index_path = os.path.join(ROOT, "sitemap_index.xml")
    if not os.path.exists(index_path):
        print("no sitemap_index.xml", file=sys.stderr)
        return 1
    refs = LOC.findall(open(index_path, encoding="utf-8").read())

    children = []
    root_url = BASE + "/sitemap.xml"
    for ref in refs:
        if ref.rstrip("/").endswith("sitemaps/main.xml"):
            continue
        if ref not in children:
            children.append(ref)
    if root_url not in children:
        children.insert(0, root_url)

    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for c in sorted(children):
        lines.append("  <sitemap><loc>%s</loc></sitemap>" % c)
    lines.append("</sitemapindex>")
    out_path = os.path.join(ROOT, "sitemaps", "main.xml")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("sitemaps/main.xml: index of %d sitemaps (lists no URLs of its own)" % len(children))
    return 0


if __name__ == "__main__":
    sys.exit(main())
