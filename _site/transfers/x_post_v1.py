# -*- coding: utf-8 -*-
"""
x_post_v1.py — Post ONE text post to X from the owner's Windows laptop
automation profile. Runs only on the laptop (Egyptian IP); Chrome must stay
CLOSED on the automation profile while this runs.

Flow: open the compose URL -> verify logged in -> fill the composer
(execCommand insertText, Arabic-safe) -> ONE click on Post, no retries ->
best-effort capture of the post URL from the "sent" toast.

--dry-run fills the composer, screenshots, and STOPS before Post.

Usage:
  python x_post_v1.py --text-file "C:\ops\captions\x01.txt" [--dry-run]

Exit codes: 0 ok / dry-run ok, 2 not logged in, 3 checkpoint/challenge
(captcha, phone verify, unusual activity), 4 step failed,
9 no composer/post control found.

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

COMPOSE_URL = "https://x.com/compose/post"
HOME_URL = "https://x.com/home"

CHECKPOINT_MARKERS = [
    "verify your phone", "confirm your identity", "unusual activity",
    "تحقق من هاتفك", "تأكيد هويتك", "نشاط غير معتاد", "captcha",
    "we've locked", "تم قفل",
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
    url = page.url.lower()
    body = ""
    try:
        body = page.locator("body").inner_text(timeout=5000).lower()
    except Exception:
        pass
    if any(m in body for m in CHECKPOINT_MARKERS) or "challenge" in url:
        sp = None
        try:
            sp = shot(page, out, f"{tag}_CHECKPOINT")
        except Exception:
            pass
        raise Abort("checkpoint_detected", 3, f"marker at {tag}; screenshot={sp}")


def check_logged_in(page, out):
    url = page.url.lower()
    if "/login" in url or "/i/flow/login" in url:
        sp = None
        try:
            sp = shot(page, out, "NOT_LOGGED_IN")
        except Exception:
            pass
        raise Abort("not_logged_in", 2, f"redirected to login; screenshot={sp}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", default="")
    ap.add_argument("--text-file", default="")
    ap.add_argument("--user-data-dir", default=r"C:\browser-automation\profile")
    ap.add_argument("--output-dir", default=r".\x_post_output")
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
        "script": "x_post_v1.py",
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
            page.goto(COMPOSE_URL, wait_until="domcontentloaded", timeout=60000)
            nav_delay()
            check_logged_in(page, out)
            check_checkpoint(page, out, "landing")
            result["screenshots"].append(shot(page, out, "01_compose"))

            box = page.locator(
                '[data-testid="tweetTextarea_0"], div[contenteditable="true"][role="textbox"]').first
            if not wait_visible_short(box, timeout_s=15):
                sp = shot(page, out, "02_NO_COMPOSER")
                finish("no_edit_control", 9, f"composer not found; screenshot={sp}")
            human_click(box)
            human_delay(0.5, 1.2)
            page.evaluate("t => document.execCommand('insertText', false, t)", text)
            human_delay(1.0, 2.0)
            result["screenshots"].append(shot(page, out, "03_filled"))
            check_checkpoint(page, out, "before_post")

            if args.dry_run:
                finish("dry_run_ok", 0,
                       "composer filled, STOPPED before Post. See 03_filled.png")

            post_btn = page.locator(
                '[data-testid="tweetButton"], [data-testid="tweetButtonInline"]').first
            if not wait_visible_short(post_btn, timeout_s=10):
                sp = shot(page, out, "04_NO_POST_BUTTON")
                finish("no_edit_control", 9, f"Post button not found; screenshot={sp}")
            human_click(post_btn)
            human_delay(6.0, 10.0)
            check_checkpoint(page, out, "after_post")
            result["screenshots"].append(shot(page, out, "05_after_post"))

            # best-effort: the "Your post was sent" toast carries a View link
            try:
                link = page.locator('a[href*="/status/"]').first
                if link.count() > 0:
                    href = link.get_attribute("href")
                    if href and "/status/" in href:
                        result["post_url"] = href if href.startswith("http") \
                            else "https://x.com" + href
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
