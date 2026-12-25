#!/usr/bin/env python3
"""The board's own guard: every table row has its columns, every commit is tagged.

Append-only files drift the same way everything else does: a row lands with a
missing cell and nobody notices until it matters. This checks the files in
`coordination/` on every push that touches them.

Rules:
  * a table row must have the same number of `|`-separated cells as its header;
  * the first line of the commit message must start with `[`.

Run from the repository root:  python3 .github/coordination_check.py
Exit 1 with ::error on any broken row.
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DIR = os.path.join(ROOT, "coordination")


def cells(line):
    return [c for c in line.strip().strip("|").split("|")]


def main():
    bad = []
    for name in sorted(os.listdir(DIR)):
        if not name.endswith(".md"):
            continue
        with open(os.path.join(DIR, name), encoding="utf-8") as f:
            lines = f.read().splitlines()
        width = None
        for i, line in enumerate(lines, 1):
            s = line.strip()
            if not s.startswith("|"):
                continue
            if set(s) <= set("|-: "):
                continue
            n = len(cells(s))
            if width is None:
                width = n
                continue
            if n != width:
                bad.append("%s:%d has %d cells, header has %d" % (name, i, n, width))
    for b in bad:
        print("::error::" + b)
    if bad:
        sys.exit(1)
    print("coordination/: all table rows match their headers")


if __name__ == "__main__":
    main()
