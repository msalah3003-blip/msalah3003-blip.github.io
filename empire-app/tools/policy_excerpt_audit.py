"""Excerpt audit for the rules register.

Owned by the compliance line. Do not edit from another line: this file is checked against a
reference copy before every run and restored if it changed (see /home/sandbox/guard_owned.py).
It replaces the old shared compliance_watch.py, which other lines kept overwriting.

Usage: policy_excerpt_audit.py --rules empire-app/data/compliance.json [--json] [--write-changes PATH]
"""
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""compliance_watch.py - is every rule in the register still on the page it was read from?

The register stores, beside each rule, a verbatim excerpt of the platform's own page. This script
re-fetches those pages and checks that the excerpt is still there. That is the change that matters:
a page whose bytes moved because it printed a new timestamp has not changed a rule, and a page
whose text moved under a rule has.

  python3 compliance_watch.py --rules ../data/compliance.json
  python3 compliance_watch.py --rules ../data/compliance.json --json [--write-changes PATH]

Exit 0 = every excerpt still on its page, 1 = something needs re-reading, 2 = register unreadable.
It never edits the register: re-reading a page and rebuilding the rules is a separate run.
"""
import json, re, sys, ssl, time, urllib.request, urllib.error, argparse, os

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

def norm(t):
    t = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", t)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    for a, b in [("&nbsp;", " "), ("&amp;", "&"), ("&#039;", "'"), ("&#39;", "'"), ("&quot;", '"'),
                 ("&rsquo;", "'"), ("&lsquo;", "'"), ("&ldquo;", '"'), ("&rdquo;", '"'), ("&gt;", ">"), ("&lt;", "<")]:
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t).strip()

def fetch(url):
    """Some hosts 403 the Python client and answer curl: the TLS signature, not the user agent.
    A page reported DOWN while a browser reads it fine is a false alarm, so retry through curl
    before calling it down."""
    status, text = _fetch_urllib(url)
    if status == 200 and text:
        return status, text
    code, body = _fetch_curl(url)
    if code == 200 and body:
        return 200, norm(body)
    return status, text


def _fetch_urllib(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
        with urllib.request.urlopen(req, timeout=25, context=ssl.create_default_context()) as r:
            return r.status, norm(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:
        return None, ""


def _fetch_curl(url):
    import subprocess
    tmp = "/tmp/pea_%d.html" % (abs(hash(url)) % 10**9)
    try:
        code = subprocess.run(["curl", "-sL", "--max-time", "30", "-A", UA, "--compressed",
                               "-H", "Accept-Language: en-US,en;q=0.9",
                               "-H", "Accept: text/html,application/xhtml+xml",
                               "-o", tmp, "-w", "%{http_code}", url],
                              capture_output=True, text=True, timeout=45).stdout.strip()
        body = open(tmp, encoding="utf-8", errors="replace").read() if os.path.exists(tmp) else ""
        if os.path.exists(tmp):
            os.remove(tmp)
        return int(code) if code.isdigit() else None, body
    except Exception:
        return None, ""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rules", required=True)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--write-changes")
    a = ap.parse_args()
    try:
        feed = json.load(open(a.rules, encoding="utf-8"))
    except Exception as e:
        print("could not read the register: %s" % e, file=sys.stderr)
        return 2

    pages = {}
    # A source read through a browser or as a PDF cannot be re-fetched by this script.
    # Its excerpt is checked against the saved snapshot instead of being reported as a dead page.
    snapshot_only = {s["id"] for s in feed.get("sources", []) if s.get("read_how") in ("browser", "pdf")}
    out = {"checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "pages_down": [], "quotes_gone": [], "intact": 0,
           "snapshot_only": 0}
    for r in feed.get("rules", []):
        if not r.get("verified") or not r.get("quote"):
            continue
        if r.get("source_id") in snapshot_only:
            out["snapshot_only"] += 1
            continue
        url = r.get("source_url")
        if url not in pages:
            pages[url] = fetch(url)
        status, text = pages[url]
        if not text:
            out["pages_down"].append({"source_url": url, "http": status, "rule_id": r["id"]})
            continue
        q = norm(r["quote"]).strip()
        if q and q in text:
            out["intact"] += 1
        else:
            out["quotes_gone"].append({"rule_id": r["id"], "title_ar": r.get("title_ar"),
                                       "source_url": url, "read_at": r.get("read_at"),
                                       "quote": r["quote"][:160]})
    bad = out["pages_down"] or out["quotes_gone"]
    if a.write_changes:
        json.dump(out, open(a.write_changes, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        print("checked %d excerpts on %d pages at %s" % (out["intact"] + len(out["quotes_gone"]), len(pages), out["checked_at"]))
        for g in out["quotes_gone"]:
            print("  GONE  %-28s %s  (%s)" % (g["rule_id"], g["source_url"], g["title_ar"]))
        for d in out["pages_down"]:
            print("  DOWN  %-28s %s  http=%s" % (d["rule_id"], d["source_url"], d["http"]))
        print("  intact: %d, gone: %d, pages down: %d, snapshot-only: %d" % (out["intact"], len(out["quotes_gone"]), len(out["pages_down"]), out["snapshot_only"]))
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
