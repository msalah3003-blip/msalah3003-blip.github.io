#!/usr/bin/env python3
"""Rebuild english-bel-arabiyy/ as real files in the repo.

Why: every page under /english-bel-arabiyy/ is served from the GitHub Pages cache but
none of them exist in the repository (checked 2026-12-25: git ls-tree, the contents
API, and the full history all come back empty for that path). When the cache purges,
the link in the channel description breaks.

This script copies each page from the still-live URL, strips the ad code the ghost
pages carry (4 nap5k tags per page plus Adsterra atOptions/bauval.org on the episode
pages), inserts the first-screen answer into the index, and writes the tree so the
next commit makes it real.

Every fetch is asserted: a short body or a non-page stops the run instead of
committing a half-tree.
"""
import base64
import os
import re
import sys
import urllib.request

BASE = "https://msalah3003-blip.github.io/english-bel-arabiyy/"
OUT = "english-bel-arabiyy"

PAGES = [
    "index.html",
    "at-on-in-time.html",
    "some-vs-any.html",
    "R4cNUYeNGGs.html",
    "Su_hu0mz8P0.html",
    "85Sag_8YFoI.html",
    "873ehYOPWdU.html",
    "9L2Im-9had4.html",
    "JbT1tHEj8yk.html",
    "JeWr4DEFnqs.html",
]
ASSETS = [
    "assets/figs/borrow-vs-lend.svg",
    "assets/figs/bring-vs-take.svg",
    "assets/figs/do-vs-make.svg",
    "assets/figs/hope-vs-wish.svg",
    "assets/figs/shadowing-steps.svg",
    "assets/figs/some-vs-any.svg",
    "assets/brand/favicon-32.png",
]
ADS = ("nap5k", "atOptions", "highperformanceformat", "bauval.org", "abscloud.org")
ANSWER = base64.b64decode("PGgyPtil2LLYp9mKINiq2KjYr9ijINiq2KrYudmE2YUg2KXZhtis2YTZitiy2Yog2YjYp9mG2Kog2LnYsdio2YrYnzwvaDI+Cgo8cD7Yp9mE2KrYsdiq2YrYqCDYp9mE2YTZiiDYqNmK2YbZgdi5INin2YTZhdio2KrYr9imINmF2LQg2YfZiCDYqtix2KrZitioINin2YTZhdiv2LHYs9ipLiDYp9io2K/YoyDYqNin2YTYo9i12YjYp9iqINin2YTZhNmKINmF2LQg2YXZiNis2YjYr9ipINmB2Yog2KfZhNi52LHYqNmKOiBQINmIIFYg2YggdGjYjCDZhNij2YbZh9inINmH2Yog2KfZhNmE2Yog2KjYqtmB2LHZkdmCINio2YrZhiDZg9mE2KfZhSDZhdmB2YfZiNmFINmI2YPZhNin2YUg2YXYtCDZhdmB2YfZiNmFLiDYqNi52K/Zh9inINin2K3Zgdi4INin2YTZg9mE2YXYp9iqINis2YjZhyDYrNmF2YQg2KzYp9mH2LLYqdiMINmF2LQg2YHZiiDZgtmI2KfZitmFOiDCq0kgd2FudOKApsK7INmIwqtDYW4gSeKApsK7INij2YbZgdi5INmF2YYg2K7Zhdiz2YrZhiDZg9mE2YXYqSDZhNmI2K3Yr9mH2KcuINio2LnYr9mH2Kcg2KfYs9mF2Lkg2YPYqtmK2LEg2YLYqNmEINmF2Kcg2KrYqtmD2YTZhdiMINmI2KfZhNmC2LHYp9ih2Kkg2YjYp9mE2YPYqtin2KjYqSDYqNi52K/ZitmH2YUuINmI2KfZhNmC2YjYp9i52K8g2KrZitis2Yog2YHZiiDYp9mE2KLYrtix2Iwg2YjYqtin2K7YryDZhdmG2YfYpyDYp9mE2YTZiiDYqNmK2YXZhti52YMg2KrZgdmH2YUg2KPZiCDYqtmB2YfZkdmFINio2LMuPC9wPgoKPHA+2KPZg9iq2LEg2K3Yp9is2Kkg2KjYqtmI2YLZkdmBINin2YTZhtin2LMg2KPYsdio2Lk6INin2YTYqNiv2KfZitipINio2KfZhNmC2YjYp9i52K/YjCDZiNit2YHYuCDZg9mE2YXYp9iqINmF2YYg2LrZitixINis2YXZhNip2Iwg2YjYqtix2KzZhdipINin2YTZg9mE2KfZhSDZg9mE2YXYqSDYqNmD2YTZhdipINmF2YYg2KfZhNi52LHYqNmK2Iwg2YjYp9iz2KrZhtmR2Ykg2YTYrdivINmF2Kcg2YrYqNmC2YkgwqvYrNin2YfYssK7INi52LTYp9mGINmK2KrZg9mE2YUuPC9wPgoKPHA+2YjZgtin2LnYr9ipINin2YTZiNmC2Ko6INi52LTYsSDYr9mC2KfZitmCINmD2YQg2YrZiNmFINij2K3Ys9mGINmF2YYg2LPYp9i52KrZitmGINmF2LHYqSDZgdmKINin2YTYo9iz2KjZiNi52Iwg2YTYo9mGINin2YTZhNi62Kkg2KjYqtir2KjYqiDYqNin2YTYqtmD2LHYp9ixINmF2LQg2KjYp9mE2YXYsNin2YPYsdipINin2YTYt9mI2YrZhNipLjwvcD4KCjxwPtin2KjYr9ijINmF2YYg2YXYs9iq2YjZiSBBMSDZhdi0INmF2YYg2KfZhNmG2LXYjCDZiNin2LnYsdmBINmF2LPYqtmI2KfZgyDYp9mE2KPZiNmELiDZhdi12K/YsSDZiNin2K3YryDZhdi52KrZhdivINmK2YPZgdmKOiA8YSBocmVmPSJodHRwczovL2xlYXJuZW5nbGlzaC5icml0aXNoY291bmNpbC5vcmcvIj5Ccml0aXNoIENvdW5jaWwgTGVhcm5FbmdsaXNoPC9hPtiMINmF2YjYp9ivINmF2KzYp9mG2YrYqSDZhdix2KrYqNipINi52YTZiSDZhdiz2KrZiNmK2KfYqiBDRUZSINmI2YXYudin2YfYpyDYp9mF2KrYrdin2YYg2YXYs9iq2YjZiSDZhdis2KfZhtmK2Iwg2Yg8YSBocmVmPSJodHRwczovL3d3dy5jYW1icmlkZ2VlbmdsaXNoLm9yZy9sZWFybmluZy1lbmdsaXNoLyI+2KfZhdiq2K3Yp9mGINmD2KfZhdio2LHZitiv2Kwg2KfZhNiz2LHZiti5PC9hPiDYp9mE2YTZiiDYqNmK2YLZiNmE2YMg2KrYqNiv2KMg2YXZhiDYo9mG2YfZiiDZhdiz2KrZiNmJLiDYp9mE2KfYqtmG2YrZhiDZhdis2KfZhtmK2YrZhtiMINmI2KfZhNin2KrZhtmK2YYg2YXYpNiz2LPYp9iqINio2KrYudmE2ZHZhSDYpdmG2KzZhNmK2LLZiiDZiNio2KrYrtiq2KjYsdmHLjwvcD4=").decode("utf-8")
LOGO = "https://msalah3003-blip.github.io/assets/brand/logo-mark-512.png"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read()


