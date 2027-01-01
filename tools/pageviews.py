#!/usr/bin/env python3
"""Record each blog's pageviews from the Blogger API, once per run, so a trend
line can exist at all.

Why this exists: the Blogger API only exposes three windows (7DAYS, 30DAYS,
all), so there is no daily series to ask for. The only way to get a trend is to
store the 30-day figure every day and read the differences afterwards.

Sources
  GET /blogger/v3/blogs/{blogId}/pageviews?range=7DAYS|30DAYS|all
  scope: https://www.googleapis.com/auth/blogger  (the same scope posting needs,
  so any token that can publish can read pageviews)

Token
  env BLOGGER_TOKEN, or --token-file PATH. With no token the run records
  nothing, says so plainly, and exits 0: the daily job must not fail over a
  missing credential, and a number is never invented.

Output
  data/pageviews/blogs.json    subdomain -> blog id, resolved from the public feeds
  data/pageviews/history.json  every snapshot ever taken, by date, per blog
  data/pageviews/latest.json   the newest snapshot plus the network totals
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data", "pageviews")

BLOGS = ["tarikh-hadarat", "architecture-engineer", "english-bel-arabiyy", "sharh-bebasata",
         "ulum-basita-science", "little-hearts-world-tv", "mostaqbal-alalam", "arabic-animal-world-ar",
         "ghumood-wa-alghaz", "hekayat-alnojoom", "cairoontheline", "simple-science-explained",
         "lemondeexplique", "unmundoexplicado", "ummundoexplicado", "9amazon",
         "ilmondospiegato", "diewelterklaert", "dunyaaciklandi"]

API = "https://www.googleapis.com/blogger/v3/blogs/%s/pageviews?range=%s"
UA = {"User-Agent": "Mozilla/5.0 (pageviews)"}
CAIRO = timezone(timedelta(hours=2))


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")


def resolve_ids():
    """Blog ids come from the public feeds, so this needs no token."""
    path = os.path.join(DATA, "blogs.json")
    ids = read_json(path, {})
    missing = [b for b in BLOGS if b not in ids]
    for sub in missing:
        try:
            req = urllib.request.Request(
                "https://%s.blogspot.com/feeds/posts/default?alt=json&max-results=0" % sub, headers=UA)
            body = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
            m = re.search(r'"id":\{"\$t":"tag:blogger\.com,1999:blog-(\d+)"', body)
            if m:
                ids[sub] = m.group(1)
                print("resolved %s -> %s" % (sub, m.group(1)))
        except Exception as e:
            print("could not resolve %s: %s" % (sub, e), file=sys.stderr)
    if ids:
        write_json(path, ids)
    return ids


def token():
    if os.environ.get("BLOGGER_TOKEN"):
        return os.environ["BLOGGER_TOKEN"].strip()
    for i, a in enumerate(sys.argv):
        if a == "--token-file" and i + 1 < len(sys.argv):
            with open(sys.argv[i + 1], encoding="utf-8") as f:
                return f.read().strip()
    return None


def pageviews(bid, rng, tok):
    req = urllib.request.Request(API % (bid, rng), headers=dict(UA, Authorization="Bearer " + tok))
    body = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    j = json.loads(body)
    counts = j.get("counts", [])
    if not counts:
        raise ValueError("no counts in the response")
    return int(counts[0]["count"])


def main():
    ids = resolve_ids()
    if "--dry-run" in sys.argv:
        print("%d blog ids known, nothing fetched" % len(ids))
        return 0
    tok = token()
    if not tok:
        print("no Blogger token in this environment: pageviews not recorded this run.\n"
              "Set BLOGGER_TOKEN or pass --token-file. The history file is left untouched.",
              file=sys.stderr)
        return 0

    today = datetime.now(CAIRO).date().isoformat()
    history = read_json(os.path.join(DATA, "history.json"), {})
    snap, failed = {}, []
    for sub in BLOGS:
        bid = ids.get(sub)
        if not bid:
            failed.append(sub)
            continue
        row = {}
        try:
            for rng, key in (("7DAYS", "d7"), ("30DAYS", "d30"), ("all", "all")):
                row[key] = pageviews(bid, rng, tok)
        except urllib.error.HTTPError as e:
            failed.append("%s (HTTP %s)" % (sub, e.code))
            continue
        except Exception as e:
            failed.append("%s (%s)" % (sub, e))
            continue
        snap[sub] = row
        history.setdefault(sub, {})[today] = row

    if not snap:
        print("nothing recorded: every blog failed (%s)" % ", ".join(failed), file=sys.stderr)
        return 1

    network = {k: sum(r[k] for r in snap.values()) for k in ("d7", "d30", "all")}
    network["blogs_reporting"] = len(snap)
    network["blogs_expected"] = len(BLOGS)
    history.setdefault("_network", {})[today] = network
    write_json(os.path.join(DATA, "history.json"), history)
    write_json(os.path.join(DATA, "latest.json"), {
        "date": today, "network": network, "blogs": snap,
        "missing": failed,
        "note": "pageviews as Blogger reports them; d7 and d30 are rolling windows, "
                "so a trend is read from the stored history, not from one snapshot",
    })

    print("%s: %d of %d blogs, 7-day %d, 30-day %d, all time %d"
          % (today, network["blogs_reporting"], network["blogs_expected"],
             network["d7"], network["d30"], network["all"]))
    if failed:
        print("not recorded: %s" % ", ".join(failed), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
