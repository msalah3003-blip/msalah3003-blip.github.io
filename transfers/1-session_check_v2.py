# -*- coding: utf-8 -*-
"""
session_check_v2.py — READ-ONLY login-state check for five sites, run on the
owner's Windows laptop automation profile. No clicks, no typing, no posts:
it opens each site's home URL, reads what is on the page, screenshots, and
writes result.json. Chrome must stay CLOSED on the automation profile.

Sites: github, linkedin, reddit, rumble, medium.

Usage:
  python session_check_v2.py [--output-dir .\session_check_output_v2]

Exit code: always 0 unless the browser itself failed (then 4).
Per-site verdicts in result.json: logged_in / logged_out / checkpoint / unclear.
For every site it also stores final_url and a short text snippet so an
"unclear" verdict can still be judged by a human.
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime

from playwright.sync_api import sync_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SITES = [
    {
        "name": "github",
        "url": "https://github.com/dashboard",
        "logged_out_url": ["/login", "/session", "/signup"],
        "logged_in_markers": ["your repositories", "repositories", "contribution activity", "dashboard"],
        "logged_out_markers": ["sign in to github", "sign up for github", "sign in"],
        "checkpoint_markers": ["captcha", "verify your device", "two-factor"],
    },
    {
        "name": "linkedin",
        "url": "https://www.linkedin.com/feed/",
        "logged_out_url": ["/login", "/authwall", "/checkpoint", "/signup"],
        "logged_in_markers": ["start a post", "my network", "ابدأ منشور", "شبكتي"],
        "logged_out_markers": ["sign in", "join now", "تسجيل الدخول", "انضم الآن"],
        "checkpoint_markers": ["security verification", "captcha", "let's do a quick security check", "تحقق أمني"],
    },
    {
        "name": "reddit",
        "url": "https://www.reddit.com/",
        "logged_out_url": ["/login", "/register", "/account/login"],
        "logged_in_markers": ["create post", "open profile menu", "my profile", "your communities"],
        "logged_out_markers": ["log in", "sign up", "تسجيل الدخول"],
        "checkpoint_markers": ["captcha", "verify you are human", "whoa there, pardner", "blocked"],
    },
    {
        "name": "rumble",
        "url": "https://rumble.com/",
        "logged_out_url": ["/login", "/signup", "/signin"],
        "logged_in_markers": ["my channel", "upload video", "sign out", "my account", "dashboard"],
        "logged_out_markers": ["sign in", "sign up", "log in"],
        "checkpoint_markers": ["captcha", "verify you are human", "cloudflare"],
    },
    {
        "name": "medium",
        "url": "https://medium.com/",
        "logged_out_url": ["/m/signin", "/signin"],
        "logged_in_markers": ["your stories", "write a story", "profile"],
        "logged_out_markers": ["sign in", "get started", "open in app"],
        "checkpoint_markers": ["captcha", "verify"],
    },
]


def verdict(page, spec):
    url = page.url.lower()
    body = ""
    try:
        body = page.locator("body").inner_text(timeout=6000).lower()
    except Exception:
        pass
    snippet = " ".join(body.split())[:300]
    for m in spec["checkpoint_markers"]:
        if m in body or m in url:
            return "checkpoint", f"marker: {m}", snippet
    for frag in spec["logged_out_url"]:
        if frag in url:
            return "logged_out", f"url contains {frag}", snippet
    for m in spec["logged_in_markers"]:
        if m in body:
            return "logged_in", f"marker: {m}", snippet
    for m in spec["logged_out_markers"]:
        if m in body:
            return "logged_out", f"marker: {m}", snippet
    return "unclear", "no marker matched", snippet


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user-data-dir", default=r"C:\browser-automation\profile")
    ap.add_argument("--output-dir", default=r".\session_check_output_v2")
    args = ap.parse_args()

    out = os.path.abspath(args.output_dir)
    os.makedirs(out, exist_ok=True)
    result = {
        "script": "session_check_v2.py",
        "started": datetime.now().isoformat(timespec="seconds"),
        "sites": {},
    }

    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=args.user_data_dir,
            channel="chrome",
            headless=True,
            viewport={"width": 1366, "height": 860},
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            for spec in SITES:
                name = spec["name"]
                entry = {"url": spec["url"]}
                try:
                    page.goto(spec["url"], wait_until="domcontentloaded", timeout=45000)
                    time.sleep(7)
                    v, detail, snippet = verdict(page, spec)
                    entry["verdict"] = v
                    entry["detail"] = detail
                    entry["final_url"] = page.url
                    entry["snippet"] = snippet
                    shot_path = os.path.join(out, f"{name}.png")
                    page.screenshot(path=shot_path, full_page=False)
                    entry["screenshot"] = shot_path
                except Exception as e:
                    entry["verdict"] = "error"
                    entry["detail"] = f"{type(e).__name__}: {e}"
                result["sites"][name] = entry
                print(f"{name}: {entry['verdict']} ({entry['detail']})")
        finally:
            try:
                ctx.close()
            except Exception:
                pass

    result["finished"] = datetime.now().isoformat(timespec="seconds")
    with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0)


if __name__ == "__main__":
    main()
