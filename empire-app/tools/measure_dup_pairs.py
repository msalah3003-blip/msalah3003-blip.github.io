#!/usr/bin/env python3
"""Measure the duplicate gate on known pairs, so the threshold is a measurement and not a guess.

The gate in trends-publish.py compares a story with the pages the site has published. Whether 0.35 is
the right line can only be answered on pairs a person has already called duplicates, which is what this
reads: a JSON list of {"a": <title>, "b": <title>, "same": true|false} and the score each pair gets.

  python3 empire-app/tools/measure_dup_pairs.py pairs.json
  python3 empire-app/tools/measure_dup_pairs.py --selftest

The score is the publisher's own title_overlap, imported from the file rather than re-implemented, so a
change to the gate shows up here as a different number.
"""
import ast
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PUBLISHER = os.path.join(HERE, "trends-publish.py")
WANTED = ("title_tokens", "title_overlap")
CONSTANTS = ("DUP_BLOCK_OVERLAP", "_AR_DIACRITICS", "_AR_FOLD", "_AR_STOP")


def load(path=PUBLISHER):
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src)
    parts = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in WANTED:
            parts.append(ast.get_source_segment(src, node))
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id in CONSTANTS:
                    parts.append(ast.get_source_segment(src, node))
    body = "\n\n".join(parts)
    for name in WANTED:
        if ("def %s(" % name) not in body:
            raise SystemExit("publisher no longer defines %s()" % name)
    ns = {"os": os, "json": json}
    exec(body, ns)
    return ns


SELFTEST = [
    # the two pairs this repository has already decided by hand
    ("the same published title again",
     "اليابان تقر موازنة ٢٠٢٧ بـ١٥١٫٦ تريليون ين — الدفاع ١٣٫٤ تريليون ين و٨٢٫٨ مليار دولار",
     "اليابان تقر موازنة ٢٠٢٧ بـ١٥١٫٦ تريليون ين — الدفاع ١٣٫٤ تريليون ين و٨٢٫٨ مليار دولار", True),
    ("a follow-up of a published page, not a repeat",
     "كتائب حزب الله تتبنى مسيّرات الكويت: استهدفنا قاعدة أميركية والسعودية تدين",
     "الكويت تحمّل «فصائل من العراق» مسيّرات الخميس وتتمسك بالمادة 51", False),
    ("two different stories that share a place and a phrase",
     "البرهان يغيّر اسم الجيش السوداني.. والمسيّرات داخلة من إثيوبيا",
     "الجيش السوداني: هجوم عبر الحدود من إثيوبيا فجراً.. وإثيوبيا كانت وعدت قبلها بيوم", False),
]


def score_pairs(ns, pairs):
    ov = ns["title_overlap"]
    line = ns.get("DUP_BLOCK_OVERLAP", 0.35)
    caught = missed = false_pos = true_neg = 0
    rows = []
    for p in pairs:
        s = ov(p.get("a"), p.get("b"))
        same = bool(p.get("same"))
        blocked = s >= line
        if same and blocked:
            caught += 1
        elif same and not blocked:
            missed += 1
        elif not same and blocked:
            false_pos += 1
        else:
            true_neg += 1
        rows.append((round(s, 3), "same" if same else "different", "blocked" if blocked else "passes",
                     (p.get("a") or "")[:44]))
    for r in sorted(rows, reverse=True):
        print("%.3f  %-9s  %-8s  %s" % r)
    total_same = caught + missed
    print("\nthreshold %.2f · same pairs %d: caught %d, missed %d (recall %s) · different pairs %d: "
          "false positives %d" % (line, total_same, caught, missed,
                                  ("%.0f%%" % (100.0 * caught / total_same)) if total_same else "n/a",
                                  false_pos + true_neg, false_pos))
    return 0 if not missed and not false_pos else 1


def main(argv):
    ns = load()
    if "--selftest" in argv:
        pairs = [{"a": a, "b": b, "same": s} for _, a, b, s in SELFTEST]
        rc = score_pairs(ns, pairs)
        print("\nselftest: %s" % ("ok" if rc == 0 else "FAIL"))
        return rc
    if len(argv) < 2:
        print(__doc__)
        return 2
    pairs = json.load(open(argv[1], encoding="utf-8"))
    if isinstance(pairs, dict):
        pairs = pairs.get("pairs") or []
    return score_pairs(ns, pairs)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
