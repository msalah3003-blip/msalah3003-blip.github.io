#!/usr/bin/env python3
"""Picture desk step 1: candidate images for each story, from the images used on
the matching Wikipedia article (one API call per article), with licence + author.

Keeps only files hosted on Commons (free) with a licence that allows commercial
use and modification (CC0, PD, CC BY, CC BY-SA). Non-free/local files are dropped.
"""
import json, os, re, sys, time, urllib.parse, urllib.request

UA = "AlaRasPictureDesk/1.0 (https://ala-ras-kol-daqiqa.com; contact@ala-ras-kol-daqiqa.com) python-urllib/3.10"
BAD = re.compile(r"(\bnc\b|-nc|non[- ]?commercial|\bnd\b|-nd|no ?deriv|fair use|non[- ]free)", re.I)
GOOD = ("cc0", "cc by", "cc-by", "attribution", "public domain", "pd-", "pd ",
        "no restrictions", "no known copyright", "copyrighted free use", "pd")


def licence_ok(lic):
    return bool(lic) and not BAD.search(lic) and lic.lower().strip().startswith(GOOD)


def get(url, tries=6):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            d = json.load(urllib.request.urlopen(req, timeout=45))
            if isinstance(d, dict) and d.get("error"):
                raise RuntimeError("api-error " + str(d["error"].get("code")))
            return d
        except Exception as e:
            last = e
            time.sleep(2 + 2 * i)
    raise last


def clean(h):
    if not h:
        return ""
    t = re.sub(r"<[^>]+>", "", h)
    for a, b in (("&amp;", "&"), ("&quot;", '"'), ("&#039;", "'"), ("&nbsp;", " "), ("&lt;", "<"), ("&gt;", ">")):
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t).strip()


def candidates(wiki_title, limit=20):
    params = {"action": "query", "format": "json", "titles": wiki_title, "generator": "images",
              "gimlimit": str(limit), "prop": "imageinfo", "iiprop": "url|size|extmetadata|mime",
              "iiextmetadatafilter": "LicenseShortName|License|Artist|Credit|ImageDescription",
              "iiurlwidth": "1000", "redirects": "1"}
    d = get("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params))
    out = []
    for _, v in (d.get("query", {}).get("pages", {}) or {}).items():
        ii = (v.get("imageinfo") or [{}])[0]
        if not ii or ii.get("imagerepository") == "local":
            continue
        if re.search(r"\.(svg|ogg|webm|pdf|tif|tiff|gif)$", v["title"], re.I):
            continue
        if ii.get("mime") not in ("image/jpeg", "image/png", "image/webp"):
            continue
        if (ii.get("width") or 0) < 1100:
            continue
        em = ii.get("extmetadata", {})
        lic = clean(em.get("LicenseShortName", {}).get("value", ""))
        if not licence_ok(lic):
            continue
        out.append({
            "file": v["title"],
            "license": lic,
            "license_url": em.get("License", {}).get("value", ""),
            "artist": clean(em.get("Artist", {}).get("value", "")),
            "credit": clean(em.get("Credit", {}).get("value", "")),
            "desc": clean(em.get("ImageDescription", {}).get("value", ""))[:350],
            "page": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(v["title"].replace(" ", "_")),
            "full": ii.get("url", ""), "thumb": ii.get("thumburl", ""),
            "width": ii.get("width"), "height": ii.get("height"),
            "wiki": wiki_title,
        })
    out.sort(key=lambda c: -(c["width"] or 0))
    return out


def main():
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    outpath = sys.argv[2]
    res = json.load(open(outpath, encoding="utf-8")) if os.path.exists(outpath) else {}
    for slug, title in spec.items():
        if res.get(slug):
            print(f"{slug}: cached {len(res[slug])}")
            continue
        try:
            res[slug] = candidates(title)
        except Exception as e:
            print(f"! {slug} ({title}): {e}", file=sys.stderr)
            continue
        json.dump(res, open(outpath, "w"), ensure_ascii=False, indent=1)
        print(f"{slug}: {len(res[slug])} usable", flush=True)
        time.sleep(1.2)


if __name__ == "__main__":
    main()
