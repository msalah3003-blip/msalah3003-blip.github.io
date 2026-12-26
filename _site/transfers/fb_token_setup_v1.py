# -*- coding: utf-8 -*-
"""
fb_token_setup_v1.py — One-time Facebook Graph API token setup, run on the
owner's Windows laptop. Pure stdlib HTTPS, no browser.

Inputs (files the owner fills during the portal sitting):
  C:\\ops\\fb_app_id.txt          the app's App ID
  C:\\ops\\fb_app_secret.txt      the app's App Secret
  C:\\ops\\fb_user_token_short.txt  short-lived USER token from Graph API Explorer
      (permissions: pages_manage_posts, pages_read_engagement, pages_show_list)

What it does:
  1. Exchanges the short-lived user token for a LONG-LIVED user token (60 days).
  2. Calls /me/accounts with it and collects PAGE access tokens; page tokens
     derived from a long-lived user token effectively do not expire.
  3. Writes everything to C:\\ops\\fb_page_tokens.json.

--dry-run: validates the short token (calls /me), prints what WOULD happen,
writes nothing.

Exit codes: 0 ok / dry-run ok, 2 an input file is missing, 3 the short token
was rejected, 4 the exchange or /me/accounts call failed, 5 no pages returned.
"""

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
import urllib.error
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

GRAPH = "https://graph.facebook.com/v21.0"
OUT_PATH = r"C:\ops\fb_page_tokens.json"


def read_file(path, label):
    try:
        with open(path, "r", encoding="utf-8") as f:
            v = f.read().strip()
    except OSError:
        print(f"INPUT_MISSING: {label} -> {path}")
        sys.exit(2)
    if not v:
        print(f"INPUT_EMPTY: {label} -> {path}")
        sys.exit(2)
    return v


def graph_get(path, params):
    url = f"{GRAPH}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:400]
        return {"__error__": f"HTTP {e.code}: {body}"}
    except Exception as e:
        return {"__error__": f"{type(e).__name__}: {e}"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app-id-file", default=r"C:\ops\fb_app_id.txt")
    ap.add_argument("--app-secret-file", default=r"C:\ops\fb_app_secret.txt")
    ap.add_argument("--user-token-file", default=r"C:\ops\fb_user_token_short.txt")
    ap.add_argument("--out", default=OUT_PATH)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    app_id = read_file(args.app_id_file, "App ID")
    app_secret = read_file(args.app_secret_file, "App Secret")
    short_token = read_file(args.user_token_file, "short-lived user token")

    me = graph_get("/me", {"fields": "id,name", "access_token": short_token})
    if "__error__" in me:
        print(f"SHORT_TOKEN_REJECTED: {me['__error__']}")
        sys.exit(3)
    print(f"short token valid for: {me.get('name')} (id {me.get('id')})")

    if args.dry_run:
        print("DRY RUN: would exchange for a long-lived user token and fetch "
              "/me/accounts, then write", args.out)
        print("Nothing written, nothing exchanged.")
        sys.exit(0)

    exch = graph_get("/oauth/access_token", {
        "grant_type": "fb_exchange_token",
        "client_id": app_id,
        "client_secret": app_secret,
        "fb_exchange_token": short_token,
    })
    if "__error__" in exch or "access_token" not in exch:
        print(f"EXCHANGE_FAILED: {exch.get('__error__', exch)}")
        sys.exit(4)
    long_token = exch["access_token"]
    print(f"long-lived user token obtained (expires_in={exch.get('expires_in')})")

    pages = []
    after = None
    while True:
        params = {"fields": "id,name,access_token,tasks", "limit": "100",
                  "access_token": long_token}
        if after:
            params["after"] = after
        resp = graph_get("/me/accounts", params)
        if "__error__" in resp:
            print(f"ME_ACCOUNTS_FAILED: {resp['__error__']}")
            sys.exit(4)
        pages.extend(resp.get("data", []))
        after = (resp.get("paging") or {}).get("cursors", {}).get("after") \
            if (resp.get("paging") or {}).get("next") else None
        if not after:
            break

    if not pages:
        print("NO_PAGES: /me/accounts returned no pages. Is pages_show_list granted?")
        sys.exit(5)

    out = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "app_id": app_id,
        "user": {"id": me.get("id"), "name": me.get("name")},
        "user_token_long_lived": long_token,
        "pages": [{"id": p["id"], "name": p.get("name"),
                   "access_token": p["access_token"]} for p in pages],
    }
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"wrote {args.out} with {len(pages)} page token(s):")
    for p in pages:
        print(f"  {p['id']}  {p.get('name')}")
    sys.exit(0)


if __name__ == "__main__":
    main()
