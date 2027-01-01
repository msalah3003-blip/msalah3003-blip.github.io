#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_coverage.py — كم كوميت من آخر ٤٠ الحارس شافهم فعلًا.

2026-12-29 (main): الحارس بيسجّل الرفض بس، فملف فيه صف واحد في يومين كان بيتقرا
«مفيش مخالفات» وهو في الحقيقة «مفيش رصد». السكربت ده بيقيس التغطية نفسها:
كام كوميت اتفحص، وكام ما اتفحصش وليه، وبيكتب صف لكل واحد ما اتفحصش.

  python3 .github/gate_coverage.py            # قياس + كتابة صفوف الناقص
  python3 .github/gate_coverage.py --check    # قياس بس، من غير أي كتابة
"""
import datetime as dt
import json
import os
import subprocess
import sys

N = 40
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXITS = os.path.join(ROOT, "gate-exits.jsonl")
COVER = os.path.join(ROOT, "gate-coverage.json")


def sh(*args):
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True).stdout


def commits(n=N):
    out = sh("git", "log", "--format=%H %ct", "-%d" % n, "origin/main")
    rows = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2:
            rows.append((parts[0], int(parts[1])))
    return rows


def trailer(sha):
    body = sh("git", "log", "-1", "--format=%B", sha)
    for line in body.splitlines():
        s = line.strip()
        if s.startswith("Agent:") or s.startswith("Agent :"):
            return s.split(":", 1)[1].strip()
    return None


def rows():
    out = []
    try:
        for line in open(EXITS, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    except OSError:
        pass
    return out


def covered_set(rs):
    """كل كوميت دخل في مدى اتفحص — لا الصفوف اللي على الرأس بس."""
    seen = set()
    for r in rs:
        if r.get("mode") != "judged":
            continue
        for c in (r.get("commits") or []):
            seen.add(c)
        if r.get("head"):
            seen.add(r["head"])
    return seen


def main():
    write = "--check" not in sys.argv
    cs = commits()
    if not cs:
        print("::error title=gate coverage::مفيش كوميتات — origin/main مش مقروء")
        return 2
    rs = rows()
    seen = covered_set(rs)
    missing = [(sha, ts) for sha, ts in cs if sha not in seen]
    report = {
        "measured_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "commits_total": len(cs),
        "commits_covered": len(cs) - len(missing),
        "commits_no_run": len(missing),
        "coverage_pct": round(100.0 * (len(cs) - len(missing)) / len(cs), 1),
        "rows_before": len(rs),
        "rows_written": 0,
    }
    if write:
        now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        written = 0
        with open(EXITS, "a", encoding="utf-8") as fh:
            for sha, ts in missing:
                who = trailer(sha)
                reason = "no_trailer" if not who else "no_run"
                fh.write(json.dumps({"at": now, "sha": sha, "pusher": "", "agent": who or "None",
                                     "path": "(unreported)", "mode": "log-only",
                                     "reason": reason}, ensure_ascii=False) + "\n")
                written += 1
        report["rows_written"] = written
    json.dump(report, open(COVER, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
