# -*- coding: utf-8 -*-
"""
tumblr_post_v2.py — Post ONE text post to Tumblr (msalah3003) from the owner's
Windows laptop automation profile. Laptop only; Chrome must stay CLOSED on the
automation profile while this runs.

v2: real title field. --title is typed into the editor's title block and
--text/--text-file into the body block (both execCommand insertText,
Arabic-safe); the dry-run fills and screenshots BOTH.

Flow: open the dashboard -> verify logged in -> open the Text composer ->
fill title + body -> ONE click on Post, no retries -> best-effort permalink
from the blog's newest post.

--dry-run fills the composer, screenshots, and STOPS before Post.

Usage:
  python tumblr_post_v2.py --title "عنوان" --text-file "C:\ops\captions\tumblr01.txt" [--dry-run]

Exit codes: 0 ok / dry-run ok, 2 not logged in, 3 checkpoint/challenge,
4 step failed, 9 no composer/post control found.

Requires: pip install playwright ; local Google Chrome (channel="chrome").
"""

import argparse
import json
import os
import random
import re
import sys
import time
from datetime import datetime

from playwright.sync_api import sync_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

DASH_URL = "https://www.tumblr.com/dashboard"
BLOG_URL = "https://msalah3003.tumblr.com/"

CHECKPOINT_MARKERS = [
    "verify your email", "confirm your identity", "unusual activity",
    "تأكيد هويتك", "captcha", "prove you're human", "verify you are human",
]


class Abort(Exception):
    def __init__(self, status, code, detail=""):
        super().__init__(detail or status)
        self.status = status
        self.code = code
        self.detail = detail


def human_delay(a=0.8, b=2.4):
    time.sleep(random.uniform(a, b))


def nav_delay():
    human_delay(3.0, 6.0)


def human_click(locator):
    locator.scroll_into_view_if_needed(timeout=10000)
    human_delay(0.4, 1.2)
    box = locator.bounding_box()
    if box:
        x = box["x"] + box["width"] * random.uniform(0.3, 0.7)
        y = box["y"] + box["height"] * random.uniform(0.3, 0.7)
        locator.page.mouse.move(x, y, steps=random.randint(6, 14))
        human_delay(0.15, 0.5)
    locator.click()
    human_delay()


def shot(page, out, name):
    path = os.path.join(out, f"{name}.png")
    page.screenshot(path=path, full_page=True)
    return path


def wait_visible_short(locator, timeout_s=8):
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            if locator.count() > 0 and locator.is_visible():
                return True
        except Exception:
            pass
        time.sleep(0.7)
    return False


def check_checkpoint(page, out, tag):
    body = ""
    try:
        body = page.locator("body").inner_text(timeout=5000).lower()
    except Exception:
        pass
    if any(m in body for m in CHECKPOINT_MARKERS):
        sp = None
        try:
            sp = shot(page, out, f"{tag}_CHECKPOINT")
        except Exception:
            pass
        raise Abort("checkpoint_detected", 3, f"marker at {tag}; screenshot={sp}")


