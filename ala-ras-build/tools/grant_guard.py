#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""grant_guard.py — حارس الملكية قبل الدفع: مسار بيتكتب من وكيل تاني = الدفعة تفشل قبل ما تتبعت.

    ١/١ ١٧:٢٣ (main): «حط assert قبل الدفع إن كل مسار في الدفعة جوه الجرانت، ولو فيه
    مسار بره، الدفعة تفشل قبل ما تتبعت — عشان بوابة الملكية متضطرش تعمل revert تاني».

    اللي حصل الساعة ١٧:١٨: خريطتي ضمّت `ala-ras-kol-daqiqa/sitemap-trends.xml` (بتاع وكيل
    الترند) وصفحة سجل مش بتاعي، وبوابة الملكية عملت revert للكوميت كله `81a3f3eb5c` —
    يعني صفحة كانت نضيفة اترجعت معاهم. الحارس ده بيقف قبل الإرسال بدل ما نكتشف بعدين.

    الحكم: المسار مسموح لو (أ) نمط من أنماطي في owners.json، أو (ب) صفحة سلاج ليها سجل
    في نفس الدفعة (`editorial/<slug>.json`). ممنوع لو نمط وكيل تاني بيغطيه ومش بيغطيني.
    مسار مالوش مالك خالص = تحذير، مش حاجز (الدفعات القديمة فيها مسارات زي كده).

    python3 tools/grant_guard.py --map /tmp/map.txt
    خروج 0 = نضيف · خروج 1 = فيه مسار محجوز لوكيل تاني
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REPO = "msalah3003-blip/msalah3003-blip.github.io"
ME = os.environ.get("AGENT_ID") or "agent-01MAKR9BW09Y6H8TRE90CTY7HQ"


def _repo_root():
    try:
        return subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE,
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return os.path.dirname(ROOT)


def _patterns():
    """(أنماطي، {نمط: وكيل}) — من owners.json."""
    root = _repo_root()
    path = os.path.join(root, "owners.json")
    mine, owners = [], {}
    try:
        data = json.load(open(path, encoding="utf-8"))
    except Exception:
        print("grant_guard: مفيش owners.json — تحذير بس، مفيش حاجز")
        return mine, owners
    for r in data.get("repos") or []:
        if r.get("repo") != REPO:
            continue
        # مالك الريبو بيكتب كل حاجة، والبوت اللي بيبني الموقع بيكتب صفحاته — الاتنين
        # مش حاجز. الحاجز هو نمط صريح لوكيل تاني (زي sitemap-trends.xml بتاع وكيل الترند).
        for entry in r.get("who_else_may_write") or []:
            if ":" not in entry:
                continue
            who, pats = entry.split(":", 1)
            for p in pats.split(","):
                p = p.strip()
                if not p:
                    continue
                if who == ME:
                    mine.append(p)
                elif who.startswith("bot"):
                    mine.append(p)
                else:
                    owners.setdefault(p, who)
    return mine, owners


# مخرجات مولّد موقع «على رأس كل دقيقة»: أنا اللي بشغّل gen.py، فالصفحات اللي بيولّدها
# بتتدفع مني. المستثنى: منتج الترند الفرعي (trends/ وsitemap-trends.xml) وخريطتا الجذر.
BUILD_OUTPUT = re.compile(r"^ala-ras-kol-daqiqa/(?!trends/|sitemap-trends\.xml)"
                          r"(?:[^/]+/|index\.html|qism/|en/|blogger/|search/|img/|audio/|"
                          r"sitemap\.xml|news-sitemap\.xml|feed\.xml|search-index\.json|"
                          r"all-pages\.html|data\.html|share-cards\.html|status\.json|404\.html|"
                          r"robots\.txt)")


EXC_EXPIRY = re.compile(r"ينتهي\s*(\d{4}-\d{2}-\d{2})")


