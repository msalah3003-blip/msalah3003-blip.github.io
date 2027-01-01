#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""trend_dispatch_guard.py — تشغيل واحد لكل دورة، حتى لكوميتات وكيل الترند.

2026-12-31 08:13 (main): وكيل الترند بيدفع بـGITHUB_TOKEN، والكوميتات دي مش بتطلق
`on.push`، فصفحات الترند والبيلد ما بيتحدّثوش غير لما حد تاني يدفع. القرار: وكيل النشر
(أنا) يبعت `workflow_dispatch` صريح، بشرطين:
  1. مفيش أكتر من dispatch واحد في الدورة.
  2. مفيش تشغيل شغال وقتها — عايزين نتخلص من التشغيلات المكررة مش نرجّعها.

القياس اللي بيتطبع كل مرة:
  - آخر تشغيل (وقت + نوع + نتيجة) وعدد التشغيلات الشغالة دلوقتي.
  - كوميتات الترند اللي بعد آخر تشغيل.
  - القرار: dispatch / skip (والسبب).

الاستخدام (من ala-ras-build، والتوكن من الـvault):
  ALA_TOKEN_FILE=... python3 tools/trend_dispatch_guard.py            # ينفّذ
  ALA_TOKEN_FILE=... python3 tools/trend_dispatch_guard.py --dry-run  # يقيس بس
"""
import argparse
import json
import os
import subprocess
import sys
import urllib.request

REPO = "msalah3003-blip/msalah3003-blip.github.io"
WF = "ala-ras-kol-daqiqa.yml"
RUNNING = ("in_progress", "queued", "requested", "waiting", "pending")
# كوميتات وكيل الترند: الرسالة بتبدأ بـ"one-world publisher trends:"
TREND_MARKS = ("one-world publisher", "trends:")


def _token():
    p = os.environ.get("ALA_TOKEN_FILE") or ""
    if p and os.path.exists(p):
        return open(p, encoding="utf-8").read().strip()
    return os.environ.get("GITHUB_TOKEN", "").strip()


def api(url, token, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "Bearer " + token)
    req.add_header("Accept", "application/vnd.github+json")
    if data:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read()
        return r.getcode(), (json.loads(raw) if raw else None)


def runs(token, n=20):
    code, d = api("https://api.github.com/repos/%s/actions/workflows/%s/runs?per_page=%d"
                  % (REPO, WF, n), token)
    return (d or {}).get("workflow_runs") or []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    token = _token()
    if not token:
        print("مفيش توكن (ALA_TOKEN_FILE أو GITHUB_TOKEN)")
        return 2
    rs = runs(token)
    if not rs:
        print("مفيش تشغيلات على الـworkflow خالص — محتاج dispatch أول")
    running = [r for r in rs if (r.get("status") in RUNNING)]
    last = rs[0] if rs else None
    if last:
        print("آخر تشغيل: %s · %s · %s" % (last.get("created_at"), last.get("event"),
                                          last.get("status") if last.get("conclusion") is None
                                          else last.get("conclusion")))
    print("تشغيلات شغالة دلوقتي: %d" % len(running))
    if running:
        print("القرار: skip — فيه تشغيل شغال (%s)، والdispatch التاني بيتلغي في الـconcurrency"
              % running[0].get("created_at"))
        return 0
    since = (last or {}).get("created_at") or "2026-01-01T00:00:00Z"
    try:
        out = subprocess.run(["git", "log", "origin/main", "--since=" + since,
                              "--format=%h|%an|%s"], capture_output=True, text=True,
                             timeout=30).stdout
    except Exception as e:  # noqa: BLE001
        print("مش قادر أقرا git: %s" % e)
        return 2
    trend = []
    for line in out.splitlines():
        parts = line.split("|", 2)
        if len(parts) < 3:
            continue
        sha, an, subj = parts
        if any(m in an or m in subj for m in TREND_MARKS):
            trend.append((sha, an, subj))
    print("كوميتات الترند بعد آخر تشغيل: %d" % len(trend))
    for sha, an, subj in trend[:5]:
        print("  %s %s" % (sha[:10], subj[:70]))
    if not trend:
        print("القرار: skip — مفيش كوميت ترند محتاج تشغيل")
        return 0
    if a.dry_run:
        print("القرار: dispatch مطلوب (dry-run، مفيش إرسال)")
        return 0
    code, _ = api("https://api.github.com/repos/%s/actions/workflows/%s/dispatches"
                  % (REPO, WF), token, method="POST", body={"ref": "main"})
    print("القرار: dispatch · HTTP %s (%s)" % (code, "ok" if code == 204 else "FAILED"))
    return 0 if code == 204 else 1


if __name__ == "__main__":
    sys.exit(main())
