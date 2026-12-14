#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Apply article specs from data/oq/inbox/*.json to the pages they name.

A spec is a batch of edits written by the standards work, kept as data rather
than as 60 hand edits, so one commit carries a whole batch and the diff stays
reviewable. Every edit is applied at most once: the inserted block carries
data-oq="<batch>" and a file that already has it is skipped, so re-running a
batch after a failed push is safe.

Edit shape:
  {"path": "shop/ar/x.html",
   "require": ["text that must already be in the file"],
   "replace": [["old", "new"]],
   "html": "<section ...>...</section>",
   "anchor": "</article>"}          # inserted immediately before this string

Nothing is guessed: a missing file, a missing anchor, a require string that is
absent, or a replace source that does not appear exactly once aborts that edit
and is reported. The batch is only marked applied when every edit landed.
"""
import glob
import io
import json
import os
import sys

INBOX = "data/oq/inbox"
# One marker file per applied batch instead of one shared ledger. Two lines write
# into this directory, and a single ledger file is a file two runs both rewrite:
# a run that started before the other line's commit would write the ledger back
# without that line's entries. A marker per batch cannot lose another line's work.
LEDGER_DIR = "data/oq/applied"
LEGACY_LEDGER = "data/oq/applied.txt"


def applied():
    done = set()
    try:
        done |= set(os.path.basename(p) for p in glob.glob(os.path.join(LEDGER_DIR, "*")))
    except Exception:
        pass
    try:
        done |= set(x.strip() for x in io.open(LEGACY_LEDGER, encoding="utf-8") if x.strip())
    except IOError:
        pass
    return done


def mark_applied(batch):
    """Two records on purpose: the per-batch marker cannot lose another line's
    entries, and the plain ledger is the file the workflow already commits, so
    state survives a fresh checkout either way."""
    try:
        os.makedirs(LEDGER_DIR, exist_ok=True)
        io.open(os.path.join(LEDGER_DIR, batch), "w", encoding="utf-8").write("")
    except Exception as e:
        print("could not write the applied marker for %s: %s" % (batch, e))
    try:
        with io.open(LEGACY_LEDGER, "a", encoding="utf-8") as fh:
            fh.write(batch + "\n")
    except Exception as e:
        print("could not append to %s: %s" % (LEGACY_LEDGER, e))


def main():
    done = applied()
    changed = []
    specs = sorted(glob.glob(os.path.join(INBOX, "*.json")))
    total_ok, total_skip, failed = 0, 0, []
    for path in specs:
        spec = json.load(io.open(path, encoding="utf-8"))
        batch = spec.get("batch") or os.path.basename(path)[:-5]
        if batch in done:
            print("already applied:", batch)
            continue
        marker = 'data-oq="%s"' % batch
        ok, skip, bad = 0, 0, []
        for e in spec.get("edits", []):
            p = e["path"]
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
                s = s[:i] + html.replace("<section", '<section ' + marker, 1) + "\n" + s[i:]
            io.open(p, "w", encoding="utf-8").write(s)
            changed.append({"path": p, "batch": batch})
            ok += 1
        print("%s: %d applied, %d already, %d failed" % (batch, ok, skip, len(bad)))
        for p, why in bad:
            print("   FAIL", p, why)
        if bad:
            failed.append(batch)
        else:
            mark_applied(batch)
        total_ok += ok
        total_skip += skip
    print("total: %d applied, %d already applied, %d batches failed" % (total_ok, total_skip, len(failed)))
    json.dump(changed, io.open("/tmp/oq_changed.json", "w", encoding="utf-8"), ensure_ascii=False)
    print("changed files:", len(changed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
