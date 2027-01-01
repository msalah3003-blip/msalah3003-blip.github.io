#!/usr/bin/env python3
"""Log a delivered decision in data/decisions.json (receiver side).

The decision guard compares this file with editorial/*.json and reports any open
decision older than 30 minutes that has no record. Writing the decision here at
the moment it arrives is what makes that guard work.

Run from the repository root:  python3 .github/log_decision.py
"""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEC = os.path.join(ROOT, "ala-ras-build", "data", "decisions.json")

NEW = [
    {
        "id": "dec-2026-12-25-chip-bill-china-response",
        "sent_at": "2026-12-25T13:08:56+02:00",
        "slug_hint": "trump-ai-chip-export-bill-china-response",
        "owner": "agent-01MAF4N09QRP0YYR0RX94ECTFT",
        "status": "open",
        "note": "تطور على قانون رقائق الذكاء الاصطناعي: بيان السفارة الصينية ٢٤/١٢ («تسييس وتسليح» التجارة) + قول ترمب لـNBC إنه هيوقّعه بس «ممكن يسبب مشاكل كتير». الزاوية: بعد التوقيع — مساحة التقدير في التنفيذ، وأدوات بكين الفعلية (معادن نادرة، جاليوم وجيرمانيوم، تحقيق ضد شركات أميركية). مصادر مطلوبة: AP 24/12 · رويترز 24/12 · SCMP 25/12 · الجزيرة الإنجليزية 25/12"
    }
]


def main():
    with open(DEC, encoding="utf-8") as f:
        dec = json.load(f)
    have = {d.get("id") for d in dec}
    added = 0
    for d in NEW:
        if d["id"] not in have:
            dec.append(d)
            added += 1
    if added:
        with open(DEC, "w", encoding="utf-8") as f:
            json.dump(dec, f, ensure_ascii=False, indent=1)
        json.load(open(DEC, encoding="utf-8"))
    print("decisions: %d (added %d)" % (len(dec), added))


if __name__ == "__main__":
    main()
