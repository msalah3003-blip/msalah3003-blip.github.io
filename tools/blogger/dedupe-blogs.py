#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
فحص المحتوى المكرر بين مدونات عالم واحد.

بيروح لكل مدونة، بياخد فيد المقالات (JSON)، بيقارن كل مقال بكل مقال
بتطابق تتابعات الكلمات الخماسية (5-gram shingles). التطابق العالي =
نسخة مكررة. التطابق المتوسط = إعادة كتابة لنفس الخبر.

الاستخدام:
    python3 dedupe-blogs.py                # تقرير في الشاشة + JSON
    python3 dedupe-blogs.py --out r.json   # مسار مخصص
    python3 dedupe-blogs.py --min 0.25     # حد اعتبار النسخة مكررة

خروجه: كود 1 لو لقى نسخة مكررة (يفيد في cron)، وصفر لو مفيش.
"""
import argparse, json, re, sys, urllib.request
from collections import defaultdict
from itertools import combinations

BLOGS = [
    "english-bel-arabiyy", "sharh-bebasata", "ulum-basita-science", "tarikh-hadarat",
    "mostaqbal-alalam", "architecture-engineer", "ghumood-wa-alghaz", "little-hearts-world-tv",
    "hekayat-alnojoom", "arabic-animal-world-ar", "alamaq-albihar", "diewelterklaert",
    "ilmondospiegato", "dunyaaciklandi", "unmundoexplicado", "ummundoexplicado",
    "9amazon", "cairoontheline", "simple-science-explained",
]
FEED = "https://{}.blogspot.com/feeds/posts/default?alt=json&max-results=200"
SHINGLE = 5
STOP = set("""في من على الى إلى عن مع ليه لماذا كيف إيه ايه اللي التي الذي ما ماذا هل ولا لم متى أين اين
هذا هذه ذلك كل بعض بين بعد قبل عند حتى أو او ثم لكن إن أن قد كان كانت يكون لا كام كم شرح قصة حكاية
حقائق معلومات عالم يعني هى هو ان warum ist im der die das und wenn sich als man obwohl wie entsteht
eine ein nicht mehr oder zu bei nach dem den des mit von auf dass es por que qué porque os as de da
do no na em um uma se são como quando mais não para com perché di che il lo la i gli le un una sono più
non per con su""".split())


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (dedupe-check)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def strip_html(h):
    h = re.sub(r"(?is)<(script|style).*?</\1>", " ", h or "")
    h = re.sub(r"(?s)<[^>]+>", " ", h)
    h = (h.replace("&nbsp;", " ").replace("&amp;", "&").replace("&quot;", '"')
          .replace("&#39;", "'").replace("&lt;", "<").replace("&gt;", ">"))
    return re.sub(r"\s+", " ", h).strip()


def words(t):
    return [w for w in re.sub(r"[^\w\u0600-\u06FF]+", " ", t).split() if len(w) > 1]


def shingles(ws, n=SHINGLE):
    return set(" ".join(ws[i:i + n]) for i in range(max(0, len(ws) - n + 1)))


def title_tokens(t):
    return set(w.lower() for w in re.sub(r"[^\w\u0600-\u06FF]+", " ", t).split()
               if len(w) >= 4 and w.lower() not in STOP)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dedupe-report.json")
    ap.add_argument("--min", type=float, default=0.30, help="حد التطابق للنسخة المكررة")
    ap.add_argument("--rewrite", type=float, default=0.12, help="حد إعادة الكتابة")
    a = ap.parse_args()

    posts = []
    for blog in BLOGS:
        try:
            d = fetch(FEED.format(blog))
        except Exception as e:
            print("!! تعذر قراءة %s: %s" % (blog, e), file=sys.stderr)
            continue
        for e in d.get("feed", {}).get("entry", []) or []:
            raw = (e.get("content", {}) or {}).get("$t") or (e.get("summary", {}) or {}).get("$t") or ""
            txt = strip_html(raw)
            ws = words(txt)
            link = ""
            for l in e.get("link", []) or []:
                if l.get("rel") == "alternate":
                    link = l.get("href", "")
            posts.append({
                "blog": blog, "title": e.get("title", {}).get("$t", ""), "url": link,
                "words": len(ws), "sh": shingles(ws), "tok": title_tokens(e.get("title", {}).get("$t", "")),
            })
    print("مقالات: %d من %d مدونة" % (len(posts), len(BLOGS)))

    # إسقاط العبارات المتكررة في أكتر من 3 مقالات (قوالب، إفصاح، توقيع)
    inv = defaultdict(list)
    for i, p in enumerate(posts):
        for s in p["sh"]:
            inv[s].append(i)
    boiler = set(s for s, ids in inv.items() if len(ids) > 3)
    for p in posts:
        p["sh"] -= boiler
    inv = defaultdict(list)
    for i, p in enumerate(posts):
        for s in p["sh"]:
            inv[s].append(i)
    shared = defaultdict(int)
    for ids in inv.values():
        if len(ids) < 2 or len(ids) > 80:
            continue
        for i, j in combinations(sorted(ids), 2):
            shared[(i, j)] += 1

    pairs = []
    for (i, j), c in shared.items():
        A, B = posts[i], posts[j]
        denom = min(len(A["sh"]), len(B["sh"]))
        if denom == 0:
            continue
        ov = c / denom
        if ov >= a.rewrite:
            pairs.append({
                "overlap": round(ov, 3), "same_blog": A["blog"] == B["blog"],
                "a": {"blog": A["blog"], "title": A["title"], "url": A["url"]},
                "b": {"blog": B["blog"], "title": B["title"], "url": B["url"]},
            })
    pairs.sort(key=lambda x: -x["overlap"])

    dups = [p for p in pairs if p["overlap"] >= a.min]
    rewrites = [p for p in pairs if a.rewrite <= p["overlap"] < a.min]

    # نفس الموضوع بعنوان مختلف: توكنز عنوان مشتركة
    topic = []
    for i, j in combinations(range(len(posts)), 2):
        A, B = posts[i], posts[j]
        if not A["tok"] or not B["tok"]:
            continue
        jac = len(A["tok"] & B["tok"]) / len(A["tok"] | B["tok"])
        if jac >= 0.5:
            topic.append({"title_overlap": round(jac, 2), "same_blog": A["blog"] == B["blog"],
                          "a": {"blog": A["blog"], "title": A["title"], "url": A["url"]},
                          "b": {"blog": B["blog"], "title": B["title"], "url": B["url"]}})

    print("\n=== نسخ مكررة (تطابق >= %.0f%%) : %d ===" % (a.min * 100, len(dups)))
    for p in dups:
        print("  %.0f%%  %s | %s\n        <> %s | %s" % (
            p["overlap"] * 100, p["a"]["blog"], p["a"]["title"][:60], p["b"]["blog"], p["b"]["title"][:60]))
        print("        %s\n        %s" % (p["a"]["url"], p["b"]["url"]))

    print("\n=== إعادة كتابة (%.0f%%-%.0f%%) : %d ===" % (a.rewrite * 100, a.min * 100, len(rewrites)))
    for p in rewrites:
        print("  %.0f%%  %s | %s  <>  %s" % (p["overlap"] * 100, p["a"]["blog"],
                                             p["a"]["title"][:50], p["b"]["title"][:50]))

    print("\n=== نفس الموضوع بعنوان شبه متطابق: %d ===" % len(topic))
    for t in topic:
        print("  [%s] %s: %s  <>  %s: %s" % ("نفس المدونة" if t["same_blog"] else "بين مدونتين",
                                             t["a"]["blog"], t["a"]["title"][:45],
                                             t["b"]["blog"], t["b"]["title"][:45]))

    report = {"blogs": len(BLOGS), "posts": len(posts), "duplicates": dups,
              "rewrites": rewrites, "same_topic": topic}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print("\nالتقرير: %s" % a.out)
    return 1 if dups else 0


if __name__ == "__main__":
    sys.exit(main())
