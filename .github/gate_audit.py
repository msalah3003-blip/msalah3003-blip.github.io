#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_audit.py - find commits on main that ownership_gate.yml never judged, and report them.

Why this exists (26 Dec): a push made with a workflow's GITHUB_TOKEN does not trigger workflows, so the
gate never runs on one - a self-deleting workflow used exactly that to push a719101f3, 1296 files, with
nothing judging it. And a commit pushed while the gate was disabled is not judged either, which is how
the gate's own patch landed. Both are invisible from inside the gate, so something has to look after.

What it does: walks the last N commits on main and asks, for each one, whether any ownership_gate run
judged it. A commit is judged when a run exists on its own sha, or when a run exists on a later commit
the same push carried: one push makes one run, on its head, and that run's range covers the commits
below it. "Same push" is read as "the run started within 120 seconds of the commit and the commit is an
ancestor of the run's head". A commit that landed while the gate was disabled fails that test, because
the next push's run starts at it rather than over it.

Every commit that fails the test is reported, and the gate's own checks are re-run over it so the report
says what the gate would have said. A commit the API cannot answer for is a finding too: silence is the
failure this audit exists to end.

It reports. It never reverts, never pushes, never edits a file.

  python3 .github/gate_audit.py [N]      exit 0 clean, exit 1 findings
"""
import calendar
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

GATE = ".github/ownership_gate.py"
GATE_WORKFLOW = "ownership_gate.yml"
TOKEN_EMAILS = ("actions@users.noreply.github.com", "github-actions[bot]")
SAME_PUSH_SECONDS = 120


def sh(*args):
    return subprocess.run(args, capture_output=True, text=True).stdout


def api(path):
    """(ok, payload). ok is False when the answer could not be read, never silently treated as zero."""
    repo = os.environ.get("GITHUB_REPOSITORY") or ""
    if not repo:
        return False, "GITHUB_REPOSITORY is not set"
    url = "https://api.github.com/repos/%s%s" % (repo, path)
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                               "User-Agent": "gate-audit"})
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return True, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return False, "HTTP %s" % e.code
    except Exception as e:
        return False, str(e)


def gate_runs():
    """(ok, [(head_sha, started_epoch)]) for the gate's recent runs."""
    ok, data = api("/actions/workflows/%s/runs?per_page=60" % GATE_WORKFLOW)
    if not ok:
        return False, data
    out = []
    for r in data.get("workflow_runs") or []:
        stamp = r.get("run_started_at") or r.get("created_at") or ""
        try:
            epoch = calendar.timegm(time.strptime(stamp[:19], "%Y-%m-%dT%H:%M:%S"))
        except Exception:
            epoch = 0
        out.append((r.get("head_sha") or "", epoch))
    return True, out


def commits(n):
    ref = "origin/main" if sh("git", "rev-parse", "--verify", "-q", "origin/main").strip() else "HEAD"
    out = sh("git", "log", "--first-parent", "-%d" % n, "--format=%H|%ae|%ce|%s", ref)
    rows = []
    for line in out.splitlines():
        parts = line.split("|", 3)
        if len(parts) == 4:
            rows.append(parts)
    return rows


def commit_epoch(sha):
    try:
        return int(sh("git", "show", "-s", "--format=%ct", sha).strip())
    except ValueError:
        return 0


def judged(sha, all_runs):
    for head, _epoch in all_runs:
        if head == sha:
            return True
    mine = commit_epoch(sha)
    if not mine:
        return False
    for head, epoch in all_runs:
        if not head or not epoch or abs(epoch - mine) > SAME_PUSH_SECONDS:
            continue
        if subprocess.run(["git", "merge-base", "--is-ancestor", sha, head],
                          capture_output=True).returncode == 0:
            return True
    return False


def gate_verdict(sha):
    """(problems, detail_lines) or (None, []) when the gate could not be run on this commit."""
    out = sh("python3", GATE, "--base", sha + "^", "--head", sha)
    if "problems:" not in out or "agent:" not in out:
        return None, []
    m = re.search(r"problems:\s*(\d+)", out)
    if not m:
        return None, []
    detail = [l.replace("::error title=ownership::", "")
              for l in out.splitlines() if l.startswith("::error")]
    return int(m.group(1)), detail


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    ok, all_runs = gate_runs()
    if not ok:
        print("::error title=gate audit::the gate's own runs could not be read, so no commit here can "
              "be called judged (%s)" % all_runs)
        return 1
    findings = 0
    for sha, author, committer, subject in commits(n):
        if judged(sha, all_runs):
            continue
        total, detail = gate_verdict(sha)
        token = author in TOKEN_EMAILS or committer in TOKEN_EMAILS
        findings += 1
        if total is None:
            print("::error title=gate audit::%s was never judged and could not be re-checked: %s"
                  % (sha[:9], subject[:70]))
            continue
        print("::error title=gate audit::%s was never judged%s; the gate would report %d problem(s): %s"
              % (sha[:9], " (token push)" if token else "", total, subject[:70]))
        for line in detail[:6]:
            print("    " + line)
    print("audited the last %d commit(s); unjudged: %d" % (n, findings))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
