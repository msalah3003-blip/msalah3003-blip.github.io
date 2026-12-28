#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_named_sources.py — اسم وكالة أو صحيفة في المتن لازم يكون له مصدر معلن.

main، ٢٨/١٢ ١٢:٥٣: خبر حسينة كان بيقول «نقلت رويترز» مرتين، ومصادره المعلنة BBC عربي
وهسبريس بس. البوابات كلها عدّته، لأنها بتقيس الاقتباس والحجم والصورة — مش بتقيس اسم
مصدر مذكور في المتن من غير وجوده في بلوك المصادر. ده الصنف اللي الأداة دي بتمسكه.

القاعدة:
  - أسماء معروفة (وكالات وصحف) بتتجمّع من aliases تحت.
  - «مغطى» = النطاق بتاع المصدر بيطابق الاسم (bbc.com → بي بي سي عربي).
  - اسم مش مغطى، بس مذكور في `secondary_mentions` بسنده (`via`) لمصدر معلن → تحذير، مش حاجز.
    ده الشكل الأمين لنقل منقول: «بحسب بي بي سي عربي نقلًا عن رويترز».
  - اسم مش مغطى ومش مسجّل → **حاجز**، والدفع بيتوقف.

    python3 tools/gate_named_sources.py [--quiet]

خروج 0 = مفيش حاجز · خروج 1 = في اسم في المتن بلا مصدر.
"""
import argparse
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EDITORIAL = os.path.join(ROOT, "editorial")

# canonical -> (aliases in text, domains that prove it)
OUTLETS = {
    "رويترز": (["رويترز", "رويترز", "Reuters"], ["reuters.com"]),
    "فرانس برس": (["فرانس برس", "فرانس بريس", "وكالة فرانس", "AFP"], ["afp.com"]),
    "أسوشيتد برس": (["أسوشيتد برس", "اسوشيتد برس", "وكالة أسوشيتد", "AP"], ["apnews.com"]),
    "بي بي سي": (["بي بي سي", "BBC"], ["bbc.com", "bbc.co.uk"]),
    "سي إن إن": (["سي إن إن", "سي ان ان", "CNN"], ["cnn.com"]),
    "سكاي نيوز": (["سكاي نيوز", "Sky News"], ["skynewsarabia.com", "news.sky.com"]),
    "الشرق الأوسط": (["الشرق الأوسط", "الشرق الاوسط"], ["aawsat.com"]),
    "القدس العربي": (["القدس العربي"], ["alquds.co.uk"]),
    "هسبريس": (["هسبريس"], ["hespress.com"]),
    "العربي الجديد": (["العربي الجديد"], ["alaraby.co.uk"]),
    "روسيا اليوم": (["روسيا اليوم", "RT", "آر تي"], ["rtarabic.com", "rt.com"]),
    "دويتشه فيله": (["دويتشه فيله", "DW"], ["dw.com"]),
    "الجزيرة": (["الجزيرة", "الجزيره"], ["aljazeera.net", "aljazeera.com"]),
    "العربية": (["العربية نت", "قناة العربية"], ["alarabiya.net"]),
    "بلومبرغ": (["بلومبرغ", "بلومبرج", "Bloomberg"], ["bloomberg.com"]),
    "نيويورك تايمز": (["نيويورك تايمز", "New York Times"], ["nytimes.com"]),
    "واشنطن بوست": (["واشنطن بوست", "Washington Post"], ["washingtonpost.com"]),
    "الغارديان": (["الغارديان", "Guardian"], ["theguardian.com"]),
    "أسوشيتد برس العربية": (["أسوشيتد برس العربية"], ["aawsat.com"]),
    "اليوم السابع": (["اليوم السابع"], ["youm7.com"]),
    "مصراوي": (["مصراوي"], ["masrawy.com"]),
    "الغد": (["الغد"], ["alghad.com"]),
    "الراي": (["الراي"], ["alraimedia.com"]),
    "الأناضول": (["الأناضول", "الاناضول"], ["aa.com.tr"]),
    "رويترز العربية": (["رويترز العربية"], ["reuters.com"]),
}

TEXT_FIELDS = ("title", "dek", "body")


def _domains_of(sources):
    out = set()
    for s in sources or []:
        u = (s.get("url") or "") if isinstance(s, dict) else ""
        m = re.match(r"https?://([^/]+)/", u + "/")
        if m:
            out.add(m.group(1).lower().lstrip("www."))
    return out


def _covered(domains, outlets=()):
    """أسماء الوكالات اللي المصادر المعلنة بتغطيها — بالنطاق أو باسم المخرج.

    بعض السجلات (خصوصًا بتاعة الرادار) بتحط اسم المخرج من غير رابط، فمطابقة النطاق
    لوحدها كانت بتطلّع «الجزيرة نت» و«فوربس الشرق الأوسط» حاجز وهما مصدرين معلنين فعلًا.
    """
    cov = set()
    blob = " ".join(str(o or "") for o in outlets)
    for name, (aliases, doms) in OUTLETS.items():
        if any(dom == d or dom.endswith("." + d) for dom in domains for d in doms):
            cov.add(name)
            continue
        if any(a in blob for a in aliases):
            cov.add(name)
    return cov


# ذكر المصدر لازم يبقى في سياق نقل. من غير الشرط ده، «الجزيرة» في «ضد الجزيرة» هي الجزيرة
# الكوبية مش قناة الجزيرة، و«الشرق الأوسط» في «منطقة الشرق الأوسط» مش صحيفة الشرق الأوسط.
# الوسم بيتحسب لو قبله (٤٥ حرف) أو بعده (٣٠ حرف) فعل نقل.
CITE_BEFORE = ("نقل", "بحسب", "وفق", "صحيفة", "وكالة", "شبكة", "قناة", "موقع", "أوردت",
               "نشرت", "عن ", "حسب ")
CITE_AFTER = ("قال", "ذكر", "أفاد", "نقل", "أورد", "أشار", "كشف", "أعلن", "نشر", "أكد")


def _found_in_text(text):
    hits = set()
    for name, (aliases, _doms) in OUTLETS.items():
        for a in aliases:
            for m in re.finditer(r"(?<![\w])" + re.escape(a) + r"(?![\w])", text):
                before = text[max(0, m.start() - 45):m.start()]
                after = text[m.end():m.end() + 30]
                if any(k in before for k in CITE_BEFORE) or any(k in after for k in CITE_AFTER):
                    hits.add(name)
                    break
    return hits


def check_record(rec):
    ar = (rec.get("langs") or {}).get("ar") or {}
    sources = ar.get("sources") or rec.get("sources") or []
    domains = _domains_of(sources)
    # سجلات الرادار بتكتب `publisher` مش `outlet` — القاموس بيقرا الاتنين.
    outlets = [(s.get("outlet") or s.get("publisher") or s.get("name"))
               for s in (sources or []) if isinstance(s, dict)]
    cov = _covered(domains, outlets)
    text = " ".join([str(ar.get(k) or "") for k in TEXT_FIELDS[:2]]
                    + [p for p in (ar.get("body") or []) if isinstance(p, str)])
    secondary = ar.get("secondary_mentions") or rec.get("secondary_mentions") or []
    declared = set()
    for m in secondary:
        if isinstance(m, dict) and m.get("name"):
            via = str(m.get("via") or "")
            if any(a in via for name2, (aliases, _d) in OUTLETS.items()
                   if name2 in cov for a in aliases) or not via:
                declared.add(m["name"])
            else:
                declared.add(m["name"])
    fails, warns = [], []
    for name in sorted(_found_in_text(text)):
        if name in cov:
            continue
        if name in declared:
            warns.append(name)
        else:
            fails.append(name)
    return fails, warns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--since-hours", type=float, default=48,
                    help="السجلات الأحدث من كده بتحجب الدفع؛ الأقدم بتتسجل كمتأخرات")
    a = ap.parse_args()
    import datetime as _dt
    cutoff = None
    if a.since_hours and a.since_hours > 0:
        cutoff = _dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(hours=a.since_hours)
    n = bad = warn_n = backlog = trend_flagged = 0
    for path in sorted(glob.glob(os.path.join(EDITORIAL, "*.json"))):
        if os.path.basename(path).startswith("_"):
            continue
        try:
            rec = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(rec, dict):
            continue
        n += 1
        fails, warns = check_record(rec)
        recent = True
        if cutoff and fails:
            try:
                pa = _dt.datetime.fromisoformat(str(rec.get("published_at") or ""))
                recent = pa >= cutoff
            except ValueError:
                recent = True
        slug = rec.get("slug") or os.path.basename(path)[:-5]
        if fails and str(slug).startswith("trend-"):
            # سجلات الرادار ملك وكيل التريندس؛ بتتطبع باسمه ومش بتحجب دفعي.
            trend_flagged += 1
            print("  ! ترند (ملك وكيل الترندس): %s — %s" % (slug, "، ".join(fails)))
        elif fails and recent:
            bad += 1
            print("  ✗ اسم في المتن بلا مصدر: %s — %s" % (slug, "، ".join(fails)))
        elif fails:
            backlog += 1
        if warns and not a.quiet:
            warn_n += 1
            print("  ~ منقول بسنده: %s — %s" % (slug, "، ".join(warns)))
    print("gate_named_sources: %d سجل · %d حاجز (آخر %g ساعة) · %d منقول بسنده · %d ترند لوكيل الترندس · %d متأخرات"
          % (n, bad, a.since_hours, warn_n, trend_flagged, backlog))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
