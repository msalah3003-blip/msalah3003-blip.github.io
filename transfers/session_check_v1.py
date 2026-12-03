# -*- coding: utf-8 -*-
"""
session_check_v1.py — READ-ONLY login-state check across platforms, run on the
owner's Windows laptop automation profile. No clicks, no posts, no typing:
it opens each site's home URL, looks at the result, screenshots, and writes
result.json. Chrome must stay CLOSED on the automation profile while it runs.

Usage:
  python session_check_v1.py [--output-dir .\session_check_output]

Exit code: always 0 unless the browser itself failed (then 4).
Per-site verdicts in result.json: logged_in / logged_out / unclear / checkpoint.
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
        "name": "x",
        "url": "https://x.com/home",
        "logged_out_url": ["/login", "/i/flow/login"],
        "logged_in_markers": ["home", "what is happening", "الرئيسية", "ماذا يحدث"],
        "logged_out_markers": ["sign in", "تسجيل الدخول", "log in"],
        "checkpoint_markers": ["captcha", "verify your phone", "unusual activity", "تحقق من"],
    },
    {
        "name": "instagram",
        "url": "https://www.instagram.com/",
        "logged_out_url": ["/accounts/login"],
        "logged_in_markers": ["suggested for you", "مقترح لك", "home", "الرئيسية"],
        "logged_out_markers": ["log in", "تسجيل الدخول", "sign up"],
        "checkpoint_markers": ["suspicious", "verify", "تأكيد", "challenge", "captcha"],
    },
    {
        "name": "pinterest",
        "url": "https://www.pinterest.com/",
        "logged_out_url": ["/login"],
        "logged_in_markers": ["home feed", "أحدث الأفكار", "ideas for you", "your homefeed"],
        "logged_out_markers": ["log in", "sign up", "تسجيل الدخول"],
        "checkpoint_markers": ["captcha", "security check", "verify you are human"],
    },
    {
        "name": "facebook",
        "url": "https://www.facebook.com/",
        "logged_out_url": ["/login"],
        "logged_in_markers": ["what's on your mind", "بم تفكر", "home", "الرئيسية"],
        "logged_out_markers": ["log in", "تسجيل الدخول", "create new account"],
        "checkpoint_markers": ["checkpoint", "confirm your identity", "تأكيد هويتك", "unusual activity"],
    },
    {
        "name": "dailymotion",
        "url": "https://www.dailymotion.com/",
        "logged_out_url": ["/signin", "/login"],
        "logged_in_markers": ["sign out", "تسجيل الخروج", "my channel", "library"],
        "logged_out_markers": ["sign in", "تسجيل الدخول", "log in"],
        "checkpoint_markers": ["captcha", "verify", "unusual activity"],
    },
]


def verdict(page, spec):
    url = page.url.lower()
    body = ""
    try:
        body = page.locator("body").inner_text(timeout=5000).lower()
    except Exception:
        pass
    for m in spec["checkpoint_markers"]:
        if m in body or m in url:
            return "checkpoint", f"marker: {m}"
    for frag in spec["logged_out_url"]:
        if frag in url:
            return "logged_out", f"url contains {frag}"
    for m in spec["logged_in_markers"]:
        if m in body:
            return "logged_in", f"marker: {m}"
    for m in spec["logged_out_markers"]:
        if m in body:
            return "logged_out", f"marker: {m}"
    return "unclear", "no marker matched"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user-data-dir", default=r"C:\browser-automation\profile")
    ap.add_argument("--output-dir", default=r".\session_check_output")
    args = ap.parse_args()

    out = os.path.abspath(args.output_dir)
    os.makedirs(out, exist_ok=True)
    result = {
        "script": "session_check_v1.py",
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
                    time.sleep(6)
                    v, detail = verdict(page, spec)
                    entry["verdict"] = v
                    entry["detail"] = detail
                    entry["final_url"] = page.url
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
