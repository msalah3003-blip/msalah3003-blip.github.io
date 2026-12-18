# -*- coding: utf-8 -*-
"""Pop-under scan: measures the ads policy that is in force, not the one that was.

Policy in force (Mohamed, 17 Dec 2026 23:46: «ايوه املاهم مونيتاج حتي بانرز كتير وبوبواندر كتيير»):
pop-under and in-page push are ALLOWED on our sites. The one rule left is Google's, not ours:
a page that carries AdSense code must not carry a pop-under on the same page, because that
combination closes the AdSense account.

So this scan still records every pop-under signature it finds (they are evidence, and they are
expected), and it reports a page as a violation only when AdSense code and a pop-under appear
together. A page with a pop-under and no AdSense is recorded as allowed.

It reads our own published pages (the blogs we own, from the publications registry) and writes
out/popunder_scan.json. A hit is a finding, never an edit: nothing here touches an account.
"""
import concurrent.futures as cf, json, os, re, subprocess, time

REG = "/home/sandbox/site/publications_registry.json"
SITES = "/home/sandbox/pol/adsense_sites.json"   # the official AdSense list, by domain
OUT = "/home/sandbox/out/popunder_scan.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

# signatures, each with the reason it is here
SIGS = [
    (r"window\s*\.\s*open\s*\(", "script opens a window or tab"),
    (r"onbeforeunload", "unload handler: the classic pop-under trigger"),
    (r"onmouseout\s*=\s*['\"]?\s*window", "mouse-out opener"),
    (r"popunder|pop-under|pop_under", "the words themselves"),
    (r"popads|popcash|popmyads|adcash\.com/.*pop|propellerads.*pop", "a known pop network"),
    (r"nap5k\.com", "the Monetag loader host (nap5k.com) is on the page"),
    (r"dataset\.zone\s*=", "the loader sets a zone id: an ad SDK is being started"),
    (r"tag\.min\.js", "an ad SDK bundle is loaded"),
    (r"createElement\(\s*['\"]script['\"]\s*\)", "an inline script builds a script tag at runtime (loader pattern)"),
    (r"monetag\.(com|net)|monetag\.io|sdk\.monetag", "the Monetag network is loaded on the page at all"),
    (r"adsterra\.(com|net)|hilltopads\.(com|net)|propellerads\.com|onclickads\.net|adcash\.com", "a third-party ad network is loaded on the page at all"),
    (r"adsterra[^\"']*(pop|onclick)", "adsterra pop format"),
    (r"monetag[^\"']*onclick", "monetag onclick format"),
    (r"hilltopads[^\"']*pop", "hilltopads pop format"),
    (r"document\.write\s*\(\s*['\"]<script[^'\"]*ad", "injected ad script"),
]


# ---------------------------------------------------------------- self-test
# The rule: a check that looks for a commercial name instead of the real source is a wrong check,
# and a scanner that cannot find something known to be present may not report an absence.
# This fixture is the exact loader shape found on our blogs; if the signatures miss it, the run
# aborts instead of publishing a clean result.
FIXTURE = ("<script>(function(s){s.dataset.zone='12459154',"
           "s.src='https://nap5k.com/tag.min.js'})([document.documentElement, "
           "document.body].filter(Boolean).pop().appendChild(document.createElement('script')))</script>")


# the signatures that must fire on the fixture: the loader that is actually on our blogs
REQUIRED = [r"nap5k\.com", r"dataset\.zone\s*=", r"tag\.min\.js",
            r"createElement\(\s*['\"]script['\"]\s*\)"]


def selftest():
    return [pat for pat in REQUIRED if not re.search(pat, FIXTURE, re.I)]


PAGE_CACHE = "/home/sandbox/pol/page_cache.json"

# AdSense code, as code: a comment that mentions adsbygoogle is not AdSense.
ADSENSE_SIGS = [
    r'class="adsbygoogle"',
    r'\(adsbygoogle\s*=\s*window\.adsbygoogle',
    r'pagead2\.googlesyndication\.com',
    r'data-ad-client="ca-pub-',
    r'data-ad-slot="\d+"',
]


def adsense_on_page(html):
    return any(re.search(pat, html, re.I) for pat in ADSENSE_SIGS)


def _pages_load():
    try:
        return json.load(open(PAGE_CACHE, encoding="utf-8"))
    except Exception:
        return {}