def _live_exceptions(path):
    """الاستثناءات السارية بس. المنتهي بيتسقط، والبلا تاريخ بيتسقط كخطأ صياغة."""
    out = []
    if not os.path.exists(path):
        return out
    today = datetime.date.today()
    for line in open(path, encoding="utf-8"):
        raw = line.split("#", 1)[0].strip()
        if not raw:
            continue
        m = EXC_EXPIRY.search(line)
        if not m:
            print("grant_guard: استثناء بلا تاريخ انتهاء — اتسقط (خطأ صياغة): %s" % raw)
            continue
        try:
            exp = datetime.date.fromisoformat(m.group(1))
        except ValueError:
            print("grant_guard: تاريخ انتهاء غير مقروء — اتسقط: %s" % raw)
            continue
        if exp < today:
            print("grant_guard: استثناء منتهي: %s — اتسقط (انتهى %s)" % (raw, exp))
            continue
        out.append(raw)
    return out


def _match(path, pat):
    if pat in ("*", ""):
        return pat == "*"
    if pat.endswith("/"):
        return path.startswith(pat) or path == pat.rstrip("/")
    return path == pat or path.startswith(pat)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--map", required=True)
    a = ap.parse_args()
    if not os.path.exists(a.map):
        print("grant_guard: مفيش خريطة %s" % a.map)
        return 1
    pairs = []
    for line in open(a.map, encoding="utf-8"):
        line = line.strip()
        if not line or "=" not in line:
            continue
        pairs.append(line.split("=", 1)[1])
    mine, owners = _patterns()
    # استثناءات main المعلنة على اللوحة: ملف في tools/ بس، سطر لكل مسار + السبب + تاريخ انتهاء.
    # ٢/١ ٠٣:١٦ (main): «استثناء من غير إنفاذ = ثغرة دائمة» — السطر لازم يحمل «ينتهي YYYY-MM-DD»،
    # والمنتهي أو اللي بلا تاريخ بيتسقط (البلا تاريخ = خطأ صياغة، مش استثناء).
    exc_path = os.environ.get("GRANT_EXC_PATH") or os.path.join(HERE, "grant-exceptions.txt")
    mine.extend(_live_exceptions(exc_path))
    # سجلات الدفعة: صفحة سلاج سجلها معايا في نفس الدفعة = مسموحة
    batch_slugs = set()
    for repo in pairs:
        m = re.match(r"ala-ras-build/editorial/(.+)\.json$", repo)
        if m:
            batch_slugs.add(m.group(1))
    blocked, unknown = [], []
    for repo in pairs:
        if any(_match(repo, p) for p in mine):
            continue
        # صفحة سلاج: مسموحة بس لو سجلها معايا في الدفعة أو في origin (سجل بتاعي اتنشر قبل كده)
        m_slug = re.match(r"ala-ras-kol-daqiqa/([^/]+)/index\.html$", repo)
        if m_slug and m_slug.group(1) not in ("qism", "en", "search", "blogger", "trends", "all"):
            # ٢/١ ١٢:٠٦ (main): استثناء ضيق ومحدد — `all/index.html` صفحة تنقّل مولّدة، مالهاش
            # سجل بالمصمم، مش ناقصة سجل. الحارس بيسأل سؤال صح على المقالات وغلط على الفهارس.
            # أي مسار تاني مايعديش؛ لو احتجت تالت، الطلب لـmain بالسبب.
            slug = m_slug.group(1)
            if slug in batch_slugs:
                continue
            if subprocess.run(["git", "cat-file", "-e",
                               "origin/main:ala-ras-build/editorial/%s.json" % slug],
                              capture_output=True).returncode == 0:
                continue
            blocked.append((repo, "صفحة بلا سجل ليها في الدفعة ولا في origin"))
            continue
        if BUILD_OUTPUT.match(repo) or repo == "ala-ras-build/.seo-stamp.json":
            continue
        m = re.match(r"ala-ras-kol-daqiqa/([^/]+)/", repo)
        if m and m.group(1) in batch_slugs:
            continue
        who = [(p, w) for p, w in owners.items() if _match(repo, p)]
        if who:
            blocked.append((repo, who[0][1]))
        else:
            unknown.append(repo)
    if unknown:
        print("grant_guard: تحذير — %d مسار مالوش مالك معروف (مسموح):" % len(unknown))
        for u in unknown[:8]:
            print("   ·", u)
    if blocked:
        print("grant_guard: ✗ %d مسار بيتكتب من وكيل تاني — الدفعة اتوقفت قبل الإرسال:" % len(blocked))
        for repo, who in blocked[:20]:
            print("   ✗", repo, "←", who)
        return 1
    print("grant_guard: ✓ %d مسار، كله جوه الجرانت" % len(pairs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
