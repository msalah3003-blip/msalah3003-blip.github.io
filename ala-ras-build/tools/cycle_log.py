#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cycle_log.py — سطر واحد لكل دورة: نشرت ولا لأ، وليه، وكام دورة ورا بعض من غير نشر.

main (٢٦/١٢): «سجّل كل دورة: نشرت ولا لأ، ولو لأ، ليه. ولو تلات دورات ورا بعض من غير نشر،
بلّغني بالرقم والسبب بدل ما تكمّل وتستنى.» السبب: القاعدة بتحمي الجودة، لكن لو بقت تمنع النشر
أغلب الوقت يبقى الموقع قاعد مكسبش حاجة — والفرق بين «يوم هادي» و«قاعدة خانقة» بيتقاس بالأرقام.

    python3 tools/cycle_log.py --published none --reason "كل الكلسترز نطاق واحد" \
        --items 39 --clusters 39 --domains 7
"""
import argparse
import datetime as dt
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LOG = os.path.join(ROOT, "data", "cycle-log.ala-ras.jsonl")   # main، ٢/١ ٠٩:٠٨: ملف لكل وكيل — كاتب واحد لكل ملف
CAIRO = dt.timezone(dt.timedelta(hours=2))


def read_log():
    rows = []
    if not os.path.exists(LOG):
        return rows
    for line in open(LOG, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--published", default="none")
    ap.add_argument("--reason", default="")
    ap.add_argument("--items", type=int, default=0)
    ap.add_argument("--clusters", type=int, default=0)
    ap.add_argument("--domains", type=int, default=0)
    ap.add_argument("--alert-at", type=int, default=3)
    ap.add_argument("--single-source", action="store_true",
                    help="النشر كان بنطاق واحد (بار single_source_gate) — بيستهلك السقف اليومي")
    a = ap.parse_args()

    published = [] if a.published.strip().lower() in ("none", "", "-") else [
        x.strip() for x in a.published.split(",") if x.strip()]
    row = {"at": dt.datetime.now(CAIRO).isoformat(timespec="seconds"),
           "published": published, "reason": a.reason.strip(),
           "items": a.items, "clusters": a.clusters, "domains": a.domains,
           "single_source": bool(a.single_source)}
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    rows = read_log()
    streak = 0
    for r in reversed(rows):
        if r.get("published"):
            break
        streak += 1
    dry = sum(1 for r in rows if not r.get("published"))
    print("cycle log: %d دورة مسجلة · %d من غير نشر · الستريك الحالي %d"
          % (len(rows), dry, streak))
    if streak >= a.alert_at:
        print("ALERT: %d دورات ورا بعض من غير نشر — لازم يتبلّغ لـmain بالرقم والسبب. "
              "آخر سبب: %s" % (streak, rows[-1].get("reason") or "غير مكتوب"))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
