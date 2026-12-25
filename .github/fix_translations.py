#!/usr/bin/env python3
"""Declare the original source of every translated quote.

The gate rejects a record whose quote is marked translated but does not name the
original article (translation_not_declared), and the original must also be one of
the cited sources. This adds that link where it is missing.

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
    if not quote.get("translated"):
        print(slug, ": quote is not marked translated, nothing to declare")
        continue
    if (quote.get("translation_of") or {}).get("url"):
        print(slug, ": already declared")
        continue
    cited = {s.get("url") for s in (body.get("sources") or [])}
    if url not in cited:
        sys.exit("%s: the original is not among the cited sources" % slug)
    quote["translation_of"] = {"url": url}
    body["quote"] = quote
    rec["langs"]["ar"] = body
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False, indent=1) + "\n")
    changed += 1
    print(slug, ": declared", url)

print("records changed:", changed)
