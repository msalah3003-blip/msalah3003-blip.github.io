#!/usr/bin/env python3
"""Read the publish gate log and say what actually happened, not just what was checked.

A gate line is an attempt. A published line is a result. This matches every result to the
attempt that allowed it, and names the ones that have no attempt behind them.

  python3 gate_log_report.py [--dir PATH] [--json]
"""
import argparse, glob, json, os, sys
from collections import Counter
from datetime import datetime

D = "/home/sandbox/site/empire-app/data/gate-log"


def load(d):
    rows = []
    for f in sorted(glob.glob(os.path.join(d, "*.jsonl"))):
        for ln, line in enumerate(open(f, encoding="utf-8"), 1):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                r = {"at": None, "unreadable": line[:80]}
            r["_file"], r["_line"] = os.path.basename(f), ln
            rows.append(r)
    rows.sort(key=lambda r: ts(r) or datetime.min.replace(tzinfo=None))
    return rows


def kind_of(r):
    if r.get("kind") == "published":
        return "published"
    if r.get("verdict"):
        return "check"
    return "other"


def ts(r):
    """One clock: the log mixes Z and +02:00 stamps, so compare parsed times, never strings."""
    raw = str(r.get("at") or "")
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except Exception:
        return None


def key(r):
    """A check names the article in `draft`; a published record names it in `article`.
    The target only exists on the published side, so the pair is (article, platform)."""
    art = (r.get("article") or r.get("draft") or r.get("url") or "").split("#")[0].rstrip("/")
    plat = str(r.get("platform") or "").lower()
    return art, plat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=D)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--window-hours", type=float, default=6.0)
    a = ap.parse_args()
    rows = load(a.dir)
    checks = [r for r in rows if kind_of(r) == "check"]
    pubs = [r for r in rows if kind_of(r) == "published"]
    others = [r for r in rows if kind_of(r) == "other"]

    by_key = {}
    for c in checks:
        by_key.setdefault(key(c), []).append(c)

    matched, orphan, after_block = [], [], []
    for p in pubs:
        pt = ts(p)
        cands = [c for c in by_key.get(key(p), []) if ts(c) and pt and ts(c) <= pt]
        if not cands:
            orphan.append(p)
            continue
        last = cands[-1]
        if last.get("verdict") in ("pass", "warn"):
            matched.append((p, last))
        else:
            after_block.append((p, last))

    out = {
        "lines": len(rows),
        "checks": len(checks),
        "verdicts": dict(Counter(c.get("verdict") for c in checks)),
        "published": len(pubs),
        "published_after_pass": len(matched),
        "published_without_a_gate_line": len(orphan),
        "published_after_a_refusal": len(after_block),
        "other_lines": len(others),
        "orphans": [{"at": p.get("at"), "platform": p.get("platform"), "target": p.get("target"),
                     "article": p.get("article"), "post_id": p.get("post_id")} for p in orphan],
        "after_refusal": [{"at": p.get("at"), "article": p.get("article"),
                           "gate_verdict": c.get("verdict"), "gate_at": c.get("at")} for p, c in after_block],
    }
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        print("lines %(lines)d | checks %(checks)d %(verdicts)s | published %(published)d" % out)
        print("  published after a pass:      %(published_after_pass)d" % out)
        print("  published with no gate line: %(published_without_a_gate_line)d" % out)
        print("  published after a refusal:   %(published_after_a_refusal)d" % out)
        for o in out["orphans"]:
            print("  NO GATE LINE  %s | %s | %s | %s" % (o["at"], o["platform"], o["target"], (o["article"] or "")[:70]))
        for o in out["after_refusal"]:
            print("  PUBLISHED AFTER %s  %s | %s" % (o["gate_verdict"], o["at"], (o["article"] or "")[:70]))
    return 0 if not out["published_without_a_gate_line"] and not out["published_after_a_refusal"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
