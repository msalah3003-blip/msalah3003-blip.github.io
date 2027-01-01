#!/usr/bin/env python3
"""Repair the Nature record's JSON: one opening brace was lost on line 82.

`"translation_of":` is followed directly by `"url":` — the `{` that opens the
object went missing, so the file no longer parses and the whole build fails
(`json.decoder.JSONDecodeError: Expecting ',' delimiter: line 82 column 10`).
This puts the brace back and refuses to commit anything that still does not parse.
Run from the repository root:  python3 .github/repair_record.py
"""
import json
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REC = os.path.join(ROOT, "ala-ras-build", "editorial",
                   "nature-ai-hallucinated-citations-100000.json")


def main():
    with open(REC, encoding="utf-8") as f:
        txt = f.read()
    try:
        json.loads(txt)
        print("record already parses; nothing to repair")
        return
    except json.JSONDecodeError as e:
        print("before: %s" % e)
    fixed, n = re.subn(r'("translation_of":\s*)(?=")', r'\1{', txt)
    print("braces inserted: %d" % n)
    if n == 0:
        raise SystemExit("::error::the record is broken in a way this script does not know how to fix")
    json.loads(fixed)          # raises if it still does not parse
    with open(REC, "w", encoding="utf-8") as f:
        f.write(fixed)
    d = json.loads(fixed)
    print("now parses; en_content paragraphs: %d" % len((d.get("en_content") or {}).get("body") or []))


if __name__ == "__main__":
    main()
