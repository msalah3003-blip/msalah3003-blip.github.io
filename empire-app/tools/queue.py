#!/usr/bin/env python3
"""Crawl submission queue for the ONE WORLD site fleet.

One source of truth for the site list: sites.txt on the repo's main branch
(the same file the daily search-engines reading uses). A blog added there is
picked up on the next run with no other edit.

What it does, per host:
  1. reads the site list, diffs it against the saved state to find new sites
  2. pulls every URL from the host's /sitemap.xml
  3. checks whether IndexNow can verify the host (is <key>.txt live at the root?)
  4. submits the eligible hosts to api.indexnow.org in one request each
  5. records what happened per host, so the next run only reports changes

IndexNow is the only engine that can be pushed without an account. Blogger
subdomains cannot host a root key file, so they are reported as
"no-root-key" and left to ordinary crawling (robots.txt + sitemap, both of
which the daily reading already verifies).

Usage:
  python3 queue.py                # run: submit eligible, print a report
  python3 queue.py --dry-run      # read and plan, submit nothing
  python3 queue.py --report       # print the last report, no network
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request

REPO_RAW = "https://raw.githubusercontent.com/msalah3003-blip/msalah3003-blip.github.io/main/sites.txt"
INDEXNOW = "https://api.indexnow.org/indexnow"
KEY = "c9020452ce434411ba17ab17d90c1843"
HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state.json")
REPORT = os.path.join(HERE, "last-report.json")
UA = "ONE-WORLD-crawl-queue/1.0"
# Hosts that are not blogs in sites.txt: the repo's own GitHub Pages site.
EXTRA_SITES = ["https://msalah3003-blip.github.io"]
# إرسال واحد بس لما مجموعة الروابط تتغير، وبالكتير مرة كل 24 ساعة لو ما اتغيرتش.
MIN_GAP_CHANGED = datetime.timedelta(minutes=60)
MAX_AGE_UNCHANGED = datetime.timedelta(hours=24)


def fingerprint(urls):
    """بصمة مجموعة الروابط — بتتغير بس لما الروابط نفسها تتغير."""
    return hashlib.sha256("\n".join(sorted(urls)).encode("utf-8")).hexdigest()[:16]


def send_gate(prev, fp, now=None):
    """(يتبعت؟، السبب) — prev = سجل آخر إرسال للموقع."""
    now = now or datetime.datetime.now().astimezone()
    at = (prev or {}).get("at")
    if not at:
        return True, "first-submit"
    try:
        prev_at = datetime.datetime.fromisoformat(at)
    except ValueError:
        return True, "unreadable-last-submit"
    age = now - prev_at
    if (prev or {}).get("fingerprint") == fp:
        if age >= MAX_AGE_UNCHANGED:
            return True, "unchanged-set daily refresh"
        return False, "unchanged-set; next allowed %s" % (prev_at + MAX_AGE_UNCHANGED).isoformat(timespec="minutes")
    if age < MIN_GAP_CHANGED:
        return False, "changed-set but rate-limited; last %s" % prev_at.isoformat(timespec="minutes")
    return True, "url-set-changed"


def get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read().decode("utf-8", "replace")


def post_json(url, payload, timeout=60):
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": UA},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def site_list():
    _, text = get(REPO_RAW)
    blogs = [line.strip().rstrip("/") for line in text.splitlines() if line.strip().startswith("http")]
    return list(dict.fromkeys(blogs + EXTRA_SITES))


def sitemap_urls(site, children=10):
    """Every page <loc> the host declares. Empty list when the sitemap is missing.

    A sitemapindex is followed one level: its <loc>s are child sitemaps, not pages, and submitting
    them as pages would send the engine a list of sitemap files. Blogger serves an index, GitHub
    Pages serves a plain urlset, so both shapes are normal here.
    """
    try:
        status, text = get(site + "/sitemap.xml")
    except Exception:
        return []
    if status != 200:
        return []
    locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", text)
    if "<sitemapindex" not in text:
        return sorted(dict.fromkeys(locs))
    pages = []
    for child in locs[:children]:
        try:
            s2, t2 = get(child)
        except Exception:
            continue
        if s2 == 200:
            pages += re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", t2)
    return sorted(dict.fromkeys(pages))


def indexnow_ready(site):
    """True when the host serves the key file at its root with the key in it."""
    try:
        status, text = get(site + "/" + KEY + ".txt", timeout=20)
    except Exception:
        return False
    return status == 200 and KEY in text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()

    if args.report:
        print(json.dumps(load(REPORT, {"note": "no report yet"}), ensure_ascii=False, indent=1))
        return

    state = load(STATE, {"sites": [], "submitted": {}})
    sites = site_list()
    new_sites = [s for s in sites if s not in state["sites"]]

    rows = []
    for site in sites:
        urls = sitemap_urls(site)
        ready = indexnow_ready(site)
        row = {"site": site, "urls": len(urls), "indexnow_ready": ready, "submitted": None, "note": ""}
        if not urls:
            row["note"] = "sitemap empty or unreadable"
        elif not ready:
            row["note"] = "no-root-key (IndexNow impossible on this host; relies on sitemap crawl)"
        elif args.dry_run:
            row["note"] = "would submit"
        else:
            fp = fingerprint(urls)
            send, why = send_gate(state["submitted"].get(site), fp)
            if not send:
                row["note"] = why
                rows.append(row)
                continue
            payload = {
                "host": site.split("//", 1)[1],
                "key": KEY,
                "keyLocation": site + "/" + KEY + ".txt",
                "urlList": urls,
            }
            status, body = post_json(INDEXNOW, payload)
            row["submitted"] = status
            row["note"] = "accepted" if status in (200, 202) else body[:200]
            state["submitted"][site] = {"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                                        "status": status, "urls": len(urls), "fingerprint": fp, "why": why}
        rows.append(row)

    report = {
        "at": __import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
        "sites": len(sites),
        "new_sites": new_sites,
        "indexnow_ready": sum(1 for r in rows if r["indexnow_ready"]),
        "submitted_ok": sum(1 for r in rows if r["submitted"] in (200, 202)),
        "urls_total": sum(r["urls"] for r in rows),
        "rows": rows,
    }
    if not args.dry_run:
        state["sites"] = sites
        with open(STATE, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=1)
    with open(REPORT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)

    print("sites=%d new=%d indexnow_ready=%d submitted_ok=%d urls=%d"
          % (report["sites"], len(new_sites), report["indexnow_ready"], report["submitted_ok"], report["urls_total"]))
    if new_sites:
        print("NEW:", ", ".join(new_sites))
    for r in rows:
        print("%-45s urls=%-5d %s" % (r["site"].split("//")[1], r["urls"], r["note"]))


if __name__ == "__main__":
    sys.exit(main())
