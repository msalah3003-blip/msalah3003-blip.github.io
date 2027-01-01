#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dup_check.py — هل الموضوع ده اتنشر قبل كده على موقع أو مدونة عندنا؟

    python3 tools/dup_check.py --slug <slug>            # قبل النشر: حاجز ولا لأ
    python3 tools/dup_check.py --last 50                 # الرقم: كام من آخر ٥٠ عندهم سابق
    python3 tools/dup_check.py --refresh                 # يحدّث كاش عناوين المدونات التانية

السبب (main، ٢٦/١٢): الفيد كان بيكتب لكل صف CHECK إنه «عنوان مخطط، مش منشور، ومش حاجز» — و١٧ من
١٨ صف كان عنوانهم منشور فعلًا على مدوناتنا. يعني الفيد كان بيقول للكاتب إن الموضوع آمن وهو مش آمن.
القاعدة اللي بتنفّذها الأداة:
  · أي تشابه مع عنوان منشور قبل كده = **حاجز**، لحد ما السجل نفسه يقول صراحة إن الزاوية مختلفة
    (`dup_review`: {"against": "<slug>", "different_angle": "<إيه المختلف بالنص>"}) — وساعتها بتبقى
    تحذير مطبوع، مش مرور صامت.
  · صفر مدخلات = فشل، وصفر عناوين في الكاش = فشل (كاش فاضي مش نظافة).

