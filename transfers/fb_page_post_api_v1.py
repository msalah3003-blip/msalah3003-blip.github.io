# -*- coding: utf-8 -*-
"""
fb_page_post_api_v1.py — Post to ONE Facebook page via the Graph API, run on
the owner's Windows laptop. Pure stdlib HTTPS, no browser.

Prerequisite: C:\\ops\\fb_page_tokens.json produced by fb_token_setup_v1.py
(page tokens for pages the user admins; no App Review needed while the app is
in Development mode).

Usage:
  python fb_page_post_api_v1.py --page-id 6159... --text-file caption.txt
      [--link https://blog.example/post] [--tokens C:\\ops\\fb_page_tokens.json]
      [--dry-run]

Select the page with --page-id (exact) or --page-name (case-insensitive
substring match against the stored page names). If --link is omitted and the
message text itself contains a URL, Facebook still link-unfurls it; --link just
forces the attachment.

--dry-run: validates inputs, prints the exact request, sends nothing.
Exit codes: 0 ok / dry-run ok, 2 missing input, 3 no such page in tokens file,
4 post call failed.
"""

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
import urllib.error

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

GRAPH = "https://graph.facebook.com/v21.0"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tokens", default=r"C:\ops\fb_page_tokens.json")
    ap.add_argument("--page-id")
    ap.add_argument("--page-name")
    ap.add_argument("--text")
    ap.add_argument("--text-file")
    ap.add_argument("--link")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.text_file:
        try:
            with open(args.text_file, "r", encoding="utf-8") as f:
                message = f.read().strip()
        except OSError:
            print(f"INPUT_MISSING: caption file -> {args.text_file}")
            sys.exit(2)
    elif args.text:
        message = args.text.strip()
    else:
        print("INPUT_MISSING: give --text or --text-file")
        sys.exit(2)
    if not message:
        print("INPUT_EMPTY: caption is empty")
        sys.exit(2)

    try:
        with open(args.tokens, "r", encoding="utf-8") as f:
            store = json.load(f)
    except OSError:
        print(f"INPUT_MISSING: tokens file -> {args.tokens} "
              "(run fb_token_setup_v1.py first)")
        sys.exit(2)
    except json.JSONDecodeError:
        print(f"INPUT_BAD: tokens file is not valid JSON -> {args.tokens}")
        sys.exit(2)

    pages = store.get("pages", [])
    page = None
    if args.page_id:
        page = next((p for p in pages if p.get("id") == args.page_id), None)
    elif args.page_name:
        needle = args.page_name.lower()
        matches = [p for p in pages if needle in (p.get("name") or "").lower()]
        if len(matches) == 1:
            page = matches[0]
        elif len(matches) > 1:
            print("PAGE_NAME_AMBIGUOUS: matches: "
                  + ", ".join(f"{p['id']} {p.get('name')}" for p in matches))
            sys.exit(3)
    else:
        print("INPUT_MISSING: give --page-id or --page-name")
        sys.exit(2)

    if not page:
        print("NO_SUCH_PAGE in tokens file. Available pages:")
        for p in pages:
            print(f"  {p['id']}  {p.get('name')}")
        sys.exit(3)

    payload = {"message": message, "access_token": page["access_token"]}
    if args.link:
        payload["link"] = args.link
    url = f"{GRAPH}/{page['id']}/feed"

    if args.dry_run:
        print(f"DRY RUN: would POST {url}")
        print(f"  page: {page['id']}  {page.get('name')}")
        print(f"  message ({len(message)} chars): {message[:160]}"
              + ("..." if len(message) > 160 else ""))
        if args.link:
            print(f"  link: {args.link}")
        print("Nothing sent.")
        sys.exit(0)

    data = urllib.parse.urlencode(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:500]
        print(f"POST_FAILED: HTTP {e.code}: {body}")
        sys.exit(4)
    except Exception as e:
        print(f"POST_FAILED: {type(e).__name__}: {e}")
        sys.exit(4)

    post_id = result.get("id", "")
    if "_" in post_id:
        pg, pt = post_id.split("_", 1)
        web_url = f"https://www.facebook.com/{pg}/posts/{pt}"
    else:
        web_url = f"https://www.facebook.com/{post_id}"
    print(f"POSTED page={page['id']} name={page.get('name')}")
    print(f"post_id={post_id}")
    print(f"url={web_url}")
    sys.exit(0)


if __name__ == "__main__":
    main()
