#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""brief.py — بيجيب نص المقالات الأصلية لكلستر من الطابور، ويكتب بريف للمحرر.

    python3 tools/brief.py c022            # كلستر واحد
    python3 tools/brief.py --top 5         # أول 5 كلسترز
    python3 tools/brief.py c022 --chars 3000

المخرج: data/briefs/<id>.json — لكل مصدر: العنوان، الناشر، اللينك، الوقت، ونص المتن.
البريف ده هو اللي المحرر بيكتب منه؛ مفيش نص بيتنشر منه مباشرة.
"""
import argparse
import json
import os
import re
import sys
import urllib.request

from bs4 import BeautifulSoup

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
UA = "Mozilla/5.0 (compatible; AlaRasNewsdesk/1.0; +https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/)"



# 2027-01-01: رابط فيه عربي خام بيرمي UnicodeEncodeError جوّه Request والاستثناء
# بيتسجل `other`. الترميز بقى في مكان واحد (urlsafe.encode_url) — مسار بس، ومن غير ترميز مزدوج.
try:
    from urlsafe import encode_url
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from urlsafe import encode_url
def get(url):
    req = urllib.request.Request(encode_url(url), headers={"User-Agent": UA, "Accept-Language": "ar,en;q=0.4"})
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read()
        enc = r.headers.get_content_charset() or "utf-8"
    try:
        return raw.decode(enc, "replace")
    except LookupError:
        return raw.decode("utf-8", "replace")


def extract_text(html):
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "nav", "footer", "header", "aside", "form", "noscript"]):
        t.decompose()
    # أحسن مرشح: أكتر <article> أو <div> فيه فقرات
    best, best_len = None, 0
    for el in soup.find_all(["article", "main", "div", "section"]):
        ps = el.find_all("p", recursive=True)
        if len(ps) < 3:
            continue
        txt = " ".join(p.get_text(" ", strip=True) for p in ps)
        if len(txt) > best_len:
            best, best_len = txt, len(txt)
    if not best:
        best = soup.get_text(" ", strip=True)
    best = re.sub(r"\s+", " ", best)
    return best.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--top", type=int, default=0)
    ap.add_argument("--queue", default=os.path.join(ROOT, "data", "queue.json"))
    ap.add_argument("--outdir", default=os.path.join(ROOT, "data", "briefs"))
    ap.add_argument("--chars", type=int, default=2600)
    ap.add_argument("--max-sources", type=int, default=4)
    args = ap.parse_args()

    q = json.load(open(args.queue, encoding="utf-8"))
    clusters = q["clusters"]
    if args.top:
        ids = [c["id"] for c in clusters[:args.top]]
    else:
        ids = args.ids
    if not ids:
        print("مفيش كلستر محدد", file=sys.stderr)
        return 2

    os.makedirs(args.outdir, exist_ok=True)
    for cid in ids:
        c = next((x for x in clusters if x["id"] == cid), None)
        if not c:
            print(f"  ! {cid} مش موجود")
            continue
        seen = set()
        sources = []
        for it in c["items"]:
            if it["domain"] in seen:
                continue
            seen.add(it["domain"])
            text = ""
            try:
                text = extract_text(get(it["link"]))[:args.chars]
            except Exception as e:
                text = f"[تعذّر جلب النص: {str(e)[:80]}]"
            sources.append({"outlet": it["outlet"], "domain": it["domain"], "url": it["link"],
                            "title": it["title"], "published": it.get("published"),
                            "summary": it.get("summary", ""), "text": text})
            if len(sources) >= args.max_sources:
                break
        brief = {"id": cid, "section": c["section"], "score": c["score"], "breakout": c["breakout"],
                 "n_domains": c["n_domains"], "newest": c["newest"], "title": c["title"],
                 "sources": sources}
        path = os.path.join(args.outdir, f"{cid}.json")
        json.dump(brief, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"  ✓ {cid}: {len(sources)} مصدر · {sum(len(s['text']) for s in sources)} حرف → {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
