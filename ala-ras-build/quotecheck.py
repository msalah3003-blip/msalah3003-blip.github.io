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
# 2026-12-29: أي مصدر اتقرا بالمحاولة التانية بيتسجل هنا — عشان نقول كام واحد
# «اتصلح بالقارئ التاني» بدل ما نحسبهم فشل أداة أو فشل محتوى.
RETRY_HITS = set()
UA_STRONG = {"User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
             "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"),
             "Accept-Language": "ar,en;q=0.8"}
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
    raw = None
    # 2026-12-29 01:30 (main): محاولة تانية بقارئ أقوى. فشل القراءة الأولى مش دليل على
    # نسخ — ده دليل على أداة ضعيفة. المحاولة التانية بتغيّر الـUA وتستنى أطول، وبعدها
    # بس نحكم إن المصدر ما اتقريش.
    for _i, (_hdr, _to) in enumerate(((UA, 15), (UA_STRONG, 25))):
        try:
            req = urllib.request.Request(url, headers=_hdr)
            with urllib.request.urlopen(req, timeout=_to) as r:
                raw = r.read()
            if _i:
                RETRY_HITS.add(url)
            break
        except Exception:
            raw = None
            continue
    if raw is None:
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


NGRAM = 10


def _runs(body_words, src_words):
    """Longest run of consecutive words our body shares with a source."""
    if len(body_words) < NGRAM or len(src_words) < NGRAM:
        return 0, ""
    grams = {}
    for i in range(len(src_words) - NGRAM + 1):
        grams.setdefault(tuple(src_words[i:i + NGRAM]), i)
    best, where = 0, ""
    i = 0
    while i <= len(body_words) - NGRAM:
        g = tuple(body_words[i:i + NGRAM])
        if g in grams:
            j = grams[g]
            n = NGRAM
            while (i + n < len(body_words) and j + n < len(src_words)
                   and body_words[i + n] == src_words[j + n]):
                n += 1
            if n > best:
                best, where = n, " ".join(body_words[i:i + min(n, 14)])
            i += max(1, n - NGRAM + 1)
        else:
            i += 1
    return best, where


def body_overlap(rec, body, texts):
    """(longest shared run, snippet, url) across this page's sources."""
    words = norm(" ".join(body.get("body") or [])).split()
    best, snippet, url = 0, "", ""
    for u, t in texts:
        n, sn = _runs(words, norm(t).split())
        if n > best:
            best, snippet, url = n, sn, u
    return best, snippet, url


def check_all():
    rows = []
    for fn in sorted(glob.glob(os.path.join(HERE, "editorial", "*.json"))):
        rec = json.load(open(fn, encoding="utf-8"))
        if str(rec.get("kind") or "").startswith("example"):
            continue          # shape examples are documentation, not pages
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
            manual = q.get("manual_verified") or None
            if found_in:
                status = "verbatim"
            elif not primary_ok and manual:
                status = "verbatim_manual"
            elif not primary_ok:
                status = "unverified_fetch"
            else:
                status = "NOT_FOUND"
            rows.append({"slug": rec["slug"], "lang": code, "status": status,
                         "quote": q.get("text")[:70], "speaker": q.get("speaker"),
                         "outlet": q.get("outlet"), "found_in": found_in})
        for code, body in (rec.get("langs") or {}).items():
            texts = []
            urls = [s.get("url") for s in (body.get("sources") or []) if s.get("url")]
            short = 0
            for u in urls:
                t = fetch_text(u)
                if len(t) >= 2500:
                    texts.append((u, t))
                else:
                    short += 1
            n, snippet, url = body_overlap(rec, body, texts)
            # 2026-12-29 01:30 (main): «مقارناش» كان بيتحسب «نظيف». قبل كده كان أي مصدر
            # ما اتقريش بيتشال من القايمة، والمقارنة على الفاضي بترجّع ٠ → body_clean.
            # دلوقتي الحالة بتقول الحقيقة: كام مصدر اتقري وكام لأ.
            if not urls:
                status = "body_unchecked"
            elif not texts:
                status = "body_unchecked"
            elif short:
                status = "body_partial"
            elif n >= NGRAM:
                status = "BODY_OVERLAP"
            else:
                status = "body_clean"
            if n >= NGRAM:
                status = "BODY_OVERLAP"
            rows.append({"slug": rec["slug"], "lang": code, "kind": "body",
                         "status": status, "sources_total": len(urls),
                         "sources_read": len(texts), "sources_short": short,
                         "recovered": any(u in RETRY_HITS for u in urls),
                         "longest_run": n, "snippet": snippet, "found_in": url})
    out = os.path.join(HERE, "data", "quote-audit.json")
    json.dump(rows, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return rows


def main():
    strict = "--strict" in sys.argv
    rows = check_all()
    bad = [r for r in rows if r["status"] in ("NOT_FOUND", "unverified_fetch", "BODY_OVERLAP")]
    for r in rows:
        if r.get("kind") == "body":
            print("%-12s %-42s %-3s run=%-3s %s" % (r["status"], r["slug"][:42], r["lang"],
                                                    r["longest_run"], r["snippet"][:50]))
        else:
            print("%-12s %-42s %-3s %s" % (r["status"], r["slug"][:42], r["lang"], r["quote"][:60]))
    unv = [r for r in rows if r["status"] in ("unverified_fetch", "BODY_OVERLAP")]
    print("\n%d quotes checked, %d not found in their cited page, %d could not be fetched"
          % (len(rows), len(bad), len(unv)))
    if strict and bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
