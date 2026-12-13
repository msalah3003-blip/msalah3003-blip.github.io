#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gapscan.py — the gap engine, smallest honest version.

What it does, once per run:
  1. Reads the real state of the project from public sources only: the served
     site (robots, sitemaps, every listed page) and the data files this repo
     publishes (channel-stats, evolution, evolution-systems, system-next-steps).
  2. Compares that state with what Mohamed asked for, which lives in
     empire-app/gapengine/asks.json: every ask carries either a machine check or
     an explicit "no instrument" and why.
  3. Writes empire-app/data/gaps.json: a ranked list of gaps, each with the
     reason it is a gap (with the numbers) and one next action.
  4. Appends the run to empire-app/data/gap-runs.json and computes the act gate:
     the gate opens only when the same top-10 list has come out identical three
     runs in a row.

It never acts on a gap. It only measures, ranks and records.

Run:  python3 empire-app/gapengine/gapscan.py [--write]
      --write  write gaps.json and gap-runs.json (default: print the ranking)
"""

import json
import os
import pathlib
import random
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

BASE = "https://msalah3003-blip.github.io"
UA = "gapscan/1 (+https://msalah3003-blip.github.io)"
CAIRO = timezone(timedelta(hours=2))

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from schedule_state import evaluate, schedule_state  # noqa: E402
from production_velocity import production_velocity  # noqa: E402
ROOT = HERE.parents[1]
DATA = ROOT / "empire-app" / "data"

# Documented ceilings that cap what the estate can publish, read from the
# providers' own pages on 2026-12-12. They are not gaps; they are the walls any
# volume plan has to fit inside.
CONSTRAINTS = [
    {"what": "رفع فيديو على يوتيوب", "limit": "100 فيديو في اليوم لكل مشروع API",
     "source": "https://developers.google.com/youtube/v3/determine_quota_cost"},
    {"what": "بحث يوتيوب (search.list)", "limit": "100 في اليوم",
     "source": "https://developers.google.com/youtube/v3/determine_quota_cost"},
    {"what": "قراءات يوتيوب (باقي النداءات)", "limit": "10,000 وحدة في اليوم مشتركة بين كل الكتاب",
     "source": "https://developers.google.com/youtube/v3/getting-started"},
    {"what": "نشر جيت هاب بيدجز", "limit": "10 builds في الساعة، ومش منطبق لأننا بننشر بـActions workflow",
     "source": "https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits"},
]

TOP_N = 10          # the list the act gate compares
GATE_RUNS = 3       # identical runs in a row before acting is allowed
GATE_SPAN_H = 24    # ...and they must straddle a full day, not a working morning

# severity weights, one per check class
W = {
    "site.url_not_200": 100,
    "site.sitemap_not_200": 95,
    "site.duplicate_url": 90,
    "site.sitemap_not_in_robots": 85,
    "site.page_no_title": 55,
    "site.page_no_description": 40,
    "yt.channel_empty": 80,
    "yt.channel_abandoned": 75,
    "yt.channel_no_subscribers": 60,
    "yt.views_per_video_low": 65,
    "data.stale": 70,
    "data.missing": 75,
    "data.input_missing": 78,   # an input the engine cannot read reads as an empty project
    "ask.no_instrument": 70,
    "sync.video_without_page": 78,
    "data.trend_stale": 72,
    "data.production_floor": 74,
    "money.zero_revenue": 88,
    "counter.coverage": 76,   # a page that opens and is not counted reads as no traffic
}


def now_cairo():
    return datetime.now(timezone.utc).astimezone(CAIRO)


def iso(dt):
    return dt.astimezone(CAIRO).strftime("%Y-%m-%dT%H:%M:%S+02:00")


def parse_ts(value):
    if not value:
        return None
    s = str(value).strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=CAIRO)
    return dt.astimezone(timezone.utc)


def get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.getcode(), resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, b""
    except Exception:
        return 0, b""


def get_text(url, timeout=30):
    code, body = get(url, timeout)
    return code, body.decode("utf-8", "replace")


def read_json(path):
    try:
        return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except Exception:
        return None


def served_json(name):
    """Data file: read the tree on disk first, the published URL only as a fallback.

    Until 2026-12-13 every reading here came from https://msalah3003-blip.github.io/... That stopped
    being true the moment the published tree stopped carrying empire-app: the first scan after that
    read 404 for its own inputs and would have reported an empty project. The file in the checkout is
    the same file that gets committed, so reading it is not a downgrade, it is the earlier truth: what
    will be built, rather than what happened to be served.
    """
    # The app's feed lives with the app, not with the engine: from 2026-12-13 the hourly public feed
    # under empire-app/data came off the public tree, and the app line writes this one daily instead.
    candidates = [DATA / name, ROOT / "android" / "app" / "src" / "main" / "assets" / "feeds" / name]
    for local in candidates:
        try:
            return json.loads(local.read_text(encoding="utf-8")), "tree:" + str(local.relative_to(ROOT))
        except Exception:
            continue
    code, text = get_text("%s/empire-app/data/%s" % (BASE, name))
    if code == 200:
        try:
            return json.loads(text), "served"
        except ValueError:
            pass
    return None, "missing"


def sitemap_state():
    """Every sitemap in robots.txt, every URL in them, every URL fetched."""
    code, robots = get_text(BASE + "/robots.txt")
    maps = []
    if code == 200:
        maps = sorted({m.strip() for m in re.findall(r"(?im)^\s*Sitemap:\s*(\S+)", robots)})
    state = {
        "robots_status": code,
        "robots_lines": len(robots.splitlines()) if code == 200 else 0,
        "maps_declared": len(maps),
        "maps_ok": 0,
        "maps_bad": [],
        "urls_total": 0,
        "urls_unique": 0,
        "duplicates": [],
        "urls_bad": [],
        "pages_no_title": [],
        "pages_no_description": [],
        "pages_checked": 0,
    }
    if not maps:
        return state

    per_map = {}

    def one_map(url):
        c, text = get_text(url)
        locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", text)
        stamps = re.findall(r"<lastmod>\s*([^<\s]+)\s*</lastmod>", text)
        newest = max(stamps) if stamps else None
        return url, c, locs, newest

    with ThreadPoolExecutor(max_workers=12) as pool:
        for url, c, locs, newest in pool.map(one_map, maps):
            per_map[url] = locs
            state.setdefault("sitemap_last", {})[url] = newest
            if c == 200:
                state["maps_ok"] += 1
            else:
                state["maps_bad"].append({"url": url, "status": c})

    seen = {}
    for url, locs in per_map.items():
        for loc in locs:
            seen.setdefault(loc, []).append(url)
    state["urls_total"] = sum(len(v) for v in per_map.values())
    state["urls_unique"] = len(seen)
    dup_urls = {k: sorted(v) for k, v in seen.items() if len(v) > 1}
    state["duplicates"] = sorted(dup_urls)[:20]
    state["duplicates_detail"] = [{"url": u, "maps": dup_urls[u]} for u in sorted(dup_urls)[:20]]
    state["duplicates_count"] = len(dup_urls)
    state["root_map_urls"] = len(per_map.get(BASE.rstrip("/") + "/sitemap.xml", [])) or None
    state["one_declaration_per_page"] = (len(dup_urls) == 0)

    urls = sorted(seen)
    title_re = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)
    desc_a = re.compile(r'<meta[^>]+name=["\']description["\'][^>]*content=["\'](.*?)["\']', re.S | re.I)
    desc_b = re.compile(r'<meta[^>]+content=["\'](.*?)["\'][^>]*name=["\']description["\']', re.S | re.I)

    def one_page(url):
        c, html = get_text(url, timeout=25)
        if c != 200:
            return url, c, None, None, False
        t = title_re.search(html)
        title = t.group(1).strip() if t else ""
        d = desc_a.search(html) or desc_b.search(html)
        desc = d.group(1).strip() if d else ""
        # Does this page load the file that carries the page counter? Costs
        # nothing extra here: the crawl already has the HTML in hand.
        return url, c, title, desc, ("i18n.js" in html)

    wired_pages = 0
    wired_urls = []
    checked_urls = []
    with ThreadPoolExecutor(max_workers=24) as pool:
        for url, c, title, desc, wired in pool.map(one_page, urls):
            state["pages_checked"] += 1
            if c != 200:
                state["urls_bad"].append({"url": url, "status": c})
                continue
            checked_urls.append(url)
            if wired:
                wired_pages += 1
                wired_urls.append(url)
            if not title:
                state["pages_no_title"].append(url)
            if not desc:
                state["pages_no_description"].append(url)
    channel_sites = ("water-atlas", "deep-depths", "why-we-forget", "cairo-on-line", "simple-science",
                     "arabic-animal-world", "architecture-engineer", "history-civilizations", "future-world",
                     "mystery-puzzles", "little-hearts-world", "star-stories", "english-bel-arabiyy",
                     "sharh-bebasata", "simple-explainers", "oneworld-explained", "mozakra", "adawatik", "thikaa")
    state["map_pages"] = {url: len(locs) for url, locs in per_map.items()}
    state["video_pages"] = len([u for u in urls
                                if re.search(r"/[A-Za-z0-9_-]{11}\.html$", u)
                                and any(("/%s/" % cs) in u for cs in channel_sites)])
    state["counter_wired_urls"] = wired_urls
    state["counter_checked_urls"] = checked_urls
    state["counter_pages"] = {
        "checked": state["pages_checked"] - len(state["urls_bad"]),
        "wired": wired_pages,
        "pct": round(100.0 * wired_pages / max(1, state["pages_checked"] - len(state["urls_bad"])), 1),
        "what_ar": "نسبة الصفحات اللي بتحمّل i18n.js، وهو الملف الوحيد اللي فيه العدّاد. الصفحة اللي مش بتحمّله بتتفتح ومش بتتعدّ.",
    }
    state["urls_bad"] = state["urls_bad"][:30]
    state["pages_no_title"] = state["pages_no_title"][:30]
    state["pages_no_description"] = state["pages_no_description"][:30]
    return state


def repo_sitemaps_vs_robots(site):
    """A sitemap file in the repo that robots.txt does not declare is a gap."""
    declared = set()
    code, robots = get_text(BASE + "/robots.txt")
    if code == 200:
        declared = {m.strip() for m in re.findall(r"(?im)^\s*Sitemap:\s*(\S+)", robots)}
    missing = []
    for path in sorted(ROOT.glob("*/sitemap.xml")):
        rel = path.parent.name
        url = "%s/%s/sitemap.xml" % (BASE, rel)
        if url not in declared:
            missing.append(url)
    return missing


# ------------------------------------------------------------------- gaps

def ar_count(n, one, few, many):
    if n == 1:
        return "1 " + one
    if 2 <= n <= 10:
        return "%d %s" % (n, few)
    return "%d %s" % (n, many)


def gap(cls, title, why, action, evidence=None, ask_ids=None):
    return {
        "id": "%s:%s" % (cls, (evidence or {}).get("key", "")),
        "class": cls,
        "severity": W.get(cls, 50),
        "title_ar": title,
        "why_ar": why,
        "next_action_ar": action,
        "ask_ids": ask_ids or [],
        "evidence": evidence or {},
    }


COUNTER_STATE = None


def counter_regressions(site):
    """Pages that carried the counter last run and do not carry it now.

    A page that never had it is missing coverage. A page that had it and lost it
    is a rebuild that dropped the line, which is a fault. One number for both
    hides the fault, so this keeps the two apart.
    """
    prev = read_json(DATA / "counter-state.json") or {}
    before = set(prev.get("wired") or [])
    now = set((site or {}).get("counter_wired_urls") or [])
    # A page that did not answer 200 this run was not measured, so it cannot be called regressed: on
    # 13 Dec a 503 during the crawl flagged a healthy page as having lost its counter.
    answered = set((site or {}).get("counter_checked_urls") or [])
    if not before:
        return {"regressed": [], "regressed_count": 0, "previous_run_at": prev.get("generated_at"),
                "why_ar": "أول قياس، فمفيش قياس قديم يتقارن بيه."}
    lost = sorted((before - now) & answered)
    return {"regressed": lost[:20], "regressed_count": len(lost),
            "previous_run_at": prev.get("generated_at"),
            "why_ar": "صفحات كان فيها العدّاد ومساحته. دي مش نقص تغطية، دي بناء مسح السطر."}


def youtube_last_known(cs):
    """The newest reading on record, when the feed itself cannot be read.

    A missing feed must not read as zero videos and zero views, and it must not read as today's number
    either. This says what the last measured value was and when it was measured.
    """
    if cs:
        return {"known": False, "why_ar": "الفيد مقروء، فمفيش داعي لقيمة قديمة."}
    hist = read_json(DATA / "channel-stats-history.json") or {}
    readings = hist.get("readings") or []
    if not readings:
        return {"known": False, "why_ar": "مفيش قراءة سابقة في السجل."}
    last = readings[-1]
    chans = last.get("channels") or []
    age_h = None
    dt = parse_ts(last.get("at"))
    if dt:
        age_h = round((datetime.now(timezone.utc) - dt).total_seconds() / 3600.0, 1)
    return {"known": True, "at": last.get("at"), "age_hours": age_h,
            "stale_note_ar": ("الرقم ده قديم بـ%.1f ساعة؛ مش رقم اللحظة." % age_h) if age_h is not None else None,
            "videos": last.get("videos") if last.get("videos") is not None
            else sum(int(c.get("videos") or 0) for c in chans),
            "views": last.get("views") if last.get("views") is not None
            else sum(int(c.get("views") or 0) for c in chans),
            "channels_count": len(chans),
            "why_ar": "الفيد مش مقروء؛ ده آخر رقم مقاس بتاريخه، مش رقم النهاردة."}


def standing_orders():
    """The rules that govern the work, read from the file that holds them.

    Published with every scan so a reader sees them without asking, and so a rule
    that disappears from the file disappears here too instead of living in memory.
    """
    path = DATA / "standing-orders.md"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return {"count": None, "path": "empire-app/data/standing-orders.md",
                "why_ar": "ملف الأوامر الدائمة مش موجود، فمفيش قاعدة مقروءة."}
    heads = [ln.strip("# ").strip() for ln in text.splitlines() if ln.startswith("## ")]
    scope = None
    if "```json" in text:
        try:
            raw = text.split("```json", 1)[1].split("```", 1)[0]
            scope = json.loads(raw)
        except ValueError:
            scope = None
    return {"count": len(heads), "titles_ar": heads, "publishing_scope": scope,
            "path": "empire-app/data/standing-orders.md",
            "what_ar": "القواعد اللي بتحكم الشغل، بنصها ومصدرها، في الملف ده. أي دورة بتقراها من الملف مش من الذاكرة."}


def fix_ledger():
    """What got fixed, with the commit and the served proof, next to what is missing.

    A list that only counts what is missing reads as a system standing still while
    it works. This is the other half of the number.
    """
    data = read_json(DATA / "fix-ledger.json") or {}
    entries = data.get("entries") or []
    now = datetime.now(timezone.utc)
    def within(days, e):
        dt = parse_ts(e.get("fixed_at"))
        return bool(dt) and (now - dt).total_seconds() <= days * 86400
    return {"total": len(entries),
            "count_24h": sum(1 for e in entries if within(1, e)),
            "count_7d": sum(1 for e in entries if within(7, e)),
            "items": [{"gap": e.get("gap"), "gap_ids": e.get("gap_ids") or [],
                       "fixed_at": e.get("fixed_at"),
                       "commits": e.get("commits"), "proof": e.get("proof")} for e in entries[-10:]],
            "rule_ar": data.get("rule_ar")}


def counter_coverage(site):
    """The counter's real reach, taken from the crawl that already ran.

    A page counts itself only if it loads /i18n.js. A 24-page hand sample said 19
    of 24; the whole site said a third, so this reads every page instead of a
    sample.
    """
    cp = (site or {}).get("counter_pages") or {}
    return {"sampled": cp.get("checked"), "wired": cp.get("wired"), "pct": cp.get("pct"),
            "whole_site": True,
            "what_ar": cp.get("what_ar") or "الرقم مش مقاس."}


def site_gaps(site):
    out = []
    for bad in site["urls_bad"]:
        out.append(gap("site.url_not_200",
                       "صفحة في الخريطة مش بترجع 200",
                       "%s بترجع %s" % (bad["url"], bad["status"]),
                       "أصلح الصفحة دي أو شيلها من الخريطة اللي بتعلنها",
                       {"key": bad["url"], "status": bad["status"]}))
    for bad in site["maps_bad"]:
        out.append(gap("site.sitemap_not_200",
                       "خريطة معلنة في robots مش شغالة",
                       "%s بترجع %s" % (bad["url"], bad["status"]),
                       "أصلح الخريطة أو شيل سطرها من robots.txt",
                       {"key": bad["url"], "status": bad["status"]}))
    for dup in site["duplicates"]:
        out.append(gap("site.duplicate_url",
                       "رابط مكرر بين خريطتين",
                       "%s متكرر في أكتر من خريطة" % dup,
                       "خليه في خريطة واحدة بس",
                       {"key": dup}))
    if site["pages_no_title"]:
        out.append(gap("site.page_no_title",
                       "صفحات من غير عنوان",
                       "%s من %d مفيهاش <title>" % (ar_count(len(site["pages_no_title"]), "صفحة", "صفحات", "صفحة"), site["pages_checked"]),
                       "اكتب عنوان لكل صفحة من دول",
                       {"key": "batch", "count": len(site["pages_no_title"]),
                        "sample": site["pages_no_title"][:5]}))
    if site["pages_no_description"]:
        out.append(gap("site.page_no_description",
                       "صفحات من غير وصف",
                       "%s من %d مفيهاش meta description" % (ar_count(len(site["pages_no_description"]), "صفحة", "صفحات", "صفحة"), site["pages_checked"]),
                       "اكتب وصف قصير لكل صفحة",
                       {"key": "batch", "count": len(site["pages_no_description"]),
                        "sample": site["pages_no_description"][:5]}))
    return out


def yt_gaps(cs):
    out = []
    channels = (cs or {}).get("channels") or []
    for ch in channels:
        name = ch.get("name") or ch.get("handle") or ch.get("id")
        videos = int(ch.get("videos") or 0)
        views = int(ch.get("views") or 0)
        subs = int(ch.get("subscribers") or 0)
        if videos == 0:
            out.append(gap("yt.channel_empty",
                           "قناة موجودة وصفر فيديو",
                           "%s: 0 فيديو، 0 مشاهدة" % name,
                           "انشر أول فيديو على القناة دي أو اقفلها بدل ما تفضل فاضية",
                           {"key": ch.get("id", name), "name": name}))
            continue
        if videos == 1 and views <= 10:
            out.append(gap("yt.channel_abandoned",
                           "قناة اتفتحت واتوقفت عند فيديو واحد",
                           "%s: فيديو واحد، %d مشاهدة، %d مشترك" % (name, views, subs),
                           "كمّل على القناة دي بفيديوين تلاتة أو ادمجها في القناة الأم",
                           {"key": ch.get("id", name), "name": name, "videos": videos, "views": views}))
        if videos >= 5 and views / videos < 40:
            out.append(gap("yt.views_per_video_low",
                           "قناة بتنشر ومش بتوصل",
                           "%s: %d فيديو و%d مشاهدة (%.0f مشاهدة للفيديو)" % (name, videos, views, views / videos),
                           "وقف النشر عليها وافحص أول فيديو: صورة، أول ثانية، عنوان",
                           {"key": ch.get("id", name), "name": name, "videos": videos,
                            "views": views, "per_video": round(views / videos, 1)}))
        if videos >= 10 and subs == 0:
            out.append(gap("yt.channel_no_subscribers",
                           "قناة بفيوهات كتير وصفر مشترك",
                           "%s: %d فيديو و0 مشترك" % (name, videos),
                           "حط دعوة اشتراك واحدة في كل فيديو وفي الوصف",
                           {"key": ch.get("id", name), "name": name, "videos": videos}))
    return out


DORMANT_DAYS = 3


def channel_activity(cs):
    out = []
    chans = (cs or {}).get("channels") or []

    def one(ch):
        cid = ch.get("id") or ""
        if not cid.startswith("UC"):
            return None
        url = "https://www.youtube.com/feeds/videos.xml?channel_id=" + cid
        code, text = get_text(url, timeout=20)
        if code != 200:
            return {"name": ch.get("name"), "id": cid, "last": None, "videos": int(ch.get("videos") or 0),
                    "views": int(ch.get("views") or 0), "subs": int(ch.get("subscribers") or 0)}
        stamps = re.findall(r"<published>([^<]+)</published>", text)
        newest = max(stamps)[:10] if stamps else None
        return {"name": ch.get("name"), "id": cid, "last": newest,
                "videos": int(ch.get("videos") or 0), "views": int(ch.get("views") or 0),
                "subs": int(ch.get("subscribers") or 0)}

    with ThreadPoolExecutor(max_workers=8) as pool:
        for row in pool.map(one, chans):
            if row:
                out.append(row)
    return out


def blog_activity():
    """Newest post per Blogger blog, from the public feed."""
    cfg = read_json(HERE / "blogs.json") or {}
    slugs = cfg.get("blogs") or []

    def one(slug):
        url = "https://%s.blogspot.com/feeds/posts/default?alt=json&max-results=1" % slug
        code, text = get_text(url, timeout=20)
        if code != 200:
            return {"name": slug, "last": None}
        m = re.search(r'"published":\s*\{"\$t":\s*"([^"]+)"', text)
        return {"name": slug, "last": m.group(1)[:10] if m else None}

    out = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for row in pool.map(one, slugs):
            out.append(row)
    return out


def dormancy(site, cs, ext):
    today = datetime.now(timezone.utc)
    items = []

    for row in channel_activity(cs):
        if row["videos"] == 0:
            items.append({"kind": "channel", "name": row["name"], "id": row["id"],
                          "quiet_days": None, "last": None, "cost": 100.0,
                          "why_ar": "قناة مفتوحة وصفر فيديو، نايمة من يوم ما اتفتحت"})
            continue
        if not row["last"]:
            continue
        last = parse_ts(row["last"] + "T00:00:00+00:00")
        if not last:
            continue
        days = (today - last).total_seconds() / 86400.0
        if days > 7:
            items.append({"kind": "channel", "name": row["name"], "id": row["id"],
                          "quiet_days": round(days, 1), "last": row["last"],
                          "cost": round(days * (1 + row["views"] / 1000.0), 1),
                          "why_ar": "آخر رفع %s، ساكتة %.1f يوم، عليها %d فيديو و%d مشاهدة"
                                    % (row["last"], days, row["videos"], row["views"])})

    for url, last in (site.get("sitemap_last") or {}).items():
        if not last:
            continue
        stamp = parse_ts(last if len(last) > 10 else last + "T00:00:00+00:00")
        if not stamp:
            continue
        days = (today - stamp).total_seconds() / 86400.0
        pages_here = (site.get("map_pages") or {}).get(url, 0)
        if days > DORMANT_DAYS and pages_here >= 3:
            name = url.split("msalah3003-blip.github.io/")[-1].replace("sitemap.xml", "").strip("/") or "الموقع الرئيسي"
            pages = (site.get("map_pages") or {}).get(url, 0)
            items.append({"kind": "site", "name": name, "id": url,
                          "quiet_days": round(days, 1), "last": last,
                          "cost": round(days * (1 + pages / 20.0), 1),
                          "why_ar": "آخر صفحة %s، الموقع ساكت %.1f يوم، عليه %d صفحة" % (last, days, pages)})

    for row in blog_activity():
        if not row["last"]:
            continue
        last = parse_ts(row["last"] + "T00:00:00+00:00")
        if not last:
            continue
        days = (today - last).total_seconds() / 86400.0
        if days > DORMANT_DAYS:
            items.append({"kind": "blog", "name": row["name"], "id": row["name"],
                          "quiet_days": round(days, 1), "last": row["last"],
                          "cost": round(days * 3, 1),
                          "why_ar": "آخر مقال %s، المدونة ساكتة %.1f يوم" % (row["last"], days)})

    prod = (ext or {}).get("production") or {}
    ts = parse_ts(prod.get("generated_at"))
    if ts:
        hours = (today - ts).total_seconds() / 3600.0
        if hours > 6:
            items.append({"kind": "instrument", "name": "ملف خط الإنتاج", "id": "production-line",
                          "quiet_days": round(hours / 24.0, 1), "last": prod.get("generated_at"),
                          "cost": round(hours * 2, 1),
                          "why_ar": "ملف خط الإنتاج مااتحركش من %.1f ساعة" % hours})

    assets = [i for i in items if i["kind"] != "instrument"]
    instruments = [i for i in items if i["kind"] == "instrument"]
    assets.sort(key=lambda i: -i["cost"])
    for n, i in enumerate(assets, 1):
        i["rank"] = n
    return assets, instruments


def append_history(cs):
    """Append the published channel reading to the history series, once per reading.

    channel-stats.json is written by the app line (it serves the number the app
    shows); this line reads it and keeps the series. Both use the same basis —
    the sum of the published videos' views — so the series stays comparable.
    """
    if not cs or not cs.get("generated_at"):
        return None
    path = DATA / "channel-stats-history.json"
    hist = read_json(path) or {"readings": []}
    readings = hist.get("readings") or []
    stamp = cs["generated_at"]
    if readings and readings[-1].get("at") == stamp:
        return None
    readings.append({
        "at": stamp,
        "source": "channel-stats.json (app line)",
        "basis": "sum of published videos' views",
        "channels": [{"id": c.get("id"), "name": c.get("name"), "views": c.get("views"),
                      "videos": c.get("videos")} for c in (cs.get("channels") or [])],
        "total_views": cs.get("total_views"),
        "total_videos": cs.get("total_videos"),
    })
    hist["readings"] = readings[-500:]
    path.write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding="utf-8")
    return len(hist["readings"])


def main_branch_state():
    """When main last moved.

    Every hourly job in the estate now rides on a push instead of a cron, so a
    quiet main is the single upstream cause of every downstream silence. One
    timestamp makes that visible before it bites.
    """
    out = {"last_commit_at": None, "age_minutes": None, "stale": None,
           "threshold_minutes": 90,
           "how_ar": "وقت آخر كوميت على main. لو عدّى 90 دقيقة، كل حاجة ساعية في المشروع واقفة لنفس السبب — مش عشرين سبب."}
    code, text = get_text("https://api.github.com/repos/msalah3003-blip/msalah3003-blip.github.io/commits?per_page=1", timeout=25)
    if code != 200:
        out["error"] = "github api %s" % code
        return out
    try:
        row = json.loads(text)[0]
        stamp = row["commit"]["author"]["date"]
    except (ValueError, KeyError, IndexError):
        out["error"] = "unreadable response"
        return out
    ts = parse_ts(stamp)
    if not ts:
        out["error"] = "unreadable timestamp"
        return out
    age = (datetime.now(timezone.utc) - ts).total_seconds() / 60.0
    out["last_commit_at"] = ts.strftime("%Y-%m-%dT%H:%M:%SZ")
    out["age_minutes"] = int(age)
    out["stale"] = age > out["threshold_minutes"]
    return out


def external_numbers():
    """Numbers that already exist somewhere and were not being read."""
    out = {}
    code, text = get_text("https://raw.githubusercontent.com/msalah3003-blip/trend-engine/main/data/properties.json")
    if code == 200:
        try:
            out["trend"] = json.loads(text).get("generated_at")
        except ValueError:
            out["trend"] = None
    else:
        out["trend"] = None
    code, text = get_text(BASE + "/data/production-line.json")
    if code == 200:
        try:
            out["production"] = json.loads(text)
        except ValueError:
            out["production"] = None
    else:
        out["production"] = None
    return out


def external_gaps(ext):
    gaps = []
    ts = parse_ts(ext.get("trend"))
    if ts is None:
        gaps.append(gap("data.trend_stale",
                        "ملف التريند مش مقروء",
                        "trend-engine/data/properties.json مش موجود أو مفيش فيه تاريخ كتابة، فمفيش رقم بيقول المحرك شغال",
                        "اتأكد من صلاحية الكتابة في trend-engine واكتب الملف بتاريخ",
                        {"key": "trend-engine"}))
    else:
        age_h = (datetime.now(timezone.utc) - ts).total_seconds() / 3600.0
        if age_h > 24:
            gaps.append(gap("data.trend_stale",
                            "محرك التريند واقف",
                            "آخر ملف تريند مكتوب قبل %.1f ساعة" % age_h,
                            "شغّل مولد التريند واكتب ملف جديد",
                            {"key": "trend-engine", "age_hours": round(age_h, 1)}))
    prod = ext.get("production") or {}
    try:
        today = int(prod.get("articles_published_today"))
        floor = int(prod.get("articles_per_fire_floor"))
        blogs = int(prod.get("blogs_publishing"))
    except (TypeError, ValueError):
        today = floor = blogs = None
    if today is not None and blogs and today < blogs * floor:
        gaps.append(gap("data.production_floor",
                        "خط الإنتاج تحت الأرضية",
                        "منشور النهارده %d مقال على %d مدونة، والأرضية %d لكل مدونة" % (today, blogs, floor),
                        "شغّل دورة إنتاج واحدة توصل للنشر للأرضية",
                        {"key": "production", "today": today, "blogs": blogs, "floor": floor}))
    return gaps


def data_gaps(files):
    out = []
    for name, spec in files.items():
        payload = spec["payload"]
        if payload is None:
            out.append(gap("data.missing",
                           "ملف بيانات مفقود",
                           "%s مش موجود" % name,
                           "رجّع الملف أو وقّف أي حاجة بتقراه",
                           {"key": name}))
            continue
        ts = parse_ts(spec.get("as_of"))
        if ts is None:
            continue
        age_h = (datetime.now(timezone.utc) - ts).total_seconds() / 3600.0
        if age_h > spec["max_age_h"]:
            out.append(gap("data.stale",
                           "بيانات بايتة",
                           "%s آخر قراءة %s (%.1f ساعة)" % (name, spec.get("as_of"), age_h),
                           "شغّل القارئ اللي بيحدّث %s" % name,
                           {"key": name, "age_hours": round(age_h, 1),
                            "max_age_hours": spec["max_age_h"]}))
    return out


def ask_gaps(asks, state_flags):
    out = []
    for ask in asks.get("asks", []):
        inst = ask.get("instrument") or {}
        weight = int(ask.get("weight") or 5)
        if inst.get("type") == "none":
            g = gap("ask.no_instrument",
                    ask["title_ar"],
                    "مفيش أداة بتقيس الطلب ده: %s" % inst.get("why_ar", ""),
                    "ابني المقياس الأول: %s" % inst.get("first_step_ar", "حدّد مصدر رقم واحد"),
                    {"key": ask["id"], "weight": weight}, [ask["id"]])
            g["severity"] = min(92, 55 + 4 * weight)
            out.append(g)
            continue
        check = inst.get("check")
        if check and state_flags.get(check):
            g = gap("ask.no_instrument",
                    ask["title_ar"],
                    state_flags[check],
                    ask.get("next_action_ar", "كمّل الخطوة الجاية"),
                    {"key": ask["id"], "check": check, "weight": weight}, [ask["id"]])
            g["severity"] = min(92, 58 + 4 * weight)
            out.append(g)
    return out


def sync_gap(ev, cs, site):
    """Videos published vs the video pages the sitemaps actually list."""
    try:
        pages = int(site.get("video_pages"))
        videos = int((cs or {}).get("total_videos") or 0)
    except (TypeError, ValueError):
        return []
    after = pages
    missing = videos - after
    if missing <= 0:
        return []
    return [gap("sync.video_without_page",
                "فيديوهات منشورة من غير صفحة على الموقع",
                "%d فيديو منشور و%d صفحة فيديو ظاهرة في الخرايط، يعني %d فيديو لسه مالوش صفحة"
                % (videos, after, missing),
                "شغّل مزامنة الفيديو بالصفحة على %d فيديو وحدّث فهارس المواقع" % missing,
                {"key": "videos_vs_pages", "videos": videos, "pages": after, "missing": missing})]


def money_gaps(balances, asks):
    out = []
    revenue = None
    if isinstance(balances, dict):
        for key in ("total_usd", "revenue_usd", "total", "usd"):
            if isinstance(balances.get(key), (int, float)):
                revenue = float(balances[key])
                break
    if revenue == 0:
        out.append(gap("money.zero_revenue",
                       "الدخل صفر على كل المنصات",
                       "أرقام الحسابات كلها بصفر دولار",
                       "افتح مسار استلام واحد قابل للتحقق (Payoneer/PayPal) واربطه بصفحة بيع واحدة",
                       {"key": "revenue", "revenue_usd": revenue},
                       [a["id"] for a in asks.get("asks", []) if "money" in a["id"]]))
    return out


# ------------------------------------------------------------------- run

def main():
    write = "--write" in sys.argv
    started = now_cairo()

    site = sitemap_state()
    site["sitemaps_missing_from_robots"] = repo_sitemaps_vs_robots(site)

    cs, cs_src = served_json("channel-stats.json")
    ev, ev_src = served_json("evolution.json")
    systems, _ = served_json("evolution-systems.json")
    steps, _ = served_json("system-next-steps.json")
    balances, _ = served_json("balances.json")
    asks = read_json(HERE / "asks.json") or {"asks": []}

    files = {
        "channel-stats.json": {
            "payload": cs,
            "as_of": (cs or {}).get("generated_at"),
            "max_age_h": 12,
        },
        "evolution.json": {
            "payload": ev,
            "as_of": (ev or {}).get("last_run_at"),
            "max_age_h": 8,
        },
    }

    no_subs = [c for c in (cs or {}).get("channels", []) if int(c.get("videos") or 0) >= 10 and int(c.get("subscribers") or 0) == 0]
    lang = [c for c in (cs or {}).get("channels", []) if int(c.get("videos") or 0) <= 1 and int(c.get("views") or 0) <= 10]
    flags = {
        "yt.lang_channels": ("%s عندها فيديو واحد أو صفر ومشاهدات صفر" % ar_count(len(lang), "قناة لغات", "قنوات لغات", "قناة لغات")) if lang else None,
        "yt.no_subs": ("%s بـ10 فيديو أو أكتر وصفر مشترك" % ar_count(len(no_subs), "قناة", "قنوات", "قناة")) if no_subs else None,
    }

    gaps = []
    gaps += site_gaps(site)
    gaps += yt_gaps(cs)
    gaps += sync_gap(ev or {}, cs, site)
    ext = external_numbers()
    gaps += external_gaps(ext)
    gaps += data_gaps(files)
    gaps += ask_gaps(asks, flags)
    gaps += money_gaps(balances, asks)
    # An input the engine cannot read is a gap, not a quiet zero: on 13 Dec the tree lost
    # channel-stats.json and every YouTube number would have read as missing while the scan stayed green.
    if cs_src == "missing":
        gaps.append(gap("data.input_missing",
                        "مدخل المحرك مش موجود في الشجرة",
                        "channel-stats.json مش مقروء لا من الشجرة ولا من المنشور، فأرقام يوتيوب مش مقاسة",
                        "خط التطبيق يقول مساره الجديد، وبعدها المحرك يقرا منه",
                        {"key": "channel-stats.json", "source": cs_src}))
    cov = counter_coverage(site)
    reg = counter_regressions(site)
    if reg["regressed_count"]:
        gaps.append(gap("counter.regressed",
                        "صفحات كان فيها العدّاد واتمسح",
                        "%d صفحة كانت بتتعدّ وبقت مش بتتعدّ (آخر قياس قبلها %s)" % (reg["regressed_count"], reg["previous_run_at"]),
                        "شوف الباني اللي أعاد بناء القسم وضيف السطر في القالب، مش في الصفحة",
                        {"key": "counter_regressed", "count": reg["regressed_count"], "urls": reg["regressed"]}))
    if cov.get("pct") is not None and cov["pct"] < 100:
        gaps.append(gap("counter.coverage",
                         "العدّاد مش على كل الصفحات",
                         "من %d صفحة في العينة، %d بس بتحمّل i18n.js (%.0f%%). الباقي بيتفتح ومش بيتعدّ." % (cov["sampled"], cov["wired"], cov["pct"]),
                         "حط سطر السكربت في القالب اللي بيتولد منه الصفحات، مش في الصفحة نفسها، عشان ما يتمسحش مع أول بناء جديد",
                         {"key": "counter_coverage", "sampled": cov["sampled"], "wired": cov["wired"], "pct": cov["pct"]}))

    dorm, dorm_instruments = dormancy(site, cs, ext)

    ledger = fix_ledger()
    # A fix closes the gap ids it names, never a whole class: one instrument does
    # not answer eleven different asks, and marking them all closed hides the ten
    # that are still open.
    closed = {}
    for e in ledger.get("items") or []:
        for gid in e.get("gap_ids") or []:
            closed[gid] = e
    for g in gaps:
        hit = closed.get(g["id"])
        if hit:
            g["fixed_at"] = hit["fixed_at"]
            g["fixed_commit"] = (hit.get("commits") or [None])[0]
    open_gaps = [g for g in gaps if not g.get("fixed_at")]
    gaps.sort(key=lambda g: (-g["severity"], g["class"], g["id"]))
    for i, g in enumerate(gaps, 1):
        g["rank"] = i

    top = [g["id"] for g in gaps[:TOP_N]]

    runs_path = DATA / "gap-runs.json"
    runs = read_json(runs_path) or {"runs": []}
    prev = runs.get("runs") or []
    streak = 1
    oldest = None
    for old in reversed(prev):
        if old.get("trigger") in (None, "local"):
            continue  # a run started by hand is not evidence the schedule works
        if old.get("top") == top:
            streak += 1
            oldest = old.get("at")
        else:
            break
    # Three identical runs a few minutes apart only prove the scan is
    # deterministic. The gate also needs the three to straddle real time, so a
    # state that changes during the day has a chance to show up first.
    span_h = None
    if oldest:
        t0 = parse_ts(oldest)
        if t0:
            span_h = round((datetime.now(timezone.utc) - t0).total_seconds() / 3600.0, 1)

    all_runs = [parse_ts(r.get("at")) for r in prev if r.get("at")]
    cron_runs = [parse_ts(r.get("at")) for r in prev if r.get("at") and r.get("trigger") == "schedule"]
    sched = schedule_state(all_runs, cron_times=cron_runs)
    sched["last_trigger"] = os.environ.get("GITHUB_EVENT_NAME", "local")
    # what a reader would conclude right now from the payload as written
    sched["read_now"] = evaluate(sched)

    act = {
        "needed": GATE_RUNS,
        "consecutive_identical": streak,
        "span_hours": span_h,
        "min_span_hours": GATE_SPAN_H,
        # True only when the identical list has survived a full day. Until then
        # this is null, not false: "not yet tested" is a different fact from
        # "tested and refused".
        "act_allowed": (True if (streak >= GATE_RUNS and span_h is not None and span_h >= GATE_SPAN_H) else None),
        "gate_state_ar": ("مفتوحة: الليستة متطابقة وثابتة على يوم كامل" if (streak >= GATE_RUNS and span_h is not None and span_h >= GATE_SPAN_H)
                          else "مقفولة لحد ما الليستة تفضل متطابقة على يوم كامل، مش على شوية ساعات"),
        "compared": "top %d gap ids" % TOP_N,
        "why_ar": "البوابة بتتفتح لما نفس أول عشر فجوات تطلع متطابقة 3 مرات متتالية ويفصل بينهم 24 ساعة، عشان التشابه في نفس الدقيقة مش دليل إن الليستة صح.",
    }

    out = {
        "schema": "empire.gaps/1",
        "generated_at": iso(started),
        "headline": {
            "counter_wired": (site.get("counter_pages") or {}).get("wired"),
            "counter_checked": (site.get("counter_pages") or {}).get("checked"),
            "counter_coverage_pct": (site.get("counter_pages") or {}).get("pct"),
            "gaps_open": len(open_gaps),
            "fixes_recorded_24h": ledger.get("count_24h"),
            "what_ar": "الرقمين اللي لازم يتقروا مع بعض وفي أول سطر: اللي ناقص، واللي اتصلح في 24 ساعة. واحد لوحده بيبان كأن المنظومة واقفة.",
        },
        "how_ar": "القراءة من الموقع المنشور نفسه (robots + الخرايط + كل صفحة) ومن ملفات البيانات المنشورة، ومقارنتها بطلبات محمد في gapengine/asks.json. مفيش تقديرات.",
        "state": {
            "site": site,
            "youtube": {
                "channels": len((cs or {}).get("channels", [])),
                "videos": sum(int(c.get("videos") or 0) for c in (cs or {}).get("channels", [])),
                "views": sum(int(c.get("views") or 0) for c in (cs or {}).get("channels", [])),
                "subscribers": sum(int(c.get("subscribers") or 0) for c in (cs or {}).get("channels", [])),
                "read_at": (cs or {}).get("generated_at"),
                "source": cs_src,
            },
            "youtube_last_known": youtube_last_known(cs),
            "evolution": {"cycles": len((ev or {}).get("cycles", [])), "last_run_at": (ev or {}).get("last_run_at"), "source": ev_src},
            "systems": {"count": ((systems or {}).get("counts") or {}).get("systems"),
                        "with_next_step": ((systems or {}).get("counts") or {}).get("with_next_step")},
            "next_steps": len((steps or {}).get("steps", steps) if isinstance(steps, dict) else steps or []),
        },
        "external": {"trend_generated_at": ext.get("trend"),
                     "articles_published_today": (ext.get("production") or {}).get("articles_published_today")},
        "schedule": sched,
        "main": main_branch_state(),
        "production": production_velocity((cs or {}).get("channels")),
        "dormancy": {"count": len(dorm), "items": dorm,
                     "what_ar": "عدد الأصول النايمة: قناة أو مدونة أو موقع ساكت أكتر من 3 أيام (القنوات 7). الرقم ده اللي المفروض ينزل.",
                     "instruments_stale": dorm_instruments},
        "standing_orders": standing_orders(),
        "constraints": CONSTRAINTS,
        "asks_total": len(asks.get("asks", [])),
        "fixes": ledger,
        "gap_count": len(gaps),
        "by_class": {},
        "gaps": gaps,
        # Counter declaration. The numbers live at the endpoint; this block only
        # says which keys are real, so a reader never counts a dead key as traffic.
        "counters": {
            "wired_since": "2026-12-13T07:13:00+02:00",
            "scheme_ar": "كل صفحة بتحمّل /i18n.js بتحسب نفسها لوحدها، والمفتاح بيتولد من مسار الصفحة: pv<path>، يعني / = pv-home، و/mozakra/ = pv-mozakra، والمقال بمساره.",
            "endpoint": "https://abacus.jasoncameron.dev/get/oneworld-evo/<key>",
            "counts": "فتحات صفحة بس (كل تحميل)، مفيش زوار ولا جلسات ولا تحويلات، ومفيش كوكيز ولا تعريف للزائر.",
            "transport": "GET بـ image ping مع كسر كاش؛ الخدمة بترفض POST (اتجرب في براوزر حقيقي 13 ديسمبر).",
            "probe_keys_ignored": ["pv-selftest-20261213", "pv-probe1", "pv-probe2"],
            "key_rule_ar": "المفتاح لازم 3 حروف على الأقل عند الخدمة، فالصفحة الرئيسية بتتسمى pv-home مش pv؛ وأي مسار أقصر من كده بيتسمى home.",
            "coverage": cov,
            "regressions": reg,
            # محمد، 13 ديسمبر: ممنوع مقارنة رقم النهاردة برقم بكرة قبل ما التغطية توصل 100%،
            # وإلا نبقى بنقيس تحسّن مش موجود: كل صفحة بتتضاف بتزود الرقم من غير ما حد يزور.
            "comparability_ar": "أرقام العدّاد مش مقارنة ببعضها لحد ما التغطية توصل 100%. كل صفحة بتتحول من غير عدّاد لعدّاد بتزوّد الرقم من غير أي زائر جديد.",
            "retired": [{"key": "mozakra-arabic", "hits_at_retirement": 6,
                         "why_ar": "المفتاح ده مكانش بيتنادى من أي صفحة؛ الستة اللي فيه من تجاربي أنا مش من زوار. اتقفل، واللي بيعدّ /mozakra/ بقى pv-mozakra."}],
            "legacy_live": [{"key": "yt-ulum", "page": "/go/yt/"}, {"key": "yt-animal", "page": "/go/yt/"},
                            {"key": "yt-arch", "page": "/go/yt/"}],
        },
        "act_gate": act,
    }
    for g in gaps:
        out["by_class"][g["class"]] = out["by_class"].get(g["class"], 0) + 1

    print("state: %d sitemaps (%d ok), %d urls, %d not 200, %d dupes"
          % (site["maps_declared"], site["maps_ok"], site["urls_unique"],
             len(site["urls_bad"]), len(site["duplicates"])))
    print("yt: %d channels, %d videos, %d views" % (out["state"]["youtube"]["channels"],
                                                    out["state"]["youtube"]["videos"],
                                                    out["state"]["youtube"]["views"]))
    print("gaps: %d" % len(gaps))
    for g in gaps[:TOP_N]:
        print("%2d  %3d  %-28s %s" % (g["rank"], g["severity"], g["class"], g["title_ar"]))
    print("schedule: at write %s | read now %s (last %s, due %s)"
          % (sched["status_at_write"], sched["read_now"]["status"],
             sched["last_success_at"], sched["expected_next_at"]))
    print("main: last commit %s (%s min old, stale=%s)"
          % (out["main"]["last_commit_at"], out["main"]["age_minutes"], out["main"]["stale"]))
    print("production 24h: %s articles / %s videos | 7d: %s / %s | quiet blogs %d, quiet channels %d"
          % (out["production"]["articles_24h"], out["production"]["videos_24h"],
             out["production"]["articles_7d"], out["production"]["videos_7d"],
             len(out["production"]["blogs_quiet_24h"]), len(out["production"]["channels_quiet_24h"])))
    print("dormant: %d (top: %s)" % (len(dorm), ", ".join(i["name"] for i in dorm[:5]) or "none"))
    print("act gate: %d/%d identical" % (act["consecutive_identical"], act["needed"]))

    if not write:
        return 0

    DATA.mkdir(parents=True, exist_ok=True)
    appended = append_history(cs)
    if appended:
        print("history: appended reading, %d total" % appended)
    (DATA / "gaps.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    (DATA / "counter-state.json").write_text(
        json.dumps({"generated_at": out["generated_at"],
                    "wired": sorted(site.get("counter_wired_urls") or []),
                    "checked": (site.get("counter_pages") or {}).get("checked")},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    prev.append({"at": out["generated_at"], "top": top, "gap_count": len(gaps),
                 "trigger": os.environ.get("GITHUB_EVENT_NAME", "local")})
    runs["runs"] = prev[-30:]
    runs["schedule"] = sched
    runs["act_gate"] = act
    runs_path.write_text(json.dumps(runs, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote gaps.json and gap-runs.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