def strip_scripts(html):
    return re.sub(r"<script\b.*?</script>", "", html, flags=re.S | re.I)


def drop_block(html, pattern):
    out, i = [], 0
    while True:
        m = re.search(pattern, html[i:], re.I)
        if not m:
            out.append(html[i:])
            break
        out.append(html[i:i + m.start()])
        tag = m.group(1).lower()
        depth, j, closed = 1, i + m.end(), False
        for t in re.compile(r"</?%s\b[^>]*>" % tag, re.I).finditer(html, j):
            if t.group(0).startswith("</"):
                depth -= 1
                if depth == 0:
                    j, closed = t.end(), True
                    break
            else:
                depth += 1
        i = j if closed else len(html)
    return "".join(out)


def clean(html):
    html = strip_scripts(html)
    html = drop_block(html, r'<(div|ins)\b[^>]*class="ad-slot[^"]*"[^>]*>')
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    return html


def main():
    os.makedirs(os.path.join(OUT, "assets", "figs"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "assets", "brand"), exist_ok=True)
    written = []

    for page in PAGES:
        try:
            raw = get(BASE + page).decode("utf-8")
        except Exception as e:
            print("::error::fetch failed %s: %s" % (page, e))
            return 1
        if len(raw) < 5000 or "<html" not in raw.lower():
            print("::error::%s came back as %d bytes, not a page" % (page, len(raw)))
            return 1
        html = clean(raw)
        if page == "index.html":
            m = re.search(r"<h1\b[^>]*>.*?</h1>", html, re.S)
            if not m:
                print("::error::index has no h1 to anchor the answer under")
                return 1
            if "firstscreen" not in html:
                html = html[:m.end()] + '\n<div class="firstscreen">\n' + ANSWER + "\n</div>\n" + html[m.end():]
                html = html.replace("</style>", ".firstscreen{margin:26px 0;padding:22px 20px;border-radius:16px;"
                                    "background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.12)}"
                                    ".firstscreen h2{margin-top:0}</style>", 1)
            html = html.replace(BASE + "assets/brand/header-dark-1500.png", LOGO)
            html = html.replace("assets/brand/header-dark-1500.png", LOGO)
        for bad in ADS:
            if bad in html:
                print("::error::%s still carries %s" % (page, bad))
                return 1
        path = os.path.join(OUT, page)
        open(path, "w", encoding="utf-8").write(html)
        written.append(path)
        print("page %s %d bytes" % (page, len(html.encode())))

    for asset in ASSETS:
        try:
            data = get(BASE + asset)
        except Exception as e:
            print("::error::asset fetch failed %s: %s" % (asset, e))
            return 1
        if len(data) < 200:
            print("::error::%s came back as %d bytes" % (asset, len(data)))
            return 1
        path = os.path.join(OUT, asset)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "wb").write(data)
        written.append(path)
        print("asset %s %d bytes" % (asset, len(data)))

    urls = [BASE + p for p in PAGES if p != "index.html"]
    urls.insert(0, BASE)
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        sm.append("  <url><loc>%s</loc><lastmod>2026-12-25</lastmod></url>" % u)
    sm.append("</urlset>")
    path = os.path.join(OUT, "sitemap.xml")
    open(path, "w", encoding="utf-8").write("\n".join(sm) + "\n")
    written.append(path)
    print("sitemap %d urls" % len(urls))

    print("files:", len(written))
    return 0


if __name__ == "__main__":
    sys.exit(main())
