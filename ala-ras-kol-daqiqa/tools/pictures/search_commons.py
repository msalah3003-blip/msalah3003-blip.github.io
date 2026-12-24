#!/usr/bin/env python3
"""Picture desk: search Wikimedia Commons for legally usable candidates.

Filters to licences that allow commercial use AND modification (cropping):
CC0, public domain, CC BY, CC BY-SA. Rejects NC, ND, fair use, non-free.
"""
import json, os, re, sys, time, urllib.parse, urllib.request

UA = "AlaRasPictureDesk/1.0 (https://ala-ras-kol-daqiqa.com; contact@ala-ras-kol-daqiqa.com) python-urllib/3.10"
API = "https://commons.wikimedia.org/w/api.php"

GOOD_PREFIX = ("cc0", "cc by", "cc-by", "attribution", "public domain", "pd-", "pd ",
               "no restrictions", "no known copyright", "copyrighted free use", "pd")
BAD = re.compile(r"(\bnc\b|-nc|non[- ]?commercial|\bnd\b|-nd|no ?deriv|fair use|non[- ]free)", re.I)


def licence_ok(lic):
    if not lic or BAD.search(lic):
        return False
    low = lic.lower().strip()
    return low.startswith(GOOD_PREFIX)


def api(params, tries=6):
    params = dict(params); params.setdefault("format", "json")
    url = API + "?" + urllib.parse.urlencode(params)
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            d = json.load(urllib.request.urlopen(req, timeout=40))
            if isinstance(d, dict) and d.get("error"):
                raise RuntimeError("api-error: " + str(d["error"].get("code")))
            return d
        except Exception as e:
            last = e
            code = getattr(e, "code", 0)
            time.sleep((8 if code == 429 else 1.5) * (i + 1))
    raise last


def clean(html):
    if not html:
        return ""
    txt = re.sub(r"<[^>]+>", "", html)
    txt = (txt.replace("&amp;", "&").replace("&quot;", '"').replace("&#039;", "'")
              .replace("&nbsp;", " ").replace("&lt;", "<").replace("&gt;", ">"))
    return re.sub(r"\s+", " ", txt).strip()


def search(query, limit=8, minw=1200):
    p = {
        "action": "query", "generator": "search", "gsrsearch": f"{query} filetype:bitmap",
        "gsrlimit": str(limit), "gsrnamespace": "6", "prop": "imageinfo",
        "iiprop": "url|size|extmetadata|mime",
        "iiextmetadatafilter": "LicenseShortName|License|Artist|Credit|ImageDescription|UsageTerms|Attribution",
        "iiurlwidth": "900",
    }
    d = api(p)
    out = []
    for _, v in (d.get("query", {}).get("pages", {}) or {}).items():
        ii = (v.get("imageinfo") or [{}])[0]
        if not ii:
            continue
        em = ii.get("extmetadata", {})
        lic = clean(em.get("LicenseShortName", {}).get("value", ""))
        licurl = em.get("License", {}).get("value", "")
        if not licence_ok(lic):
            print(f"      rej-lic {v['title'][:60]} :: {lic}", file=sys.stderr)
            continue
        if ii.get("width", 0) < minw:
            print(f"      rej-size {v['title'][:60]} :: {ii.get('width')}x{ii.get('height')}", file=sys.stderr)
            continue
        if ii.get("mime") not in ("image/jpeg", "image/png", "image/webp"):
            continue
        out.append({
            "title": v["title"].replace("File:", ""),
            "page": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(v["title"].replace(" ", "_")),
            "license": lic,
            "license_url": licurl,
            "artist": clean(em.get("Artist", {}).get("value", "")),
            "credit": clean(em.get("Credit", {}).get("value", "")),
            "desc": clean(em.get("ImageDescription", {}).get("value", ""))[:300],
            "width": ii["width"], "height": ii["height"],
            "full": ii["url"], "thumb": ii.get("thumburl", ii["url"]),
            "query": query,
        })
    return out


def main():
    plan = json.load(open(sys.argv[1], encoding="utf-8"))
    outdir = sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    cpath = os.path.join(outdir, "candidates.json")
    results = json.load(open(cpath, encoding="utf-8")) if os.path.exists(cpath) else {}
    for slug, queries in plan.items():
        if len(results.get(slug) or []) >= 3:
            print(f"{slug}: cached {len(results[slug])}")
            continue
        cands, seen = [], set()
        for q in queries:
            try:
                for c in search(q):
                    if c["title"] in seen:
                        continue
                    seen.add(c["title"]); cands.append(c)
            except Exception as e:
                print(f"  ! {slug} / {q}: {e}", file=sys.stderr)
            time.sleep(0.7)
        results[slug] = cands[:14]
        json.dump(results, open(cpath, "w"), ensure_ascii=False, indent=1)
        print(f"{slug}: {len(results[slug])} candidates", flush=True)
    json.dump(results, open(cpath, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
