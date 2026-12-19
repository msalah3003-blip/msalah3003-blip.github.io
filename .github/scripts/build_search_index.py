#!/usr/bin/env python3
"""Build search-index.json from sitemap.xml and add the search script to every page.

Run by .github/workflows/search-index.yml. Safe to run repeatedly: the index is
rebuilt from scratch and the script tag is only added to pages that lack it.

For each sitemap URL the title and meta description are taken from the local
file when it exists, otherwise from the live page (some sitemap directories are
mirrored into the deployment and are not present in this repository).
"""
import html
import json
import os
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = "https://msalah3003-blip.github.io/"
TAG = '<script src="/assets/search.js?v=2" defer></script>'
TAG_RE = re.compile(r'<script[^>]+src="[^"]*assets/search\.js[^"]*"[^>]*></script>')
UA = {"User-Agent": "Mozilla/5.0 (compatible; ow-search-index/1.0)"}


def local_path(url):
    if not url.startswith(BASE):
        return None
    p = url[len(BASE):]
    for cand in ([p] if p.endswith(".html") else [p + "index.html", p]):
        full = os.path.join(ROOT, cand)
        if cand and os.path.isfile(full):
            return full
    return None


def extract(h):
    t = re.search(r"<title[^>]*>(.*?)</title>", h, re.S)
    d = re.search(r"<meta[^>]+name=[\"']description[\"'][^>]+content=[\"'](.*?)[\"']", h, re.S | re.I)
    title = html.unescape(re.sub(r"\s+", " ", t.group(1)).strip()) if t else ""
    desc = html.unescape(re.sub(r"\s+", " ", d.group(1)).strip()) if d else ""
    return title, desc


def entry(url):
    path = local_path(url)
    if path:
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                title, desc = extract(f.read())
        except OSError:
            return None
    else:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
                if r.status != 200:
                    return None
                title, desc = extract(r.read().decode("utf-8", "replace"))
        except Exception:
            return None
    if not title and not desc:
        return None
    return {"u": url, "t": title[:160], "d": desc[:200]}


def main():
    sm = os.path.join(ROOT, "sitemap.xml")
    if not os.path.isfile(sm):
        print("no sitemap.xml", file=sys.stderr)
        return 1
    with open(sm, encoding="utf-8") as f:
        locs = [u.strip() for u in re.findall(r"<loc>(.*?)</loc>", f.read())]
    out = []
    with ThreadPoolExecutor(max_workers=16) as ex:
        for e in ex.map(entry, locs):
            if e:
                out.append(e)
    out.sort(key=lambda e: e["u"])
    dest = os.path.join(ROOT, "search-index.json")
    with open(dest, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print("index: %d of %d urls, %d bytes" % (len(out), len(locs), os.path.getsize(dest)))

    added = 0
    updated = 0
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules", "empire-app")]
        for name in filenames:
            if not name.endswith(".html"):
                continue
            p = os.path.join(dirpath, name)
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    h = f.read()
            except OSError:
                continue
            m = TAG_RE.search(h)
            if m:
                if m.group(0) == TAG:
                    continue
                nh = h[:m.start()] + TAG + h[m.end():]
                updated += 1
            else:
                i = h.rfind("</body>")
                if i < 0:
                    i = h.rfind("</html>")
                if i < 0:
                    continue
                nh = h[:i] + TAG + "\n" + h[i:]
                added += 1
            with open(p, "w", encoding="utf-8") as f:
                f.write(nh)
    print("pages given the search script: %d new, %d updated to the current version" % (added, updated))
    return 0


if __name__ == "__main__":
    sys.exit(main())
