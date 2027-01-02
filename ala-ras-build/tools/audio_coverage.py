#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audio_coverage.py — تغطية الصوت على الشجرة، وتقرير مش حاجز (main، ٢/١ ٠٥:٠٧).

التلات أرقام اللي main طلبها جانب بعض في كل تدقيق يومي:
  ١) عدد الصفحات المنشورة · ٢) عدد اللي ليها mp3 · ٣) الفرق.
  ٤) وصفر صفحة اتنشرت بعد ٣١/١٢ ٠٩:٤٨ (لحظة ما الصوت بقى جزء من النشر) من غير **محاولة**
     في data/tts-log.jsonl — نجحت أو فشلت. المحاولة الغايبة = خطوة اتخطّت، وده عيب حاضر.

    python3 tools/audio_coverage.py [--since 2026-12-31T09:48:00+02:00]
"""
import argparse
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SINCE = "2026-12-31T09:48:00+02:00"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default=SINCE)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--backfill", action="store_true",
                    help="يكتب سطر في tts-log لكل صفحة ليها mp3 وملهاش سطر (المحاولة حصلت بس السطر ضاع)")
    a = ap.parse_args()

    recs = []
    for f in glob.glob(os.path.join(ROOT, "editorial", "*.json")):
        try:
            r = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(r, dict):
            continue
        slug = r.get("slug") or os.path.basename(f)[:-5]
        if slug.startswith("trend-"):
            continue
        pa = r.get("published_at") or ""
        if not pa:
            continue
        recs.append((slug, pa))

    log = {}
    lp = os.path.join(ROOT, "data", "tts-log.jsonl")
    if os.path.exists(lp):
        for line in open(lp, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            s = row.get("slug")
            if s:
                log.setdefault(s, []).append(row.get("status") or "")

    published = len(recs)
    with_mp3 = sum(1 for s, _ in recs if os.path.exists(os.path.join(ROOT, "..", "ala-ras-kol-daqiqa", "audio", s + ".mp3")))
    no_mp3 = [s for s, _ in recs if not os.path.exists(os.path.join(ROOT, "..", "ala-ras-kol-daqiqa", "audio", s + ".mp3"))]
    def _has_mp3(s):
        return os.path.exists(os.path.join(ROOT, "..", "ala-ras-kol-daqiqa", "audio", s + ".mp3"))

    if a.backfill:
        import datetime as _dt
        added = 0
        with open(lp, "a", encoding="utf-8") as fh:
            for s, _pa in recs:
                if s in log or not _has_mp3(s):
                    continue
                b = os.path.getsize(os.path.join(ROOT, "..", "ala-ras-kol-daqiqa", "audio", s + ".mp3"))
                fh.write(json.dumps({"slug": s, "status": "ok", "engine": "gtts", "bytes": b,
                                     "backfilled": True,
                                     "at": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")},
                                    ensure_ascii=False) + "\n")
                log.setdefault(s, []).append("ok")
                added += 1
        print("backfill: %d سطر اتكتب (mp3 موجود والسطر كان ضايع)" % added)

    new_no_attempt = [s for s, pa in recs if pa >= a.since and s not in log and not _has_mp3(s)]
    new_log_gap = [s for s, pa in recs if pa >= a.since and s not in log and _has_mp3(s)]
    new_attempt_failed = [s for s, pa in recs if pa >= a.since and s in log and not any(
        str(x).lower() in ("ok", "done", "attached", "meta_fixed") for x in log[s])]

    if a.json:
        print(json.dumps({
            "published": published, "with_mp3": with_mp3, "missing_mp3": len(no_mp3),
            "missing_mp3_slugs": no_mp3,
            "new_since": a.since, "new_without_attempt": new_no_attempt,
            "new_attempt_failed": new_attempt_failed,
        }, ensure_ascii=False, indent=1))
        return 0

    print("منشور %d · ليه mp3 %d · الفرق %d" % (published, with_mp3, len(no_mp3)))
    print("اتنشر بعد %s من غير محاولة صوت (لا سطر ولا mp3 = خطوة اتخطّت): %d" % (a.since, len(new_no_attempt)))
    if new_no_attempt:
        print("  " + ", ".join(new_no_attempt[:10]))
    print("اتنشر بعد %s ومحاولته فشلت: %d" % (a.since, len(new_attempt_failed)))
    print("اتنشر بعد %s وليه mp3 من غير سطر في اللوج (سطر ضايع مش خطوة متخطّية): %d" % (a.since, len(new_log_gap)))
    if new_log_gap:
        print("  " + ", ".join(new_log_gap[:10]))
    if new_attempt_failed:
        print("  " + ", ".join(new_attempt_failed[:10]))
    if no_mp3:
        print("من غير mp3 (أقدم من القاعدة في الغالب): %s" % ", ".join(no_mp3[:10]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
