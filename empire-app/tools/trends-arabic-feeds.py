#!/usr/bin/env python3
"""Read the Arabic news wires directly, and say per feed whether it answered and how many rows it gave.

main, 26 Dec: two candidates a cycle is not enough, and the fix is more sources, not a lower floor. The
engine's own ingest is not mine to change (#452), so this reads a fixed list of Arabic feeds into
data/trends/arabic-feeds.json where the feed can use them, and records the ones that refuse.

Every request is bounded and nothing here can fail the job: a feed that answers 403, 404 or a redirect to
HTML is recorded with its status and its zero, not hidden.
"""
import datetime
import json
import os
import re
import sys
import urllib.request

OUT = os.environ.get("TREND_ARABIC_OUT") or "data/trends/arabic-feeds.json"
TIMEOUT = float(os.environ.get("TREND_ARABIC_TIMEOUT") or 12)
PER_FEED = int(os.environ.get("TREND_ARABIC_PER_FEED") or 25)
UA = "Mozilla/5.0 (compatible; trend-engine/1.0; +https://msalah3003-blip.github.io/trends/)"

# Measured 26 Dec 10:00 EET with curl -sSL -m 15: these nine answered 200 with items. The eleven that did
# not are listed below them so the next reader does not repeat the search.
FEEDS = [
    ("aljazeera", "https://www.aljazeera.net/aljazeerarss/a7c186be-1baa-4bd4-9d80-a84db769f779/73d0e1b4-532f-45ef-b135-bfdff8b8cab9"),
    ("bbc-arabic", "https://feeds.bbci.co.uk/arabic/rss.xml"),
    ("skynews-arabia", "https://www.skynewsarabia.com/rss"),
    ("rt-arabic", "https://rtarabic.com/rss/"),
    ("sputnik-arabic", "https://arabic.sputniknews.com/export/rss2/archive/index.xml"),
    ("ajnet", "https://www.ajnet.me/aljazeerarss/a7c186be-1baa-4bd4-9d80-a84db769f779/73d0e1b4-532f-45ef-b135-bfdff8b8cab9"),
    ("cnn-arabic", "https://arabic.cnn.com/api/v1/rss/rss.xml"),
    ("madamasr", "https://www.madamasr.com/feed/"),
    ("alquds", "https://www.alquds.co.uk/feed/"),
    # main, 27 Dec 07:55: add Arabic sources - the audience and the site are Arabic, an English-shaped
    # feed was wrong. Measured 27 Dec 08:00 EET with curl -sSL -m 12 against 12 candidates; only these
    # two answered with items AND carried a story under 12 hours old: aawsat (300 items, newest 75 min)
    # and france24-ar (24 items, newest 10 h). The rest are in the dead list below.
    ("aawsat", "https://aawsat.com/feed"),
    ("france24-ar", "https://www.france24.com/ar/rss"),
    # main, 27 Dec 21:30: add at least two sources for the animal blog and measure after a week.
    # Measured 27 Dec 23:29-23:31 EET with this file's own fetch(), newest item age included, because
    # a feed that answers 200 with month-old stories adds a source and no news:
    #   cnn-ar-health  20 items, newest 8.9 h   -> added
    #   dw-ar-sci      11 items, newest 54 h    -> refused, older than the 48 h window
    #   cnn-ar-sci     20 items, newest 81 days -> refused
    #   cnn-tech       20 items, newest 4 years -> refused
    #   dw-ar-env 0 items; aljazeera science / skynews / youm7 / masrawy / aljadeed / nabd: 0 or dead
    #   alarabiya, independent-ar, dostor, albawaba: 403 to a plain client
    # One source verified fresh, not two. The animal blog's real gap is that the wires carry no
    # animal story at all: 238 items on 27 Dec, zero animal headlines, and all five keyword hits
    # were false (الأسد = Assad, جملة, دبابات, طائرات). Recorded on #1345 with the numbers.
    ("cnn-ar-health", "https://arabic.cnn.com/api/v1/rss/health/rss.xml"),
]

