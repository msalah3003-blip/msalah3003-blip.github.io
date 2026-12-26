#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build data/posts/feed.json: every post this line publishes, newest first."""
import json, urllib.request, datetime, os

BLOGS = [
    ("mostaqbal-alalam", "مستقبل العالم | عالم واحد", "ar"),
    ("architecture-engineer", "هندسة وعمارة | عالم واحد", "ar"),
    ("english-bel-arabiyy", "إنجليزي بالعربي | عالم واحد", "ar"),
    ("9amazon", "9amazon · الشراء من أمازون مصر", "ar"),
    ("tarikh-hadarat", "تاريخ وحضارات | عالم واحد", "ar"),
    ("hekayat-alnojoom", "حكايات النجوم | عالم واحد", "ar"),
    ("sharh-bebasata", "شروحات ببساطة | عالم واحد", "ar"),
    ("arabic-animal-world-ar", "عالم الحيوان بالعربي | عالم واحد", "ar"),
    ("little-hearts-world-tv", "عالم القلوب الصغيرة | عالم واحد", "ar"),
    ("ulum-basita-science", "علوم بسيطة | عالم واحد", "ar"),
    ("ghumood-wa-alghaz", "غموض وألغاز | عالم واحد", "ar"),
    ("simple-science-explained", "لماذا؟", "ar"),
    ("cairoontheline", "القاهرة على الخط | عالم واحد", "ar"),
    ("alamaq-albihar", "الأعماق | عالم واحد", "ar"),
    ("diewelterklaert", "Die Welt Erklärt | ONE WORLD", "de"),
    ("dunyaaciklandi", "Dünya Açıklandı | ONE WORLD", "tr"),
    ("ilmondospiegato", "Il Mondo Spiegato | ONE WORLD", "it"),
]
NEVER_TOUCH = {"lemondeexplique", "unmundoexplicado", "ummundoexplicado"}
KEEP = 200

def fetch(host):
    url = "https://%s.blogspot.com/feeds/posts/summary?alt=json&max-results=30" % host
    req = urllib.request.Request(url, headers={"User-Agent": "one-world-posts-feed/1"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))

def main():
    out, errors = [], []
    for host, title, lang in BLOGS:
        if host in NEVER_TOUCH:
            continue
        try:
            j = fetch(host)
        except Exception as e:
            errors.append("%s: %s" % (host, e))
            continue
        for e in j.get("feed", {}).get("entry", []):
            alt = [l for l in e.get("link", []) if l.get("rel") == "alternate"]
            if not alt:
                continue
            pub = e["published"]["$t"]
            try:
                dt = datetime.datetime.strptime(pub, "%Y-%m-%dT%H:%M:%S.%f%z")
            except ValueError:
                dt = datetime.datetime.strptime(pub, "%Y-%m-%dT%H:%M:%S%z")
            out.append({
                "title": e["title"]["$t"],
                "blog": host,
                "blog_title": title,
                "lang": lang,
                "url": alt[0]["href"],
                "published_at": pub,
                "published_utc": dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "published_cairo": (dt.astimezone(datetime.timezone(datetime.timedelta(hours=2)))
                                    .strftime("%Y-%m-%dT%H:%M:%S+02:00")),
            })
    out.sort(key=lambda p: p["published_utc"], reverse=True)
    out = out[:KEEP]
    doc = {
        "schema": "posts.feed/1",
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "timezone": "Africa/Cairo",
        "note": "Every post this publishing line has published, newest first. Written by tools/build_posts_feed.py in the same commit as the posts.",
        "count": len(out),
        "blogs_checked": len(BLOGS) - len(NEVER_TOUCH & {b[0] for b in BLOGS}),
        "errors": errors,
        "posts": out,
    }
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "posts", "feed.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1); f.write("\n")
    print("wrote %s posts=%d errors=%d" % (path, len(out), len(errors)))
    for e in errors: print("  err", e)

if __name__ == "__main__":
    main()
