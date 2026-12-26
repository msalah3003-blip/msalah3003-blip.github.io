#!/usr/bin/env python3
"""Pull the world's own trend feeds into data/trends/global.json.

main, 26 Dec: the engine read news sites only, so it could never see a trend before it became a story.
The three strongest products in this field are Google Trends, X trending and Reddit rising. This reads
the two that answer without a paid key and writes them as one file: every trend with its own rank, its
own address, its own publication time and the minutes between that and the moment we read it. X needs a
paid API, so it is named in the file as a source that is not read rather than quietly missing.

One source failing never stops the other and never fails the job: each request is bounded, and the file
says which sources answered and which did not.
"""
import datetime
import json
import os
import re
import sys
import urllib.parse
import urllib.request

# 26 Dec: main's order is the Arabic audience first, so the default read is every Arab market Google
# Trends answers for, plus the two largest English ones. Measured before adding them: all nine extra
# Arab geos answer with 8-10 trends each.
GEOS = [g.strip().upper() for g in (os.environ.get("TREND_GEOS") or "EG,SA,AE,MA,KW,QA,JO,IQ,LB,DZ,TN,US,GB").split(",") if g.strip()]
OUT = os.environ.get("TREND_GLOBAL_OUT") or "data/trends/global.json"
TIMEOUT = float(os.environ.get("TREND_GLOBAL_TIMEOUT") or 12)
TOP = int(os.environ.get("TREND_GLOBAL_TOP") or 10)
UA = "Mozilla/5.0 (trend-engine global; +https://msalah3003-blip.github.io/trends/)"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read(900000).decode("utf-8", "replace"), r.status


def parse_dt(s):
    s = (s or "").strip()
    if not s:
        return None
    try:
        t = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc)
    except Exception:
        pass
    try:
        import email.utils
        t = email.utils.parsedate_to_datetime(s)
        return t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc)
    except Exception:
        return None


def google_trends(geo, now):
    """Google Trends' own RSS: one item per trending search, with its approximate traffic."""
    raw, status = get("https://trends.google.com/trending/rss?geo=%s" % geo)
    out = []
    for item in re.findall(r"(?is)<item>(.*?)</item>", raw):
        def pick(tag):
            m = re.search(r"(?is)<%s[^>]*>(.*?)</%s>" % (tag, tag), item)
            return re.sub(r"(?s)<[^>]+>", "", m.group(1)).strip() if m else None
        term = pick("title")
        if not term:
            continue
        pub = parse_dt(pick("pubDate"))
        traffic = pick("ht:approx_traffic")
        out.append({"source": "google-trends", "geo": geo, "term": term,
                    "traffic": traffic, "published_at": pub.isoformat() if pub else None,
                    "age_minutes": round((now - pub).total_seconds() / 60.0, 1) if pub else None,
                    "link": ("https://trends.google.com/trends/explore?geo=%s&q=%s"
                             % (geo, urllib.parse.quote(term)))})
    return out, status


def reddit_rising(now):
    """Reddit's rising feed: what is climbing right now, with the time the post was made."""
    raw, status = get("https://www.reddit.com/r/all/rising.json?limit=25")
    d = json.loads(raw)
    out = []
    for child in ((d.get("data") or {}).get("children") or []):
        p = child.get("data") or {}
        if not p.get("title"):
            continue
        created = p.get("created_utc")
        pub = (datetime.datetime.fromtimestamp(float(created), datetime.timezone.utc)
               if created else None)
        out.append({"source": "reddit", "geo": None, "term": p.get("title"),
                    "traffic": ("%s upvotes" % p.get("score")) if p.get("score") is not None else None,
                    "published_at": pub.isoformat() if pub else None,
                    "age_minutes": round((now - pub).total_seconds() / 60.0, 1) if pub else None,
                    "link": ("https://www.reddit.com" + p.get("permalink", "")) if p.get("permalink") else None,
                    "subreddit": p.get("subreddit")})
    return out, status


def main():
    now = datetime.datetime.now(datetime.timezone.utc)
    sources, trends = [], []
    for geo in GEOS:
        try:
            rows, status = google_trends(geo, now)
            rows.sort(key=lambda r: r.get("age_minutes") if r.get("age_minutes") is not None else 1e9)
            sources.append({"name": "google-trends", "geo": geo, "status": status, "count": len(rows)})
            trends.extend(rows[:TOP])
        except Exception as e:
            sources.append({"name": "google-trends", "geo": geo, "status": None,
                            "count": 0, "error": "%s: %s" % (type(e).__name__, str(e)[:80])})
    try:
        rows, status = reddit_rising(now)
        sources.append({"name": "reddit", "geo": None, "status": status, "count": len(rows)})
        trends.extend(rows)
    except Exception as e:
        sources.append({"name": "reddit", "geo": None, "status": None, "count": 0,
                        "error": "%s: %s" % (type(e).__name__, str(e)[:80])})
    sources.append({"name": "x-trending", "geo": None, "status": "not-read",
                    "count": 0, "note": "X's trends endpoint needs a paid API key; recorded, not guessed"})
    ages = sorted(t["age_minutes"] for t in trends if t.get("age_minutes") is not None)
    # Per geo, because a market's own freshness is what a page should pick from: the first read across
    # four geos had a median of 85 minutes and the same read across thirteen had 422 - the small Arab
    # markets answer with older trends, and a single blended median hides which list is actually fresh.
    by_geo_age = {}
    for t in trends:
        if t.get("age_minutes") is None:
            continue
        by_geo_age.setdefault(t.get("geo") or "global", []).append(t["age_minutes"])
    by_geo_age = {g: {"n": len(v), "median": sorted(v)[len(v) // 2], "fastest": min(v)}
                  for g, v in by_geo_age.items()}
    fresh = sum(1 for a in ages if a <= 60)
    doc = {"schema": "trends.global/1", "fetched_at": now.isoformat().replace("+00:00", "Z"),
           "geos": GEOS, "top_per_geo": TOP,
           "sources": sources, "count": len(trends),
           "age_minutes": {"n": len(ages), "median": ages[len(ages) // 2] if ages else None,
                           "fastest": ages[0] if ages else None,
                           "under_60": fresh},
           "by_geo_age": by_geo_age,
           "trends": trends}
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=0)
    os.replace(tmp, OUT)
    print("global trends: %d rows from %d source(s) -> %s" % (len(trends), len(sources), OUT))
    for s in sources:
        print("  %-14s geo=%-2s status=%s count=%s %s" % (s["name"], s.get("geo") or "-", s.get("status"),
                                                          s.get("count"), s.get("error") or s.get("note") or ""))
    print("  ages: n=%s median=%s under 60 min=%s" % (doc["age_minutes"]["n"], doc["age_minutes"]["median"], fresh))
    return 0


if __name__ == "__main__":
    sys.exit(main())