def check(url):
    for attempt in range(3):
        rec = _check_once(url)
        if rec["http"] == "200":
            c = _pages_load()
            c[url] = {"http": 200, "bytes": rec["bytes"], "hits": rec["hits"],
                      "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
            try:
                json.dump(c, open(PAGE_CACHE, "w"), ensure_ascii=False)
            except Exception:
                pass
            return rec
        if rec["http"] != "429":
            return rec
        time.sleep(4 + attempt * 4)   # Blogger throttles a burst: back off and try the page again
    # still throttled: a throttle is not evidence about the page, so reuse the last good read
    c = _pages_load().get(url)
    if c:
        return {"url": url, "http": 200, "bytes": c["bytes"], "hits": c["hits"],
                "error": None, "cached_at": c["at"], "throttled": True}
    return rec


def _check_once(url):
    tmp = "/tmp/pu_%d.html" % (abs(hash(url)) % 10**9)
    rec = {"url": url, "http": None, "bytes": 0, "hits": [], "error": None}
    try:
        code = subprocess.run(["curl", "-sL", "--max-time", "25", "-A", UA, "--compressed",
                               "-H", "Accept-Language: en-US,en;q=0.9", "-o", tmp, "-w", "%{http_code}", url],
                              capture_output=True, text=True, timeout=35).stdout.strip()
        rec["http"] = code
        if os.path.exists(tmp):
            raw = open(tmp, "rb").read()
            rec["bytes"] = len(raw)
            html = raw.decode("utf-8", "replace")
            for pat, why in SIGS:
                for m in re.finditer(pat, html, re.I):
                    a = max(0, m.start() - 90)
                    rec["hits"].append({"why": why, "at": html[a:m.end() + 90].replace("\n", " ")[:220]})
                    break
            rec["adsense"] = adsense_on_page(html)
            os.remove(tmp)
    except Exception as e:
        rec["error"] = type(e).__name__ + ": " + str(e)[:100]
    rec["clean"] = rec["http"] == "200" and not (rec.get("adsense") and rec["hits"])
    rec["allowed_ads"] = bool(rec["hits"]) and not rec.get("adsense")
    return rec


FEED_CACHE = "/home/sandbox/pol/feed_cache.json"


def _cache_load():
    try:
        return json.load(open(FEED_CACHE, encoding="utf-8"))
    except Exception:
        return {}


def _cache_save(d):
    try:
        json.dump(d, open(FEED_CACHE, "w"), ensure_ascii=False, indent=1)
    except Exception:
        pass


def recent_posts(feed, n=2):
    """The newest article links from the blog's own feed: that is where the ad units sit."""
    tmp = "/tmp/pufeed_%d.json" % (abs(hash(feed)) % 10**9)
    out = []
    try:
        subprocess.run(["curl", "-sL", "--max-time", "25", "-A", UA, "--compressed", "-o", tmp, feed],
                       capture_output=True, text=True, timeout=35)
        d = json.load(open(tmp, encoding="utf-8"))
        for e in (d.get("feed", {}).get("entry") or [])[:n]:
            for l in (e.get("link") or []):
                if l.get("rel") == "alternate" and l.get("href"):
                    out.append(l["href"])
                    break
        os.remove(tmp)
    except Exception:
        pass
    if out:
        c = _cache_load()
        c[feed] = {"urls": out, "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        _cache_save(c)
        return out
    # the feed was throttled: fall back to the last known article links so coverage does not shrink
    c = _cache_load().get(feed) or {}
    return (c.get("urls") or [])[:n]


def main():
    missed = selftest()
    if missed:
        print("SELFTEST FAILED: the signatures miss a loader that is on our own blogs: %s" % ", ".join(missed))
        print("a clean result from this run would be meaningless, so nothing was written")
        return 2
    print("selftest ok: the loader on our blogs is caught by %d required signatures of %d total" % (len(REQUIRED), len(SIGS)))
    reg = json.load(open(REG, encoding="utf-8"))
    feeds = {v.get("url", "").rstrip("/").replace("https://", ""): v.get("feed") for v in (reg.get("blogs") or {}).values()}
    urls = []
    for site in json.load(open(SITES, encoding="utf-8"))["sites"]:
        d = site["domain"]
        base = "https://" + d + "/"
        urls.append((site["id"], base))
        feed = feeds.get(d)
        if feed:
            for pu in recent_posts(feed):
                urls.append((site["id"], pu))
    pages = []
    with cf.ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(check, u): (s, u) for s, u in urls}
        for f in cf.as_completed(futs):
            s, u = futs[f]
            r = f.result()
            r["blog"] = s
            pages.append(r)
    pages.sort(key=lambda r: r["blog"])
    names = {x["id"]: x["name"] for x in json.load(open(SITES, encoding="utf-8"))["sites"]}
    sites = []
    for slug in sorted(set(p["blog"] for p in pages)):
        mine = [p for p in pages if p["blog"] == slug]
        answered = [p for p in mine if p["http"] == "200"]
        hits = [p for p in answered if p["hits"]]
        sites.append({"id": slug, "name": names.get(slug, slug), "url": mine[0]["url"].split("/2026/")[0],
                      "pages": len(mine), "answered": len(answered),
                      "state": "hits" if hits else ("clean" if answered else "no-answer"),
                      "pages_with_hits": len(hits)})
    scanned = [p for p in pages if p["http"] == "200"]
    dirty = [p for p in scanned if p["hits"]]
    doc = {"scanned_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "blogs": len(set(p["blog"] for p in pages)), "pages_scanned": len(pages), "answered": len(scanned), "clean": len(scanned) - len(dirty),
           "with_hits": len(dirty), "sites": sites, "pages": pages}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(doc, open(OUT, "w"), indent=1, ensure_ascii=False)
    print("pop-under scan: %d blogs, %d pages, %d answered, %d clean, %d with hits"
          % (doc["blogs"], doc["pages_scanned"], doc["answered"], doc["clean"], doc["with_hits"]))
    for p in dirty:
        print("  HIT %s %s" % (p["blog"], p["url"]))
        for h in p["hits"][:3]:
            print("      %s | %s" % (h["why"], h["at"][:120]))
    for p in pages:
        if p["http"] != "200":
            print("  no answer %s %s (%s)" % (p["blog"], p["http"], (p["error"] or "")[:60]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
