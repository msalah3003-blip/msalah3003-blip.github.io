#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""single_source_gate.py — متى ينشر كلستر بنطاق واحد (main، ٢٦/١٢).

القاعدة اللي كانت: النشر محتاج نطاقين مستقلين. المشكلة إن التغطية المتقاطعة على حدث واحد
بتبقى نادرة في ساعات معيّنة، فالقاعدة بتمنع النشر اليومي كله. main عدّلها مش لغاها:

  B1  الكلستر بنطاق واحد.
  B2  ثلاثة عناصر مستقلة على الأقل من نفس النطاق على نفس الحدث (روابط مختلفة).
  B3  النطاق في الشريحة الأولى من الثقة (data/source-tiers.json).
  B4  سكور الكلستر ≥ 8.0.
  B5  عنصر واحد بنطاق واحد في اليوم — لو اتنشر واحد، الباقي النهاردة لازم نطاقين.
  B6  لو آخر نشر النهاردة كان بنطاق واحد، العنصر اللي بعده لازم نطاقين مهما كان.

    python3 tools/single_source_gate.py                 # يطبع المرشحين والسبب لكل رفض
    python3 tools/single_source_gate.py --json

خروج 0 = فيه مرشح مؤهل (بيطبع الـid والرابط)، خروج 1 = مفيش. المدخل الفاضي مش نجاح.
"""
import argparse
import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
QUEUE = os.path.join(ROOT, "data", "queue.json")
TIERS = os.path.join(ROOT, "data", "source-tiers.json")
LOG = os.path.join(ROOT, "data", "cycle-log.jsonl")
CAIRO = dt.timezone(dt.timedelta(hours=2))
MIN_ITEMS = 3
MIN_SCORE = 8.0


def today():
    return dt.datetime.now(CAIRO).date().isoformat()


def networks():
    """نطاق → شبكة. أي نطاق مش في الخريطة شبكته نفسه."""
    try:
        d = json.load(open(TIERS, encoding="utf-8"))
    except Exception:
        return {}
    return {str(k).strip().lower(): str(v).strip().lower()
            for k, v in (d.get("networks") or {}).items()}


def net_of(dom, netmap):
    d = (dom or "").strip().lower()
    if d.startswith("www."):
        d = d[4:]
    return netmap.get(d, d)


def tier1():
    try:
        d = json.load(open(TIERS, encoding="utf-8"))
    except Exception:
        return set(), "مفيش ملف شرائح (data/source-tiers.json) — القاعدة B3 بتفشل مقفولة"
    return set(d.get("tier1") or []), ""


def single_source_today():
    """عدد عناصر النطاق الواحد اللي اتنشرت النهاردة، من سجل الدورات."""
    n = 0
    try:
        for line in open(LOG, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if str(r.get("at", ""))[:10] != today():
                continue
            if r.get("single_source"):
                n += max(1, len(r.get("published") or []))
    except OSError:
        pass
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--queue", default=QUEUE)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    q = json.load(open(a.queue, encoding="utf-8"))
    clusters = q.get("clusters") or []
    t1, t1err = tier1()
    used = single_source_today()
    netmap = networks()
    for c in clusters:
        nets = {net_of(d, netmap) for d in (c.get("domains") or [])}
        c["networks"] = sorted(nets)
        c["n_networks"] = len(nets)
    if not clusters:
        print("بناء مرفوض: طابور الكلسترز فاضي — مفيش مدخل، ومفيش قرار نشر يتاخد على مدخل فاضي")
        return 1

    eligible, rejected = [], []
    for c in clusters:
        why = []
        if c.get("n_networks", c.get("n_domains")) != 1:
            continue                      # متعدد النطاقات مساره التاني، مش البوابة دي
        items = c.get("items") or []
        links = {i.get("link") for i in items if i.get("link")}
        if len(links) < MIN_ITEMS:
            why.append("B2: %d عنصر مستقل (الحد %d)" % (len(links), MIN_ITEMS))
        dom = (c.get("domains") or [""])[0]
        if t1 and dom not in t1:
            why.append("B3: %s مش في الشريحة الأولى" % dom)
        elif not t1:
            why.append("B3: " + t1err)
        if float(c.get("score") or 0) < MIN_SCORE:
            why.append("B4: سكور %.1f (الحد %.1f)" % (float(c.get("score") or 0), MIN_SCORE))
        if used >= 1:
            why.append("B5: اتنشر عنصر بنطاق واحد النهاردة (%d) — الباقي لازم نطاقين" % used)
        if why:
            rejected.append((c.get("id"), c.get("title", "")[:44], dom, why))
        else:
            eligible.append(c)

    print("· %d كلستر · %d بنطاق واحد · الشريحة الأولى %d نطاق · بنطاق واحد اتنشر النهاردة %d"
          % (len(clusters),
             sum(1 for c in clusters if c.get("n_networks", c.get("n_domains")) == 1), len(t1), used))
    print("· البار: ≥%d عنصر مستقل من نفس النطاق على نفس الحدث · نطاق شريحة أولى · سكور ≥%.1f · عنصر واحد باليوم"
          % (MIN_ITEMS, MIN_SCORE))
    for e in eligible:
        print("  ✓ %s · %s · %s · سكور %.1f · %d عنصر"
              % (e.get("id"), (e.get("domains") or [""])[0], e.get("title", "")[:40],
                 float(e.get("score") or 0), len(e.get("items") or [])))
    if not eligible:
        top = sorted(rejected, key=lambda r: -len(r[3]))[:3]
        for cid, title, dom, why in top:
            print("  ✗ %s · %s · %s — %s" % (cid, dom, title, "; ".join(why)))
    print("· مؤهل: %d" % len(eligible))
    if a.json:
        print(json.dumps({"eligible": [c.get("id") for c in eligible],
                          "used_today": used, "min_items": MIN_ITEMS,
                          "min_score": MIN_SCORE}, ensure_ascii=False))
    return 0 if eligible else 1


if __name__ == "__main__":
    sys.exit(main())
