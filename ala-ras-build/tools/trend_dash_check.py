#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""trend_dash_check.py — is the served trend dashboard stale, and if so dispatch one rebuild.

The page at https://msalah3003-blip.github.io/trend-engine/ is built, not live: `dashboard.yml` in
the trend-engine repo rebuilds it from the published feed and stamps the run time into the page as
`data-gen`. Its own cron is at :25 hourly, and scheduled runs in this account are unreliable, so the
page can sit for hours while the feed behind it is current.

What this reads: the SERVED PAGE's `data-gen` stamp, not the feed's generated_at. They are different
facts and the gap between them is the fault being watched.

What it does: if the stamp is older than 90 minutes, dispatch dashboard.yml ONCE and record the
dispatch with the stamp that triggered it. If a dashboard run already started in the last 15 minutes,
it does nothing — someone else may have dispatched, and a second dispatch is noise. A dispatch that
starts nothing is reported as such; the caller does not retry it in the same cycle.

    python3 tools/trend_dash_check.py            # check, dispatch only if stale
    python3 tools/trend_dash_check.py --dry-run  # check and say what it would do

Exit: 0 fresh or dispatched-and-started, 2 stale and no run appeared, 1 dispatch failed.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LOG = os.path.join(ROOT, "data", "trend-dispatch-log.jsonl")

PAGE = "https://msalah3003-blip.github.io/trend-engine/"
REPO = "msalah3003-blip/trend-engine"
WORKFLOW = "dashboard.yml"
STALE_MIN = 90
RECENT_RUN_MIN = 15
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"


def token():
    p = os.environ.get("ALA_TOKEN_FILE", "")
    if p and os.path.exists(p):
        return open(p, encoding="utf-8").read().strip()
    raise SystemExit("no token: set ALA_TOKEN_FILE")


def api(path, method="GET", data=None):
    req = urllib.request.Request(
        "https://api.github.com" + path, method=method,
        data=json.dumps(data).encode() if data is not None else None,
        headers={"Authorization": "token " + token(), "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json", "User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read()
            return r.status, (json.loads(body) if body.strip() else {})
    except urllib.error.HTTPError as e:
        return e.code, {"message": e.read().decode()[:300]}


RAW = "https://raw.githubusercontent.com/msalah3003-blip/trend-engine/main/docs/index.html"


def raw_stamp():
    """بصمة النسخة اللي على main نفسها، مش المخدومة.

    ليه الاتنين: المخدوم بيتأخر عن main بحوالي ساعة في طابور نشر Pages. لو main حديث والمخدوم قديم،
    المشكلة في طابور النشر مش في البناء — وdispatch تاني بيزوّد الطابور ومش بيحل حاجة.
    """
    req = urllib.request.Request(RAW, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        html = r.read().decode("utf-8", "replace")
    m = re.search(r'data-gen="([0-9T:\-]+Z)"', html)
    if not m:
        return None
    return dt.datetime.strptime(m.group(1), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)


def page_stamp():
    req = urllib.request.Request(PAGE, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        html = r.read().decode("utf-8", "replace")
    m = re.search(r'data-gen="([0-9T:\-]+Z)"', html)
    if not m:
        return None
    return dt.datetime.strptime(m.group(1), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)


def recent_run():
    st, d = api("/repos/%s/actions/workflows/%s/runs?per_page=1" % (REPO, WORKFLOW))
    if st != 200 or not d.get("workflow_runs"):
        return None
    r = d["workflow_runs"][0]
    created = dt.datetime.strptime(r["created_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    return {"id": r["id"], "created_at": r["created_at"], "created": created,
            "status": r["status"], "conclusion": r["conclusion"], "event": r["event"]}


def log(entry):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="dispatch even if the page looks fresh (a deliberate test)")
    args = ap.parse_args()

    now = dt.datetime.now(dt.timezone.utc)
    stamp = page_stamp()
    if stamp is None:
        print("trend dashboard: مفيش data-gen في الصفحة المخدومة — الفحص مش قادر يحكم")
        return 1
    age_min = int((now - stamp).total_seconds() // 60)
    raw = raw_stamp()
    raw_age = int((now - raw).total_seconds() // 60) if raw else None
    print("trend dashboard: مخدوم data-gen=%s (عمرها %d دقيقة) · main %s · الحد %d"
          % (stamp.strftime("%Y-%m-%dT%H:%M:%SZ"), age_min,
             (raw.strftime("%Y-%m-%dT%H:%M:%SZ") + " (عمرها %d دقيقة)" % raw_age) if raw else "غير مقروء",
             STALE_MIN))
    if raw and raw_age is not None and raw_age <= STALE_MIN and age_min > STALE_MIN and not args.force:
        print("  → main حديث والمخدوم متأخر: طابور نشر Pages، مش البناء. مفيش dispatch"
              " (المتأخر %d دقيقة)" % (age_min - raw_age))
        return 0
    if age_min <= STALE_MIN and not args.force:
        print("  → حديثة، مفيش dispatch")
        return 0

    last = recent_run()
    if last and (now - last["created"]).total_seconds() // 60 < RECENT_RUN_MIN and not args.force:
        print("  → قديمة بس فيه run بدأ %s (%s, %s) — مفيش dispatch تاني"
              % (last["created_at"], last["id"], last["conclusion"] or last["status"]))
        return 0

    if args.dry_run:
        print("  → كانت هتتعمل dispatch (dry run)")
        return 0

    st, d = api("/repos/%s/actions/workflows/%s/dispatches" % (REPO, WORKFLOW), method="POST",
                data={"ref": "main"})
    entry = {"at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "page_stamp": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
             "age_min": age_min, "dispatch_http": st, "run_id": None}
    if st not in (204, 201):
        entry["error"] = d.get("message", "")[:200]
        log(entry)
        print("  ✗ الـdispatch فشل: HTTP %s %s" % (st, entry["error"]))
        return 1

    # A 204 means "accepted", not "started": wait for a run id, and say so if none appears.
    for _ in range(12):
        time.sleep(5)
        last = recent_run()
        if last and last["created"] > now - dt.timedelta(minutes=2):
            entry["run_id"] = last["id"]
            entry["run_status"] = last["status"]
            log(entry)
            print("  ✓ dispatch مقبول، run=%s (%s)" % (last["id"], last["status"]))
            return 0
    log(entry)
    print("  ✗ dispatch رجع 204 بس مفيش run ظهر في دقيقة — مفيش إعادة محاولة في الدورة دي")
    return 2


if __name__ == "__main__":
    sys.exit(main())
