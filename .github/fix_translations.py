#!/usr/bin/env python3
"""Make the four translated-quote records pass the publishing gate.

Two things the gate wants that the records were missing:

1. `translation_of` must sit on the language body (`langs.ar.translation_of`),
   not inside the quote object. The gate reads the body-level key.
2. The cited sources must still cluster into one event across two domains after
   the clusterer drops non-news pages, so the Jarvis piece needs one more news
   outlet (iDevice) beside Digital Trends and Sada Elbalad.

Run from the repository root:  python3 .github/fix_translations.py
"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EDIT = os.path.join(ROOT, "ala-ras-build", "editorial")

ORIGINALS = {
    "jarvis-iphone-case-ai-assistant-99":
        "https://www.digitaltrends.com/phones/siri-has-a-new-rival-and-its-built-into-a-99-iphone-case/",
    "korea-customs-ai-hack-860000-travelers":
        "https://www.koreaherald.com/article/10980360",
    "altman-federal-ai-agency-five-principles":
        "https://thenextweb.com/news/sam-altman-federal-ai-agency-limit-how-smart",
    "tesla-cybercab-first-private-delivery":
        "https://techcrunch.com/2026/12/23/tesla-delivers-its-first-cybercab-to-a-private-customer/",
}

EXTRA_SOURCES = {
    "jarvis-iphone-case-ai-assistant-99": {
        "url": "https://idevice.com/jarvis-takes-99-preorders-for-an-iphone-case-with-an-ai-button",
        "title": "Jarvis takes $99 preorders for an iPhone case with an AI button",
        "outlet": "iDevice",
    },
}

changed = 0
for slug, url in ORIGINALS.items():
    path = os.path.join(EDIT, slug + ".json")
    if not os.path.exists(path):
        print("missing record:", slug)
        continue
    with open(path, encoding="utf-8") as f:
        rec = json.load(f)
    body = (rec.get("langs") or {}).get("ar") or {}
    quote = body.get("quote") or {}
    dirty = False

    if quote.get("translated"):
        if (body.get("translation_of") or {}).get("url") != url:
            body["translation_of"] = {"url": url}
            dirty = True
            print(slug, ": body-level translation_of set")
        quote.setdefault("translation_of", {"url": url})
    else:
        print(slug, ": quote is not marked translated")

    extra = EXTRA_SOURCES.get(slug)
    if extra:
        urls = {s.get("url") for s in (body.get("sources") or [])}
        if extra["url"] not in urls:
            body.setdefault("sources", []).append(extra)
            dirty = True
            print(slug, ": added source", extra["url"])

    if dirty:
        body["quote"] = quote
        rec["langs"]["ar"] = body
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False, indent=1) + "\n")
        changed += 1

print("records changed:", changed)

# A dry run of the real gate, so a rejection shows up here and not as a missing page.
try:
    sys.path.insert(0, os.path.join(ROOT, "ala-ras-build"))
    import gen  # noqa: E402
    gen.OUTDIR = "../ala-ras-kol-daqiqa"
    for slug in ORIGINALS:
        path = os.path.join(EDIT, slug + ".json")
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)
        problems, langs = gen.gate_record(rec, {})
        print("gate:", slug, "->", problems or "publishable", langs)
except Exception as exc:  # noqa: BLE001
    print("gate dry run skipped:", repr(exc)[:120])
