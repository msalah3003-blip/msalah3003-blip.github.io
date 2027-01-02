#!/usr/bin/env python3
"""تقرير آخر ٥٠ دورة: سبب عدم النشر بالاسم، والفرق بين «مفيش خبر عدّى البار» و«بوابة علّقت».

الأمر (main، ٢٩/١٢ ٠٩:١٨): «اعمل جدول بسيط في اللوحة: آخر ٥٠ دورة، لكل واحدة سبب عدم النشر
بالاسم. لو أكتر من نص الحالات سببها بوابة واحدة، يبقى البوابة غلط مش المحتوى. والفرق بين
«مفيش خبر عدّى البار» و«البوابة علّقت» لازم يبان في السجل.»

    python3 tools/cycle_report.py [--last 50] [--json]
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ترتيب القواعد مهم: أول قاعدة بتطابق هي التصنيف.
RULES = [
    # ١) إشارات صريحة الأول: النص الحر بيذكر حاجات في الطريق كتير، فالكلمة العابرة مش تصنيف.
    ("no_new_story", r"مفيش حدث جديد|مفيش حدث|مفيش خبر|لا جديد|لا شيء جديد|مش جديد|نفسه خبر|نفس الخبر"
                     r"|مغطّاة بالفعل|مغطاة بالفعل|مش خبر يستاهل|بلا حدث جديد|مفيش مرشح عدّى"),
    ("preempted", r"أمر main|أخد الأولوية|اتأخرت ساعة"),
    ("build_hang", r"البناء ما خلصش|share guard|البناء.*(علّق|ما خلصش|اتقطع)"),
    ("gate_quotes", r"quotecheck|بوابة الاقتباس|gate_quotes|الاقتباس ما خلصش"),
    ("gate_sources", r"sources_below_two|sources_not_same_event|مصدرين|أقل من مصدرين"),
    ("gate_dup", r"dup_check|مكرر|تكرار"),
    ("gate_images", r"gate_images|صور?ة مش|صور مش|لوحة مش"),
    ("gate_seo", r"check_seo|verify_stamp|سيو"),
    ("gate_sitemap", r"gate_sitemap|الخريطة"),
    ("network", r"الشبكة|timeout|مهلة|urlopen"),
]


def classify(reason):
    r = (reason or "").strip()
    if not r:
        return "no_reason"
    for name, pat in RULES:
        if re.search(pat, r, re.I):
            return name
    return "other"


def load(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--last", type=int, default=50)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    import glob as _glob
    rows = []
    for _f in sorted(_glob.glob(os.path.join(HERE, "data", "cycle-log*.jsonl"))):
        _part = load(_f) or []
        if isinstance(_part, list):
            rows.extend(_part)
    rows.sort(key=lambda r: (r.get("at") or ""))
    tail = rows[-a.last:]
    table = []
    for i, r in enumerate(tail, 1):
        pub = r.get("published") or []
        table.append({
            "n": i,
            "at": (r.get("at") or "")[:16].replace("T", " "),
            "published": bool(pub),
            "slug": pub[0] if pub else "",
            "reason_name": "" if pub else classify(r.get("reason")),
            "reason": (r.get("reason") or "")[:120],
        })
    counts = {}
    for row in table:
        if not row["published"]:
            counts[row["reason_name"]] = counts.get(row["reason_name"], 0) + 1
    no_pub = sum(counts.values())
    worst = max(counts.items(), key=lambda kv: kv[1]) if counts else ("", 0)
    verdict = ""
    gates = {k: v for k, v in counts.items() if k.startswith("gate_")}
    gworst = max(gates.items(), key=lambda kv: kv[1]) if gates else ("", 0)
    if no_pub and gworst[1] * 2 > no_pub:
        verdict = ("أكتر من نص اللي من غير نشر سببه بوابة واحدة: %s (%d من %d) — البوابة غلط مش المحتوى"
                   % (gworst[0], gworst[1], no_pub))
    out = {"cycles": len(table), "no_publish": no_pub,
           "by_reason": dict(sorted(counts.items(), key=lambda kv: -kv[1])),
           "verdict": verdict, "rows": table}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0
    print("آخر %d دورة · %d نشرت · %d من غير نشر" % (len(table), len(table) - no_pub, no_pub))
    for row in table:
        mark = "نشر" if row["published"] else row["reason_name"]
        print("  %2d. %s  %-14s %s" % (row["n"], row["at"], mark,
                                       (row["slug"] or row["reason"])[:70]))
    print("الأسباب: " + (" · ".join("%s=%d" % (k, v) for k, v in out["by_reason"].items()) or "مفيش"))
    if verdict:
        print("تحذير: " + verdict)
    return 0


if __name__ == "__main__":
    sys.exit(main())
