#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Apply one article spec from data/oq2/inbox to the page it names.

Same contract as oq_apply.py, with three differences that keep this line from
touching the other line's bookkeeping:

  * inbox is data/oq2/inbox, ledger is data/oq2/applied-ashum.txt
  * a path outside the directories this line owns is refused, never written
  * one spec file per run, so the workflow can commit one page at a time

Every inserted block carries data-oq="<batch>"; a file that already has it is
skipped, so a rerun after a failed push changes nothing.
"""
import io
import json
import os
import sys

INBOX = "data/oq2/inbox"
LEDGER = "data/oq2/applied-ashum.txt"
OWNED = ("ashum/", "preipo/", "portfolio/", "en/", "ai-sehha/")


def applied():
    try:
        return set(x.strip() for x in io.open(LEDGER, encoding="utf-8") if x.strip())
    except IOError:
        return set()


def apply_spec(path, done):
    spec = json.load(io.open(path, encoding="utf-8"))
    batch = spec.get("batch") or os.path.basename(path)[:-5]
    if batch in done:
        print("already applied:", batch)
        return 0
    marker = 'data-oq="%s"' % batch
    ok, skip, bad = 0, 0, []
    for e in spec.get("edits", []):
        p = e["path"]
        if not p.startswith(OWNED):
            bad.append((p, "outside this line's directories"))
            continue
        try:
            s = io.open(p, encoding="utf-8").read()
        except IOError:
            bad.append((p, "missing file"))
            continue
        if marker in s:
            skip += 1
            continue
        missing = [r for r in e.get("require", []) if r not in s]
        if missing:
            bad.append((p, "require absent: %s" % missing[:2]))
            continue
        broken = False
        for old, new in e.get("replace", []):
            n = s.count(old)
            if n != 1:
                bad.append((p, "replace source appears %d times" % n))
                broken = True
                break
            s = s.replace(old, new)
        if broken:
            continue
        html = e.get("html", "")
        if html:
            anchor = e.get("anchor") or "</article>"
            if anchor not in s:
                anchor = "</main>"
            if anchor not in s:
                bad.append((p, "no anchor"))
                continue
            i = s.rfind(anchor)
            s = s[:i] + html.replace("<section", "<section " + marker, 1) + "\n" + s[i:]
        io.open(p, "w", encoding="utf-8").write(s)
        ok += 1
    print("%s: %d applied, %d already, %d failed" % (batch, ok, skip, len(bad)))
    for p, why in bad:
        print("   FAIL", p, why)
    if bad:
        return 1
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    with io.open(LEDGER, "a", encoding="utf-8") as fh:
        fh.write(batch + "\n")
    return 0


def main():
    done = applied()
    targets = sys.argv[1:] or sorted(
        os.path.join(INBOX, f) for f in os.listdir(INBOX) if f.endswith(".json")
    )
    rc = 0
    for path in targets:
        rc |= apply_spec(path, done)
    return rc


if __name__ == "__main__":
    sys.exit(main())
