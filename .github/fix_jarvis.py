#!/usr/bin/env python3
"""jarvis: drop the unsupported date from the sentence and the figure box.

The audit agent decided it: «يوم 22 ديسمبر» is in none of the four sources
(Digital Trends · jarvis.shop · صدى البلد · iDevice). An unsupported number on a
published page is worse than no number, so both the sentence fragment and the
figure row go. Nothing else on the page changes.

The edit is made on the file's own text, not by re-dumping the JSON, so the
record keeps its original formatting and the diff shows only what changed.
Idempotent: a record that no longer carries the date is left alone.
Run from the repository root:  python3 .github/fix_jarvis.py
"""
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REC = os.path.join(ROOT, "ala-ras-build", "editorial",
                   "jarvis-iphone-case-ai-assistant-99.json")

SENTENCE_OLD = " يوم 22 ديسمبر،"
SENTENCE_NEW = "،"
FIG_RE = re.compile(r'\s*\{\s*"label":\s*"22 ديسمبر",\s*"value":\s*"[^"]*"\s*\},?')


def main():
    with open(REC, encoding="utf-8") as f:
        raw = f.read()

    before = json.loads(raw)  # the file must parse before we touch it
    changed = []

    new = raw
    if SENTENCE_OLD in new:
        new = new.replace(SENTENCE_OLD, SENTENCE_NEW, 1)
        changed.append("sentence")
    m = FIG_RE.search(new)
    if m:
        new = new[:m.start()] + new[m.end():]
        changed.append("figure")

    if not changed:
        print("jarvis: already clean, nothing to do")
        return 0

    try:
        after = json.loads(new)
    except Exception as e:
        print("::error::edited record does not parse: %s" % e)
        return 1
    if "22 ديسمبر" in json.dumps(after, ensure_ascii=False):
        print("::error::the date is still in the record")
        return 1
    for key in ("slug", "title", "langs", "image"):
        if key not in after:
            print("::error::record lost its %s key" % key)
            return 1
    if before.get("slug") != after.get("slug"):
        print("::error::slug changed")
        return 1

    with open(REC, "w", encoding="utf-8") as f:
        f.write(new)
    print("jarvis: removed %s" % ", ".join(changed))
    print("record parses, keys intact, slug %s" % after["slug"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
