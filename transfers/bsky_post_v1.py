# -*- coding: utf-8 -*-
"""
bsky_post_v1.py — Post ONE text post to Bluesky via the AT Protocol API.
Pure stdlib HTTPS, no browser, no Playwright. Runs on the owner's Windows
laptop via the Muse relay.

Auth: the owner's Bluesky APP PASSWORD, read from a local file
(default C:\\ops\\bsky_app_password.txt). The app password is typed by the
owner at the laptop once; it is never sent through chat.

Facets: http(s) links in the text are detected and attached as link facets
with correct UTF-8 byte offsets, so links are clickable.

Usage:
  python bsky_post_v1.py --text-file "C:\\ops\\captions\\bsky.txt"
  python bsky_post_v1.py --text "..." [--dry-run]

--dry-run creates the session and builds the record but does NOT post.

Exit codes: 0 ok / dry-run ok, 2 auth failed, 3 password file missing,
4 post failed.
"""

import argparse
import json
import re
import sys
import urllib.request
import urllib.error
from datetime import datetime, timezone

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

PDS = "https://bsky.social"


def xrpc(method, path, payload=None, token=None):
    url = f"{PDS}/xrpc/{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def link_facets(text):
    """app.bsky.richtext.facet entries for every http(s) URL, byte offsets."""
    facets = []
    encoded = text.encode("utf-8")
    for m in re.finditer(r"https?://[^\s]+", text):
        start = len(text[: m.start()].encode("utf-8"))
        end = start + len(m.group(0).encode("utf-8"))
        if end <= len(encoded):
            facets.append({
                "index": {"byteStart": start, "byteEnd": end},
                "features": [{
                    "$type": "app.bsky.richtext.facet#link",
                    "uri": m.group(0),
                }],
            })
    return facets


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", default="")
    ap.add_argument("--text-file", default="")
    ap.add_argument("--handle", default="mohamedsala7o.bsky.social")
    ap.add_argument("--password-file", default=r"C:\ops\bsky_app_password.txt")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    text = args.text
    if args.text_file:
        with open(args.text_file, "r", encoding="utf-8") as f:
            text = f.read().strip()
    if not text:
        ap.error("nothing to post: pass --text or --text-file")

    try:
        with open(args.password_file, "r", encoding="utf-8") as f:
            password = f.read().strip()
    except OSError:
        print(f"PASSWORD_FILE_MISSING: {args.password_file}")
        print("The owner types his Bluesky app password into this file at the laptop, once.")
        sys.exit(3)

    try:
        session = xrpc("POST", "com.atproto.server.createSession",
                       {"identifier": args.handle, "password": password})
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        print(f"AUTH_FAILED: HTTP {e.code} {body}")
        sys.exit(2)

    token = session["accessJwt"]
    did = session["did"]
    print(f"session ok: did={did} handle={session.get('handle')}")

    record = {
        "$type": "app.bsky.feed.post",
        "text": text,
        "createdAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    facets = link_facets(text)
    if facets:
        record["facets"] = facets

    if args.dry_run:
        print("DRY RUN: session created, record built, NOT posting:")
        print(json.dumps(record, ensure_ascii=False, indent=2))
        sys.exit(0)

    try:
        resp = xrpc("POST", "com.atproto.repo.createRecord", {
            "repo": did,
            "collection": "app.bsky.feed.post",
            "record": record,
        }, token=token)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        print(f"POST_FAILED: HTTP {e.code} {body}")
        sys.exit(4)

    at_uri = resp.get("uri", "")
    rkey = at_uri.rsplit("/", 1)[-1] if "/" in at_uri else ""
    web_url = f"https://bsky.app/profile/{args.handle}/post/{rkey}" if rkey else None
    print(json.dumps({
        "status": "ok",
        "at_uri": at_uri,
        "cid": resp.get("cid"),
        "web_url": web_url,
        "posted_at": record["createdAt"],
    }, ensure_ascii=False, indent=2))
    sys.exit(0)


if __name__ == "__main__":
    main()
