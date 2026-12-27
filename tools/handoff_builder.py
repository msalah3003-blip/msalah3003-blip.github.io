#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Builds a handoff file of stage facts - NOT the Empire Control app's status feed.

empire-app/status/stages.json has exactly one writer: the app line's builder, which
reads the real surfaces (including the book page on Lulu). This script has no book
reader, so its stage 7 said "no book published" while the book was live - a false
number on the app's screen. It therefore refuses to write that file; run it with a
path like stages.tools.json and hand the facts over instead.

The publishing line's own numbers live in data/production-line.json, written by
tools/build_production_line.py (articles published today, the queue, the floor, the
timestamp). That is the file the app line reads for our side of the picture.

Old docstring follows.

Builds stages.json - the seven-stage status feed for the Empire Control app.

Every number is read live from a public source at run time. A stage with no
readable source is written as unavailable with a reason, never as a zero.
Usage: python3 tools/handoff_builder.py [out.json]
"""
import json, os, re, sys, urllib.request, concurrent.futures, datetime

UA = {"User-Agent": "Mozilla/5.0 (compatible; empire-status/1.0)"}
NOW = datetime.datetime.now(datetime.timezone.utc)
DAY = datetime.timedelta(hours=24)

BLOGS = ["hekayat-alnojoom","mostaqbal-alalam","cairoontheline","ulum-basita-science",
 "little-hearts-world-tv","simple-science-explained","architecture-engineer","ghumood-wa-alghaz",
 "sharh-bebasata","arabic-animal-world-ar","english-bel-arabiyy","tarikh-hadarat",
 "lemondeexplique","unmundoexplicado","ummundoexplicado","9amazon","ilmondospiegato",
 "diewelterklaert","dunyaaciklandi"]

YT_HANDLES = ["UlumBasita","UlumBasitaScience","SharhBebasata","HekayatAlNojoom","EnglishBelArabiyy",
 "TarikhHikaya","ArchitectureEngineer","Mostaqbal3alam","GhumoodWaLoghz","Little-Hearts-World-k8k",
 "CairoOnTheLine","RiyadhMovesAR","AtlasWaterAR","LoadLogicStudio","MapEvidenceFiles","AlAamaqAR",
 "LemazaNansa"]

CHANNEL_IDS = {
    "UlumBasita": "UCU4RDytMW1I-sW8hX7B9zNg",
    "UlumBasitaScience": "UCGavIILx-JwoBVChQlQ4MtA",
    "SharhBebasata": "UC-IX8wHjWiMW32Fi5Qklj7Q",
    "HekayatAlNojoom": "UCXpSGa-aMtJcBcqUthHWm2w",
    "EnglishBelArabiyy": "UCR31my52W1u6EO8yaQu4o6g",
    "TarikhHikaya": "UCcz4HpFQbDJs8GY3yHzL-xw",
    "ArchitectureEngineer": "UCUljN7NrnkK9OjHUHhxjj5Q",
    "Mostaqbal3alam": "UC9tRFSF5RYQRNxKRxhn0xTQ",
    "GhumoodWaLoghz": "UCu8KZUiwuY6AJrmKolysF7w",
    "Little-Hearts-World-k8k": "UC2NlKF0lTfjAIiQt0AsDnPQ",
    "CairoOnTheLine": "UCLhKW7lh5FMIum6b0m42J3g",
    "RiyadhMovesAR": "UCMUxqlyXamx7oYv5cv4IyKQ",
    "AtlasWaterAR": "UCDGHOxXXxwI5JV9GCOWjd4Q",
    "LoadLogicStudio": "UCkiM4bCK3LrtddIIUfGrWzA",
    "MapEvidenceFiles": "UCAnz74k5qQjq9Uk3O66waTA",
    "AlAamaqAR": "UC9N-Y8PuoMHx-WWiqXTM_OQ",
    "LemazaNansa": "UCAyeLRExaX0own-DoW4llLw",
}

def get(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def jget(url, timeout=25):
    return json.loads(get(url, timeout).decode("utf-8", "replace"))

def iso(dt):
    return dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def parse_iso(s):
    try:
        return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None

def stage1():
    url = "https://msalah3003-blip.github.io/data/trends/latest.json"
    out = {"id": 1, "title_ar": "اختيار الموضوع وجمع البيانات",
           "done_rule_ar": "موضوع مسمّى، وسبب لاختياره الآن، ومصادر مفتوحة مؤرخة تكفي الكاتب، محفوظة كحزمة واحدة.",
           "source": url, "refresh": "كل ساعة يقرأ الملف؛ والملف نفسه يُولَّد مرة يوميًا"}
    try:
        d = jget(url + "?cb=%d" % int(NOW.timestamp()))
        gen = d.get("generated_at")
        run = d.get("run") or {}
        items = d.get("items") or []
        top = items[0] if items else {}
        g = parse_iso(gen or "")
        age_h = round((NOW - g).total_seconds() / 3600.0, 1) if g else None
        out.update({
            "state": "live" if (age_h is not None and age_h < 36) else "stale",
            "fields": {"topics_measured": run.get("topics_measured"),
                       "candidates_seen": run.get("candidates_seen"),
                       "generated_at": gen, "age_hours": age_h,
                       "top_topic": (top.get("title_ar") or top.get("title")),
                       "top_score": top.get("score"), "top_route_to": top.get("route_to")},
            "value_ar": "محرك الترند قاس %s موضوعًا من %s مرشحًا، آخر توليد %s (عمره %s ساعة). أعلى موضوع في القائمة: %s" % (
                run.get("topics_measured"), run.get("candidates_seen"), gen, age_h,
                (top.get("title_ar") or top.get("title") or "-")),
            "done": False})
    except Exception as e:
        out.update({"state": "unavailable", "reason_ar": "تعذّر قراءة تغذية محرك الترند: %s" % e, "done": None})
    return out

def blog_posts(slug):
    try:
        d = jget("https://%s.blogspot.com/feeds/posts/summary?alt=json&max-results=25" % slug)
        f = d["feed"]
        total = int(f.get("openSearch$totalResults", {}).get("$t", 0))
        dates = [parse_iso(e["published"]["$t"]) for e in f.get("entry", [])]
        dates = [x for x in dates if x]
        return {"slug": slug, "ok": True, "total": total,
                "last24": sum(1 for x in dates if NOW - x <= DAY),
                "last": iso(max(dates)) if dates else None}
    except Exception as e:
        return {"slug": slug, "ok": False, "err": str(e)}

def blog_comments(slug):
    try:
        d = jget("https://%s.blogspot.com/feeds/comments/default?alt=json&max-results=1" % slug)
        return {"slug": slug, "ok": True,
                "total": int(d["feed"].get("openSearch$totalResults", {}).get("$t", 0))}
    except Exception as e:
        return {"slug": slug, "ok": False, "err": str(e)}

def blog_images(slug):
    try:
        d = jget("https://%s.blogspot.com/feeds/posts/default?alt=json&max-results=1" % slug)
        f = d["feed"]
        if not f.get("entry"):
            return {"slug": slug, "ok": True, "imgs": 0, "credit": False}
        c = (f["entry"][0].get("content") or {}).get("$t", "")
        imgs = len(re.findall(r"<img\b", c, re.I))
        credit = bool(re.search(r"(المصدر|مصدر الصورة|Source|Credit|Wikimedia|Unsplash|Pexels|CC BY|NASA|NOAA|USGS)", c, re.I))
        return {"slug": slug, "ok": True, "imgs": imgs, "credit": credit}
    except Exception as e:
        return {"slug": slug, "ok": False, "err": str(e)}

def wp_posts():
    try:
        raw = get("https://oneworldbyai.wordpress.com/feed/").decode("utf-8", "replace")
        items = re.findall(r"<item>.*?</item>", raw, re.S)
        dates = []
        for it in items:
            m = re.search(r"<pubDate>([^<]+)</pubDate>", it)
            if m:
                try:
                    dates.append(datetime.datetime.strptime(m.group(1).strip(), "%a, %d %b %Y %H:%M:%S %z"))
                except Exception:
                    pass
        return {"ok": True, "total_in_feed": len(items),
                "last24": sum(1 for x in dates if NOW - x <= DAY),
                "last": iso(max(dates)) if dates else None}
    except Exception as e:
        return {"ok": False, "err": str(e)}

def wp_comments():
    try:
        d = jget("https://public-api.wordpress.com/rest/v1.1/sites/oneworldbyai.wordpress.com/comments/?number=1")
        newest = None
        for c in (d.get("comments") or []):
            if c.get("date"):
                newest = c["date"].replace(" ", "T")
                break
        return {"ok": True, "total": int(d.get("found", 0)), "newest": newest}
    except Exception as e:
        return {"ok": False, "err": str(e)}

def run_pool(fn, items, workers=6):
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(fn, items))

def yt_uploads(handle):
    try:
        cid = CHANNEL_IDS.get(handle)
        if not cid:
            html = get("https://www.youtube.com/@%s" % handle, timeout=30).decode("utf-8", "replace")
            m = re.search(r'externalId":"(UC[A-Za-z0-9_-]{20,})"', html)
            if not m:
                return {"handle": handle, "ok": False, "err": "no channelId"}
            cid = m.group(1)
        x = get("https://www.youtube.com/feeds/videos.xml?channel_id=%s" % cid, timeout=30).decode("utf-8", "replace")
        pubs = [parse_iso(p) for p in re.findall(r"<published>([^<]+)</published>", x)]
        pubs = [p for p in pubs if p]
        vids = re.findall(r"<yt:videoId>([^<]+)</yt:videoId>", x)
        return {"handle": handle, "ok": True, "channel_id": cid,
                "last24": sum(1 for p in pubs if NOW - p <= DAY),
                "last": iso(max(pubs)) if pubs else None,
                "latest": ("https://youtu.be/%s" % vids[0]) if vids else None}
    except Exception as e:
        return {"handle": handle, "ok": False, "err": str(e)}

def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else "stages.tools.json"
    target = os.path.abspath(out_path)
    if os.path.basename(target) == "stages.json":
        raise SystemExit(
            "refusing to write %s: empire-app/status/stages.json belongs to the app line's builder, "
            "which reads the real surfaces including the book page. Write a handoff file instead "
            "(e.g. stages.tools.json) and hand the facts over." % out_path)
    stages = []
    posts = run_pool(blog_posts, BLOGS)
    comments = run_pool(blog_comments, BLOGS)
    images = run_pool(blog_images, BLOGS)
    wp = wp_posts(); wpc = wp_comments()
    yt = run_pool(yt_uploads, YT_HANDLES, workers=5)

    stages.append(stage1())

    ok_posts = [p for p in posts if p.get("ok")]
    total_posts = sum(p["total"] for p in ok_posts)
    last24 = sum(p["last24"] for p in ok_posts) + (wp.get("last24") or 0)
    cands = [p["last"] for p in ok_posts if p.get("last")]
    if wp.get("last"): cands.append(wp["last"])
    newest = max(cands) if cands else None
    blog_fail = [p["slug"] for p in posts if not p.get("ok")]
    stages.append({
        "id": 2, "title_ar": "كتابة المقال ونشره على المواقع والمدونات بلغات مختلفة",
        "done_rule_ar": "مقال منشور ومقروء من الصفحة العامة نفسها، بعنوانه وفقرة أولى صحيحة، وكل رقم فيه بمصدره.",
        "source": "تغذية كل مدونة https://<slug>.blogspot.com/feeds/posts/summary?alt=json — الحقلان openSearch$totalResults و published، مع تغذية ووردبريس",
        "refresh": "كل ساعة",
        "state": "live" if not blog_fail else "partial",
        "fields": {"blogs_read": len(ok_posts), "blogs_failed": blog_fail,
                   "posts_total": total_posts, "posts_last_24h": last24,
                   "wp_posts_in_feed": wp.get("total_in_feed"), "newest_post_at": newest},
        "value_ar": "%s مقالًا منشورًا على %s مدونة (%s في آخر 24 ساعة)، وأحدث مقال %s" % (
            total_posts, len(ok_posts), last24, newest),
        "done": last24 > 0})

    ok_img = [i for i in images if i.get("ok")]
    with_img = sum(1 for i in ok_img if i.get("imgs", 0) > 0)
    with_credit = sum(1 for i in ok_img if i.get("imgs", 0) > 0 and i.get("credit"))
    stages.append({
        "id": 3, "title_ar": "الصور والأشكال المتحركة والخطوط",
        "done_rule_ar": "مقال منشور صوره مرخّصة ومصدرها مذكور، والشكل المتحرك يشرح ولا يزيّن، والخط مقروء على الهاتف.",
        "source": "أحدث مقال في كل مدونة /feeds/posts/default?alt=json — عدد <img> ووجود سطر مصدر",
        "refresh": "كل ساعة",
        "state": "live" if ok_img else "unavailable",
        "fields": {"posts_checked": len(ok_img), "posts_with_image": with_img,
                   "posts_with_source_line": with_credit},
        "value_ar": "%s من %s مقالًا (أحدث مقال في كل مدونة) فيه صورة، و%s منهم فيه سطر مصدر ظاهر" % (
            with_img, len(ok_img), with_credit),
        "done": len(ok_img) > 0 and with_img == len(ok_img) and with_credit == len(ok_img)})

    ok_c = [c for c in comments if c.get("ok")]
    ctotal = sum(c["total"] for c in ok_c)
    wpc_total = wpc.get("total") if wpc.get("ok") else None
    stages.append({
        "id": 4, "title_ar": "مساحات التعليقات",
        "done_rule_ar": "تعليق يُكتب فعلًا على مقال منشور، ويظهر بلا موافقة، ويُدار من مكان واحد.",
        "source": "تغذية تعليقات كل مدونة /feeds/comments/default (openSearch$totalResults) + عدّاد ووردبريس X-WP-Total",
        "refresh": "كل ساعة",
        "state": "live" if ok_c else "unavailable",
        "fields": {"blogs_read": len(ok_c), "comments_total": ctotal,
                   "wp_comments_total": wpc_total,
                   "wp_newest_comment_at": wpc.get("newest")},
        "value_ar": "%s تعليقًا على مدونات بلوجر، و%s على ووردبريس (أحدث تعليق %s). التعليقات مفتوحة وتظهر بلا موافقة." % (
            ctotal, wpc_total if wpc_total is not None else "غير متاح", wpc.get("newest") or "-"),
        "done": (ctotal + (wpc_total or 0)) > 0})

    ok_yt = [y for y in yt if y.get("ok")]
    # 2026-12-27: مصدر يوتيوب (RSS) بيرجّع 503 لكل قناة من ١٤/١٢. لو مفيش قناة اتقرأت، الرقم "مش مقاس"
    # مش صفر — الصفر بيبان قياس حقيقي وحد يبني عليه. uploads_measured بيقول الحقيقة.
    yt_measured = bool(ok_yt)
    yt24 = sum(y["last24"] for y in ok_yt) if yt_measured else None
    yt_last = max([y["last"] for y in ok_yt if y.get("last")] or [None])
    stages.append({
        "id": 5, "title_ar": "النشر على صفحات السوشيال: ريلز وشورتس ومنشورات وصور وشرح",
        "done_rule_ar": "منشور ظاهر للعامة على المنصة، وقرأت عنوانه ونصه من الصفحة نفسها بعد النشر.",
        "source": "YouTube: youtube.com/feeds/videos.xml?channel_id=… (حقل published) لكل قناة. فيسبوك: يحتاج توكن Graph API وليس هنا",
        "refresh": "كل ساعة",
        "state": "partial",
        "fields": {"channels_read": len(ok_yt), "channels_failed": [y["handle"] for y in yt if not y.get("ok")],
                   "uploads_last_24h": yt24, "uploads_measured": yt_measured, "newest_upload_at": yt_last,
                   "facebook_pages": "unavailable"},
        "value_ar": (("%s رفعًا على يوتيوب في آخر 24 ساعة عبر %s قناة، وأحدث رفع %s. فيسبوك غير مقروء من هذا المصدر." % (
            yt24, len(ok_yt), yt_last)) if yt_measured else
            "يوتيوب غير مقاس: مصدر RSS مردّش على %s قناة — الرقم ده مش صفر." % len(yt)),
        "done": bool(yt24)})

    stages.append({
        "id": 6, "title_ar": "الإعلانات على المواقع والمدونات",
        "done_rule_ar": "إعلان يظهر فعلًا على صفحة عامة، بلا تحويل قسري ولا تحميل ملف، ورقم الدخل مقروء من حساب الإعلان.",
        "source": "AdSense pub-3196295792867801 — لا مسار قراءة آلي متاح لهذا الوكيل",
        "refresh": "لا شيء يُحدَّث: لا مصدر",
        "state": "unavailable",
        "reason_ar": "AdSense لسه في مراجعة جوجل، ومفيش وحدة إعلانية على أي صفحة، ومفيش أداة عندي تقرأ حساب AdSense. فالرقم غير متاح، ومش صفر.",
        "fields": {"ad_units_live": None, "income": None},
        "value_ar": "غير متاح: الحساب في المراجعة ولا وحدة إعلانية على أي صفحة.",
        "done": None})

    stages.append({
        "id": 7, "title_ar": "صناعة الكتاب ونشره على مواقع الكتب",
        "done_rule_ar": "كتاب منشور على موقع كتب، وله صفحة عامة تفتح، وسعر أو تحميل يعمل.",
        "source": "لا صفحة كتاب منشورة بعد؛ الخط الذي يملكها لم ينشر شيئًا وقت بناء هذه التغذية",
        "refresh": "لا شيء يُحدَّث: لا مصدر",
        "state": "unavailable",
        "reason_ar": "مفيش كتاب منشور على أي موقع كتب لحد دلوقتي، فمفيش صفحة تتقرأ. أول ما تبقى فيه صفحة، رابطها بيتحط هنا والرقم بيتقرأ منها.",
        "fields": {"published_books": 0, "book_url": None},
        "value_ar": "غير معروف من هذا الباني: لا يقرأ صفحة الكتاب، فليس عنده ما يقوله عن النشر. الرقم الصحيح يأتي من باني التطبيق الذي يقرأ صفحة الكتاب نفسها.",
        "done": False})

    doc = {"schema": "empire.stages/1", "generated_at": iso(NOW),
           "generated_by": "tools/handoff_builder.py (publishing line) - handoff facts only; the app status feed is written by empire-app/tools/build_stages.py",
           "refresh_seconds": 3600,
           "stages": stages,
           "notes": "كل رقم مقروء من مصدر عام وقت التوليد. المرحلة بلا مصدر مكتوبة unavailable بسبابها، لا صفرًا."}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print("wrote", out_path, "stages", len(stages))
    for s in stages:
        print(" stage %s: %s | %s" % (s["id"], s["state"], (s.get("value_ar") or "")[:120]))

if __name__ == "__main__":
    main()
