#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_depth.py — صفحة من غير تقرير حقيقي مش بتاخد رابط.

الباني عنده حد أدنى: 1000 حرف متن. الدورة مكانتش بتفحصه، فكتبنا سجلات الباني بيرفضها،
والصفحات القديمة فضلت على الشجرة بعدد مختلف عن العداد. القاعدة دلوقتي في مكان واحد:
سجل جديد تحت الحد = الدورة بتقف. السجلات اللي اتكتبت قبل القاعدة وقاعدة في MIGRATION
بتتحسب «قيد التوسيع» لحد ما تتكتب من أول وجديد، وساعتها اسمها بيتشال من القايمة.

    python3 tools/gate_depth.py            # يفحص ويفشل لو فيه سجل جديد تحت الحد
    python3 tools/gate_depth.py --list     # كل السجلات وطولها
"""
import argparse
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FLOOR = 1000  # نفس رقم الباني (DEPTH_FLOOR في gen.py) — رقم واحد في مكان واحد

# اللي اتكتب قبل ما القاعدة تتحوّل لبوّابة. كل واحد بيتشال من هنا لما يتوسّع.
MIGRATION = set()   # 2026-12-25: القايمة اتفرغت — كل اللي كان فيها عدّى 1000 حرف


def body_len(rec):
    ar = (rec.get("langs") or {}).get("ar") or {}
    return sum(len(p or "") for p in (ar.get("body") or []))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    rows, fails, pending = [], [], []
    paths = (sorted(glob.glob(os.path.join(ROOT, "src", "editorial", "*.json")))
             + sorted(glob.glob(os.path.join(ROOT, "editorial", "*.json"))))
    # السجلات في مكانين حسب اللي بيشغّل. قبل كده البوّابة كانت بتقرا src/editorial بس،
    # تلاقي صفر سجل، وتطبع «0 تحت الحد» — يعني بوابة بتقول أخضر وهي مش فاتحة حاجة.
    for p in paths:
        rec = json.load(open(p, encoding="utf-8"))
        if not isinstance(rec, dict):
            continue
        # مثال الشكل مش سجل منشور: الباني وفاحص الاقتباس بيتخطّوه بـkind، والبوّابة كانت
        # بتعدّه «تحت الحد» وتفشل على ملف توثيق. نفس القاعدة في المكانين.
        if str(rec.get("kind") or "").startswith("example"):
            continue
        n = body_len(rec)
        rows.append((rec["slug"], n))
        if n >= FLOOR:
            continue
        if rec["slug"] in MIGRATION:
            pending.append((rec["slug"], n))
        else:
            fails.append((rec["slug"], n))
    if a.list:
        for slug, n in sorted(rows, key=lambda r: r[1]):
            print("  %-52s %5d" % (slug[:52], n))
        return 0
    # أمر main ٢٩/١٢ ١٨:١٥: اللي في الدفعة حاجز، والباقي تقرير بالاسم.
    # سجل قديم قصير منشور من قبل مش سبب لوقف دورة بتاعة خبر جديد.
    batch_env = (os.environ.get("ALA_BATCH_SLUGS") or "").strip()
    if batch_env:
        batch = {x.strip() for x in batch_env.split(",") if x.strip()}
    else:
        site_dir = os.path.join(ROOT, "site")
        batch = {slug for slug, _ in fails if not os.path.isdir(os.path.join(site_dir, slug))}
    blockers = [(s, n) for s, n in fails if s in batch]
    legacy = [(s, n) for s, n in fails if s not in batch]
    for slug, n in pending:
        print("  · قيد التوسيع %-44s %4d/%d" % (slug[:44], n, FLOOR))
    for slug, n in blockers:
        print("  ✗ تحت الحد %-46s %4d/%d" % (slug[:46], n, FLOOR))
    if legacy:
        print("  · %d سجل قديم تحت الحد (تقرير، مش حاجز): %s"
              % (len(legacy), ", ".join(s for s, _ in legacy[:6])))
    fails = blockers
    if not (rows or fails or pending):
        print("  ✗ البوابة ما فحصتش ولا سجل — المسار غلط أو السجلات مش موجودة")
        return 1
    print("  · %d سجل · %d حاجز في الدفعة · %d قيد التوسيع · %d تقرير على الشجرة"
          % (len(rows), len(fails), len(pending), len(legacy)))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
