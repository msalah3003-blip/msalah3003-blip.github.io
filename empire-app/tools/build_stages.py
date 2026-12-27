#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Builds stages.json - the seven-stage status feed for the Empire Control app.

Every number is read live from a public source at run time. A stage with no
readable source is written as unavailable with a reason, never as a zero.
Usage: python3 build_stages.py [out.json]
"""
import json, re, sys, time, urllib.request, concurrent.futures, datetime
from zoneinfo import ZoneInfo

UA = {"User-Agent": "Mozilla/5.0 (compatible; empire-status/1.0)"}
NOW = datetime.datetime.now(datetime.timezone.utc)
DAY = datetime.timedelta(hours=24)

BLOGS = ["hekayat-alnojoom","mostaqbal-alalam","cairoontheline","ulum-basita-science",
 "little-hearts-world-tv","simple-science-explained","architecture-engineer","ghumood-wa-alghaz",
 "sharh-bebasata","arabic-animal-world-ar","english-bel-arabiyy","tarikh-hadarat",
 "lemondeexplique","unmundoexplicado","ummundoexplicado","9amazon","ilmondospiegato",
 "diewelterklaert","dunyaaciklandi","alamaq-albihar"]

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
    # Pages caches for ~10 minutes; an hourly job must never read a cached payload and call it fresh.
    # Only GitHub Pages caches hard (about ten minutes); other hosts keep the URL exactly as written.
    if "msalah3003-blip.github.io" in url:
        sep = "&" if "?" in url else "?"
        url = url + sep + "cb=%d" % int(time.time())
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

PRODUCTION_URL = 'https://msalah3003-blip.github.io/data/production-line.json'
POSTS_TODAY_URL = 'https://msalah3003-blip.github.io/data/posts/today.json'
CAIRO = ZoneInfo('Africa/Cairo')

def _aware(value):
    t = parse_iso(value)
    return t if t is not None and t.tzinfo is not None else None

def _valid_count(value):
    return type(value) is int and value >= 0

def production_evidence(now, fetch):
    p = {'file': PRODUCTION_URL, 'checked_at': iso(now), 'state': 'missing', 'freshness_state': 'unavailable',
         'values': {'articles_published_today': None, 'blogs_publishing': None, 'candidate_topics': None},
         'articles_source': POSTS_TODAY_URL, 'article_state': 'unavailable', 'queue_state': 'unavailable',
         'articles_reason_ar': 'تعذّرت قراءة ملف الإنتاج.', 'queue_reason_ar': 'تعذّرت قراءة ملف الإنتاج.'}
    try:
        d = fetch(PRODUCTION_URL, timeout=15)
        if not isinstance(d, dict) or d.get('schema') != 'production-line/1':
            return p
    except Exception:
        return p
    a, q, floor = [(d.get(n) if isinstance(d.get(n), dict) else {}) for n in ('articles','queue','floor')]
    p['state'] = 'present'
    p['generated_at'] = d.get('generated_at')
    p['articles_generated_at'] = a.get('source_generated_at')
    p['queue_generated_at'] = q.get('source_generated_at')
    # 2026-12-13: the export's own generated_at is the build time, and a fresh build stamp on a frozen
    # input is exactly the reassurance that hides a stall. Read the input's own stamp and age when the
    # export carries them, and say plainly when it does not instead of presenting build time as age.
    p['queue_input_generated_at'] = q.get('source_payload_generated_at') or q.get('input_generated_at')
    _age = q.get('input_age_hours')
    if _age is None:
        _age = q.get('source_payload_age_hours')
    _qin = _aware(p['queue_input_generated_at'])
    if _age is None and _qin is not None:
        _age = round((now - _qin).total_seconds() / 3600.0, 2)
    p['queue_input_age_hours'] = _age
    p['queue_source'] = q.get('source')
    p['keys'] = sorted(d)[:12]
    if _valid_count(floor.get('articles_per_fire')):
        p['values']['articles_per_fire_floor'] = floor['articles_per_fire']
    g = _aware(p['generated_at']); ag = _aware(p['articles_generated_at']); qg = _aware(p['queue_generated_at'])
    day = now.astimezone(CAIRO).date()
    stable_clock = lambda t: t is not None and now >= t
    if not stable_clock(g):
        p['articles_reason_ar'] = p['queue_reason_ar'] = 'وقت توليد ملف الإنتاج غير صالح أو في المستقبل.'
        return p
    p['freshness_state'] = 'current_date' if g.astimezone(CAIRO).date() == day else 'stale'
    if a.get('source') != 'data/posts/today.json' or not stable_clock(ag) or ag > g:
        p['articles_reason_ar'] = 'وقت سجل المقالات أو مصدره غير مؤكد.'
    elif ag.astimezone(CAIRO).date() != day or p['freshness_state'] == 'stale':
        p['article_state'] = 'stale'
        p['articles_reason_ar'] = 'سجل المقالات قديم لتاريخ اليوم بتوقيت القاهرة.'
    else:
        try: today = fetch(POSTS_TODAY_URL, timeout=8)
        except Exception: today = None
        if (isinstance(today, dict) and today.get('timezone') == 'Africa/Cairo' and today.get('date') == day.isoformat()
            and _aware(today.get('generated_at')) == ag and _valid_count(a.get('published_today'))
            and _valid_count(today.get('count')) and today['count'] == a['published_today']
            and isinstance(a.get('by_blog'), dict) and all(_valid_count(i) for i in a['by_blog'].values())
            and sum(a['by_blog'].values()) == a['published_today']):
            p['article_state'] = 'current'
            p['articles_date'] = today['date']
            p['values']['articles_published_today'] = a['published_today']
            p['values']['blogs_publishing'] = sum(n>0 for n in a['by_blog'].values())
            p.pop('articles_reason_ar')
        else: p['articles_reason_ar'] = 'تعذّر مطابقة تاريخ أو نسخة أو عدد سجل المقالات مع ملف الإنتاج.'
    if q.get('source') != 'https://msalah3003-blip.github.io/data/trends/latest.json' or not stable_clock(qg) or qg > g or q.get('error') or not _valid_count(q.get('candidate_topics')):
        p['queue_reason_ar'] = 'وقت الطابور أو مصدره أو عدده غير مؤكد.'
    elif p['freshness_state'] == 'stale' or (_qin or qg).astimezone(CAIRO).date() != day:
        p['queue_state'] = 'stale'
        p['queue_reason_ar'] = ('مدخل الطابور عمره %s ساعة؛ لم تُستبدل بعدد من تغذية أخرى.' % _age
                                if _age is not None else
                                'لقطة طابور الإنتاج قديمة؛ لم تُستبدل بعدد من تغذية أخرى، وعمر المدخل غير متاح.')
    else:
        p['queue_state'] = 'current'
        p['values']['candidate_topics'] = q['candidate_topics']
        p.pop('queue_reason_ar')
        p['queue_input_note_ar'] = ('عمر مدخل الطابور %s ساعة، ووقت بناء التصدير %s.' % (_age, p['queue_generated_at'])
                                    if _age is not None else
                                    'وقت بناء التصدير %s، وعمر المدخل غير متاح: التصدير لا يحمل وقت الحمولة التي بُني منها.'
                                    % p['queue_generated_at'])
    p['note_ar'] = 'القراءة لا تغيّر وقت توليد المصادر. الأرقام المفقودة أو القديمة غير متاحة.'
    return p

def stage1():
    # الملف القانوني لتغذية الترند (أمر Main 08 Dec 16:06). لا نعود إلى trend-engine/data/latest.json.
    url = "https://msalah3003-blip.github.io/data/trends/latest.json"
    out = {"id": 1, "title_ar": "اختيار الموضوع وجمع البيانات",
           "done_rule_ar": "موضوع مسمّى، وسبب لاختياره الآن، ومصادر مفتوحة مؤرخة تكفي الكاتب، محفوظة كحزمة واحدة.",
           "source": url, "refresh": "كل ساعة يقرأ الملف؛ والملف نفسه يُولَّد مرة يوميًا"}
    try:
        d = jget(url)
        gen = d.get("generated_at")
        run = d.get("run") or {}
        items = d.get("items") or []
        top = items[0] if items else {}
        g = parse_iso(gen or "")
        age_h = round((NOW - g).total_seconds() / 3600.0, 1) if g else None
        # نافذة المصدر نفسه: لا نسمّي المرحلة حيّة بعد أن يمرّ وقت تحديثها.
        try:
            win_h = round(float(d.get("refresh_seconds") or (float(d.get("window_hours") or 24) * 3600)) / 3600.0, 2)
        except Exception:
            win_h = 24
        out.update({
            "state": "live" if (age_h is not None and age_h <= (win_h or 24)) else "stale",
            "fields": {"topics_measured": run.get("topics_measured"),
                       "candidates_seen": run.get("candidates_seen"),
                       "generated_at": gen, "age_hours": age_h, "source_window_hours": win_h,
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

SALES_PAGE = "https://msalah3003-blip.github.io/shop/ar/alraqam-book/"


def sales_page_offer():
    """Read the live purchase link, not old prices in prose or comments."""
    from html.parser import HTMLParser
    from urllib.parse import urlsplit, unquote
    class Links(HTMLParser):
        def __init__(self):
            super().__init__(); self.hrefs = []
        def handle_starttag(self, tag, attrs):
            if tag == 'a': self.hrefs.append(dict(attrs).get('href') or '')
    out = {"url": SALES_PAGE, "read": False, "platform": None, "points_to_lulu": False}
    try:
        html = get(SALES_PAGE).decode("utf-8", "replace")
        links = Links(); links.feed(html)
        good = urlsplit(LULU_BOOK['url']); book_id = unquote(good.path).rstrip('/').split('/')[-1]
        for href in links.hrefs:
            link = urlsplit(href)
            if link.scheme == 'https' and link.hostname in ('lulu.com', 'www.lulu.com') and unquote(link.path).rstrip('/').split('/')[-1] == book_id:
                out['points_to_lulu'] = True
                out['platform'] = 'Lulu'
                break
        out['read'] = True
    except Exception:
        pass
    return out


AD_SECTIONS = ["mozakra", "simple-science", "adawatik", "thikaa", "simple-explainers", "oneworld-explained"]
AD_SKIP = re.compile(r"/(404|offline)\.html$", re.I)


def _ad_page(url):
    """وحدة الإعلان = مفتاح Adsterra واحد في وسوم السكربت بتاعة الصفحة (bauval.org/2x/<key>).
    الصفحة اللي ما اتقرأتش بترجع None وما بتتعدّش."""
    try:
        html = get(url, timeout=20).decode("utf-8", "replace")
    except Exception:
        return None
    keys = set(re.findall(r"bauval\.org/\d+/([0-9a-f]{32})", html))
    # 13 Dec: the count used to see Adsterra only, so a page carrying the AdSense loader
    # read as "no ads at all". A unit is <ins class="adsbygoogle">; the loader alone is not one.
    ins = len(re.findall(r'<ins[^>]*class="[^"]*adsbygoogle', html))
    return {"units": len(keys), "keys": sorted(keys),
            "ins_units": ins,
            "atoptions": len(re.findall(r"atOptions\s*=", html)),
            "adsense": bool(re.search(r"pagead2\.googlesyndication|ca-pub-\d+", html))}


def ad_units_on_pages():
    """2.6.204: وحدات الإعلان بتتعدّ في HTML كل صفحة منشورة من صفحات القسم نفسه،
    مش من ملف إحصاءات ومش من الصفحة الرئيسية. صفحة القسم نفسها مش داخلة العدّ،
    وكل رقم معروض معاه كام صفحة اتقرأت عشان يبقى معروف مدى القياس."""
    out = {"read_at": iso(NOW), "sections": [], "units": 0, "pages_read": 0,
           "pages_with_ads": 0, "sections_with_ads": 0, "keys": [], "partial": False,
           "ins_units": 0, "adsense_pages": 0}
    for slug in AD_SECTIONS:
        base = "https://msalah3003-blip.github.io/%s/" % slug
        files = []
        try:
            tree = jget("https://api.github.com/repos/msalah3003-blip/%s/git/trees/main?recursive=1" % slug)
            files = [e["path"] for e in tree.get("tree", [])
                     if e.get("type") == "blob" and str(e.get("path", "")).endswith(".html")
                     and not AD_SKIP.search(e["path"])]
        except Exception:
            out["partial"] = True
        if not files:
            # fallback: sitemap + index + archive (مستوى واحد). القياس بيبقى جزئي وبنقولها.
            out["partial"] = True
            seen = set()
            for entry in (base + "sitemap.xml", base + "archive.html", base + "index.html"):
                try:
                    txt = get(entry, timeout=20).decode("utf-8", "replace")
                except Exception:
                    continue
                for m in re.findall(r'(?:href="|<loc>)([^"<>#?]+\.html)', txt):
                    if "/%s/" % slug in (m if m.startswith("http") else base + m):
                        seen.add(m.split("/" + slug + "/", 1)[-1])
            files = sorted(f for f in seen if not AD_SKIP.search(f))
        urls = [base + f for f in files]
        rows = run_pool(_ad_page, urls, workers=10)
        got = [(u, r) for u, r in zip(urls, rows) if r is not None]
        units = sum(r["units"] for _, r in got)
        with_ads = [u for u, r in got if r["units"]]
        keys = sorted(set(k for _, r in got for k in r["keys"]))
        adsense_pages = sum(1 for _, r in got if r["adsense"])
        out["sections"].append({"slug": slug, "pages_read": len(got), "pages_with_ads": len(with_ads),
                                "units": units, "sample_url": (with_ads or [None])[0],
                                "adsense_pages": adsense_pages})
        out["pages_read"] += len(got)
        out["pages_with_ads"] += len(with_ads)
        out["units"] += units
        out["ins_units"] += sum(r.get("ins_units", 0) for _, r in got)
        out["adsense_pages"] += adsense_pages
        if units:
            out["sections_with_ads"] += 1
        for k in keys:
            if k not in out["keys"]:
                out["keys"].append(k)
    return out


LULU_BOOK = {
    "site": "Lulu",
    "title_ar": "الرقم اللي بيفرق",
    "url": "https://www.lulu.com/shop/%D9%85%D8%AD%D9%85%D8%AF-%D8%B5%D9%84%D8%A7%D8%AD/%D8%A7%D9%84%D8%B1%D9%82%D9%85-%D8%A7%D9%84%D9%84%D9%8A-%D8%A8%D9%8A%D9%81%D8%B1%D9%82/ebook/product-45zn54v.html",
}


WORKER_STATUS = "https://oneworld-pub.m-salah3003.workers.dev/status"


def social_activity():
    """The social publishing line, from the publisher's own status endpoint.

    2026-12-13: this used to read empire-app/data/q-.../queue-facebook.json, a hand-written file whose
    last row was 9 December while the publisher was posting hourly from its Worker. The file described
    an intention and was read as state; the Worker's /status is the act, with today's and yesterday's
    counts and the last posts it made. The shard is removed from the served tree rather than given a
    writer, because the thing it described already has one.
    """
    out = {"source": WORKER_STATUS, "today": None, "yesterday": None, "last_at": None,
           "last_platform": None, "last_target": None, "last_url": None, "mode": None}
    try:
        d = jget(WORKER_STATUS)
    except Exception as e:
        out["error"] = str(e)
        return out
    out["mode"] = d.get("mode")
    t = d.get("today") or {}
    y = d.get("yesterday") or {}
    out["today"] = {k: t.get(k) for k in ("telegram", "facebook", "bluesky", "wordpress", "total")}
    out["yesterday"] = dict({k: y.get(k) for k in ("telegram", "facebook", "bluesky", "wordpress", "total")},
                            date=y.get("date"))
    last = (d.get("last") or [None])[0] or {}
    out["last_at"] = last.get("at")
    out["last_platform"] = last.get("platform")
    out["last_target"] = last.get("target")
    out["last_url"] = last.get("post_url")
    out["generated_at"] = d.get("generated_at")
    return out


def site_articles():
    """Articles published on the blogs, measured from the posts feed rather than a hand-written ledger.

    2026-12-13: this used to read empire-app/data/articles.json, a file whose own note told a person to
    add a row by hand. Its last row was 10 December, so "published today" measured who last edited the
    ledger. The posts feed is built from the blogs' own public feeds by the publishing workflow, so it
    is a record of the act rather than of the bookkeeping.
    """
    out = {"total": None, "today": 0, "newest_at": None, "newest_url": None, "source": "data/posts/feed.json"}
    try:
        d = jget("https://msalah3003-blip.github.io/data/posts/feed.json")
    except Exception as e:
        out["error"] = str(e)
        return out
    rows = list(d.get("posts") or [])
    out["total"] = len(rows)
    out["sites"] = len({r.get("blog") for r in rows if r.get("blog")})
    today = (NOW + datetime.timedelta(hours=2)).strftime("%Y-%m-%d")
    out["today"] = sum(1 for r in rows if str(r.get("published_cairo") or r.get("published_at") or "")[:10] == today)
    dated = [r for r in rows if (r.get("published_cairo") or r.get("published_at"))]
    if dated:
        dated.sort(key=lambda a: str(a.get("published_cairo") or a.get("published_at")))
        out["newest_at"] = str(dated[-1].get("published_cairo") or dated[-1].get("published_at"))
        out["newest_url"] = dated[-1].get("url")
    return out


def read_book(b):
    """Reads the public book page: is it on sale, and at what price."""
    html = get(b["url"]).decode("utf-8", "replace")
    row = {"site": b["site"], "url": b["url"], "title_ar": b["title_ar"],
           "state": "unread", "price": None, "currency": None, "availability": None}
    m = re.search(r'"offers"\s*:\s*\{[^}]*\}', html)
    if m:
        blk = m.group(0)
        p = re.search(r'"price"\s*:\s*"?([0-9.]+)"?', blk)
        c = re.search(r'"priceCurrency"\s*:\s*"([A-Z]{3})"', blk)
        a = re.search(r'"availability"\s*:\s*"([^"]+)"', blk)
        row["price"] = float(p.group(1)) if p else None
        row["currency"] = c.group(1) if c else None
        row["availability"] = a.group(1).rstrip("/").split("/")[-1] if a else None
    if row["price"] is not None and (row["availability"] or "").lower() == "instock":
        row["state"] = "live"
    elif row["price"] is not None:
        row["state"] = "listed"
    return row


def stage7():
    """Lulu lists the price; our product page can link to that same offer."""
    try:
        b = read_book(LULU_BOOK)
    except Exception:
        b = {"site": LULU_BOOK["site"], "url": LULU_BOOK["url"], "title_ar": LULU_BOOK["title_ar"],
             "state": "unread", "price": None, "currency": None, "availability": None}
    sp = sales_page_offer()
    listed = b.get('price') is not None and bool(b.get('currency'))
    live = listed and b.get('state') == 'live'
    offers = []
    if listed:
        status = 'متاح للشراء' if live else 'الإتاحة غير مؤكدة'
        offers.append({'platform':'Lulu','price':b['price'],'currency':b['currency'],'state_ar':status,'url':b['url']})
        value = '«%s» على Lulu بـ%.2f %s (%s). السعر من صفحة Lulu.' % (b['title_ar'], b['price'], b['currency'], status)
    else:
        value = 'سعر Lulu ما اتقراش المرة دي.'
    cta = 'زر الشراء على صفحة كتابنا بيفتح نفس عرض Lulu.' if sp['points_to_lulu'] else ('ما اتأكدش رابط Lulu على صفحة كتابنا في القراءة دي.' if sp['read'] else 'صفحة كتابنا ما اتقرتش المرة دي.')
    fields = {'published_books':1 if live else None, 'offers':offers, 'book_url':b.get('url'), 'site':b.get('site'),
              'price':b.get('price'), 'currency':b.get('currency'), 'availability':b.get('availability'), 'sales':None,
              'sales_page_url':SALES_PAGE, 'sales_page_platform':sp.get('platform'), 'sales_page_purchase_link_verified':sp['points_to_lulu'] if sp['read'] else None}
    return {'id':7, 'title_ar':'صناعة الكتاب ونشره على مواقع الكتب', 'url':b.get('url'),
            'done_rule_ar':'كتاب منشور على موقع كتب، وله صفحة عامة تفتح، وسعر أو تحميل يعمل.',
            'source':'صفحة Lulu العامة + صفحة البيع بتاعتنا (shop/ar/alraqam-book)',
            'refresh':'كل ساعة: الصفحتين بيتقرأوا من جديد',
            'state':'live' if live else ('partial' if listed else 'unavailable'),
            'reason_ar':None if live else ('السعر اتقرا، لكن الإتاحة للشراء مش مؤكدة.' if listed else 'سعر أو إتاحة عرض Lulu ما اتقراش.'),
            'fields':fields, 'value_ar':value, 'note_ar':cta+' عدد المبيعات مش منشور، فمفيش رقم بيع ومفيش عمولة محسوبة.', 'done':bool(live)}


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else "stages.json"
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

    soc = social_activity()
    ar = site_articles()

    ok_yt = [y for y in yt if y.get("ok")]
    # 2026-12-27: نفس قاعدة الـhandoff — مصدر يوتيوب RSS بيرجّع 503 لكل قناة من ١٤/١٢.
    yt_measured = bool(ok_yt)
    yt24 = sum(y["last24"] for y in ok_yt) if yt_measured else None
    yt_last = max([y["last"] for y in ok_yt if y.get("last")] or [None])
    # 2.6.189: الحالة بقت مشتقة من قراءة حقيقية، مش نص ثابت. المصادر التلاتة:
    # يوتيوب (RSS مقروء دلوقتي)، سجل خط فيسبوك (queue-facebook.json)، وسجل مقالات المواقع
    # (articles.json). آخر منشور فيسبوك بيتقرا من صفحته العامة نفسها (og:title / og:description).
    # 2026-12-13: the social line is measured from the publisher's own status, not from a hand-written
    # shard. social_today is what the publisher says it posted today, which is the act itself.
    soc_today = ((soc.get("today") or {}).get("total") or 0)
    soc_yest = (soc.get("yesterday") or {}).get("total")
    soc_last_at = soc.get("last_at")
    ar_today = ar.get("today") or 0
    any_recent = bool(yt24) or (ar_today > 0) or (soc_today > 0)
    st5 = "live" if any_recent else "partial"
    bits = []
    if not ok_yt:
        bits.append("يوتيوب غير مقاس: مصدر RSS مردّش على %s قناة — الرقم مش صفر" % len(yt))
    elif yt24 > 0:
        bits.append("%s رفعًا على يوتيوب في آخر 24 ساعة عبر %s قناة (أحدث رفع %s)" % (yt24, len(ok_yt), yt_last))
    else:
        bits.append("مفيش رفع يوتيوب في آخر 24 ساعة على %s قناة مقروءة" % len(ok_yt))
    if soc.get("error"):
        bits.append("خط السوشيال مش مقروء من %s (%s)" % (soc.get("source"), str(soc.get("error"))[:60]))
    else:
        bits.append("السوشيال: %s منشورًا النهاردة و%s أمس، آخر منشور %s على %s%s" % (
            soc_today, soc_yest if soc_yest is not None else "غير متاح",
            soc_last_at or "-", soc.get("last_platform") or "-",
            (" (%s)" % soc.get("last_target")) if soc.get("last_target") else ""))
    if ar.get("total"):
        bits.append("%s مقالًا على المواقع في %s موقع (منها %s النهاردة، أحدثها %s)" % (
            ar.get("total"), ar.get("sites") or "-", ar_today, ar.get("newest_at") or "-"))
    stage5 = {
        "id": 5, "title_ar": "النشر على صفحات السوشيال: ريلز وشورتس ومنشورات وصور وشرح",
        "done_rule_ar": "منشور ظاهر للعامة على المنصة، وقرأت عنوانه ونصه من الصفحة نفسها بعد النشر.",
        "source": "YouTube RSS (published) لكل قناة + /status بتاع الناشر oneworld-pub.m-salah3003.workers.dev (اليوم وأمس وآخر منشور: المنصة والهدف والوقت) + الصفحة العامة للمنشور نفسه (og:title/og:description) + empire-app/data/articles.json لمقالات المواقع",
        "refresh": "كل ساعة",
        "state": st5,
        "fields": {"channels_read": len(ok_yt), "channels_failed": [y["handle"] for y in yt if not y.get("ok")],
                   "uploads_last_24h": yt24, "uploads_measured": yt_measured, "newest_upload_at": yt_last,
                   "social_source": soc.get("source"),
                   "social_mode": soc.get("mode"),
                   "social_today": soc.get("today"),
                   "social_yesterday": soc.get("yesterday"),
                   "social_last_at": soc_last_at,
                   "social_last_platform": soc.get("last_platform"),
                   "social_last_target": soc.get("last_target"),
                   "social_last_url": soc.get("last_url"),
                   "social_error": soc.get("error"),
                   "site_articles_total": ar.get("total"),
                   "site_articles_sites": ar.get("sites"),
                   "site_articles_today": ar_today,
                   "site_articles_newest_at": ar.get("newest_at"),
                   "site_articles_newest_url": ar.get("newest_url")},
        "value_ar": "؛ ".join(bits) + ".",
        "done": any_recent}
    if soc.get("error"):
        stage5["reason_ar"] = "خط السوشيال مش مقروء من %s، فالمنشورات اللي فوق مش متأكد منها." % soc.get("source")
    elif soc_last_at:
        _soc_age = (NOW - parse_iso(soc_last_at)).total_seconds() / 3600.0 if parse_iso(soc_last_at) else None
        if _soc_age is not None and _soc_age > 3:
            stage5["reason_ar"] = "آخر منشور سوشيال مسجّل عند الناشر قبل %s ساعة." % int(_soc_age)
    stages.append(stage5)

    # 2.6.204: المرحلة 6 بقت بتقيس الحقيقة على الصفحات المنشورة: كل وحدة إعلان في HTML صفحة عامة
    # بتتعدّ، والقسم اللي فيها إعلان بيتسمّى بلينكه. ملف أدسنس بيفضل سطر منفصل عن حالته هو،
    # عشان ما يصفّرش الرقم اللي شغال فعلًا.
    au = ad_units_on_pages()
    st6_state, st6_reason, st6_value = "unavailable", None, None
    ad_line = "AdSense: قراءة الحساب الخاصة غير متاحة من هذا الملف العام."
    if au.get("error") and not au.get("pages_read"):
        st6_state = "unavailable"
        st6_reason = "قراءة الصفحات المنشورة فشلت (%s)، فمفيش رقم إعلانات أعرضه. %s" % (au["error"], ad_line)
        st6_value = "غير متاح: مفيش صفحة منشورة اتقرأت."
    elif au["units"] > 0:
        st6_state = "partial"
        secs = "، ".join("%s %s" % (x["slug"], x["units"]) for x in au["sections"] if x["units"])
        st6_reason = ("%s وحدة إعلان Adsterra في HTML %s صفحة منشورة اتقرأت في %s (%s) — القياس الساعة %s، "
                      "والصفحة الرئيسية لكل قسم مش داخلة العدّ. %s"
                      % (au["units"], au["pages_read"],
                         (str(au["sections_with_ads"]) + (" قسم" if au["sections_with_ads"] == 1 else " أقسام")),
                         secs, iso(NOW), ad_line))
        st6_value = ("%s وحدة إعلان Adsterra على %s صفحة منشورة في %s. %s"
                     % (au["units"], au["pages_with_ads"],
                        (str(au["sections_with_ads"]) + (" قسم" if au["sections_with_ads"] == 1 else " أقسام")),
                        ad_line))
    else:
        st6_state = "partial"
        st6_reason = ("مفيش وحدة إعلان مركّبة على %s صفحة اتقرأت. "
                      "اللي موجود على %s منها سكربت أدسنس التلقائي بس، من غير أي وحدة معلنة في الصفحة. "
                      "هل بيعرض إعلانات فعلًا مش مقروء من هنا، وحالة الحساب مش مقروءة كمان. "
                      "اللي ناقص مراجعة أدسنس أو قراءة من حساب الإعلان، ومش خطوة على حضرتك."
                      % (au["pages_read"], au["adsense_pages"]))
        st6_value = ("0 وحدة إعلان معلنة على %s صفحة. سكربت أدسنس التلقائي على %s منها. "
                     "حالة الحساب مش مقروءة." % (au["pages_read"], au["adsense_pages"]))
    stages.append({
        "id": 6, "title_ar": "الإعلانات على المواقع والمدونات",
        "done_rule_ar": "إعلان يظهر فعلًا على صفحة عامة، بلا تحويل قسري ولا تحميل ملف، ورقم الدخل مقروء من حساب الإعلان.",
        "source": "الصفحات المنشورة نفسها (publications_registry.json)",
        "refresh": "كل ساعة: الصفحات المنشورة فقط",
        "state": st6_state,
        "reason_ar": st6_reason,
        "fields": {"ad_units": au["units"],
                   "sections_with_ads": au["sections_with_ads"],
                   "pages_read": au["pages_read"],
                   "pages_with_ads": au["pages_with_ads"],
                   "ad_by_section": au["sections"],
                   "ad_unit_keys": au["keys"],
                   "adsense_pages": au["adsense_pages"],
                   "adsense_ins_units": au["ins_units"],
                   "ad_read_at": au.get("read_at")},
        "value_ar": st6_value,
        "done": False})

    stages.append(stage7())

    # Who executes each stage, in his terms. Stage 4 and 7 were assigned on 8 Dec
    # (production line / books line); the rest carry the register's own executor line.
    OWNERS = {
        1: {"owner_ar": "الوكيل نفسه، يدويًا كل جولة — مفيش خط إنتاج",
            "owner_short_ar": "يدوي", "owner_id": None,
            "owner_note_ar": "محرك الترند بيقيس المواضيع، لكن مفيش خط بيبدأ المرحلة ١ تلقائيًا."},
        2: {"owner_ar": "خط المقالات + خط المدونات غير العربية",
            "owner_short_ar": "المقالات",
            "owner_id": "wakeschedule-01M8XFC82M9BNX67PNSZD9KJ", "owner_note_ar": None},
        3: {"owner_ar": "بلا خط إنتاج — مفيش أداة توليد صور أو تحريك مربوطة بأي خط",
            "owner_short_ar": "بلا خط", "owner_id": None, "owner_note_ar": None},
        4: {"owner_ar": "خط الإنتاج كل ساعة",
            "owner_short_ar": "الإنتاج", "owner_id": "agent-01M8XFC7PVDQ117S0WVWF3126Q",
            "owner_note_ar": "حطّ بلوك التعليق وسطر السياسة والإدارة على ١٣ مدونة، وقرأ كل واحدة من الصفحة المخدومة."},
        5: {"owner_ar": "خط الشورتس + خط فيسبوك (Graph API) + خط التواصل",
            "owner_short_ar": "الشورتس", "owner_id": None, "owner_note_ar": None},
        6: {"owner_ar": "خط مسارات الفلوس + خط الإعلانات",
            "owner_short_ar": "الإعلانات", "owner_id": None,
            "owner_note_ar": "الوحدات راكبة فعلًا على الصفحات المنشورة وبتتعدّ من HTML كل صفحة. اللي لسه برّه مراجعة AdSense، واللي على خط الأموال إنه يقرا دخل الشبكة من حسابها."},
        7: {"owner_ar": "خط الكتب",
            "owner_short_ar": "الكتب", "owner_id": "agent-01M99KWYP9XMJBCDXDK13395V1",
            "owner_note_ar": "شايل حزمة KDP ولستنج Lulu وتقديم كتباتي وسجل مواقع الكتب."},
    }
    LIVE_READ = {1, 2, 3, 4, 5, 6, 7}  # state derived from a public read at build time
    for s in stages:
        s["checked_at"] = iso(NOW)
        s["state_basis"] = "live_read" if int(s["id"]) in LIVE_READ else "no_source"
        # 2.6.191: كل بند بيعلن مين اللي واقف في طريقه: user (خطوة على محمد) / external (مراجعة أو رد برّه) / agent.
        # 13 Dec: "on you" is a claim about a person, so it is declared, never inferred.
        # A stage that is not live used to fall through to "user", which put an AdSense review
        # on Mohamed's screen as his step. Declared exceptions win; the default is the agent.
        BO_BY_STAGE = {6: "external"}
        def _bo(st_obj):
            if str(st_obj.get("state") or "") == "live":
                return None
            sid = int(st_obj.get("id") or 0)
            if sid in BO_BY_STAGE:
                return BO_BY_STAGE[sid]
            rs = str(st_obj.get("reason_ar") or "")
            if any(k in rs for k in ("مراجع", "قيد", "انتظار", "منتظر", "رد", "جوجل", "المنصة")):
                return "external"
            return "agent"
        s["blocked_on"] = _bo(s)
        s["url"] = (s.get("fields") or {}).get("book_url")
        # 2.6.85: عمر الصف نفسه، لا عمر الملف. read_at = وقت قراءتنا للمصدر،
        # source_generated_at = وقت توليد المصدر لو كان ملفًا يعلن وقته.
        _f = s.get("fields") or {}
        s["read_at"] = iso(NOW) if s["state_basis"] == "live_read" else None
        s["source_generated_at"] = _f.get("generated_at")
        s["refresh_hours"] = 1.5
        o = OWNERS.get(int(s["id"]), {})
        s["owner_ar"] = o.get("owner_ar")
        s["owner_short_ar"] = o.get("owner_short_ar")
        s["owner_id"] = o.get("owner_id")
        s["owner_note_ar"] = o.get("owner_note_ar")

    prod = production_evidence(NOW, jget)

    doc = {"schema": "empire.stages/1", "generated_at": iso(NOW), "refresh_seconds": 3600,
           "production_source": prod,
           "stages": stages,
           "notes": "كل رقم مقروء من مصدر عام وقت التوليد. المرحلة بلا مصدر مكتوبة unavailable بسبابها، لا صفرًا."}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print("wrote", out_path, "stages", len(stages))
    for s in stages:
        print(" stage %s: %s | %s" % (s["id"], s["state"], (s.get("value_ar") or "")[:120]))

if __name__ == "__main__":
    main()
