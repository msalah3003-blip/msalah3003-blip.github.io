#!/usr/bin/env python3
"""Add a real, licensed second picture inside the article body.

No invented imagery and no stand-in photos: each entry names the Wikipedia
article whose lead image is genuinely the subject of the story (the stadium, the
building, the airport), and the licence is read from Wikimedia Commons at build
time. A file whose licence is not free is skipped, loudly, and the page keeps its
single hero picture.

The licence, the author and the Commons file page are written into the record, so
the credit under the picture is the real one, not a guess.

Run from the repository root:  python3 .github/body_photos.py
"""
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.error
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EDIT = os.path.join(ROOT, "ala-ras-build", "editorial")
IMG = os.path.join(ROOT, "ala-ras-kol-daqiqa", "img")
UA = {"User-Agent": "AlaRasKolDaqiqaBot/1.0 (https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/contact.html) python-urllib"}
FREE = ("cc0", "public domain", "cc by", "cc-by", "pd-")

ITEMS = [
    {
        "slug": "manchester-united-relegation-broadcast-cost",
        "article": "Old Trafford",
        "caption": "\u0645\u0644\u0639\u0628 \u0623\u0648\u0644\u062f \u062a\u0631\u0627\u0641\u0648\u0631\u062f\u060c \u0645\u0639\u0642\u0644 \u0645\u0627\u0646\u0634\u0633\u062a\u0631 \u064a\u0648\u0646\u0627\u064a\u062a\u062f.",
        "alt": "\u0645\u0646\u0638\u0631 \u062e\u0627\u0631\u062c\u064a \u0644\u0645\u0644\u0639\u0628 \u0643\u0631\u0629 \u0642\u062f\u0645 \u0643\u0628\u064a\u0631 \u0628\u0645\u062f\u0631\u062c\u0627\u062a \u0648\u0623\u0628\u0631\u0627\u062c \u0625\u0636\u0627\u0621\u0629",
    },
    {
        "slug": "fsb-moscow-car-bomb-officer-plot",
        "article": "Lubyanka Building",
        "caption": "\u0645\u0628\u0646\u0649 \u0644\u0648\u0628\u064a\u0627\u0646\u0643\u0627 \u0641\u064a \u0645\u0648\u0633\u0643\u0648\u060c \u0645\u0642\u0631 \u062c\u0647\u0627\u0632 \u0627\u0644\u0623\u0645\u0646 \u0627\u0644\u0641\u064a\u062f\u0631\u0627\u0644\u064a \u0627\u0644\u0631\u0648\u0633\u064a.",
        "alt": "\u0645\u0628\u0646\u0649 \u062d\u062c\u0631\u064a \u0636\u062e\u0645 \u0628\u0648\u0627\u062c\u0647\u0629 \u0635\u0641\u0631\u0627\u0621 \u0648\u0646\u0648\u0627\u0641\u0630 \u0643\u062b\u064a\u0631\u0629 \u0641\u064a \u0648\u0633\u0637 \u0645\u0648\u0633\u0643\u0648",
    },
    {
        "slug": "tripoli-airport-reopens-first-terminal",
        "article": "Tripoli International Airport",
        "caption": "\u0645\u0637\u0627\u0631 \u0637\u0631\u0627\u0628\u0644\u0633 \u0627\u0644\u062f\u0648\u0644\u064a.",
        "alt": "\u0635\u0627\u0644\u0629 \u0648\u0635\u0648\u0644 \u0641\u064a \u0645\u0637\u0627\u0631 \u0628\u0645\u0642\u0627\u0639\u062f \u0627\u0646\u062a\u0638\u0627\u0631 \u0648\u0644\u0648\u062d\u0627\u062a \u0625\u0631\u0634\u0627\u062f",
    },
]


def api(url, tries=4):
    # ويكيميديا بترد بـ 429 لو الطلبات قربت من بعض، فبنستنى ونعيد بدل ما نسكت ونخسر الصورة.
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.load(r)
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 503) and attempt < tries - 1:
                time.sleep(20 * (attempt + 1))
                continue
            raise
    raise RuntimeError("unreachable")


def lead_file(article):
    u = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "query", "format": "json", "prop": "pageimages", "piprop": "name", "titles": article})
    d = api(u)
    for p in d["query"]["pages"].values():
        return p.get("pageimage")
    return None


def commons(filename):
    u = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "query", "format": "json", "prop": "imageinfo",
         "iiprop": "url|extmetadata|size", "titles": "File:" + filename})
    d = api(u)
    for v in d["query"]["pages"].values():
        if "imageinfo" not in v:
            return None
        ii = v["imageinfo"][0]
        em = ii.get("extmetadata", {})
        clean = lambda k: re.sub("<[^>]+>", "", (em.get(k) or {}).get("value", "")).strip()
        return {"src": ii.get("url"), "license": clean("LicenseShortName"),
                "artist": clean("Artist"), "page": ii.get("descriptionurl"),
                "width": ii.get("width")}
    return None


def save_webp(raw, slug, widths=(400, 800, 1200)):
    from PIL import Image
    im = Image.open(io.BytesIO(raw))
    im = im.convert("RGB")
    out = []
    for w in widths:
        h = round(im.height * w / im.width)
        r = im.resize((w, h), Image.LANCZOS)
        p = os.path.join(IMG, "%s-b1-%d.webp" % (slug, w))
        r.save(p, "WEBP", quality=82, method=4)
        out.append((p, os.path.getsize(p)))
    return out


def main():
    os.makedirs(IMG, exist_ok=True)
    done = 0
    for it in ITEMS:
        slug = it["slug"]
        path = os.path.join(EDIT, slug + ".json")
        if not os.path.exists(path):
            print("skip (no record):", slug)
            continue
        rec = json.load(open(path, encoding="utf-8"))
        body = (rec.get("langs") or {}).get("ar") or {}
        if (body.get("media") or {}).get("file"):
            print("already has media:", slug)
            continue
        try:
            name = lead_file(it["article"])
            time.sleep(4)
            if not name:
                print("skip (no lead image):", slug)
                continue
            meta = commons(name)
            time.sleep(4)
            if not meta or not meta.get("src"):
                print("skip (no commons info):", slug)
                continue
            lic = (meta.get("license") or "").lower()
            if not any(lic.startswith(k) or k in lic for k in FREE):
                print("REFUSED, licence is not free:", slug, meta.get("license"))
                continue
            req = urllib.request.Request(meta["src"], headers=UA)
            raw = urllib.request.urlopen(req, timeout=90).read()
            sizes = save_webp(raw, slug)
            artist = re.sub(r"\s+", " ", meta.get("artist") or "").strip(" ,;")
            body["media"] = {
                "file": "img/%s-b1-1200.webp" % slug,
                "widths": [400, 800, 1200],
                "alt": it["alt"],
                "caption": it["caption"],
                "credit": "%s \u00b7 %s \u00b7 \u0648\u064a\u0643\u064a\u0645\u064a\u062f\u064a\u0627 \u0643\u0648\u0645\u0646\u0632" % (artist, meta["license"]),
                "source_page": meta["page"],
            }
            rec.setdefault("langs", {})["ar"] = body
            with open(path, "w", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False, indent=1) + "\n")
            done += 1
            print("added:", slug, "|", meta["license"], "|", artist, "|", [s[1] for s in sizes])
        except Exception as exc:  # noqa: BLE001
            print("skip (error):", slug, repr(exc)[:120])
    print("pictures added:", done)


if __name__ == "__main__":
    main()