# Tried and not usable on 26 Dec (recorded so nobody re-tests them blindly):
#   arabi21.com/rss and /Rss -> 200 with zero <item>; asharq.com/rss -> 404 after redirect;
#   alarabiya.net/.mrss/ar.xml -> 403; alaraby.co.uk/rss -> 403; masrawy.com/rss -> 404;
#   youm7.com/rss/SectionRss -> redirects to an HTML page; almanar.com.lb/rss -> zero items;
#   alghad.com/feed -> 403; alwatanvoice.com/arabic/rss.xml -> 404; addustour.com/rss -> 404;
#   alayam.com/rss -> 403.
# Re-tested 27 Dec 08:00 EET, added to the dead list with what each one actually did:
#   alarabiya.net/.mrss/ar.xml -> 403; al-ain.com/rss -> 404; youm7 SectionRss -> 200 but zero items;
#   elwatannews.com/rss -> 404; dostor.org/rss -> 403; cairo24.com/rss -> 404; elbalad.news/rss -> 404;
#   extranews.tv/rss -> no response; shorouknews upload/rss -> 200 but zero items;
#   independentarabia.com/rss -> 403; dw.com/ar -> 200 but its items carry no parseable date;
#   almasryalyoum.com/rss/rssfeed -> 200 but its newest story was 7.7 days old (dead feed).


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


def fetch(name, url, now):
    out = {"name": name, "url": url, "status": None, "count": 0, "items": []}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml,application/xml,text/xml,*/*"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            out["status"] = r.status
            raw = r.read(900000).decode("utf-8", "replace")
    except Exception as e:
        code = getattr(e, "code", None)
        out["status"] = code if isinstance(code, int) else "unreachable"
        out["error"] = "%s: %s" % (type(e).__name__, str(e)[:80])
        return out
    rows = []
    # 27 Dec 23:29: DW's Arabic science wire is RSS 1.0 (RDF), whose items carry an
    # rdf:about attribute - <item> matched nothing and the feed read as empty while it answered
    # 200 with twelve stories. The tag now tolerates attributes, which every other feed here
    # also benefits from and none can be hurt by.
    # \b after item matters: RSS 1.0 wraps its items in an <items> container, and without the
    # boundary the container matched first and its own channel title ("DW") became item one.
    for block in re.findall(r"(?is)<item\b[^>]*>(.*?)</item>", raw):
        def pick(tag):
            m = re.search(r"(?is)<%s[^>]*>(.*?)</%s>" % (tag, tag), block)
            if not m:
                return None
            v = m.group(1)
            v = re.sub(r"(?s)^\s*<!\[CDATA\[(.*?)\]\]>\s*$", r"\1", v.strip())
            return re.sub(r"(?s)<[^>]+>", "", v).strip()
        title, link = pick("title"), pick("link")
        if not title or not link:
            continue
        pub = parse_dt(pick("pubDate") or pick("published") or pick("dc:date"))
        rows.append({"feed": name, "title": title, "link": link,
                     "published_at": pub.isoformat() if pub else None,
                     "age_minutes": round((now - pub).total_seconds() / 60.0, 1) if pub else None})
        if len(rows) >= PER_FEED:
            break
    out["count"] = len(rows)
    out["items"] = rows
    return out


def main():
    now = datetime.datetime.now(datetime.timezone.utc)
    sources, items = [], []
    for name, url in FEEDS:
        got = fetch(name, url, now)
        items.extend(got.pop("items"))
        sources.append(got)
    ages = sorted(i["age_minutes"] for i in items if i.get("age_minutes") is not None)
    doc = {"schema": "trends.arabic-feeds/1", "fetched_at": now.isoformat().replace("+00:00", "Z"),
           "feeds": len(FEEDS),
           "answered": sum(1 for s in sources if s.get("count")),
           "count": len(items),
           "age_minutes": {"n": len(ages), "median": ages[len(ages) // 2] if ages else None,
                           "fastest": ages[0] if ages else None,
                           "under_60": sum(1 for a in ages if a <= 60)},
           "sources": sources, "items": items}
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=0)
    os.replace(tmp, OUT)
    print("arabic feeds: %d of %d answered, %d items -> %s" % (doc["answered"], doc["feeds"], doc["count"], OUT))
    for s in sources:
        print("  %-16s status=%-11s count=%s %s" % (s["name"], s.get("status"), s.get("count"), s.get("error") or ""))
    print("  ages: n=%s median=%s under_60=%s" % (doc["age_minutes"]["n"], doc["age_minutes"]["median"], doc["age_minutes"]["under_60"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
