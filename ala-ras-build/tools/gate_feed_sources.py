#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_feed_sources.py — ملخص الفيد مصدر مساعد، مش مصدر وحيد (main، ٢٨/١٢ ١٩:٢٥).

القاعدة:
  - السجل بيعلّم المصدر المقروء من ملخص فيد بـ `source_kind: "feed_summary"`.
  - صفحة كل مصادرها ملخصات فيد = مرفوضة: الفيد بيدي لقطة، والمقال محتاج تفاصيل.
  - اقتباس حرفي من ملخص فيد = مرفوض: الاقتباس يحتاج نص المقال نفسه.
خروج 0 = نضيف، 1 = حاجز.
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EDITORIAL = os.path.join(ROOT, "editorial")


def main():
    recs = sorted(glob.glob(os.path.join(EDITORIAL, "*.json")))
    fails, rows = [], 0
    n_feed = 0
    for path in recs:
        try:
            rec = json.load(open(path, encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(rec, dict):
            continue
        ar = (rec.get("langs") or {}).get("ar") or {}
        srcs = ar.get("sources") or []
        if not srcs:
            continue
        rows += 1
        feed = [s for s in srcs if isinstance(s, dict) and (s.get("source_kind") or "") == "feed_summary"]
        n_feed += len(feed)
        slug = rec.get("slug") or os.path.basename(path)
        if feed and len(feed) == len(srcs):
            fails.append((slug, "كل المصادر ملخصات فيد (%d) — محتاج نطاق مقروء واحد على الأقل" % len(feed)))
        # main، ٣١/١٢ ٠٠:١١: العدّ من `independent_sources` (نطاقات مقروءة ومختلفة بالمتن)،
        # مش من عدد المصادر المكتوبة. السجلات القديمة اللي مفيهاش الحقل بتتخطى زي ما هي.
        ind = rec.get("independent_sources")
        if isinstance(ind, int) and ind < 2:
            fails.append((slug, "مصدر مستقل واحد بس (%d) — بوابة المصدرين" % ind))
        q = ar.get("quote") or {}
        if q.get("text"):
            outlets = {(s.get("outlet") or "").strip() for s in feed}
            if (q.get("outlet") or "").strip() in outlets:
                fails.append((slug, "اقتباس حرفي من ملخص فيد (%s) — الاقتباس يحتاج نص المقال" % q.get("outlet")))
    for slug, why in fails:
        print("  ✗ %s — %s" % (slug, why))
    print("gate_feed_sources: %d سجل · %d مصدر ملخص فيد · %d حاجز" % (rows, n_feed, len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
