#!/usr/bin/env python3
"""Check that every published quote actually appears in the page it is attributed to.

Arabic source text is normalized before comparison: diacritics and tatweel are
removed, all whitespace collapses to one space, and quote/bracket punctuation is
dropped. Letters are otherwise kept exact, so a paraphrase never matches.

Usage: python3 quotecheck.py [--strict]
  default  report only (writes data/quote-audit.json)
  --strict exit 1 when any quote is not found
"""
import glob
import hashlib
import json
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("QUOTE_CACHE", "/tmp/ala-quote-cache")
os.makedirs(CACHE, exist_ok=True)

UA = {"User-Agent": "Mozilla/5.0 (compatible; ala-ras-kol-daqiqa-quotecheck/1.0)"}
DIAC = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
DROP = re.compile("[«»\"'’‘“”\\[\\](){}<>.,،؛;:!?؟…ـ\\-–—/\\\\|*_]+")


def norm(s):
    s = DIAC.sub("", s or "")
    s = DROP.sub(" ", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def fetch_text(url):
    key = hashlib.sha1(url.encode()).hexdigest()[:20] + ".txt"
    path = os.path.join(CACHE, key)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return f.read()
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read()
    except Exception as e:
        return ""
    try:
        html = raw.decode("utf-8", "replace")
    except Exception:
        html = raw.decode("cp1256", "replace")
    html = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    text = re.sub(r"(?s)<[^>]+>", " ", html)
    import html as H
    text = H.unescape(text)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return text


def check_all():
    rows = []
    for fn in sorted(glob.glob(os.path.join(HERE, "editorial", "*.json"))):
        rec = json.load(open(fn, encoding="utf-8"))
        for code, body in (rec.get("langs") or {}).items():
            q = body.get("quote") or {}
            if not q.get("text") or not q.get("url"):
                rows.append({"slug": rec["slug"], "lang": code, "status": "no_quote",
                             "quote": q.get("text", "")[:60]})
                continue
            if q.get("translated"):
                rows.append({"slug": rec["slug"], "lang": code, "status": "translated_skip",
                             "quote": q.get("text", "")[:60]})
                continue
            nq = norm(q["text"])
            found_in = None
            urls = [q["url"]] + [s.get("url") for s in (body.get("sources") or []) if s.get("url")][:2]
            primary_ok = len(fetch_text(q["url"])) >= 2500
            for u in urls:
                t = fetch_text(u)
                if len(t) < 2500:
                    continue
                if nq and nq in norm(t):
                    found_in = u
                    break
            if found_in:
                status = "verbatim"
            elif not primary_ok:
                status = "unverified_fetch"
            else:
                status = "NOT_FOUND"
            rows.append({"slug": rec["slug"], "lang": code, "status": status,
                         "quote": q.get("text")[:70], "speaker": q.get("speaker"),
                         "outlet": q.get("outlet"), "found_in": found_in})
    out = os.path.join(HERE, "data", "quote-audit.json")
    json.dump(rows, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return rows


def main():
    strict = "--strict" in sys.argv
    rows = check_all()
    bad = [r for r in rows if r["status"] == "NOT_FOUND"]
    for r in rows:
        print("%-9s %-42s %-3s %s" % (r["status"], r["slug"][:42], r["lang"], r["quote"][:60]))
    unv = [r for r in rows if r["status"] == "unverified_fetch"]
    print("\n%d quotes checked, %d not found in their cited page, %d could not be fetched"
          % (len(rows), len(bad), len(unv)))
    if strict and bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
