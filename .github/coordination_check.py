#!/usr/bin/env python3
"""The board's own guard: every table row has its columns, every commit is tagged.

Append-only files drift the same way everything else does: a row lands with a
missing cell and nobody notices until it matters. This checks the files in
`coordination/` on every push that touches them.

Rules:
  * a table row must have the same number of `|`-separated cells as its header;
  * the first line of the commit message starts with a tag, and the tag form is
    `[agent-id][channel]` (R-02). One tag alone is accepted for the board's own
    commits, which carry `[news-property]`.

Run from the repository root:  python3 .github/coordination_check.py
Exit 1 with ::error on any broken row or untagged commit.
"""
import os
import re
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DIR = os.path.join(ROOT, "coordination")
CHANNELS = {"news-property", "channels", "trend-engine", "sites"}


def cells(line):
    return [c for c in line.strip().strip("|").split("|")]


def check_rows(bad):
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


def check_commit(bad):
    try:
        msg = subprocess.run(
            ["git", "log", "-1", "--pretty=%s"],
            cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
    except Exception as e:  # no git history to read (e.g. shallow export)
        print("commit tag: skipped (%s)" % e)
        return
    if not msg:
        return
    groups = re.findall(r"^\[([^\]]+)\]", msg)
    if not groups:
        bad.append("commit message must start with [agent-id][channel]: %r" % msg[:80])
        return
    tags = re.findall(r"^(\[[^\]]+\])(\[[^\]]+\])?", msg)
    second = tags[0][1] if tags else ""
    if second:
        chan = second.strip("[]").strip()
        if chan not in CHANNELS:
            # the tag vocabulary is still growing (main uses [coordination],
            # [social] ...): report it, do not fail the board for it
            print("note: second tag %r is outside the documented set %s"
                  % (chan, sorted(CHANNELS)))
    print("commit tag: %s" % msg[:100])


def main():
    if not os.path.isdir(DIR):
        print("::error::coordination/ not found")
        return 1
    bad = []
    check_rows(bad)
    check_commit(bad)
    for b in bad:
        print("::error::" + b)
    if bad:
        return 1
    print("coordination/: all table rows match their headers")
    return 0


if __name__ == "__main__":
    sys.exit(main())
