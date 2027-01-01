#!/usr/bin/env python3
"""Say out loud when a rule that was enforcing stopped enforcing.

A rule disappearing is invisible: the gate simply stops mentioning it, and a clean
verdict then reads like a pass. This compares the live register against the last good
baseline and refuses to let a publish through while any rule that was enforcing is gone,
unverified, or no longer in force.

  python3 rule_regression.py [--rules PATH] [--baseline PATH] [--json] [--update]

Exit 0: nothing regressed (baseline refreshed when --update is passed or by default on clean runs).
Exit 3: a rule regressed. Nothing is allowed to pass until it is restored.
"""
import argparse, json, os, sys, time

RULES = "/home/sandbox/out/compliance.json"
BASE = "/home/sandbox/out/rules_baseline.json"
LOG = "/home/sandbox/out/rule_regression_log.jsonl"


def enforcing_ids(feed):
    out = {}
    for r in feed.get("rules", []):
        if r.get("verified") and not r.get("stale"):
            out[r["id"]] = r.get("source_id")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rules", default=RULES)
    ap.add_argument("--baseline", default=BASE)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--update", action="store_true")
    ap.add_argument("--no-update", action="store_true")
    a = ap.parse_args()
    feed = json.load(open(a.rules, encoding="utf-8"))
    live = enforcing_ids(feed)
    base = {}
    if os.path.exists(a.baseline):
        base = json.load(open(a.baseline, encoding="utf-8")).get("rules", {})
    lost = sorted(set(base) - set(live))
    added = sorted(set(live) - set(base))
    res = {"checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "enforcing_now": len(live), "baseline": len(base),
           "stopped_enforcing": [{"rule": k, "source": base[k]} for k in lost],
           "newly_enforcing": added,
           "verdict": "STOPPED ENFORCING" if lost else "intact"}
    if lost:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(res, ensure_ascii=False) + "\n")
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print("rules enforcing now: %d, baseline: %d, newly enforcing: %d" %
              (len(live), len(base), len(added)))
        for x in res["stopped_enforcing"]:
            print("  STOPPED ENFORCING  %-32s (source %s)" % (x["rule"], x["source"]))
        if not lost:
            print("  nothing that was enforcing has stopped")
    if not lost and not a.no_update:
        json.dump({"updated_at": res["checked_at"], "rules": live},
                  open(a.baseline, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 3 if lost else 0


if __name__ == "__main__":
    raise SystemExit(main())
