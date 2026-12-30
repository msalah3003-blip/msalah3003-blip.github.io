#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""postrender_dup.py — compare a freshly published page with the pages before it.

2026-12-30 17:40 (main): فحص التكرار وقت الفيد بيقارن صف لسه ما اتنشرش بعنوان مخطط، فبيسيب
صفحتين لنفس القصة (المقيس: عنوان الصف «صدارة وانقلاب…» مقابل عنوان الصفحة المنشورة
«190 مباراة و75 انتصاراً…» = تشابه 0.06). المقارنة الصح بعد الرندر: صفحة بصفحة.

عتبتان:
  * تشابه >= 0.5  -> الصفحة الأقدم تاخد canonical على الأحدث، وتتسجل في الليدجر (action=auto).
  * 0.2 - 0.5     -> بلاغ بس (action=report)، مفيش أي تعديل.
  * مفيش مسح ولا تعديل على المتن — قانون محمد.

الليدجر: ala-ras-build/data/auto-canonical.json — وgen.py بيقراه ويكتب العدّاد في status.json.

    python3 empire-app/tools/postrender_dup.py --hours 24
    python3 empire-app/tools/postrender_dup.py --hours 24 --apply   # يكتب الـcanonical في seo.json
"""
import argparse
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
EDITORIAL = os.path.join(ROOT, "ala-ras-build", "editorial")
SEO = os.path.join(ROOT, "ala-ras-build", "tools", "seo.json")
LEDGER = os.path.join(ROOT, "ala-ras-build", "data", "auto-canonical.json")
BASE = "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/"
AUTO = 0.5
REPORT = 0.2
COMPARE_N = 20
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_STOP = {"في", "من", "على", "عن", "إلى", "الى", "مع", "بعد", "قبل", "بين", "أن", "إن",
         "هذا", "هذه", "ذلك", "التي", "الذي", "كل", "ما", "لا", "لم", "قد", "كان", "كانت",
         "the", "and", "for", "with", "that", "this", "from"}


def tokens(title):
    t = str(title or "").translate(_DIGITS)
    t = "".join(c if (c.isalnum() or c.isspace()) else " " for c in t)
    return set(w for w in t.split() if len(w) > 2 and w not in _STOP)


def overlap(a, b):
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / float(len(ta | tb))


def load_records():
    rows = []
    try:
        names = sorted(os.listdir(EDITORIAL))
    except OSError:
        return rows
    for fn in names:
        if not fn.endswith(".json"):
            continue
        try:
            r = json.load(open(os.path.join(EDITORIAL, fn), encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(r, dict):
            continue
        ar = (r.get("langs") or {}).get("ar") or {}
        if not ar.get("title"):
            continue
        try:
            when = datetime.datetime.fromisoformat(str(r.get("published_at")).replace("Z", "+00:00"))
        except Exception:
            when = None
        rows.append({"slug": r.get("slug"), "title": ar["title"], "published_at": r.get("published_at"),
                     "when": when})
    rows.sort(key=lambda x: (x["when"] or datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)))
    return rows


def find_pairs(rows, hours=24, compare_n=COMPARE_N):
    """(older, newer, overlap) for every recent page and the pages published before it."""
    if not rows:
        return []
    now = rows[-1]["when"] or datetime.datetime.now(datetime.timezone.utc)
    cutoff = now - datetime.timedelta(hours=hours)
    out = []
    for i, row in enumerate(rows):
        if row["when"] and row["when"] < cutoff:
            continue
        for prev in rows[max(0, i - compare_n):i]:
            ov = overlap(prev["title"], row["title"])
            if ov >= REPORT:
                out.append((prev, row, round(ov, 3)))
    return out


def write_ledger(rows):
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with open(LEDGER, "w", encoding="utf-8") as f:
        json.dump({"generated_at": datetime.datetime.now(datetime.timezone.utc)
                   .replace(microsecond=0).isoformat().replace("+00:00", "Z"),
                   "rows": rows}, f, ensure_ascii=False, indent=1)
        f.write("\n")


def apply_canonical(pairs):
    """Only the >= AUTO pairs get a canonical, and it goes on the OLDER page."""
    if not pairs:
        return 0
    doc = json.load(open(SEO, encoding="utf-8"))
    pages = doc.setdefault("pages", {})
    wrote = 0
    for older, newer, ov in pairs:
        key = "%s/index.html" % older["slug"]
        entry = pages.get(key) or {}
        if entry.get("canonical"):
            continue                      # a human decision already exists — never overwrite it
        entry["canonical"] = BASE + str(newer["slug"]) + "/"
        entry["reason"] = ("auto: same story, titles overlap %.2f with %s" % (ov, newer["slug"]))
        pages[key] = entry
        wrote += 1
    if wrote:
        with open(SEO, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.write("\n")
    return wrote


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=int, default=24)
    ap.add_argument("--apply", action="store_true", help="write the >=0.5 canonicals into seo.json")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    rows = load_records()
    pairs = find_pairs(rows, hours=a.hours)
    auto = [p for p in pairs if p[2] >= AUTO]
    report = [p for p in pairs if REPORT <= p[2] < AUTO]
    wrote = apply_canonical(auto) if a.apply else 0
    write_ledger([{"older": o["slug"], "newer": n["slug"], "overlap": ov,
                   "action": "auto" if ov >= AUTO else "report"}
                  for o, n, ov in pairs])
    if not a.quiet:
        print("postrender_dup: %d pairs — auto(>=%.1f)=%d · report(%.1f-%.1f)=%d · canonicals written=%d"
              % (len(pairs), AUTO, len(auto), REPORT, AUTO, len(report), wrote))
        for o, n, ov in pairs[:10]:
            print("   %.3f  %s  <-  %s" % (ov, (o["slug"] or "")[:44], (n["slug"] or "")[:44]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
