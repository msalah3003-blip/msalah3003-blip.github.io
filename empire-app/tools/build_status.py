#!/usr/bin/env python3
"""One file that says which lines changed, so the app can say "there is an update".

The app cannot hash what it reads (no crypto in a file:// WebView), so the fingerprint is made here:
each line's served bytes are fetched from Pages, hashed, and written next to their size and the
file's own timestamp. The app compares the fingerprint it kept against this one; equal means nothing
new, different means there is an update.

Rules that matter:
  - The bytes hashed are the bytes Pages serves, not the bytes in this working tree. A file that was
    edited but not published has not changed for anyone reading the site, so it must not fire.
  - A line that could not be fetched is left out of `lines` and named in `errors` with its reason.
    It never gets a zero, an empty fingerprint or a copy of the previous value.
  - `at` is the file's own timestamp when it carries one. When it does not, `at` is empty rather
    than the build time, because the build time says nothing about when that line changed.

Usage: build_status.py [--out empire-app/data/status.json] [--base https://.../]
"""

import argparse
import hashlib
import json
import pathlib
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://msalah3003-blip.github.io/"
CAIRO = timezone(timedelta(hours=2))

# Only lines the app actually reads. A line the app never loads would notify about a change the
# screen cannot show.
LINES = [
    ("stages", "empire-app/status/stages.json"),
    ("plan2", "empire-app/status/plan2.json"),
    ("achievements", "empire-app/data/achievements.json"),
    ("queue-blogs", "empire-app/data/q-96d876d33df4a5694f901ea85c172fdf/queue-blogs.json"),
    ("channel-stats", "empire-app/data/channel-stats.json"),
    ("property-publications", "empire-app/data/property-publications.json"),
    ("channels-registry", "empire-app/data/channels-registry.json"),
    ("construction", "empire-app/data/construction.json"),
    ("numbers-history", "empire-app/data/numbers-history.json"),
    ("earnings", "empire-app/data/earnings-415645e604afb7e40e1dbc609bf154bf.json"),
]

# Field names a payload uses for "when this was built". First one present wins.
STAMP_FIELDS = ("generated_at", "built_at", "updated_at", "published_at", "at", "date", "snapshot_at")


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": "oneworld-status/1", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


def stamp_of(data):
    if not isinstance(data, dict):
        return ""
    for f in STAMP_FIELDS:
        v = data.get(f)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="empire-app/data/status.json")
    ap.add_argument("--base", default=BASE)
    args = ap.parse_args()

    now = datetime.now(CAIRO)
    lines, errors = {}, {}
    for name, path in LINES:
        url = args.base.rstrip("/") + "/" + path
        try:
            status, raw = fetch(url + "?_s=" + str(int(now.timestamp())))
        except urllib.error.HTTPError as e:
            errors[name] = "HTTP %s" % e.code
            continue
        except Exception as e:  # timeout, DNS, TLS
            errors[name] = type(e).__name__ + ": " + str(e)[:80]
            continue
        if status != 200 or not raw:
            errors[name] = "HTTP %s · %d bytes" % (status, len(raw or b""))
            continue
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            errors[name] = "الملف مش JSON (%d bytes)" % len(raw)
            continue
        lines[name] = {
            "url": path,
            "bytes": len(raw),
            "fp": hashlib.sha256(raw).hexdigest()[:12],
            "at": stamp_of(data),
        }

    out = {
        "schema": "oneworld.status/1",
        "generated_at": now.isoformat(timespec="seconds"),
        "note_ar": "بصمة آخر نسخة منشورة لكل خط. التطبيق بيقارنها باللي عنده، والاختلاف معناه فيه تحديث.",
        "base": args.base.rstrip("/") + "/",
        "lines": lines,
    }
    if errors:
        out["errors"] = errors

    p = pathlib.Path(args.out)
    p.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(out, ensure_ascii=False, indent=1) + "\n"

    # Do not churn the repository when nothing a reader can see has changed: the same fingerprints
    # mean the same content, and only the build time would differ.
    if p.exists():
        try:
            old = json.loads(p.read_text(encoding="utf-8"))
            if old.get("lines") == out["lines"] and old.get("errors") == out.get("errors"):
                print("status unchanged · %d lines · %d errors" % (len(lines), len(errors)))
                return 0
        except Exception:
            pass

    p.write_text(text, encoding="utf-8")
    print("wrote %s · %d lines · %d errors" % (p, len(lines), len(errors)))
    for k, v in lines.items():
        print("  %-22s %8d bytes  %s  %s" % (k, v["bytes"], v["fp"], v["at"] or "بدون توقيت داخلي"))
    for k, v in errors.items():
        print("  ERROR %-16s %s" % (k, v))
    return 0


if __name__ == "__main__":
    sys.exit(main())
