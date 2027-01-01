#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gates_push.py — البوابات تقيس الدفعة، مش الشجرة (أمر main، ٢٩/١٢ ٠١:١٩).

القاعدة:
  - اللي بيتدفع: حاجز. يوقف الدفع.
  - الشجرة كلها: تقرير، تحذير، مش حاجز.

السبب: وكيل ما يقدرش يوقف وكيل تاني بملف كتبه هو (نفس درس سجل التريند و#1581).

الاستخدام:
    python3 tools/gates_push.py --map /tmp/map.txt        # من جوه ala-ras-build
خروج 0 = مفيش حاجز في الدفعة. خروج 1 = فيه حاجز في الدفعة.
"""
import argparse
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

GATES = [
    # ٢٩/١٢ (أمر main): نفس القاعدة على كل بوابة بتقيس الشجرة — المصادر والإعلانات كمان.
    ("feed_sources", ["python3", "tools/gate_feed_sources.py"]),
    ("named_sources", ["python3", "tools/gate_named_sources.py"]),
    # 2026-12-31 10:08 (main): صفحة فيها رابط مصدر بلا نص = مرفوضة. القالب كان بيعرض
    # <a></a> فاضي لما المصدر مالوش title، والمراجع لقى 18 من 60 رابط كده.
    ("source_labels", ["python3", "tools/gate_source_labels.py"]),
    # 2027-01-01 03:05 (main): المقال المعاد تأريخه. garaanews أعلن ٣١/١٢ وصورته في
    # /assets/2026-06-10/ — gate_source_dates بتثق في الميتاداتا فمش هتمسكها.
    # البوابة دي بتشتغل قبلها وبتحكم من الصفحة نفسها.
    ("redated", ["python3", "tools/gate_redated.py", "--days", "3"]),
    ("ads", ["python3", "tools/gate_ad_networks.py", ".", "../ala-ras-kol-daqiqa", "../go/sub"]),
    # 2026-12-31 14:26 (main): كل صفحة تنشر لازم فيها إعلان واحد وصوت. صفحة ناقصة واحدة
    # منهم = تتنشر ناقصة، فالقاعدة تتحوّل بوابة على الدفعة.
    ("page_requirements", ["python3", "tools/gate_page_requirements.py"]),
    # ١/١ ٠٨:٠٦ (main): البوابة اللي مكانتش موجودة. `gate_depth` بيحمي السجل الجديد وقت
    # الكتابة بس، والسجل اللي **اتعدّل** بعد النشر كان بينزل متنًا بصمت وهو لايف ومفهرس:
    # إيران ١٠٢٩→٩٥٨ · جنينة الحيوانات ١٣٢٥→٦٨٨ (fc7379638a). القاعدة: النشر مش بيتوقف على
    # قديم، التعديل بيتوقف على العمق. بتقرا خريطة الدفع (PUSH_MAP) زي page_requirements.
    ("depth_edit", ["python3", "tools/gate_depth_edit.py"]),
    # ١/١ ٠٨:٢٦ (main): قانون محمد ٢٧/١٢ بالنص — الجذر `msalah3003-blip.github.io` ممنوع
    # يتنشر كرابط للزائر، والمسارات الفرعية مسموحة. اتنفّذ ٢٧/١٢ ورجع تاني في
    # `checklist/index.html` سطر ٦٨ (النص ظاهر والـhref صح). البوابة بتمنع الرجوع الرابع.
    ("root_link", ["python3", "tools/gate_root_link.py"]),
    ("quotes", ["python3", "tools/gate_quotes.py"]),
    ("images", ["python3", "tools/gate_images.py"]),
    ("seo", ["python3", "tools/check_seo.py", "--site", "../ala-ras-kol-daqiqa",
             "--base-url", "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa"]),
    # gate_sitemap بيلزق الأساس على السلاج من غير سلاش، فبيدّي URL مكسور و«مش في الخريطة»
    # لصفحة موجودة في الخريطة فعلًا. الأساس هنا بسلاش، مقيس ٢٩/١٢ ٠١:٢١.
    ("sitemap", ["python3", "tools/gate_sitemap.py",
                 "--site", "../ala-ras-kol-daqiqa",
                 "--base-url", "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/"]),
    ("verify_site", ["python3", "tools/verify_site.py", "--site", "../ala-ras-kol-daqiqa"]),
]


def batch_keys(map_file):
    """مفاتيح الدفعة: السلاجات وأسماء الملفات، عشان أي سطر بوابة نعرف ننسبه للدفعة ولا لأ."""
    slugs, paths = set(), []
    try:
        lines = open(map_file, encoding="utf-8").read().splitlines()
    except Exception:
        return slugs, paths
    for ln in lines:
        ln = ln.strip()
        if not ln or "=" not in ln:
            continue
        _, repo = ln.split("=", 1)
        # ملفات مولّدة بتتدفع مع كل دفعة (خرائط وفيد والرئيسية): أي سطر عنها مش «سجل في الدفعة»،
        # وإلا كل مشكلة خريطة على الشجرة بتبقى حاجز لكل دفعة.
        if repo.split("/")[-1] in ("sitemap.xml", "news-sitemap.xml", "feed.xml", "index.html"):
            continue
        paths.append(repo)
        m = re.match(r"ala-ras-build/editorial/(.+)\.json$", repo)
        if m:
            slugs.add(m.group(1))
        m = re.match(r"ala-ras-kol-daqiqa/([^/]+)/index\.html$", repo)
        if m:
            slugs.add(m.group(1))
    return slugs, paths


def in_batch(line, slugs, paths):
    for s in slugs:
        if s and s in line:
            return True
    for p in paths:
        if p and p in line:
            return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--map", required=True)
    ap.add_argument("--max-report", type=int, default=12)
    a = ap.parse_args()
    slugs, paths = batch_keys(a.map)
    if not slugs and not paths:
        print("gates_push: خريطة الدفعة فاضية — مفيش حاجة تتقاس، ومفيش دفعة أصلاً")
        return 1
    # البوابات بتحل الصور من خلال symlink اسمه site؛ وخريطة الدفع بتتبني بعد شيله،
    # فكانت gate_images بتقول missing_file لكل صورة. بنعمله هنا ونشيله بعدين لو إحنا اللي عملناه.
    _site = os.path.join(ROOT, "site")
    _made_link = False
    if not os.path.exists(_site):
        try:
            os.symlink("../ala-ras-kol-daqiqa", _site)
            _made_link = True
        except Exception:
            pass
    blockers, report = [], []
    for name, cmd in GATES:
        if not os.path.exists(os.path.join(ROOT, cmd[1])):
            report.append((name, "البوابة مش موجودة: %s" % cmd[1]))
            continue
        if name == "redated" and not slugs:
            report.append((name, "اتخطّت: الدفعة مالهاش سجلات — مفيش مصدر جديد يتفحص"))
            continue
        if name == "quotes" and not slugs:
            # دفعة بلا سجلات (سجل دورة، خريطة، صورة): مفيش اقتباس جديد يتقاس، ولفّ الأرشيف هنا
            # هو اللي كان بيعلّق الدفع بلا سبب.
            report.append((name, "اتخطّت: الدفعة مالهاش سجلات — مفيش اقتباس جديد"))
            continue
        _env = dict(os.environ)
        # 2026-12-31 14:44: بوابة page_requirements لازم تقيس صفحات الدفعة بس. من غير
        # الخريطة كانت بتقرا `git status` وتعدّ صفحات متعدّلة عند وكلاء تانيين «دفعة».
        if a.map:
            _env["PUSH_MAP"] = a.map
        if name == "redated":
            _env["REDATED_SLUGS"] = ",".join(sorted(slugs))
        if name == "quotes":
            # أمر main ٢٩/١٢ ٠٥:٢٤ — بوابة الاقتباس تقيس سجلات الدفعة بس، والأرشيف له تدقيق يومي.
            _env["QUOTE_SLUGS"] = ",".join(sorted(slugs))
        if name == "images":
            # ١/١ ٠٦:١٠ — بوابة الصور كانت بتحسب دفعة من الشجرة (السجلات اللي لسه ملهاش صفحة)،
            # فسجلات وكلاء تانيين بلا صفحة كانت بتوقف دفعي. الدفعة = خريطة الدفع.
            _env["ALA_BATCH_SLUGS"] = ",".join(sorted(slugs))
        try:
            out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                                 timeout=420, env=_env).stdout
        except subprocess.TimeoutExpired:
            blockers.append((name, "البوابة عدّت المهلة — قياس ناقص ومش حكم"))
            continue
        for ln in out.splitlines():
            s = ln.strip()
            if not s or not re.search(r"✗|FAIL|مشكلة|problems|NOT_FOUND|unverified", s):
                continue
            # سطر «0 problems» مش مشكلة — كان بيتطبع في التقرير كأنه حاجة.
            if re.search(r"\b0 problems\b|0 hit", s):
                continue
            if in_batch(s, slugs, paths):
                # صفحة لسه ما اتنشرتش مستحيل تكون في الخريطة المجمّعة المعلنة في robots.txt.
                # لو مش مخدومة ٢٠٠ دلوقتي، السطر تقرير لحد ما تنشر؛ ولو مخدومة وبلا إعلان، حاجز.
                if "missing_from_declared_sitemap" in s:
                    import urllib.request as _u
                    _url = s.split()[-1]
                    _live = 0
                    try:
                        _rq = _u.Request(_url, method="HEAD")
                        _live = _u.urlopen(_rq, timeout=10).status
                    except Exception:
                        _live = 0
                    if _live != 200:
                        report.append((name, s + " — الصفحة لسه مش مخدومة، الإعلان بييجي بعد النشر"))
                        continue
                blockers.append((name, s))
            elif s not in [r for _, r in report]:
                report.append((name, s))
    print("gates_push: الدفعة %d سلاج · %d ملف" % (len(slugs), len(paths)))
    if blockers:
        print("\n== حاجز (جوه الدفعة — يوقف الدفع) ==")
        for n, s in blockers[:40]:
            print("  [%s] %s" % (n, s[:180]))
    if report:
        print("\n== تقرير (الشجرة، مش حاجز) — %d سطر ==" % len(report))
        for n, s in report[:a.max_report]:
            print("  [%s] %s" % (n, s[:180]))
        if len(report) > a.max_report:
            print("  … و%d سطر كمان" % (len(report) - a.max_report))
    if _made_link:
        try:
            os.unlink(_site)
        except Exception:
            pass
    if blockers:
        print("\ngates_push: %d حاجز في الدفعة — مفيش دفع" % len(blockers))
        return 1
    print("\ngates_push: 0 حاجز في الدفعة · %d سطر تقرير على الشجرة (مش حاجز)" % len(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
