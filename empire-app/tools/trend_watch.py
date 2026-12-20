#!/usr/bin/env python3
"""Read Google Trends daily search trends (RSS, no API key, no money) and match them
against the topics our channels actually publish.

Why RSS: Google Trends has no free public API. The daily RSS feed is the cheapest real
source: one GET, no key, no quota, no browser. It returns the day's trending searches for
a country with an approximate traffic bucket.

The point is not to find a trend. The point is to answer one question with a number every
day: do our topics appear in what people are actually searching today? Most days the
answer will be no, and that is the measurement.

Usage:  trend_watch.py [--geo EG] [--out PATH]
Exit:   0 always (a zero-match day is data, not an error); 2 if the feed could not be read.
"""
import argparse, json, re, sys, urllib.request, datetime

FEED = "https://trends.google.com/trending/rss?geo={geo}"
UA = "Mozilla/5.0 (compatible; one-world-trend-watch/1)"

# Five topics, each tied to a channel and a series that actually publishes.
# all-of groups inside a topic: every group must hit, any word inside a group is enough.
TOPICS = [
    {"id": "cairo-metro", "channel": "القاهرة على الخط", "label": "مترو القاهرة",
     "all": [["مترو", "المترو", "مترو الانفاق", "metro"]]},
    {"id": "animals", "channel": "عالم الحيوان بالعربي", "label": "عالم الحيوان",
     "all": [["حيوان", "حيوانات", "فيل", "زرافة", "ضبع", "حوت", "أسد", "قطط", "كلاب", "animal"]]},
    {"id": "ai", "channel": "قنوات المستقبل", "label": "الذكاء الاصطناعي",
     "all": [["ذكاء اصطناعي", "الذكاء الاصطناعي", "chatgpt", "openai", "gemini", "ai"]]},
    {"id": "space", "channel": "حكايات النجوم", "label": "الفضاء والفلك",
     "all": [["فضاء", "الفضاء", "فلك", "كوكب", "كواكب", "ناسا", "nasa", "قمر", "المريخ", "space"]]},
    {"id": "kids-stories", "channel": "عالم القلوب الصغيرة", "label": "حكايات قبل النوم للأطفال",
     "all": [["حكاية", "حكايات", "قصة قبل النوم", "قصص اطفال", "أطفال"]]},
]


def fetch(geo):
    req = urllib.request.Request(FEED.format(geo=geo), headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def parse(xml):
    items = []
    for block in re.findall(r"<item>(.*?)</item>", xml, re.S):
        title = re.search(r"<title>(.*?)</title>", block, re.S)
        traffic = re.search(r"<ht:approx_traffic>(.*?)</ht:approx_traffic>", block, re.S)
        pub = re.search(r"<pubDate>(.*?)</pubDate>", block, re.S)
        if not title:
            continue
        items.append({
            "title": re.sub(r"<!\[CDATA\[|\]\]>", "", title.group(1)).strip(),
            "approx_traffic": re.sub(r"<!\[CDATA\[|\]\]>", "", traffic.group(1)).strip() if traffic else None,
            "pub_date": pub.group(1).strip() if pub else None,
        })
    return items


AR_LETTER = "\u0621-\u064A"


def _word_hit(w, low):
    """مطابقة كلمة كاملة، مش جزء من كلمة.

    20 ديسمبر 2026: «ضبع» طابقت «الضبعة النووية»، و«فيل» كانت هتطابق «فيلم».
    المطابقة الجزئية بتخلق ترند وهمي، والترند الوهمي بيودّي فيديو في اتجاه غلط.
    """
    w = w.strip().lower()
    if not w:
        return False
    if re.fullmatch(r"[a-z0-9 .\-]+", w):
        return re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", low) is not None
    prefixes = r"(?:وال|بال|كال|فال|ال|و|ب|ل|ف|ك)?"
    lead = r"(?:^|[\s،.:؛!؟\"'«»\-\(\)\[\]])"
    return re.search(lead + prefixes + re.escape(w) + r"(?![" + AR_LETTER + r"])", low) is not None


def hits(items, topic):
    out = []
    for it in items:
        low = it["title"].lower()
        if all(any(_word_hit(w, low) for w in group) for group in topic["all"]):
            out.append(it)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--geo", default="EG")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    try:
        xml = fetch(a.geo)
    except Exception as e:
        print(json.dumps({"geo": a.geo, "error": f"feed unreadable: {e}"}, ensure_ascii=False))
        return 2
    items = parse(xml)
    if not items:
        print(json.dumps({"geo": a.geo, "error": "feed returned zero items", "raw_len": len(xml)}, ensure_ascii=False))
        return 2
    result = {
        "geo": a.geo,
        "read_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "feed": FEED.format(geo=a.geo),
        "trends_today": len(items),
        "matched": 0,
        "topics": [],
    }
    for t in TOPICS:
        h = hits(items, t)
        result["topics"].append({
            "id": t["id"], "label": t["label"], "channel": t["channel"],
            "hits": len(h), "matches": h[:5],
        })
        if h:
            result["matched"] += 1
    result["verdict"] = (f"{result['matched']} من {len(TOPICS)} مواضيع بتاعتنا ظهرت في ترند مصر النهاردة"
                         if result["matched"] else
                         f"صفر من {len(TOPICS)}: مواضيعنا مش في ترند مصر النهاردة ({len(items)} ترند)")
    txt = json.dumps(result, ensure_ascii=False, indent=1)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(txt)
    print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