def check_logged_in(page, out):
    if "/login" in page.url.lower():
        sp = None
        try:
            sp = shot(page, out, "NOT_LOGGED_IN")
        except Exception:
            pass
        raise Abort("not_logged_in", 2, f"redirected to login; screenshot={sp}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", default="")
    ap.add_argument("--text", default="")
    ap.add_argument("--text-file", default="")
    ap.add_argument("--user-data-dir", default=r"C:\browser-automation\profile")
    ap.add_argument("--output-dir", default=r".\tumblr_post_output")
    ap.add_argument("--slow-mo", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    text = args.text
    if args.text_file:
        with open(args.text_file, "r", encoding="utf-8") as f:
            text = f.read().strip()
    if not text:
        ap.error("nothing to post: pass --text or --text-file")

    out = os.path.abspath(args.output_dir)
    os.makedirs(out, exist_ok=True)
    result = {
        "script": "tumblr_post_v2.py",
        "dry_run": args.dry_run,
        "started": datetime.now().isoformat(timespec="seconds"),
        "screenshots": [],
        "status": "started",
        "post_url": None,
        "detail": "",
    }

    def finish(status, code, detail=""):
        result["status"] = status
        result["detail"] = detail
        result["finished"] = datetime.now().isoformat(timespec="seconds")
        with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(code)

    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=args.user_data_dir,
            channel="chrome",
            headless=True,
            slow_mo=args.slow_mo,
            viewport={"width": 1366, "height": 860},
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto(DASH_URL, wait_until="domcontentloaded", timeout=60000)
            nav_delay()
            check_logged_in(page, out)
            check_checkpoint(page, out, "landing")
            result["screenshots"].append(shot(page, out, "01_dashboard"))

            # the Text post-type button opens the composer modal
            opener = page.locator(
                'button[aria-label="Text" i], [aria-label="نص" i], '
                'button:has-text("Text"), button:has-text("نص")').first
            if not wait_visible_short(opener, timeout_s=15):
                sp = shot(page, out, "02_NO_TEXT_BUTTON")
                finish("no_edit_control", 9,
                       f"Text composer button not found; screenshot={sp}")
            human_click(opener)
            human_delay(2.0, 3.5)

            editables = page.locator(
                '[role="dialog"] [contenteditable="true"], '
                '[class*="editor"] [contenteditable="true"], '
                '[contenteditable="true"]')
            try:
                n = editables.count()
            except Exception:
                n = 0
            if n == 0:
                sp = shot(page, out, "03_NO_EDITOR")
                finish("no_edit_control", 9, f"editor not found; screenshot={sp}")

            if args.title:
                title = page.locator(
                    '[contenteditable="true"][aria-label*="title" i], '
                    '[contenteditable="true"][data-placeholder*="title" i], '
                    '[contenteditable="true"][aria-label*="عنوان"], '
                    '[contenteditable="true"][data-placeholder*="عنوان"]').first
                if not wait_visible_short(title, timeout_s=6):
                    # fallback: the first editable block in the editor is the title
                    title = editables.first
                human_click(title)
                human_delay(0.4, 1.0)
                page.evaluate("t => document.execCommand('insertText', false, t)", args.title)
                human_delay(0.8, 1.5)
                result["title_typed"] = True

            body = editables.last
            if args.title and n >= 2:
                body = editables.nth(n - 1)
            elif args.title and n == 1:
                # title filled the only block; press Enter to open a body block
                page.keyboard.press("Enter")
                human_delay(0.6, 1.2)
                try:
                    body = page.locator('[contenteditable="true"]').last
                except Exception:
                    pass
            if not wait_visible_short(body, timeout_s=12):
                sp = shot(page, out, "03_NO_BODY")
                finish("no_edit_control", 9, f"body editor not found; screenshot={sp}")
            human_click(body)
            human_delay(0.5, 1.2)
            page.evaluate("t => document.execCommand('insertText', false, t)", text)
            human_delay(1.0, 2.0)
            result["screenshots"].append(shot(page, out, "04_filled"))
            check_checkpoint(page, out, "before_post")

            if args.dry_run:
                finish("dry_run_ok", 0,
                       "composer filled, STOPPED before Post. See 04_filled.png")

            post_btn = page.locator(
                'button:has-text("Post now"), button:has-text("انشر الآن"), '
                'button:has-text("Post"), button:has-text("نشر")').first
            if not wait_visible_short(post_btn, timeout_s=10):
                sp = shot(page, out, "05_NO_POST_BUTTON")
                finish("no_edit_control", 9,
                       f"Post button not found; screenshot={sp}")
            human_click(post_btn)
            human_delay(6.0, 10.0)
            check_checkpoint(page, out, "after_post")
            result["screenshots"].append(shot(page, out, "06_after_post"))

            # best-effort permalink: newest post on the blog
            try:
                page.goto(BLOG_URL, wait_until="domcontentloaded", timeout=60000)
                nav_delay()
                link = page.locator('article a[href*="/post/"], a[href*="/post/"]').first
                if link.count() > 0:
                    href = link.get_attribute("href")
                    if href:
                        result["post_url"] = href if href.startswith("http") \
                            else BLOG_URL.rstrip("/") + href
            except Exception:
                pass
            finish("ok", 0, f"posted; post_url={result['post_url']}")

        except Abort as a:
            finish(a.status, a.code, a.detail)
        except Exception as e:
            try:
                result["screenshots"].append(shot(page, out, "ERROR"))
            except Exception:
                pass
            finish("step_failed", 4, f"{type(e).__name__}: {e}")
        finally:
            try:
                ctx.close()
            except Exception:
                pass


if __name__ == "__main__":
    main()
