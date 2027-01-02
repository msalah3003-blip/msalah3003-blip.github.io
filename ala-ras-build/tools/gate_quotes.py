#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_quotes.py — same gate the repo runs: a quote that is not in its cited page blocks publishing.

Runs tools/quotecheck.py (the repo's own checker, paths adapted) and exits 1 when any record is
NOT_FOUND, unverified_fetch or BODY_OVERLAP. gen.py does exactly this inside the repo, so the
local cycle now measures with the same ruler instead of a weaker one.

    python3 tools/gate_quotes.py
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BAD = ("NOT_FOUND", "unverified_fetch", "BODY_OVERLAP")


def main():
    import time
    audit_path = os.path.join(ROOT, "data", "quote-audit.json")
    started = time.time() - 2
    # الفاحص بيسقّف نفسه من QUOTE_CAP. من غير تمريره كان بياخد ٣٠٠ث (كل السجلات)
    # فالبوّابة تعلّق صامتة — نفس عيب الدورة اللي اتصلح ٢٩/١٢ ١٨:٠٧، بس في خطوة تانية.
    _cap = int(os.environ.get("QUOTE_CAP", "60"))
    _env = dict(os.environ, QUOTE_CAP=str(_cap))
    # الفحص اللي قبله في نفس الدورة بيكتب نفس الملف. إعادة تشغيله كانت بتاكل ٢٥ ثانية
    # زيادة في كل دورة (قاسها ٢٩/١٢ ١٨:١٨: خطوتين × ٢٥ث). ملف أحدث من دقيقتين = فحص طازة.
    if os.path.exists(audit_path) and (time.time() - os.path.getmtime(audit_path)) < 120:
        print("  · بستخدم ملف الفحص الطازة (%dث)" % int(time.time() - os.path.getmtime(audit_path)))
        return _judge(audit_path)
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "quotecheck.py")],
                           capture_output=True, text=True, timeout=_cap + 20, env=_env)
    except subprocess.TimeoutExpired:
        print("  ✗ فاحص الاقتباس عدّى سقف %dث واتقتل — الحكم: timeout" % (_cap + 20))
        return 1
    # فاحص وقع وملف قديم = «صفر مشاكل» كذابة: الفاحص بيموت بكود 1، والبوّابة كانت بتقرا
    # ملف الجولة اللي قبله. الملف لازم يكون اتكتب في الجولة دي، وإلا البوّابة بتقف.
    if os.path.exists(audit_path) and os.path.getmtime(audit_path) < started:
        err = (r.stderr or "").strip().splitlines()
        print("  ✗ الفاحص ما كتبش data/quote-audit.json في الجولة دي — الحكم قديم، مش نظيف")
        if err:
            print("     " + err[-1][:200])
        return 1
    # فاحص بيقع مش فاحص ناجح: لو الملف مش اتكتب من جديد، البوّابة بتقف بدل ما تقرا حكم قديم
    if r.returncode not in (0, 1):
        print("  ✗ فاحص الاقتباس وقع: " + (r.stderr or r.stdout or "")[-300:])
        return 1
    return _judge(audit_path)


