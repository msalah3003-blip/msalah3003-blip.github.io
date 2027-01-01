#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fresh_audit.py — دفعة الفحص النضيف (main، ٣١/١٢ ٠٤:٤٤).

القرار: ٤ دورات فحص نضيف في اليوم (٠٣:٠٠ · ٠٩:٠٠ · ١٥:٠٠ · ٢١:٠٠)، كل واحدة ١٠٧ سجل
بالأقدم فحصًا، فكل الـ٤٢٨ اقتباس يتقروا فعليًا كل ٢٤ ساعة. مفيش فحص نضيف في دورات النشر.

القواعد:
- الاختيار بالأقدم `at` في `data/quote-audit.json` (وقت آخر قراءة فعلية).
- الدفعة اللي ما كملتش: اللي ما اتفحصش بيفضل بأقدم وقت، فالدورة اللي بعدها بتبدأ منه
  أوتوماتيك — مفيش سجل بيتخطى عشان دورة وقعت.
- السجل اللي فشل جلبه بيتعلّم `stale` (بيتعمل جوه quotecheck)، وبوابة النشر بترفضه.

    python3 tools/fresh_audit.py --limit 107
    python3 tools/fresh_audit.py --limit 107 --json
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUDIT = os.path.join(ROOT, "data", "quote-audit.json")
TOTAL_EXPECTED = 428


def load_rows():
    try:
        return json.load(open(AUDIT, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return []


def freshness(rows):
    """(slug -> آخر وقت قراءة فعلية) من صفوف `via=fetched`."""
    last = {}
    for r in rows:
        if r.get("via") != "fetched":
            continue
        slug = r.get("slug")
        at = r.get("at") or ""
        if slug and (slug not in last or at > last[slug]):
            last[slug] = at
    return last


def pick(rows, limit):
    """أقدم السجلات فحصًا. السجل اللي عمره ما اتفحص نضيف = أقدم من الكل."""
    last = freshness(rows)
    slugs = sorted({r.get("slug") for r in rows if r.get("slug")})
    slugs.sort(key=lambda s: (last.get(s, ""), s))
    return slugs[:limit], last


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=107)
    ap.add_argument("--cap", type=int, default=900, help="سقف quotecheck بالثواني")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    all_rows = load_rows()
    # main (٣١/١٢ ٢١:٣٢): السجل اليتيم (صفحته مش موجودة/مسحوبة) بيتشال من الكوربس،
    # مش بيفضل يخلي النسبة أقل من ١٠٠٪ للأبد. quotecheck بيعلّم الصفوف دي `orphan`.
    rows = [r for r in all_rows if not r.get("orphan")]
    dropped = len(all_rows) - len(rows)
    if dropped:
        print("fresh_audit: %d صف يتيم مستبعد (سجله مش في editorial/) — الكوربس %d صف"
              % (dropped, len(rows)))
    batch, last = pick(rows, args.limit)
    if not batch:
        print("fresh_audit: مفيش سجلات في سجل الفحص")
        return 2

    now = dt.datetime.now(dt.timezone.utc)
    oldest = last.get(batch[0], "") or "عمره ما اتفحص نضيف"
    print("fresh_audit: %d سجل في الدفعة · أقدمهم %s · إجمالي %d"
          % (len(batch), oldest, len({r.get("slug") for r in rows})))

    env = dict(os.environ, QUOTE_SLUGS=",".join(batch), QUOTE_CAP=str(args.cap))
    env.pop("QUOTE_FRESH", None)
    p = subprocess.run([sys.executable, os.path.join(HERE, "quotecheck.py"), "--fresh"],
                       cwd=ROOT, env=env, capture_output=True, text=True)

    fresh_line = ""
    for line in (p.stdout or "").splitlines():
        if line.startswith("قراءة فعلية"):
            fresh_line = line
    rows_after = [r for r in load_rows() if not r.get("orphan")]
    last_after = freshness(rows_after)
    all_slugs = {r.get("slug") for r in rows_after if r.get("slug")}
    _cut = (now - dt.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    done_24h = [s for s in all_slugs if last_after.get(s) and last_after[s] >= _cut]
    # main بيعدّ **الاقتباسات** (الصفوف) مش السجلات: «كام اقتباس اتقرا فعليًا من ٤٢٨».
    fresh_rows_24h = sum(1 for r in rows_after
                         if r.get("via") == "fetched" and (r.get("at") or "") >= _cut)

    out = {
        "batch": len(batch),
        "rc": p.returncode,
        "fresh_line": fresh_line,
        "fresh_total_24h": len(done_24h),
        "fresh_rows_24h": fresh_rows_24h,
        "total_rows": len(rows_after),
        "total_slugs": len(all_slugs),
        "expected": TOTAL_EXPECTED,
    }
    if args.json:
        print(json.dumps(out, ensure_ascii=False))
    else:
        print(fresh_line or "(مفيش سطر قراءة فعلية — الفحص ما وصلش للكتابة)")
        # main، ١/١ ٠٣:٢٨: العدّاد لازم يقول الحقيقة في الحالتين — الفرق بين
        # الإجمالي والمقروء فعلًا بيظهر كسطر، مش بيختفي لو rebuild كتب cached.
        _cached = sum(1 for r in rows_after if r.get("via") == "cached")
        if _cached:
            print("fresh_audit: %d صف cached من %d — التغطية بتعدّ fetched بس" % (_cached, len(rows_after)))
        print("fresh_audit: مقروء فعليًا في آخر ٢٤ ساعة: %d اقتباس من %d · %d سجل من %d"
              % (fresh_rows_24h, len(rows_after), out["fresh_total_24h"], out["total_slugs"]))
        if p.returncode != 0:
            print("fresh_audit: quotecheck خرج %d — الدفعة اللي ما كملتش هتبدأ منها الدورة الجاية"
                  % p.returncode)
    return 0


if __name__ == "__main__":
    sys.exit(main())
