#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_audit.py - re-read the last N commits on main and report the ones the gate could not judge.

Why this exists (26 Dec): a push made with a workflow's GITHUB_TOKEN does not trigger workflows, so
ownership_gate.yml never runs on one. That is how a self-deleting workflow pushed a719101f3, 1296
files changed, with nothing judging it, minutes after the gate had reverted the commit that created
that workflow. The gate cannot see those pushes from the inside; something has to look afterwards.

What it does: walks the last N commits, keeps the ones a token authored or committed, and re-runs the
gate's own checks over each one by calling ownership_gate.py. It reports. It never reverts, never
pushes, and never edits a file.

  python3 .github/gate_audit.py [N]      exit 0 clean, exit 1 findings
"""
import re
import subprocess
import sys

TOKEN_EMAILS = ("actions@users.noreply.github.com", "github-actions[bot]")
GATE = ".github/ownership_gate.py"


def sh(*args):
    return subprocess.run(args, capture_output=True, text=True).stdout


def commits(n):
    ref = "origin/main" if sh("git", "rev-parse", "--verify", "-q", "origin/main").strip() else "HEAD"
    out = sh("git", "log", "--first-parent", "-%d" % n, "--format=%H|%ae|%ce|%s", ref)
    rows = []
    for line in out.splitlines():
        parts = line.split("|", 3)
        if len(parts) == 4:
            rows.append(parts)
    return rows


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    findings = 0
    checked = 0
    for sha, author, committer, subject in commits(n):
        if author not in TOKEN_EMAILS and committer not in TOKEN_EMAILS:
            continue  # a human or agent push triggers workflows, so the gate sees it
        if len(sh("git", "rev-list", "--parents", "-n", "1", sha).split()) > 2:
            continue  # a merge commit judges nothing on its own
        checked += 1
        out = sh("python3", GATE, "--base", sha + "^", "--head", sha)
        problems = [l for l in out.splitlines() if l.startswith("::error")]
        m = re.search(r"problems:\s*(\d+)", out)
        if not m or "agent:" not in out:
            # An unreadable commit is a finding, not a skip: silence is the failure this audit exists
            # to end. Either the range would not resolve or the gate did not run.
            findings += 1
            print("::error title=gate audit::%s could not be judged by the gate, and that counts as a "
                  "finding: %s" % (sha[:9], subject[:80]))
            continue
        total = int(m.group(1))
        if total:
            findings += total
            print("::error title=gate audit::%s never reached the gate and has %d problem(s): %s"
                  % (sha[:9], total, subject[:80]))
            for p in problems[:6]:
                print("    " + p.replace("::error title=ownership::", ""))
    print("audited %d token-authored commit(s) of the last %d; findings: %d" % (checked, n, findings))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
