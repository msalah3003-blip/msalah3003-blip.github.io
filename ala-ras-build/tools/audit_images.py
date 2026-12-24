#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit_images.py — فحص صور كل السجلات: ترخيص حر فعلاً، ومش جرافيك مصمم.

    python3 tools/audit_images.py                 # تقرير بس
    python3 tools/audit_images.py --fix           # يعيد اختيار اللي بيفشل من كومنز
    python3 tools/audit_images.py --fix --only slug1,slug2

قاعدة الترخيص الحرة: CC0 / ملك عام / CC BY / CC BY-SA، والكريدت ما يقولش «صورة الناشر»
ولا «نسبة ولينك للمقال» — الصور اللي جاية من الناشر مش مرخّصة للنشر، مهما كان شكلها.
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import images as I  # noqa: E402

FREE = re.compile(r"(cc0|cc[- ]by|cc by|public domain|ملك عام|creative commons)", re.I)
PUBLISHER = re.compile(r"(صورة الناشر|نسبة ولينك|بإذن الناشر|حقوق الناشر|courtesy)", re.I)


def verdict(rec):
    img = rec.get("image") or {}
    lic = (img.get("license") or "").strip()
    credit = (img.get("credit") or "").strip()
    problems = []
    if img.get("fallback") or "لوحة بديلة" in lic:
        return []          # اللوحة المصممة بديل مشروع، مش مخالفة ترخيص
    if PUBLISHER.search(lic) or PUBLISHER.search(credit):
        problems.append("publisher_image")
    elif not FREE.search(lic):
        problems.append(f"licence_not_free:{lic or '(none)'}")
    src = img.get("src") or ""
    if not src:
        problems.append("no_image")
    elif not os.path.exists(os.path.join(ROOT, "site", src)):
        problems.append("missing_file")
    elif not img.get("fallback"):
        try:
            from PIL import Image
            im = Image.open(os.path.join(ROOT, "site", src)).convert("RGB")
            sig = I.poster_signals(im)
            hard = [x for x in sig if x.startswith(("text_block", "text_heavy"))]
            if hard or len(sig) >= 3:
                problems.append("not_a_photograph:" + ";".join(sig))
        except Exception as e:  # noqa: BLE001
            problems.append(f"unreadable:{str(e)[:30]}")
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fix", action="store_true")
    ap.add_argument("--only", default="")
    args = ap.parse_args()

    only = {s for s in args.only.split(",") if s}
    recs = []
    for fn in sorted(os.listdir(os.path.join(ROOT, "src", "editorial"))):
        if fn.endswith(".json"):
            recs.append(os.path.join(ROOT, "src", "editorial", fn))

    fails, fixed = [], []
    for path in recs:
        rec = json.load(open(path, encoding="utf-8"))
        if only and rec["slug"] not in only:
            continue
        problems = verdict(rec)
        if not problems:
            continue
        fails.append((rec["slug"], problems))
        if not args.fix:
            continue
        # إعادة اختيار: المكان/المؤسسة أولاً، ومن غير صورة ناشر
        if not rec.get("img_place_queries"):
            field = rec.get("field", "world")
            rec["img_place_queries"] = {
                "tech": ["data center servers", "computer chip close up"],
                "money": ["stock exchange building", "trading floor"],
                "science": ["observatory telescope", "space telescope"],
                "world": ["city skyline", "parliament building"],
                "egypt": ["Cairo street", "Cairo skyline"],
                "culture": ["concert hall stage", "theatre stage"],
                "sport": ["football stadium pitch", "stadium crowd"],
            }.get(field, ["city skyline"])
            rec["img_place"] = rec.get("img_place") or "صورة توضيحية"
        rec.pop("caption", None)
        rec["image"] = {}
        json.dump(rec, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        r = subprocess.run([sys.executable, os.path.join(HERE, "images.py"),
                            "--story", path, "--site", os.path.join(ROOT, "site")],
                           capture_output=True, text=True)
        out = (r.stdout or "").strip().splitlines()
        fixed.append((rec["slug"], out[-1] if out else f"exit {r.returncode}"))

    print(f"فشل: {len(fails)} من {len(recs)}")
    for slug, problems in fails:
        print(f"  ✗ {slug}: {', '.join(problems)[:120]}")
    if args.fix:
        print(f"\nأعيد اختيارها: {len(fixed)}")
        for slug, line in fixed:
            print(f"  · {slug}: {line[:110]}")
    return 1 if fails and not args.fix else 0


if __name__ == "__main__":
    sys.exit(main())
