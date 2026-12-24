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
MIGRATION = {
    "alexandria-ai-heritage-forum", "anthropic-stock-nasdaq-100-slide",
    "giza-zoo-orman-tourism-plan", "google-ftc-schools-ai-toggle",
    "musk-spacex-2-8b-trump-accounts", "openai-codex-researcher-decisions",
    "ramp-3b-round-78b-valuation", "roblox-ftc-child-safety-lawsuit",
    "sisi-end-evening-school-shifts-2029", "starship-flight-16-ship-catch",
    "waraq-ai-safety-videos-egypt", "wfp-yemen-malnutrition-generation",
    "mohamed-mounir-death-aswan", "nadella-ai-lowers-cyberattack-barrier",
}


def body_len(rec):
    ar = (rec.get("langs") or {}).get("ar") or {}
    return sum(len(p or "") for p in (ar.get("body") or []))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    rows, fails, pending = [], [], []
    for p in sorted(glob.glob(os.path.join(ROOT, "src", "editorial", "*.json"))):
        rec = json.load(open(p, encoding="utf-8"))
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
    for slug, n in pending:
        print("  · قيد التوسيع %-44s %4d/%d" % (slug[:44], n, FLOOR))
    for slug, n in fails:
        print("  ✗ تحت الحد %-46s %4d/%d" % (slug[:46], n, FLOOR))
    print("  · %d سجل · %d تحت الحد · %d قيد التوسيع"
          % (len(rows), len(fails), len(pending)))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
