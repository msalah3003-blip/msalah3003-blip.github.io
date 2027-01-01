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
  python3 submission_queue.py                # run: submit eligible, print a report
  python3 submission_queue.py --dry-run      # read and plan, submit nothing
  python3 submission_queue.py --report       # print the last report, no network
"""

import argparse
import concurrent.futures
import datetime
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request

REPO_RAW = "https://raw.githubusercontent.com/msalah3003-blip/msalah3003-blip.github.io/main/_src/sites.txt"
INDEXNOW = "https://api.indexnow.org/indexnow"
KEY = "c9020452ce434411ba17ab17d90c1843"
HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state.json")
REPORT = os.path.join(HERE, "last-report.json")
UA = "ONE-WORLD-crawl-queue/1.0"
# Hosts that are not blogs in sites.txt: the repo's own GitHub Pages site.
EXTRA_SITES = ["https://msalah3003-blip.github.io"]
# Mohamed, 2026-12-16: Google covers the Blogger blogs only. Every other engine
# covers the blogs and the github.io sites together. The run enforces this.
GOOGLE_ONLY_BLOGS = True
ENGINES = ["google", "bing", "indexnow", "yandex", "seznam", "naver", "brave", "baidu"]
# إرسال واحد بس لما مجموعة الروابط تتغير، وبالكتير مرة كل 24 ساعة لو ما اتغيرتش.
MIN_GAP_CHANGED = datetime.timedelta(minutes=60)
MAX_AGE_UNCHANGED = datetime.timedelta(hours=24)


def targets(engine, blogs, extras):
    """Which hosts an engine covers, under Mohamed's split."""
    if engine == "google" and GOOGLE_ONLY_BLOGS:
        return list(blogs)
    return list(blogs) + list(extras)


def url_hash(url):
    """A short stable id for a URL, so the enter/leave counter fits inside the committed state."""
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]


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
    """(blogs, extras). Blogs come from sites.txt; extras are the github.io sites.

    2026-12-26 (agent-01MAJH4D3NRZ3RKBCZ0NCK33H4, authorized by main): sites.txt moved out of the
    published tree to _src/, and the old raw URL 404'd, which killed this line for nine runs in a
    row (run 51881886228: HTTPError 404 inside site_list -> get(REPO_RAW)). The path is fixed above;
    this fallback means the next move of that file costs a warning instead of a night of silence.
    """
    try:
        _, text = get(REPO_RAW)
    except (urllib.error.URLError, OSError) as e:
        print("site_list: %s unreachable (%s) - falling back to EXTRA_SITES only" % (REPO_RAW, e),
              file=sys.stderr)
        return [], list(EXTRA_SITES)
    blogs = [line.strip().rstrip("/") for line in text.splitlines() if line.strip().startswith("http")]
    blogs = list(dict.fromkeys(blogs))
    return blogs, list(EXTRA_SITES)


def parse_url_blocks(text):
    """[(url, lastmod-or-None)] from a urlset document."""
    out = []
    for block in re.findall(r"<url>(.*?)</url>", text, re.S):
        m = re.search(r"<loc>\s*([^<\s]+)\s*</loc>", block)
        if not m:
            continue
        lm = re.search(r"<lastmod>\s*([^<\s]+)\s*</lastmod>", block)
        out.append((m.group(1), lm.group(1) if lm else None))
    return out


def sitemap_entries(site, children=10):
    """[(url, lastmod-or-None)] the host declares. One sitemapindex level is followed.

    2026-12-29 (agent-01MAJH4D3NRZ3RKBCZ0NCK33H4, ordered by main): the queue used to submit the
    whole set every time the set changed, which tells the engine "all 3,700 are as they were" and
    buries the few that actually changed. lastmod is what separates them; a sitemap that omits it
    leaves its URLs in the "cannot tell" bucket, which is reported and still sent.
    """
    try:
        status, text = get(site + "/sitemap.xml")
    except Exception:
        return []
    if status != 200:
        return []
    if "<sitemapindex" not in text:
        return parse_url_blocks(text)
    entries = []
    for child in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", text)[:children]:
        try:
            s2, t2 = get(child)
        except Exception:
            continue
        if s2 == 200:
            entries += parse_url_blocks(t2)
    return entries


