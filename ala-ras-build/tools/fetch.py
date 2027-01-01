#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fetch.py — بيجيب خلاصات المصادر العربية ويخزّن العناصر الخام.

    python3 tools/fetch.py                 # كل المصادر
    python3 tools/fetch.py --only bbc-ar   # مصدر واحد للتجربة

المخرجات: data/items.json (عناصر آخر 7 أيام، مفتاحها اللينك)
          data/fetch-log.json (حالة كل مصدر في آخر جولة)
"""
import argparse
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CAIRO = timezone(timedelta(hours=2))
UA = "Mozilla/5.0 (compatible; AlaRasNewsdesk/1.0; +https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/)"
KEEP_DAYS = 7

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "dc": "http://purl.org/dc/elements/1.1/",
    "content": "http://purl.org/rss/1.0/modules/content/",
    "rss1": "http://purl.org/rss/1.0/",
}


def strip_html(s):
    if not s:
        return ""
    s = re.sub(r"<script.*?</script>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<style.*?</style>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def parse_date(raw):
    if not raw:
        return None
    raw = raw.strip()
    try:
        d = parsedate_to_datetime(raw)
        if d:
            return d.astimezone(CAIRO)
    except Exception:
        pass
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            d = datetime.strptime(raw.replace("Z", "+0000") if fmt.endswith("%z") else raw, fmt)
            if d.tzinfo is None:
                d = d.replace(tzinfo=CAIRO)
            return d.astimezone(CAIRO)
        except Exception:
            continue
    try:
        d = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=CAIRO)
        return d.astimezone(CAIRO)
    except Exception:
        return None


def domain(url):
    m = re.match(r"https?://([^/]+)/?", url or "")
    d = (m.group(1) if m else "").lower()
    return d[4:] if d.startswith("www.") else d



# 2027-01-01: رابط فيه عربي خام بيرمي UnicodeEncodeError جوّه Request والاستثناء
# بيتسجل `other`. الترميز بقى في مكان واحد (urlsafe.encode_url) — مسار بس، ومن غير ترميز مزدوج.
try:
    from urlsafe import encode_url
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from urlsafe import encode_url
def fetch(url):
    req = urllib.request.Request(encode_url(url), headers={
        "User-Agent": UA,
        "Accept": "application/rss+xml, application/xml, text/xml, */*",
        "Accept-Language": "ar,en;q=0.5",
    })
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read()


def denamespace(raw):
    """بيشيل النيم-سبيسات عشان نقرا RSS 2.0 و RDF و Atom بنفس الكود."""
    s = re.sub(rb'\sxmlns(:[\w-]+)?="[^"]*"', b"", raw)
    s = re.sub(rb"<(/?)[A-Za-z][\w.-]*:", rb"<\1", s)
    s = re.sub(rb"(\s)[A-Za-z][\w.-]*:([A-Za-z][\w.-]*=)", rb"\1\2", s)
    return s


def parse_feed(raw, src):
    """بيرجّع ليستة عناصر من RSS 2.0 أو RDF أو Atom."""
    items = []
    raw = denamespace(raw)
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        # بعض الخلاصات فيها بايتات زيادة قبل XML
        m = re.search(rb"<\?xml|<rss|<feed|<rdf", raw)
        if not m:
            raise
        root = ET.fromstring(raw[m.start():])

    tag = root.tag.split("}")[-1].lower()
    nodes = []
    if tag == "rss":
        nodes = root.findall(".//item")
    elif tag == "rdf":
        nodes = root.findall("rss1:item", NS) or [e for e in root if e.tag.endswith("item")]
    elif tag == "feed":
        nodes = root.findall("atom:entry", NS) or [e for e in root if e.tag.endswith("entry")]
    else:
        nodes = root.findall(".//item")

    for n in nodes:
        def g(*paths):
            for p in paths:
                el = n.find(p, NS)
                if el is not None and (el.text or "").strip():
                    return el.text.strip()
            return ""

        title = strip_html(g("title", "atom:title"))
        link = g("link")
        if not link:
            le = n.find("atom:link", NS)
            if le is not None:
                link = le.get("href") or ""
        if not link:
            link = g("guid", "rss1:about") or ""
        desc = strip_html(g("description", "atom:summary", "atom:content", "content:encoded"))
        if len(desc) < 40:
            desc = strip_html(g("content:encoded")) or desc
        date = parse_date(g("pubDate", "dc:date", "atom:updated", "atom:published", "date"))
        cats = [strip_html(c.text or "") for c in n.findall("category")] + \
               [strip_html(c.text or "") for c in n.findall("atom:category", NS)]
        if not title or not link.startswith("http"):
            continue
        items.append({
            "id": hashlib.sha1((link.split("?")[0]).encode()).hexdigest()[:16],
            "source_id": src["id"],
            "outlet": src["name"],
            "domain": domain(link),
            "section": src.get("section", ""),
            "title": title,
            "link": link,
            "summary": desc[:1200],
            "published": date.isoformat() if date else None,
            "categories": [c for c in cats if c][:6],
        })
    return items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--items", default=os.path.join(ROOT, "data", "items.json"))
    ap.add_argument("--log", default=os.path.join(ROOT, "data", "fetch-log.json"))
    args = ap.parse_args()

    sources = json.load(open(os.path.join(HERE, "sources.json"), encoding="utf-8"))
    if args.only:
        sources = [s for s in sources if s["id"] == args.only]

    os.makedirs(os.path.dirname(args.items), exist_ok=True)
    store = {}
    if os.path.exists(args.items):
        for it in json.load(open(args.items, encoding="utf-8")):
            store[it["id"]] = it

    now = datetime.now(CAIRO)
    cutoff = now - timedelta(days=KEEP_DAYS)
    log = []
    added = 0

    for src in sources:
        t0 = time.time()
        try:
            raw = fetch(src["url"])
            got = parse_feed(raw, src)
        except (urllib.error.URLError, urllib.error.HTTPError, ET.ParseError, OSError, ValueError) as e:
            log.append({"source": src["id"], "ok": False, "error": str(e)[:200],
                        "at": now.isoformat(timespec="seconds")})
            print(f"  ✗ {src['id']:<18} {str(e)[:70]}")
            continue
        fresh = 0
        for it in got:
            if it["id"] in store:
                continue
            store[it["id"]] = dict(it, first_seen=now.isoformat(timespec="seconds"))
            added += 1
            fresh += 1
        log.append({"source": src["id"], "ok": True, "items": len(got), "new": fresh,
                    "ms": int((time.time() - t0) * 1000), "at": now.isoformat(timespec="seconds")})
        print(f"  ✓ {src['id']:<18} {len(got):>3} عنصر · {fresh:>3} جديد")

    kept = {}
    for k, it in store.items():
        ts = it.get("published") or it.get("first_seen")
        try:
            d = datetime.fromisoformat(ts)
        except (TypeError, ValueError):
            d = now
        if d >= cutoff:
            kept[k] = it

    json.dump(list(kept.values()), open(args.items, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(log, open(args.log, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    ok = sum(1 for x in log if x["ok"])
    print(f"\n{ok}/{len(sources)} مصدر · {added} عنصر جديد · المخزون {len(kept)} عنصر")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
