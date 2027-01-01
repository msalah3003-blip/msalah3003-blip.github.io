#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build sitemap.xml from the live site, not from the old sitemap files.

- Seeds: every child sitemap listed in sitemap_index.xml + sitemap.xml
- Then follows internal links (2 passes) to catch pages missing from any sitemap
- Verifies every URL returns 200
- Collapses the /x/index.html duplicate of /x/ into one canonical URL
- Excludes build/app artefacts that must never be indexed
- Writes sitemap.xml (single urlset; the site is far below the 50k/50MB limits)

Usage:  python3 build_sitemap.py [--out sitemap.xml] [--dry-run]
"""
import argparse, concurrent.futures, json, re, sys, urllib.parse, urllib.request
from email.utils import parsedate_to_datetime

SITE = "msalah3003-blip.github.io"
BASE = f"https://{SITE}"
UA = {"User-Agent": "Mozilla/5.0 (sitemap-builder)"}

# Never index these: source fragments, temp files, auth endpoints, app shells.
EXCLUDE_PATTERNS = [
    r"/_src/",
    r"/data/",
    r"/tmp/",
    r"/oauth2callback/?$",
    r"\.webmanifest$",
    r"/affiliate-offers-preview\.html$",
    r"/construction/canvas/",
    r"/construction/project\.html$",
    r"/empire-app/d/",
    r"/ulum-basita-science/en/?$",   # redirect bridge to the Blogger blog; its parent 404s
]
EXCLUDE_RE = re.compile("|".join(EXCLUDE_PATTERNS))
ASSET_RE = re.compile(r"\.(css|js|png|jpe?g|svg|webp|ico|xml|txt|json|pdf|woff2?|mp4|webmanifest)$", re.I)

def canon(u):
    return u[: -len("index.html")] if u.endswith("/index.html") else u

def norm(link, base):
    if link.startswith(("#", "mailto:", "javascript:")):
        return None
    p = urllib.parse.urlparse(urllib.parse.urljoin(base, link))
    if p.netloc != SITE:
        return None
    path = p.path
    if not path.endswith("/") and not re.search(r"\.[A-Za-z0-9]{1,5}$", path):
        path += "/"
    return canon(f"{BASE}{path}")

def fetch(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25)
        return u, r.status, r.read().decode("utf-8", "ignore")
    except Exception:
        return u, 0, ""

def head_lastmod(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, method="HEAD", headers=UA), timeout=20)
        d = r.headers.get("Last-Modified")
        return u, parsedate_to_datetime(d).strftime("%Y-%m-%d") if d else None
    except Exception:
        return u, None

def seeds():
    out = set()
    for entry in (f"{BASE}/sitemap_index.xml", f"{BASE}/sitemap.xml"):
        _, s, h = fetch(entry)
        if s == 200:
            out |= set(re.findall(r"<loc>([^<]+)</loc>", h))
    # one level of child sitemaps
    children = [u for u in list(out) if u.endswith(".xml")]
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        for _, _, h in ex.map(fetch, children):
            out |= set(re.findall(r"<loc>([^<]+)</loc>", h))
    return {u for u in out if not u.endswith(".xml")}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="sitemap.xml")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true",
                    help="write even if the new sitemap is smaller than the existing one")
    a = ap.parse_args()

    known = {}
    todo = sorted(seeds())
    for _pass in range(2):
        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
            for u, s, h in ex.map(fetch, todo):
                # A page that tells robots not to index it must never be in the
                # sitemap: the two signals contradict each other and the crawl
                # budget is spent on a page that cannot be indexed.
                noindex = bool(s == 200 and re.search(
                    r'<meta[^>]+name=["\']robots["\'][^>]*content=["\'][^"\']*noindex', h, re.I))
                # A page whose canonical points at a different URL is a
                # duplicate of that page: list the canonical target, not this one.
                cm = re.search(r'<link[^>]+rel=["\']canonical["\'][^>]*href=["\']([^"\']+)', h, re.I)
                selfcanon = True
                if cm:
                    target = urllib.parse.urljoin(u, cm.group(1))
                    selfcanon = target.rstrip('/') == canon(u).rstrip('/')
                known[canon(u)] = {"status": s, "noindex": noindex, "selfcanon": selfcanon,
                                   "links": re.findall(r'href="([^"]+)"', h) if s == 200 else []}
        discovered = set()
        for u, v in known.items():
            for l in v["links"]:
                t = norm(l, u)
                if t and t not in known:
                    discovered.add(t)
        todo = sorted(discovered)
        if not todo:
            break

    live = [u for u, v in known.items()
            if v["status"] == 200 and not v.get("noindex") and v.get("selfcanon", True)
            and not ASSET_RE.search(u) and not EXCLUDE_RE.search(u)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        lastmod = dict(ex.map(head_lastmod, live))
    today = __import__("datetime").date.today().isoformat()
    rows = sorted((u, lastmod.get(u) or today) for u in live)

    body = ['<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    body += [f"  <url><loc>{u}</loc><lastmod>{d}</lastmod></url>" for u, d in rows]
    body.append("</urlset>")
    xml = "\n".join(body) + "\n"

    dead = [u for u, v in known.items() if v["status"] != 200]
    print(f"pages checked: {len(known)}")
    print(f"in sitemap:    {len(rows)}")
    print(f"excluded:      {sum(1 for u in known if EXCLUDE_RE.search(u))}")
    print(f"noindex:       {sum(1 for v in known.values() if v.get('noindex'))}")
    print(f"dup-canonical: {sum(1 for v in known.values() if v.get('selfcanon') is False)}")
    print(f"dead (non-200):{len(dead)}")
    for u in dead[:20]:
        print("  dead:", u)
    if a.dry_run:
        print("dry run, nothing written")
        return
    # A crawl cut short (rate limiting, network) yields a smaller sitemap, and
    # writing it silently shrinks what search engines are told about the site.
    # Measured 2026-12-14: a short crawl wrote 186 URLs over a 1,059-URL file.
    import os as _os
    current = 0
    if _os.path.exists(a.out):
        try:
            current = open(a.out, encoding="utf-8").read().count("<loc>")
        except Exception:
            current = 0
    if len(rows) < current and not a.force:
        print(f"ABORT: built {len(rows)} URLs but {a.out} already has {current}. "
              "A short crawl must not overwrite a larger sitemap. Use --force to override.")
        return 2
    if dead and len(dead) > max(10, len(known) // 20):
        print(f"ABORT: {len(dead)} of {len(known)} pages did not return 200 - the crawl looks cut short. "
              "Use --force to override.")
        return 2
    open(a.out, "w").write(xml)
    print(f"wrote {a.out} ({len(xml)} bytes)")

if __name__ == "__main__":
    main()
