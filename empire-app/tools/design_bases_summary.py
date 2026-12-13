# -*- coding: utf-8 -*-
"""The design-bases summary is derived, never typed.

The rows are the only source of truth. This module counts them and writes the summary from the
count, so the stored summary can never drift from the rows it summarises. `check()` recomputes
and reports a mismatch; the engine calls it and fails when the two disagree.

    python3 design_bases_summary.py            # print the derived summary
    python3 design_bases_summary.py --check    # exit 3 when the stored summary is not the derived one
    python3 design_bases_summary.py --write    # rewrite the stored summary from the rows
"""
import json
import os
import sys

DEFAULT = "/home/sandbox/site/empire-app/data/design-bases.json"
BUCKETS = {"مقروء": "read", "عنوان": "title_only", "لم يُقرأ": "not_read"}


def rows(doc):
    for bt in (doc.get("building_types") or {}).values():
        for cat in (bt.get("categories") or {}).values():
            for r in cat or []:
                yield r


def counts_from_rows(doc):
    """Derive the summary from the rows. Any status outside the three buckets is an error, not a
    silent drop: a count that does not add up to the row count is the same lie as a typed number."""
    out = {"total_items": 0, "read": 0, "title_only": 0, "not_read": 0}
    unknown = {}
    for r in rows(doc):
        out["total_items"] += 1
        key = BUCKETS.get(r.get("status"))
        if key is None:
            unknown[r.get("status")] = unknown.get(r.get("status"), 0) + 1
            continue
        out[key] += 1
    if unknown:
        raise SystemExit("حالة صف مش معروفة للعدّاد: %r — العدّاد مش هيخمّن" % unknown)
    if out["read"] + out["title_only"] + out["not_read"] != out["total_items"]:
        raise SystemExit("العدّاد مش مطابق لعدد الصفوف: %r" % out)
    return out


def refresh(doc):
    doc["summary"] = counts_from_rows(doc)
    return doc["summary"]


def check(path=DEFAULT):
    doc = json.load(open(path, encoding="utf-8"))
    derived = counts_from_rows(doc)
    stored = doc.get("summary") or {}
    diff = {k: (stored.get(k), derived[k]) for k in derived if stored.get(k) != derived[k]}
    return derived, stored, diff


def main(argv):
    path = DEFAULT
    args = [a for a in argv[1:] if not a.startswith("--")]
    if args:
        path = args[0]
    derived, stored, diff = check(path)
    if "--write" in argv:
        doc = json.load(open(path, encoding="utf-8"))
        refresh(doc)
        json.dump(doc, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("summary كتب من الصفوف: %r" % derived)
        return 0
    if "--check" in argv:
        if diff:
            print("الملخص المخزّن مش مطابق للصفوف (المخزّن، المشتق): %r" % diff)
            return 3
        print("الملخص مطابق للصفوف: %r" % derived)
        return 0
    print(json.dumps(derived, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
