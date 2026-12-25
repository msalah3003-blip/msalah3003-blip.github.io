#!/usr/bin/env python3
"""Two corrections on published pages.

1. barnea-mossad-haniyeh-local-agents said Haniyeh was in Tehran «لحضور جنازة
   الرئيس إبراهيم رئيسي». Raisi's funeral was in May 2024; Haniyeh was killed on
   31 July 2024, while he was in Tehran for Masoud Pezeshkian's inauguration.
   Two different events, two months apart. The sentence is corrected to the
   established fact; nothing else on the page is touched.

2. damascus-mazzeh-taxi-explosion carried a second source, aawsat.com/node/5356535,
   that is about an explosion in Babil, Iraq — a different event. It is replaced
   with France 24 Arabic on the same Mazzeh explosion (3 dead, 7 injured, device
   in the taxi's boot, near a security checkpoint), fetched and read before use.

Both edits assert their anchor, re-parse the JSON after writing, and print the
before/after text so the change is visible in the job log.
Run from the repository root:  python3 .github/fix_two_pages.py
"""
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ED = os.path.join(ROOT, "ala-ras-build", "editorial")

OLD = "لحضور جنازة الرئيس إبراهيم رئيسي"
NEW = "لحضور تنصيب الرئيس مسعود بيزشكيان"
BAD_SRC = "aawsat.com/node/5356535"
NEW_SRC = {
    "url": "https://www.france24.com/ar/%D8%A7%D9%84%D8%B4%D8%B1%D9%82-%D8%A7%D9%84%D8%A3%D9%88%D8%B3%D8%B7/20261225-%D8%B3%D9%88%D8%B1%D9%8A%D8%A7-%D8%AF%D9%85%D8%B4%D9%82-%D8%A7%D9%86%D9%81%D8%AC%D8%A7%D8%B1-%D8%B3%D9%8A%D8%A7%D8%B1%D8%A9-%D8%A7%D9%84%D9%85%D8%B2%D8%A9-%D9%82%D8%AA%D9%84%D9%89-%D8%AC%D8%B1%D8%AD%D9%89-%D8%AA%D8%AD%D9%82%D9%8A%D9%82",
    "title": "سوريا: مقتل 3 أشخاص وإصابة 7 آخرين بانفجار سيارة في منطقة المزة بدمشق",
    "outlet": "فرانس 24",
}


def load(slug):
    p = os.path.join(ED, slug + ".json")
    with open(p, encoding="utf-8") as f:
        return p, json.load(f)


def save(p, rec):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    with open(p, encoding="utf-8") as f:
        json.load(f)          # parses after writing, or the job fails here


def _replace_everywhere(node, old, new, hits):
    """Every string under langs.ar — body, context, dek, angle, quote — carries the same claim."""
    if isinstance(node, dict):
        return {k: _replace_everywhere(v, old, new, hits) for k, v in node.items()}
    if isinstance(node, list):
        return [_replace_everywhere(v, old, new, hits) for v in node]
    if isinstance(node, str) and old in node:
        hits.append(node)
        print("  BEFORE: ..." + node[-170:])
        node = node.replace(old, new)
        print("  AFTER : ..." + node[-170:])
    return node


def fix_barnea():
    p, rec = load("barnea-mossad-haniyeh-local-agents")
    hits = []
    rec["langs"]["ar"] = _replace_everywhere(rec["langs"]["ar"], OLD, NEW, hits)
    if not hits:
        print("barnea: sentence already corrected")
        return
    print("barnea: %d place(s) corrected" % len(hits))
    blob = json.dumps(rec, ensure_ascii=False)
    assert OLD not in blob, "the wrong claim is still in the record"
    assert NEW in blob, "the correction did not land"
    save(p, rec)


def fix_damascus():
    p, rec = load("damascus-mazzeh-taxi-explosion")
    ar = rec["langs"]["ar"]
    srcs = ar.get("sources") or []
    if not any(BAD_SRC in (s.get("url") or "") for s in srcs):
        print("damascus: bad source already gone")
        return
    print("damascus BEFORE: %s" % [s.get("outlet") for s in srcs])
    ar["sources"] = [s for s in srcs if BAD_SRC not in (s.get("url") or "")]
    ar["sources"].append(dict(NEW_SRC))
    print("damascus AFTER : %s" % [s.get("outlet") for s in ar["sources"]])
    hosts = {s["url"].split("/")[2] for s in ar["sources"]}
    assert len(hosts) >= 2, "fewer than two publishers left"
    save(p, rec)


if __name__ == "__main__":
    fix_barnea()
    fix_damascus()