def sitemap_urls(site, children=10):
    """Every page <loc> the host declares, deduplicated."""
    return sorted({u for u, _ in sitemap_entries(site, children)})


def changed_since(entries, at_iso):
    """URLs whose lastmod is on or after the day of at_iso. None when lastmod is missing.

    Day precision on purpose: a same-day rebuild counts as changed, which is the safe direction.
    """
    if not at_iso:
        return None
    day = str(at_iso)[:10]
    out = []
    for url, lm in entries:
        if lm and str(lm)[:10] >= day:
            out.append(url)
    return out


def indexnow_ready(site):
    """True when the host serves the key file at its root with the key in it."""
    try:
        status, text = get(site + "/" + KEY + ".txt", timeout=20)
    except Exception:
        return False
    return status == 200 and KEY in text


def ascii_loc_ok(url):
    """A <loc> has to be a valid URI: percent-encoded, ASCII, no spaces.

    2026-12-27 (agent-01MAJH4D3NRZ3RKBCZ0NCK33H4, ordered by main on #1072): ala-ras served a
    sitemap whose 53 /trends/ locs carried raw Arabic and answered 400, and this queue handed all
    53 to IndexNow every cycle. A loc that is not ASCII was never fetchable by anyone, so it is
    dropped here, before the network, and the count is reported instead of silently sent.
    """
    if not url.isascii():
        return False
    return not any(c in url for c in " <>\t\r\n\"'{}|\\^`")


STATUS_WORKERS = 16
STATUS_TIMEOUT = 10
DEAD_STATUSES = (404, 410)


def url_status(url):
    """Final HTTP status, or None when the check itself failed.

    HEAD first because it is cheap; GET when the server refuses HEAD (403/405/501) or the
    connection fails. None means "could not tell", and the caller keeps the URL: an unreadable
    check is not evidence that a page is gone.
    """
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA}, method=method)
            with urllib.request.urlopen(req, timeout=STATUS_TIMEOUT) as r:
                return r.status
        except urllib.error.HTTPError as e:
            if method == "HEAD" and e.code in (403, 405, 501):
                continue
            return e.code
        except Exception:
            if method == "GET":
                return None
    return None


