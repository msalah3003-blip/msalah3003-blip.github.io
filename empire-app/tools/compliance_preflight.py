#!/usr/bin/env python3
"""Pre-publish gate for the production line.

One call before a post is published. It runs the compliance guard on the draft and
either lets it through (exit 0) or stops it (exit 1), writing the post name, the
verdict, the rule that fired and the reason into a log the line and the register
can both read.

    python3 compliance_preflight.py --draft /path/to/draft.json
    python3 compliance_preflight.py --dir /path/to/drafts          # every *.json, newest first
    python3 compliance_preflight.py --draft - --json < draft.json  # draft on stdin

A draft is JSON with at least: title, body, url, platform (or blog).
Exit codes: 0 pass (or warn), 1 blocked, 2 the check could not run.
"""
import argparse, json, os, subprocess, sys, time, glob

GUARD = "/home/sandbox/site/empire-app/tools/compliance_publish_guard.py"
RULES = "/home/sandbox/out/compliance.json"
LOG = "/home/sandbox/out/preflight_log.jsonl"
_HERE = os.path.dirname(os.path.abspath(__file__))
REGRESSION = (os.path.join(_HERE, "rule_regression.py") if os.path.exists(os.path.join(_HERE, "rule_regression.py"))
              else "/home/sandbox/rule_regression.py")

def run_guard(path, rules):
    p = subprocess.run([sys.executable, GUARD, "--rules", rules, "--draft", path, "--json"],
                       capture_output=True, text=True, timeout=180)
    out = (p.stdout or "").strip()
    try:
        return json.loads(out), p.returncode, (p.stderr or "").strip()
    except Exception:
        return None, p.returncode, (p.stderr or out).strip()[:400]

def regression(rules):
    """A rule that used to enforce and stopped is not a pass. Refuse before looking at the draft."""
    try:
        p = subprocess.run([sys.executable, REGRESSION, "--rules", rules, "--json", "--no-update"],
                           capture_output=True, text=True, timeout=120)
        if p.returncode == 3:
            return json.loads(p.stdout or "{}")
    except Exception:
        return {"verdict": "unknown", "stopped_enforcing": []}
    return None


def check(path, rules, quiet=False):
    stop = regression(rules)
    if stop:
        rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "draft": path, "post": "(not checked)",
               "verdict": "cannot-check", "exit": 2,
               "stopped_enforcing": stop.get("stopped_enforcing"),
               "error": "a rule that was enforcing has stopped: nothing may pass until it is restored"}
        try:
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except Exception:
            pass
        if not quiet:
            print("CANNOT CHECK  %s" % os.path.basename(path))
            print("   STOPPED ENFORCING: %s" % ", ".join(x["rule"] for x in stop.get("stopped_enforcing") or []))
            print("   a publish cannot pass while a rule that used to fire is gone")
        return 2
    res, code, err = run_guard(path, rules)
    name = os.path.basename(path)
    verdict = (res or {}).get("verdict") or ("error" if code == 2 else "unknown")
    try:
        _t = json.load(open(path, encoding="utf-8"))
    except Exception:
        _t = {}
    post_name = _t.get("title") or name
    if verdict == "block": rc = 1
    elif verdict in ("pass", "warn"): rc = 0
    else: rc = 2
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "draft": path, "post": post_name,
           "verdict": verdict, "exit": rc, "rules_of": (res or {}).get("rules_generated_at"),
           "rules_total": (res or {}).get("rules_total"), "rules_verified": (res or {}).get("rules_verified"),
           "laws": len((res or {}).get("laws") or []),
           "similarity_threshold": (res or {}).get("similarity_threshold"),
           "findings": [{k: f.get(k) for k in ("level", "rule_id", "title_ar", "why_ar")}
                        for f in ((res or {}).get("findings") or [])[:20]],
           "blocked": [], "manual_rules": (res or {}).get("manual_rules") or [], "error": err or None}
    for r in ((res or {}).get("findings") or [])[:20]:
        if r.get("level") == "block":
            rec["blocked"].append({"rule": r.get("rule_id"), "title": r.get("title_ar"),
                                   "why": r.get("why_ar"), "source": r.get("source_url"),
                                   "read_at": r.get("read_at")})
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception as e:
        print("WARN: could not write the log: %s" % e, file=sys.stderr)
    if not quiet:
        head = {"block": "BLOCKED", "pass": "PASS", "warn": "PASS (warn)"}.get(verdict, "CANNOT CHECK")
        print("%-12s %s  (%s)" % (head, name, verdict))
        for b in rec["blocked"]:
            print("   rule %s | %s | %s" % (b["rule"], b["title"], b["why"]))
            if b.get("source"):
                print("   source %s (read %s)" % (b["source"], b.get("read_at")))
        if rec["error"]:
            print("   error: %s" % rec["error"])
    return rc

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft"); ap.add_argument("--dir")
    ap.add_argument("--rules", default=RULES)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(a.rules):
        print("CANNOT CHECK: no register at %s" % a.rules); return 2
    if a.draft == "-":
        tmp = "/tmp/_preflight_stdin.json"
        open(tmp, "w", encoding="utf-8").write(sys.stdin.read())
        return check(tmp, a.rules, a.quiet)
    if a.draft:
        return check(a.draft, a.rules, a.quiet)
    if a.dir:
        files = sorted(glob.glob(os.path.join(a.dir, "*.json")), key=os.path.getmtime, reverse=True)
        if not files:
            print("no drafts in %s" % a.dir); return 0
        worst = 0
        for f in files:
            worst = max(worst, check(f, a.rules, a.quiet))
        return worst
    ap.error("pass --draft or --dir")

if __name__ == "__main__":
    sys.exit(main())
