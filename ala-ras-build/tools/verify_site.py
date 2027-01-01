#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_site.py — فحص الموقع كله قبل ما الجولة تتحسب ناجحة.

    python3 tools/verify_site.py --site site                      # البناء المحلي
    python3 tools/verify_site.py --site site --live               # + جيت هاب المنشور
    python3 tools/verify_site.py --blogger                        # + نسخة بلوجر

بيتحقق من: كل صفحة ليها title وh1 ومتن، مفيش ميتا مكررة، كل لينك داخلي بيوصل لملف،
كل صورة موجودة، وكل صفحة في السايتماب بترجع 200 وفيها عنوانها.
بيطبع كل حاجة ناقصة بدل ما يعدّيها، وبيرجع كود 1 لو فيه فشل.
"""
import argparse
import json
import os
import re
import sys
import datetime as dt
import time
import urllib.error
import urllib.parse
import urllib.request

from bs4 import BeautifulSoup

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
UA = "Mozilla/5.0 (compatible; AlaRasNewsdesk/1.0; +https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/)"
BASE = "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/"
BLOGGER = "https://ala-ras-kol-daqiqa.blogspot.com/"

# 2026-12-31 (main): a link to another project site on the same domain is not a dead link. Each of
# these is served from its own repo at /<slug>/, so it is absent from this repo's tree by design.
# /molakhas/ answered 200 on the served site while this checker called it broken. Broken now means
# one thing only: the target is inside this repo and is not there. Anything under a prefix below is
# reported as outside the repo, by name, in the warnings.
OUTSIDE_PREFIXES = {
    "molakhas", "adawatik", "simple-science", "history-civilizations", "little-hearts-world",
    "khatawat-alsafha", "mozakra", "future-world", "thikaa", "arabic-animal-world",
    "waraqat-nahw", "lisan", "architecture-engineer", "sharh-bebasata", "oneworld-explained",
    "mystery-puzzles", "laab", "mokhtar-uloom", "english-bel-arabiyy", "star-stories", "brands",
    "fiqh-bebasata", "simple-explainers", "qasas-al-anbiya", "trend-engine", "fb-groups",
}


def pages_of(site):
    out = []
    for root, dirs, files in os.walk(site):
        dirs[:] = [d for d in dirs if d not in ("img", "fonts", "tools", "docs", "share", ".git")]
        for f in files:
            if f.endswith(".html"):
                out.append(os.path.relpath(os.path.join(root, f), site).replace(os.sep, "/"))
    return sorted(out)


def pages_root_of(site):
    """جذر جيت هاب بيدجز: أقرب أب فيه .git — اللينكات اللي بتبدأ بـ/ بتتحل عليه مش على فولدر الموقع.

    الموقع ده مش الجذر لوحده: /properties/ صفحة موجودة في جذر الريبو وبتتخدم على الدومين،
    فلينك مطلق ليها سليم — والبوّابة كانت بتحله على فولدر الموقع فتفتكره مكسور.
    """
    p = os.path.abspath(site)
    while p and p != os.path.dirname(p):
        if os.path.isdir(os.path.join(p, ".git")):
            return p
        p = os.path.dirname(p)
    return None


DATE_STATS = {"dated": 0, "future": 0}


def _walk_ld(node, out):
    if isinstance(node, list):
        for one in node:
            _walk_ld(one, out)
        return
    if not isinstance(node, dict):
        return
    for key in ("datePublished", "dateModified"):
        val = node.get(key)
        if isinstance(val, str) and val.strip():
            out.append((key, val.strip()))
    for val in node.values():
        if isinstance(val, (dict, list)):
            _walk_ld(val, out)


def ld_dates(soup):
    """(key, iso) لكل datePublished/dateModified في JSON-LD الصفحة، جوه @graph كمان."""
    out = []
    for s in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            data = json.loads(s.string or s.get_text() or "{}")
        except Exception:  # noqa: BLE001
            continue
        _walk_ld(data, out)
    return out


def date_ts(iso):
    try:
        t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except Exception:  # noqa: BLE001
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone.utc)
    return t.timestamp()


def future_date_problems(rel, soup, now_ts):
    """صفحة بتاريخ نشر/تحديث بعد دلوقتي = صفحة بتقول إنها نزلت بعد ما نزلت."""
    global DATE_STATS
    bad = []
    dates = ld_dates(soup)
    if dates:
        DATE_STATS["dated"] += 1
    for key, val in dates:
        ts = date_ts(val)
        if ts is None:
            continue
        if ts > now_ts:
            DATE_STATS["future"] += 1
            bad.append(f"{rel}: {key} في المستقبل ({val})")
    return bad


def check_local(site):
    problems, warnings = [], []
    pages = pages_of(site)
    root = pages_root_of(site)
    skipped = []
    for rel in pages:
        path = os.path.join(site, rel)
        html = open(path, encoding="utf-8").read()
        soup = BeautifulSoup(html, "html.parser")
        # 2026-12-26: صفحة noindex معلنة مش محتوى قارئ، فمش بتتحاسب على h1 ولا طول المتن —
        # نفس القاعدة اللي gate_sitemap وcheck_seo وgate_page_blocks بتمشي عليها، وبتتطبع بالاسم.
        _rob = soup.find("meta", attrs={"name": "robots"})
        if _rob and "noindex" in (_rob.get("content") or "").lower():
            skipped.append(rel)
            continue
        if not soup.title or not soup.title.get_text(strip=True):
            problems.append(f"{rel}: مفيش title")
        if len(soup.find_all("h1")) != 1:
            problems.append(f"{rel}: عدد h1 = {len(soup.find_all('h1'))}")
        body_text = " ".join(soup.get_text(" ", strip=True).split())
        if len(body_text) < 300:
            problems.append(f"{rel}: متن الصفحة قصير ({len(body_text)} حرف)")
        for name in ("description", "robots"):
            n = len(soup.find_all("meta", attrs={"name": name}))
            if n > 1:
                problems.append(f"{rel}: ميتا {name} مكررة ({n})")
        for prop in ("og:title", "og:image", "og:url"):
            n = len(soup.find_all("meta", attrs={"property": prop}))
            if n > 1:
                problems.append(f"{rel}: {prop} مكرر ({n})")
        if not soup.find("link", rel="canonical"):
            problems.append(f"{rel}: مفيش canonical")
        problems.extend(future_date_problems(rel, soup, time.time()))
        for img in soup.find_all("img"):
            src = img.get("src") or ""
            if src.startswith(("http", "data:")):
                continue
            # 2026-12-31 (main): same decoding as the links below - an Arabic src written
            # percent-encoded is a file that exists, not a missing image.
            local = os.path.normpath(os.path.join(os.path.dirname(path),
                                                  urllib.parse.unquote(src)))
            if not os.path.exists(local):
                problems.append(f"{rel}: صورة مش موجودة ({src})")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href.startswith(("http", "#", "mailto:", "tel:", "javascript:", "data:")):
                continue
            # 2026-12-31 (main): 12 links to ai-cyber/index.html were reported broken while the
            # target answered 200 on the served site. The href is percent-encoded and the check
            # compared it to the raw file name, so an Arabic path that exists read as a 404. Decode
            # before resolving - the checker was wrong, not the page.
            raw = urllib.parse.unquote(href.split("#")[0].split("?")[0])
            # القالب بيركّب بادئة نسبية على لينك مطلق: ../../ /properties/ — نفك البادئة الأول
            # عشان اللينك المطلق يتحل على جذر الريبو زي ما بيتخدم فعلاً، مش على فولدر الموقع.
            rooted = re.sub(r"^(?:\.{1,2}/)+", "", raw)
            if rooted.startswith("/"):
                raw = rooted
                if not root:
                    problems.append(f"{rel}: لينك مطلق ومفيش جذر ريبو يتحل عليه ({href})")
                    continue
                target = os.path.normpath(os.path.join(root, raw.lstrip("/")))
            else:
                target = os.path.normpath(os.path.join(os.path.dirname(path), raw))
            if os.path.isdir(target):
                target = os.path.join(target, "index.html")
            if not os.path.exists(target):
                # 2026-12-31 (main): "broken" is only for a target inside this repo. A link under
                # another project site's prefix lives in that site's own repo, so it is named as
                # outside the repo in the warnings instead of counted as a dead link.
                seg = raw.lstrip("/").split("/")[0]
                if seg in OUTSIDE_PREFIXES:
                    warnings.append(f"{rel}: لينك خارج الريبو (/{seg}/) - مخدوم من ريبو تاني")
                else:
                    problems.append(f"{rel}: لينك داخلي مكسور ({href})")
    if skipped:
        print("· %d صفحة noindex اتخطت (مش محتوى قارئ): %s" % (len(skipped), ", ".join(skipped)))
    return problems, warnings, pages


def get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ar,en;q=0.4"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read().decode("utf-8", "replace")


def check_remote(base, limit=200):
    """كل صفحة في السايتماب: 200 + عنوانها موجود في HTML."""
    problems, checked = [], 0
    try:
        _, sm = get(base.rstrip("/") + "/sitemap.xml")
    except Exception as e:  # noqa: BLE001
        return [f"sitemap.xml مش بيتجاب: {str(e)[:80]}"], 0
    locs = re.findall(r"<loc>(.*?)</loc>", sm)[:limit]
    for loc in locs:
        try:
            status, html = get(loc)
        except urllib.error.HTTPError as e:
            problems.append(f"{loc}: HTTP {e.code}")
            continue
        except Exception as e:  # noqa: BLE001
            problems.append(f"{loc}: {str(e)[:60]}")
            continue
        checked += 1
        if status != 200:
            problems.append(f"{loc}: HTTP {status}")
            continue
        if re.search(r'"date(?:Published|Modified)"', html):
            DATE_STATS["dated"] += 1
        for _m in re.finditer(r'"date(?:Published|Modified)"\s*:\s*"([^"]+)"', html):
            _ts = date_ts(_m.group(1))
            if _ts and _ts > time.time():
                DATE_STATS["future"] += 1
                problems.append(f"{loc}: تاريخ في المستقبل ({_m.group(1)})")
        t = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        title = re.sub(r"<[^>]+>", "", t.group(1)).strip() if t else ""
        if not title:
            problems.append(f"{loc}: مفيش h1")
        elif title[:25] not in html:
            problems.append(f"{loc}: العنوان مش ظاهر")
    return problems, checked


def check_blogger(limit=60):
    """نسخة بلوجر: كل بوست في الخلاصة لازم يرجّع 200 وفيه عنوانه.

    429 معناها إن بلوجر بيحدّ الطلبات — بتتسجل كتحذير مش كفشل، وبنقف بدل ما نعيد المحاولة.
    """
    problems, warnings, checked = [], [], 0
    try:
        _, feed = get(BLOGGER + "feeds/posts/default?alt=json&max-results=" + str(limit))
        entries = json.loads(feed)["feed"].get("entry", [])
    except Exception as e:  # noqa: BLE001
        return [f"خلاصة بلوجر مش بتتجاب: {str(e)[:80]}"], [], 0
    for e in entries:
        title = (e.get("title") or {}).get("$t", "")
        url = next((l["href"] for l in e.get("link", []) if l.get("rel") == "alternate"), "")
        if not url:
            problems.append(f"بوست من غير لينك: {title[:40]}")
            continue
        try:
            status, html = get(url)
        except urllib.error.HTTPError as ex:
            if ex.code == 429:
                warnings.append(f"بلوجر حدّ الطلبات (429) عند {url} — وقفت الفحص هنا")
                break
            problems.append(f"{url}: HTTP {ex.code}")
            continue
        except Exception as ex:  # noqa: BLE001
            problems.append(f"{url}: {str(ex)[:60]}")
            continue
        checked += 1
        if status != 200:
            problems.append(f"{url}: HTTP {status}")
        elif title and title[:20] not in html:
            problems.append(f"{url}: العنوان مش ظاهر")
        time.sleep(0.3)
    return problems, warnings, checked


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=os.path.join(ROOT, "site"))
    ap.add_argument("--live", action="store_true", help="افحص الموقع المنشور كمان")
    ap.add_argument("--blogger", action="store_true", help="افحص نسخة بلوجر كمان")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    report = {"local": {}, "remote": {}, "blogger": {}}
    fails = []

    problems, warnings, pages = check_local(os.path.abspath(args.site))
    report["local"] = {"pages": len(pages), "problems": problems, "warnings": warnings}
    print(f"· محلي: {len(pages)} صفحة · {len(problems)} مشكلة")
    print(f"· تواريخ النشر: {DATE_STATS['dated']} صفحة فيها datePublished · {DATE_STATS['future']} في المستقبل")
    for p in problems[:20]:
        print("   ✗ " + p)
    fails += problems
    # صفر مدخلات = فشل: بوابة تواريخ ما شافتش ولا تاريخ مش بوابة نظيفة.
    if DATE_STATS["dated"] == 0:
        print("   ✗ مفيش أي صفحة فيها datePublished — فحص التواريخ مش شايف حاجة")
        fails.append("zero dated pages")

    if args.live:
        problems, checked = check_remote(BASE)
        report["remote"] = {"checked": checked, "problems": problems}
        print(f"· جيت هاب: {checked} صفحة · {len(problems)} مشكلة")
        for p in problems[:20]:
            print("   ✗ " + p)
        fails += problems

    if args.blogger:
        problems, warnings, checked = check_blogger()
        report["blogger"] = {"checked": checked, "problems": problems, "warnings": warnings}
        print(f"· بلوجر: {checked} بوست · {len(problems)} مشكلة · {len(warnings)} تحذير")
        for p in problems[:20]:
            print("   ✗ " + p)
        for w in warnings:
            print("   · " + w)
        fails += problems

    out = os.path.join(ROOT, "out", "verify.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(report, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    print(f"  تقرير: {out}")
    # صفر مدخلات = فشل (main على #290): بوابة ما فحصتش ولا صفحة مش بوابة نظيفة.
    if not pages:
        print("  ✗ البوابة ما فحصتش ولا صفحة — المسار غلط أو الموقع مش مبني")
        return 1
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