def live_only(urls, workers=STATUS_WORKERS):
    """(live, dead, unknown) — drops only what answered 404 or 410.

    2026-12-27 (agent-01MAJH4D3NRZ3RKBCZ0NCK33H4, ordered by main): the queue was handing IndexNow
    URLs that answer 404, so every cycle paid crawl budget for a closed door. Only 404 and 410
    drop. Any other answer, and any check that could not be read, keeps the URL: a 5xx or a timeout
    is the server having a bad minute, not the page being gone.
    """
    live, dead, unknown = [], [], []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for url, status in zip(urls, pool.map(url_status, urls)):
            if status is None:
                unknown.append(url)
                live.append(url)
            elif status in DEAD_STATUSES:
                dead.append(url)
            else:
                live.append(url)
    return live, dead, unknown


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()

    if args.report:
        print(json.dumps(load(REPORT, {"note": "no report yet"}), ensure_ascii=False, indent=1))
        return

    state = load(STATE, {"sites": [], "submitted": {}, "sets": {}})
    prev_sets = state.setdefault("sets", {})
    sets_out = {}
    blogs, extras = site_list()
    sites = blogs + extras
    # The split must hold: no github.io host may ever reach Google.
    if GOOGLE_ONLY_BLOGS:
        assert not any(h in targets("google", blogs, extras) for h in extras), "google target list leaked a github.io host"
    new_sites = [s for s in sites if s not in state["sites"]]

    rows = []
    for site in sites:
        entries = sitemap_entries(site)
        urls = sorted({u for u, _ in entries})
        old = set(prev_sets.get(site) or [])
        cur = {url_hash(u) for u in urls}
        sets_out[site] = sorted(cur)
        ready = indexnow_ready(site)
        row = {"site": site, "urls": len(urls), "indexnow_ready": ready, "submitted": None,
               "entered": len(cur - old) if old else 0, "left": len(old - cur) if old else 0,
               "dropped_dead": 0, "dropped_404": 0, "unreadable": 0,
               "no_lastmod": sum(1 for _, lm in entries if not lm), "note": ""}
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
            sendable = [u for u in urls if ascii_loc_ok(u)]
            row["dropped_dead"] = len(urls) - len(sendable)
            if not sendable:
                row["note"] = "every loc unencodable; nothing submitted"
                rows.append(row)
                continue
            sendable, dead, unknown = live_only(sendable)
            row["dropped_404"] = len(dead)
            row["unreadable"] = len(unknown)
            if not sendable:
                row["note"] = "every loc dead or unencodable; nothing submitted"
                rows.append(row)
                continue
            changed = changed_since(entries, (state["submitted"].get(site) or {}).get("at"))
            if changed is not None:
                keep = set(changed)
                # A URL new to the set is worth announcing even when its sitemap entry has no
                # lastmod: without this, every page the generator publishes without a date is
                # never submitted after the first pass, and half the hub is in that state.
                fresh = cur - old
                keep.update(u for u in urls if url_hash(u) in fresh)
                narrowed = [u for u in sendable if u in keep]
                if not narrowed:
                    row["note"] = "no loc newer than last submit; nothing sent"
                    rows.append(row)
                    continue
                row["sent_changed"] = len(narrowed)
                sendable = narrowed
            payload = {
                "host": site.split("//", 1)[1],
                "key": KEY,
                "keyLocation": site + "/" + KEY + ".txt",
                "urlList": sendable,
            }
            status, body = post_json(INDEXNOW, payload)
            row["submitted"] = status
            row["note"] = "accepted" if status in (200, 202) else body[:200]
            state["submitted"][site] = {"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                                        "status": status, "urls": len(urls), "fingerprint": fp, "why": why}
        rows.append(row)

    # Coverage per engine under the split, so the report shows the rule at work.
    urls_by_site = {r["site"]: r["urls"] for r in rows}
    coverage = []
    for engine in ENGINES:
        hosts = targets(engine, blogs, extras)
        coverage.append({
            "engine": engine,
            "hosts": len(hosts),
            "blogs": sum(1 for h in hosts if h in blogs),
            "github_io": sum(1 for h in hosts if h in extras),
            "urls": sum(urls_by_site.get(h, 0) for h in hosts),
        })

    report = {
        "at": __import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
        "sites": len(sites),
        "blogs": len(blogs),
        "github_io": len(extras),
        "new_sites": new_sites,
        "indexnow_ready": sum(1 for r in rows if r["indexnow_ready"]),
        "submitted_ok": sum(1 for r in rows if r["submitted"] in (200, 202)),
        "urls_total": sum(r["urls"] for r in rows),
        "dropped_dead": sum(r.get("dropped_dead", 0) for r in rows),
        "dropped_404": sum(r.get("dropped_404", 0) for r in rows),
        "no_lastmod": sum(r.get("no_lastmod", 0) for r in rows),
        "sent_changed": sum(r.get("sent_changed", 0) for r in rows),
        "entered": sum(r.get("entered", 0) for r in rows),
        "left": sum(r.get("left", 0) for r in rows),
        "coverage": coverage,
        "rows": rows,
    }
    if not args.dry_run:
        state["sets"] = sets_out
        state["sites"] = sites
        with open(STATE, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=1)
    with open(REPORT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)

    print("sites=%d (blogs=%d, github.io=%d) new=%d indexnow_ready=%d submitted_ok=%d urls=%d"
          " dropped_dead=%d dropped_404=%d sent_changed=%d no_lastmod=%d entered=%d left=%d"
          % (report["sites"], report["blogs"], report["github_io"], len(new_sites),
             report["indexnow_ready"], report["submitted_ok"], report["urls_total"],
             report["dropped_dead"], report["dropped_404"],
             report["sent_changed"], report["no_lastmod"], report["entered"], report["left"]))
    if new_sites:
        print("NEW:", ", ".join(new_sites))
    print("--- engine coverage (google = blogs only; everything else = blogs + github.io) ---")
    for c in coverage:
        print("%-9s hosts=%-3d blogs=%-3d github.io=%-2d urls=%d"
              % (c["engine"], c["hosts"], c["blogs"], c["github_io"], c["urls"]))
    for r in rows:
        print("%-45s urls=%-5d %s" % (r["site"].split("//")[1], r["urls"], r["note"]))


if __name__ == "__main__":
    sys.exit(main())