def _judge(audit_path):
    import time
    audit = os.path.join(ROOT, "data", "quote-audit.json")
    if not os.path.exists(audit):
        print("  ! مفيش data/quote-audit.json — الفحص ما اشتغلش")
        return 1
    rows = json.load(open(audit, encoding="utf-8"))
    # ملف فحص فاضي مش «كل حاجة تمام»: معناه الفاحص ما شافش السجلات.
    import glob as _g
    recs = (_g.glob(os.path.join(ROOT, "src", "editorial", "*.json"))
            + _g.glob(os.path.join(ROOT, "editorial", "*.json")))
    if not rows and recs:
        print("  ✗ ملف فحص الاقتباس فاضي و%d سجل موجود — البوّابة مش بتقرا حاجة" % len(recs))
        return 1
    # صف أحمر على صفحة منشورة بالفعل = عيب قديم بيتصلّح، ومش سبب لوقف ليلة نشر كاملة.
    # صف أحمر على صفحة لسه هتتنشر = بوابة. الفرق بيتقاس بالملف نفسه: الصفحة موجودة على الموقع
    # ولا لأ. القاعدة دي بتخلّي البوّابة تحبس السجل مش الجولة، ومحتاجة صاحب الصف يتصلّح
    # بدل ما تخلّي الوكيل يشغّل الخطوات بإيده (وده اللي ضيّع خطوة from_editorial مرة).
    site = os.path.join(ROOT, "site")
    if not os.path.isdir(site):
        # اللينك بيروح وقت الدفع (مش بينفع يفضل في الشجرة)، والبوّابة لازم تلاقي الموقع
        # المنشور على أي حال — وإلا كل صف يبان «لسه هيتنشر» وتوقف الجولة على صف مش بتاعها.
        alt = os.path.abspath(os.path.join(ROOT, "..", "ala-ras-kol-daqiqa"))
        if os.path.isdir(alt):
            site = alt
    def _published(slug):
        return os.path.exists(os.path.join(site, slug, "index.html"))
    # صف بلا سجل = يتيم: السجل اتمسح/اتغيّر اسمه والصف فضل. مش عيب في محتوى، ومش بوابة.
    import glob as _gg
    _have = {os.path.basename(f)[:-5] for f in (_gg.glob(os.path.join(ROOT, "editorial", "*.json"))
                                                + _gg.glob(os.path.join(ROOT, "src", "editorial", "*.json")))}
    # ٢/١ ١٣:٢٠ (main): «data/hold/ مش محترم» — السجل المحتجز كان بيرجع لـeditorial/ كل دورة
    # ويوقف الدورة للأبد. الحجز بقى بيتحسب هنا كمان، مش في cycle.py بس: أي slug في data/hold
    # مايتعدّش في البوّابة ولا يحجب دفعة، لحد ما يترجّع بيد صاحبه.
    _hold = {os.path.basename(f)[:-5] for f in _gg.glob(os.path.join(ROOT, "data", "hold", "*.json"))}
    if _hold:
        _before = len(rows)
        rows = [x for x in rows if x.get("slug") not in _hold]
        if _before != len(rows):
            print("  · %d صف محتجز في data/hold — متخطّى" % (_before - len(rows)))
    _orphans = [x for x in rows if x.get("slug") and x.get("slug") not in _have]
    if _orphans:
        print("  · %d صف لسجل مش موجود (يتيم) — متخطّى: %s"
              % (len(_orphans), ", ".join(sorted({x["slug"] for x in _orphans})[:3])))
    rows = [x for x in rows if not (x.get("slug") and x.get("slug") not in _have)]
    allbad = [x for x in rows if x.get("status") in BAD]
    bad = [x for x in allbad if not _published(x["slug"])]
    known = [x for x in allbad if _published(x["slug"])]
    # المقارنة الناقصة مش إخفاق ومش نجاح: بتتطبع كل جولة باسمها لحد ما تتقارن بكل مصادرها.
    partial = [x for x in rows if x.get("status") == "body_partial"]
    # ٣٠/١٢ ١٢:٠٩ (main): «صفحة مش كل مصادرها اتقرأت ما تعدّيش كـنضيفة». المقارنة الناقصة
    # كانت بتتطبع وتعدّي، والصفحتين اللي فيهم متن منسوخ فعلًا (inter-lazio ٣٠ كلمة،
    # zeng-ai-snapteks ٢٨) صفوفهم body_partial — المصدر اللي فيه المقطع ما اتقرأش وقت الفحص.
    # القاعدة الجديدة: سجل **لسه هيتنشر** ومصادره ما اتقرأتش كلها = بيحجب. صفحة منشورة بالفعل
    # بتتبلّغ زي باقي الصفوف الحمرا، عشان عيب قديم ما يوقفش ليلة نشر.
    partial_block = [x for x in partial if not _published(x["slug"])]
    partial_known = [x for x in partial if _published(x["slug"])]
    for x in partial_block:
        if x not in bad:
            bad.append(x)
    # ٣٠/١٢ ١٢:٠٩ (main): سقف الاقتباس ٢٥ كلمة. اقتباس ٥٩ كلمة من اليوم السابع نسخ حتى لو
    # مكتوب عليه مين قاله — الاقتباس المنسوب مش تصريح بنسخ. الأطول بيتقصّر أو يتلخّص،
    # والصفحة اللي لسه هتتنشر بتتحجب لحد ما يتقصّر.
    LONGQ = int(os.environ.get("QUOTE_WORD_CAP", "25"))
    longq = [x for x in rows
             if (x.get("kind") or "") != "body" and (x.get("quote") or "").strip()
             and len((x.get("quote") or "").split()) > LONGQ]
    longq_block = [x for x in longq if not _published(x["slug"])]
    for x in longq_block:
        if x not in bad:
            bad.append(x)
    # main، ٣١/١٢ ٠٤:٤٤: «أي سجل stale يتعاد قبل النشر، مش في الدورة الجاية».
    # القاعدة هنا: أي سجل في الدفعة اللي هتتنشر، آخر قراءة فعلية لاقتباسه/متنه أقدم من ٢٤ ساعة
    # = stale = بيحجب، وبيتعاد فحصه في الدورة المخصصة قبل ما يتنشر.
    import datetime as _dt
    _cut = (_dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    _scoped = {x.strip() for x in (os.environ.get("QUOTE_SLUGS") or "").split(",") if x.strip()}
    stale = []
    for x in rows:
        if _scoped and x.get("slug") not in _scoped:
            continue
        if x.get("status") in BAD:
            continue
        if (x.get("at") or "") < _cut and not _published(x.get("slug", "")):
            stale.append(x)
    for x in stale:
        print("  ✗ stale      %-42s %-2s آخر قراءة فعلية %s"
              % ((x.get("slug") or "")[:42], x.get("lang"), x.get("at") or "مفيش"))
        if x not in bad:
            bad.append(x)
    for x in longq:
        print("  ~ اقتباس طويل %d كلمة (السقف %d) %-40s %-2s%s"
              % (len((x.get("quote") or "").split()), LONGQ, x["slug"][:40], x["lang"],
                 "" if x in longq_block else " — صفحة منشورة: بيتقصّر في أول تحديث"))
    for x in partial:
        print("  ~ متن مقارن جزئياً %-40s %-2s %s/%s مصادر"
              % (x["slug"][:40], x["lang"], x.get("sources_fetched"), x.get("sources_declared")))
    for x in known:
        kind = x.get("kind") or "quote"
        print("  ! %-14s %-46s %-2s %s — صفحة منشورة بالفعل: بتتبلّغ وما بتمنعش الجولة"
              % (x["status"], x["slug"][:46], x["lang"], kind))
    for x in bad:
        kind = x.get("kind") or "quote"
        extra = (" run=%s" % x["longest_run"]) if kind == "body" else ""
        # صف متحوّل من body_partial: الرقم المقاس على المتن القديم، ومتن السجل اتغيّر بعده.
        if kind == "body" and x.get("body_changed_since_run") and x.get("previous_run"):
            extra += " (الجولة اللي فاتت: %s كلمة متصلة، والمتن اتغيّر بعدها)" % x["previous_run"]
        if kind != "body" and x.get("captured") is not None:
            extra += " captured=%d" % x["captured"]
        if x.get("fetch_error"):
            extra += " (%s)" % x["fetch_error"][:70]
        print("  ✗ %-14s %-46s %-2s %s%s" % (x["status"], x["slug"][:46], x["lang"], kind, extra))
    print("  · %d فحص · %d مشكلة بتمنع · %d صف على صفحات منشورة (بيتبلّغ)" % (len(rows), len(bad), len(known)))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