المقارنة على كلمات العنوان بعد شيل كلمات الوقف: تشابه Jaccard ≥ 0.45 أو ٤ كلمات مشتركة.
الحد ده متحفظ عن قصد: عنوانين عن نفس الحدث بكلمات مختلفة ممكن يفوتوا، وعشان كده الحاجز بيتقرا
كمان من `--titles` (ملف عناوين إضافي) ومن كاش المدونات.
"""
import argparse
import glob
import html
import json
import os
import re
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE = os.path.join(ROOT, "data", "cross-blog-titles.json")
BLOGS = ["simple-science", "future-world", "little-hearts-world", "history-civilizations",
         "mystery-puzzles", "architecture-engineer", "thikaa", "oneworld-explained",
         "simple-explainers", "star-stories"]
STOP = set("""في من على إلى عن أن مع هذا هذه التي الذي اللي بعد قبل بين كما لكن أو ثم قد كان كانت هو هي هم
ما لا لم لن إن إذ لدى ضد خلال حول دون عند نحو كل بعض غير حيث وهو وهي كمان كذلك ده دي دا إيه ليه""".split())


def toks(t):
    t = re.sub(r"[^\w\u0600-\u06FF ]", " ", t or "")
    return {w for w in t.split() if len(w) > 2 and w not in STOP}


def sim(a, b):
    if not a or not b:
        return 0.0, 0
    return len(a & b) / len(a | b), len(a & b)


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (ala-ras dup check)"})
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "replace")


def refresh():
    out = {}
    for name in BLOGS:
        titles = []
        for path in ("feed.xml",):
            try:
                t = fetch("https://raw.githubusercontent.com/msalah3003-blip/%s/main/%s" % (name, path))
            except Exception:
                continue
            for x in re.findall(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", t, re.S):
                x = re.sub(r"\s+", " ", html.unescape(x)).strip()
                if len(x) > 8:
                    titles.append(x)
        try:
            t = fetch("https://msalah3003-blip.github.io/%s/" % name)
            for x in re.findall(r"<(?:h1|h2|h3)[^>]*>(.*?)</(?:h1|h2|h3)>", t, re.S):
                x = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()
                if 8 <= len(x) <= 140 and re.search(r"[\u0600-\u06FF]", x):
                    titles.append(x)
        except Exception:
            pass
        out[name] = sorted(set(titles))
    json.dump(out, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("كاش المدونات: %d مدونة · %d عنوان" % (len(out), sum(len(v) for v in out.values())))
    return out


def load_cache():
    """كتالوج المدونات: data/blog-titles/<blog>.json (كامل، ملف لكل مدونة) وإلا الكاش القديم.

    الكاش القديم (cross-blog-titles.json) كان ١٩٣ عنوان من فيدات وفهارس — تغطية ناقصة. الكتالوج
    الكامل ٣٩٣ عنوان من ٣٩٣ صفحة، وده اللي بيتقارن بيه دلوقتي.
    """
    out = {}
    d = os.path.join(ROOT, "data", "blog-titles")
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if not f.endswith(".json"):
                continue
            try:
                j = json.load(open(os.path.join(d, f), encoding="utf-8"))
            except Exception:
                continue
            name = j.get("blog") or f[:-5]
            out[name] = [i["title"] for i in (j.get("items") or []) if i.get("title")]
    if out and sum(len(v) for v in out.values()):
        return out
    if not os.path.exists(CACHE):
        return {}
    try:
        return json.load(open(CACHE, encoding="utf-8"))
    except Exception:
        return {}


def own_titles():
    """عناوين كل السجلات المنشورة على الموقع ده: slug -> title (عربي)."""
    pub = json.load(open(os.path.join(ROOT, "data", "published.json"), encoding="utf-8")).get("rows") or {}
    out = {}
    for f in glob.glob(os.path.join(ROOT, "editorial", "*.json")):
        try:
            r = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(r, dict):
            continue
        slug = r.get("slug")
        ar = ((r.get("langs") or {}).get("ar") or {})
        if slug and isinstance(ar, dict) and ar.get("title"):
            out[slug] = ar["title"]
    return pub, out


def compare(title, pool):
    """pool: list of (label, title). يرجع أفضل تطابق."""
    a = toks(title)
    best = None
    for label, other in pool:
        j, sh = sim(a, toks(other))
        if j >= 0.45 or sh >= 4:
            if best is None or j > best[1]:
                best = (label, j, sh, other)
    return best


_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _flat(t):
    return (t or "").translate(_AR_DIGITS)


def update_verdict(rec, slug):
    """UPDATE (main، ٢٦/١٢): حدث متدحرج بياخد تحديث بدل حاجز، بشرط رقم جديد متحقق.

    الشروط: الصفحة القديمة موجودة · الرقم الجديد مش موجود في السجل القديم · الرقم في العنوان
    والليد · ومصدره (verified_url) من مصادر السجل. أي شرط ناقص = BLOCK زي ما هو.
    """
    ar = (rec.get("langs") or {}).get("ar") or {}
    u = ar.get("update_of") or rec.get("update_of") or {}
    if not isinstance(u, dict):
        return None, "no_update_declared"
    old = (u.get("slug") or "").strip()
    num = _flat((u.get("new_number") or "").strip())
    if not old or not num:
        return None, "update_missing_slug_or_number"
    old_path = os.path.join(ROOT, "editorial", old + ".json")
    if not os.path.exists(old_path):
        return None, "update_target_missing:%s" % old
    try:
        oldrec = json.load(open(old_path, encoding="utf-8"))
    except Exception:
        return None, "update_target_unreadable:%s" % old
    if num in _flat(json.dumps(oldrec, ensure_ascii=False)):
        return None, "update_number_not_new:%s" % num
    if num not in _flat(ar.get("title") or ""):
        return None, "update_number_not_in_title:%s" % num
    if num not in _flat(ar.get("dek") or ""):
        return None, "update_number_not_in_dek:%s" % num
    srcs = {((x.get("url") or "").split("?")[0]).rstrip("/") for x in (ar.get("sources") or [])}
    vurl = ((u.get("verified_url") or "").split("?")[0]).rstrip("/")
    if not vurl or vurl not in srcs:
        return None, "update_number_source_not_in_record"
    return {"slug": old, "new_number": num, "verified_url": vurl,
            "old_title": (((oldrec.get("langs") or {}).get("ar") or {}).get("title") or old)}, "ok"


def log_update(slug, upd):
    path = os.path.join(ROOT, "data", "update-log.jsonl")
    row = {"at": __import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
           "slug": slug, "update_of": upd["slug"], "new_number": upd["new_number"],
           "verified_url": upd["verified_url"]}
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug")
    ap.add_argument("--last", type=int, default=0)
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()

    if args.refresh:
        refresh()
        return 0

    blogs = load_cache()
    if not blogs:
        print("✗ كاش المدونات فاضي — شغّل --refresh الأول. كاش فاضي مش نظافة.")
        return 1
    pub, titles = own_titles()
    if not titles:
        print("✗ مفيش عناوين منشورة اتقرت — المسار غلط")
        return 1

    blog_pool = [(name + ": " + t, t) for name, ts in blogs.items() for t in ts]

    if args.slug:
        rec_path = os.path.join(ROOT, "editorial", args.slug + ".json")
        if not os.path.exists(rec_path):
            print("✗ السجل مش موجود: %s" % rec_path)
            return 1
        rec = json.load(open(rec_path, encoding="utf-8"))
        title = (((rec.get("langs") or {}).get("ar") or {}).get("title") or "")
        if not title:
            print("✗ السجل مفيهوش عنوان عربي")
            return 1
        first = (pub.get(args.slug) or {}).get("first_published") or ""
        pool = [(s, t) for s, t in titles.items() if s != args.slug and (not first or ((pub.get(s) or {}).get("first_published") or "9") < first)]
        pool += blog_pool
        best = compare(title, pool)
        review = rec.get("dup_review") or {}
        if not best:
            print("✓ مفيش عنوان سابق متشابه — %s" % title[:70])
            return 0
        label, j, sh, other = best
        if review.get("against") and review.get("different_angle"):
            print("! تشابه مع %s (j=%.2f، %d كلمة) — والزاوية المختلفة مكتوبة في السجل: %s"
                  % (label[:44], j, sh, review["different_angle"][:120]))
            return 0
        upd, why = update_verdict(rec, args.slug)
        if upd:
            log_update(args.slug, upd)
            print("UPDATE — تحديث لصفحة سابقة: %s (j=%.2f مع %s)\n   الرقم الجديد اللي برّر النشر: %s"
                  "\n   مصدره: %s" % (upd["slug"], j, label[:44], upd["new_number"], upd["verified_url"]))
            return 0
        print("   (UPDATE مرفوض: %s)" % why)
        print("✗ حاجز: العنوان ده متشابه مع %s (j=%.2f، %d كلمة مشتركة)\n   القديم: %s\n   الجديد: %s"
              % (label[:44], j, sh, other[:90], title[:90]))
        print("   عشان يعدّي: يا زاوية مختلفة فعلًا وتتكتب في `dup_review.different_angle` مع `against`، يا تتخطى.")
        return 1

    n = args.last or 50
    rows = sorted(((s, (v or {}).get("first_published") or "", titles.get(s, "")) for s, v in pub.items()),
                  key=lambda x: x[1])[-n:]
    hits = []
    for slug, ts, title in rows:
        pool = [(s, t) for s, t in titles.items()
                # STEP 31: `first_published` موجود بقيمة null بيرجّع None مش الـdefault،
                # والمقارنة بتقع. القياس ١/١ ٠٥:٣٦: TypeError على --last 50.
                if s != slug and ((pub.get(s) or {}).get("first_published") or "9") < ts]
        pool += blog_pool
        best = compare(title, pool)
        if best:
            hits.append((slug, title, best))
    print("آخر %d مقال · %d عندهم عنوان سابق متشابه (على الموقع أو على %d مدونة عندنا، %d عنوان في الكاش)"
          % (len(rows), len(hits), len(blogs), sum(len(v) for v in blogs.values())))
    for slug, title, best in hits:
        print("  - %-42s %-46s <-> %s (j=%.2f، %d كلمة)" % (slug[:42], title[:46], best[0][:40], best[1], best[2]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
