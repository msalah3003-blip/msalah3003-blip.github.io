#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_depth_edit.py — تعديل على سجل منشور ينزّل متنه تحت الأرضية = حاجز.

ليه: `gate_depth.py` بيحمي السجل الجديد وقت الكتابة بس. السجل اللي اتكتب فوق الأرضية
وبعدين **اتعدّل** بينزل متنًا وهو منشور ومفهرس ومحدش بيشوفه:
  · `trend-إيران-…` ١٠٢٩ → ٩٥٨
  · `giza-zoo-orman-tourism-plan` ١٣٢٥ → ٦٨٨ (كوميت fc7379638a، ١/١ ٠٤:٠٧Z)
الاتنين كانوا لايف ومخدومين ٢٠٠. والقاعدة عمرها ما كانت على المسار اللي بيكتب فعلًا:
`gates_push.py` مكانش فيه بوابة عمق، والكوميت المباشر بيعدّي من غير دورة أصلاً.

القاعدة هنا: **النشر مش بيتوقف على قديم، التعديل بيتوقف على العمق.**
السجل اللي كان تحت الأرضية قبل الدفعة = تقرير (مش ذنب الدفعة دي). السجل اللي الدفعة
نزّلته تحتها = حاجز.

    python3 tools/gate_depth_edit.py              # من PUSH_MAP (بيمرّره gates_push)
    python3 tools/gate_depth_edit.py --staged     # من الـstaging area
    python3 tools/gate_depth_edit.py <file.json>…
    python3 tools/gate_depth_edit.py --all        # كل السجلات (رصد، بلا حاجز)

الخروج: 0 = مفيش تعديل نزّل متن تحت الأرضية · 1 = فيه (حاجز) · 2 = مدخلات غلط
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)              # ala-ras-build/
REPO = os.path.dirname(ROOT)
FLOOR_FALLBACK = 1000
REC = re.compile(r"ala-ras-build/editorial/(.+)\.json$")


def floor():
    """الأرضية من مكان واحد: DEPTH_FLOOR في gen.py. لو مش مقروء، ١٠٠٠ ومكتوب في المخرجات."""
    try:
        with open(os.path.join(ROOT, "gen.py"), encoding="utf-8") as f:
            for line in f:
                if line.startswith("DEPTH_FLOOR"):
                    return int(line.split("=", 1)[1].split("#")[0].strip()), True
    except Exception:  # noqa: BLE001
        pass
    return FLOOR_FALLBACK, False


def body_chars(rec):
    ar = (rec.get("langs") or {}).get("ar") or {}
    return sum(len(p or "") for p in (ar.get("body") or []))


def _git(*args):
    try:
        p = subprocess.run(("git",) + args, cwd=REPO, capture_output=True, text=True, timeout=30)
        return p.stdout if p.returncode == 0 else None
    except Exception:  # noqa: BLE001
        return None


def head_body(relpath):
    """طول المتن في HEAD. None = مش موجود في HEAD (سجل جديد) أو git مش متاح."""
    blob = _git("show", "HEAD:" + relpath)
    if blob is None:
        return None
    try:
        return body_chars(json.loads(blob))
    except Exception:  # noqa: BLE001
        return None


def paths_from_map(map_file):
    out = []
    try:
        for ln in open(map_file, encoding="utf-8").read().splitlines():
            ln = ln.strip()
            if "=" not in ln:
                continue
            _, repo = ln.split("=", 1)
            if REC.search(repo.strip()):
                out.append(repo.strip())
    except Exception:  # noqa: BLE001
        return []
    return out


def paths_from_staged():
    names = _git("diff", "--cached", "--name-only", "--diff-filter=ACMR") or ""
    return [n for n in names.splitlines() if REC.search(n.strip())]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--staged", action="store_true")
    ap.add_argument("--all", action="store_true", help="كل السجلات (رصد بلا حاجز)")
    ap.add_argument("--map", default=os.environ.get("PUSH_MAP", ""))
    a = ap.parse_args()

    floor_n, from_gen = floor()
    if a.all:
        paths = ["ala-ras-build/editorial/" + os.path.basename(p)
                 for p in sorted(glob.glob(os.path.join(ROOT, "editorial", "*.json")))]
        mode = "كل السجلات (رصد)"
    elif a.files:
        paths, mode = a.files, "ملفات محددة"
    elif a.staged:
        paths, mode = paths_from_staged(), "staging"
    elif a.map:
        paths, mode = paths_from_map(a.map), "خريطة الدفع"
    else:
        print("gate_depth_edit: مفيش مدخلات — لا --map ولا --staged ولا ملفات. "
              "القياس مش ناقص، هو مالوش مدخل. (خروج ٠: مفيش دفعة تتقاس)")
        return 0

    if not paths:
        print("gate_depth_edit: الدفعة مالهاش سجلات editorial — مفيش تعديل متن يتقاس")
        return 0

    print("gate_depth_edit: %s · %d سجل · الأرضية %d%s" % (
        mode, len(paths), floor_n, "" if from_gen else " (افتراضي — DEPTH_FLOOR مش مقروء)"))
    blockers, reports, ok = [], [], 0
    for rel in paths:
        rel = rel.strip()
        m = REC.search(rel)
        if not m:
            continue
        slug = m.group(1)
        abs_p = os.path.join(REPO, rel)
        if not os.path.exists(abs_p):
            continue                      # ملف محذوف — مش شغل البوابة دي
        try:
            now = body_chars(json.load(open(abs_p, encoding="utf-8")))
        except Exception as e:  # noqa: BLE001
            reports.append("unverified %s — السجل مش مقروء: %s" % (slug, str(e)[:80]))
            continue
        was = head_body(rel)
        if now >= floor_n:
            ok += 1
            continue
        if was is not None and was < floor_n:
            # كان تحت الأرضية قبل الدفعة — مش ذنبها، بس بيتسجّل باسمه.
            reports.append("%s كان تحت الأرضية قبل الدفعة (%s → %s) — مش حاجز على دفعة مش سببها"
                           % (slug, was, now))
            continue
        # الدفعة دي نزّلته تحت الأرضية (أو سجل جديد اتولد تحتها)
        how = "جديد %s" % now if was is None else "%s → %s" % (was, now)
        blockers.append("✗ below_floor_edit %s body %d < %d (%s)" % (slug, now, floor_n, how))

    for b in blockers:
        print(b)
    for r in reports:
        print("· " + r)
    if blockers and not a.all:
        print("gate_depth_edit: %d تعديل نزّل متن تحت الأرضية — مرفوض" % len(blockers))
        return 1
    if blockers:
        # --all رصد مش بوابة: بيسمّي اللي تحت الأرضية وبيخرج ٠ (الحاجز على الدفعة، مش على الشجرة)
        print("gate_depth_edit: %d سجل تحت الأرضية (رصد — مفيش حاجز من المسار ده)"
              % len(blockers))
        return 0
    print("gate_depth_edit: 0 تعديل نزّل متن تحت الأرضية · %d سجل فوقها" % ok)
    return 0


if __name__ == "__main__":
    sys.exit(main())
