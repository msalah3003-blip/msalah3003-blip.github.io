#!/usr/bin/env python3
"""Write data/posts/today.json: every post published today (Africa/Cairo), one row each.

The renderer reads this file instead of scraping feeds. Same path every day, always
describes today, always exists (empty list when nothing published yet).

Usage: python3 tools/build_today_posts.py [out_path]
"""
import json, os, re, sys, time, urllib.request, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CARDS = os.path.join(HERE, "hub_cards.json")
OUT = os.path.join(ROOT, "data", "posts", "today.json")
CAIRO = datetime.timezone(datetime.timedelta(hours=2))  # EET in December
NEVER_TOUCH = {"lemondeexplique.blogspot.com", "unmundoexplicado.blogspot.com", "ummundoexplicado.blogspot.com"}
ARABIC = re.compile(r'[\u0600-\u06FF]')


def blogs():
    data = json.load(open(CARDS, encoding="utf-8"))
    out = []
    for c in data["sections"]:
        if c["section"] not in ("blogs", "languages"):
            continue
        host = c["url"].split("//", 1)[1].rstrip("/")
        if host in NEVER_TOUCH:
            continue
        out.append({"host": host, "url": c["url"], "name_en": c["en"]["title"], "name_ar": c["ar"]["title"]})
    return out


def get(url):
    req = urllib.request.Request(url, headers={"Cache-Control": "no-cache", "User-Agent": "instinct-today-posts/1"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))


def parse(ts):
    try:
        return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except Exception:
        return None


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else OUT
    now = datetime.datetime.now(datetime.timezone.utc)
    today = now.astimezone(CAIRO).date()
    rows, errors = [], []
    all_blogs = blogs()
    for b in all_blogs:
        url = "https://%s/feeds/posts/default?alt=json&max-results=30&cb=%d" % (b["host"], int(time.time()))
        try:
            d = get(url)
        except Exception as e:
            errors.append({"blog": b["host"], "error": str(e)[:160]})
            continue
        for e in (d.get("feed", {}).get("entry") or []):
            pub = parse(e.get("published", {}).get("$t", ""))
            if not pub:
                continue
            loc = pub.astimezone(CAIRO)
            if loc.date() != today:
                continue
            link = ""
            for l in e.get("link") or []:
                if l.get("rel") == "alternate":
                    link = l.get("href", "")
                    break
            title = (e.get("title", {}) or {}).get("$t", "").strip()
            upd = parse(e.get("updated", {}).get("$t", ""))
            rows.append({
                "title": title,
                "url": link,
                "blog": b["name_en"],
                "blog_ar": b["name_ar"],
                "blog_host": b["host"],
                "lang": "ar" if ARABIC.search(title) else "en",
                "published_at": pub.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "published_cairo": loc.strftime("%Y-%m-%d %H:%M"),
                "updated_at": upd.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if upd else None,
            })
    rows.sort(key=lambda r: r["published_at"], reverse=True)
    doc = {
        "schema": "posts.today/1",
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generated_by": "tools/build_today_posts.py (publishing line)",
        "date": today.isoformat(),
        "timezone": "Africa/Cairo",
        "count": len(rows),
        "blogs_checked": len(all_blogs),
        "posts": rows,
    }
    if errors:
        doc["feed_errors"] = errors
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("wrote %s: %d posts for %s (%d blogs, %d errors)" % (out_path, len(rows), today, len(all_blogs), len(errors)))


if __name__ == "__main__":
    main()
