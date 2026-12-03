# -*- coding: utf-8 -*-
"""
pinterest_pin_v1.py — Create ONE Pin (image + title + description + link) on
Pinterest (msalah3003) from the owner's Windows laptop automation profile.
Laptop only; Chrome must stay CLOSED on the automation profile while this runs.

A Pin REQUIRES an image; pass --image (a poster PNG from gen.py).

Flow: open the Pin builder -> verify logged in -> upload the image via the
file input -> fill title/description/destination link -> ONE click on
Publish, no retries (board picker: first board if asked) -> best-effort pin
URL from the published toast/redirect.

--dry-run fills everything, screenshots, and STOPS before Publish.

Usage:
  python pinterest_pin_v1.py --image "C:\ops\img\pin01.png" --title "عنوان" \
      --text-file "C:\ops\captions\pin01.txt" --link "https://blog..." [--dry-run]

Exit codes: 0 ok / dry-run ok, 2 not logged in, 3 checkpoint/challenge,
4 step failed, 9 no composer/publish control found.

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

BUILDER_URL = "https://www.pinterest.com/pin-builder/"

CHECKPOINT_MARKERS = [
    "confirm your identity", "unusual activity", "تأكيد هويتك",
    "captcha", "verify you are human", "security check",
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
    url = page.url.lower()
    body = ""
    try:
        body = page.locator("body").inner_text(timeout=5000).lower()
    except Exception:
        pass
    if "/login" in url or "log in to see more" in body or "تسجيل الدخول" in body:
        sp = None
        try:
            sp = shot(page, out, "NOT_LOGGED_IN")
        except Exception:
            pass
        raise Abort("not_logged_in", 2, f"login wall; screenshot={sp}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("--text", default="")
    ap.add_argument("--text-file", default="")
    ap.add_argument("--link", default="")
    ap.add_argument("--user-data-dir", default=r"C:\browser-automation\profile")
    ap.add_argument("--output-dir", default=r".\pinterest_pin_output")
    ap.add_argument("--slow-mo", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    desc = args.text
    if args.text_file:
        with open(args.text_file, "r", encoding="utf-8") as f:
            desc = f.read().strip()
    if not os.path.isfile(args.image):
        ap.error(f"image not found: {args.image}")

    out = os.path.abspath(args.output_dir)
    os.makedirs(out, exist_ok=True)
    result = {
        "script": "pinterest_pin_v1.py",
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
            page.goto(BUILDER_URL, wait_until="domcontentloaded", timeout=60000)
            nav_delay()
            check_logged_in(page, out)
            check_checkpoint(page, out, "landing")
            result["screenshots"].append(shot(page, out, "01_builder"))

            inp = page.locator('input[type="file"]').first
            try:
                inp.wait_for(state="attached", timeout=15000)
            except Exception:
                sp = shot(page, out, "02_NO_FILE_INPUT")
                finish("no_edit_control", 9,
                       f"image file input not found; screenshot={sp}")
            inp.set_input_files(args.image)
            human_delay(3.0, 6.0)  # upload + preview render
            result["screenshots"].append(shot(page, out, "03_uploaded"))

            if args.title:
                title = page.locator(
                    'input[placeholder*="title" i], input[aria-label*="title" i], '
                    'textarea[placeholder*="title" i], input[placeholder*="عنوان"]').first
                if wait_visible_short(title, timeout_s=8):
                    human_click(title)
                    human_delay(0.3, 0.8)
                    page.evaluate("t => document.execCommand('insertText', false, t)", args.title)
                    human_delay(0.6, 1.2)

            if desc:
                box = page.locator(
                    'div[contenteditable="true"], textarea[placeholder*="description" i], '
                    'textarea[placeholder*="وصف" i]').first
                if wait_visible_short(box, timeout_s=8):
                    human_click(box)
                    human_delay(0.3, 0.8)
                    page.evaluate("t => document.execCommand('insertText', false, t)", desc)
                    human_delay(0.6, 1.2)

            if args.link:
                link = page.locator(
                    'input[placeholder*="destination" i], input[placeholder*="link" i], '
                    'input[aria-label*="link" i], input[placeholder*="رابط" i]').first
                if wait_visible_short(link, timeout_s=8):
                    human_click(link)
                    human_delay(0.3, 0.8)
                    page.evaluate("t => document.execCommand('insertText', false, t)", args.link)
                    human_delay(0.6, 1.2)

            result["screenshots"].append(shot(page, out, "04_filled"))
            check_checkpoint(page, out, "before_publish")

            if args.dry_run:
                finish("dry_run_ok", 0,
                       "pin filled, STOPPED before Publish. See 04_filled.png")

            pub = page.locator(
                'div[role="button"]:has-text("Publish"), button:has-text("Publish"), '
                'div[role="button"]:has-text("نشر"), button:has-text("نشر")').first
            if not wait_visible_short(pub, timeout_s=10):
                sp = shot(page, out, "05_NO_PUBLISH")
                finish("no_edit_control", 9, f"Publish not found; screenshot={sp}")
            human_click(pub)
            human_delay(2.0, 4.0)

            # board picker may appear: take the first board
            try:
                board = page.locator(
                    '[data-test-id*="board"] [role="button"], div[role="dialog"] [role="button"]:has(img)').first
                if board.count() > 0 and board.is_visible():
                    human_click(board)
                    human_delay(1.5, 3.0)
                    pub2 = page.locator(
                        'div[role="button"]:has-text("Publish"), button:has-text("Publish"), '
                        'div[role="button"]:has-text("نشر")').first
                    if pub2.count() > 0 and pub2.is_visible():
                        human_click(pub2)
            except Exception:
                pass

            human_delay(5.0, 9.0)
            check_checkpoint(page, out, "after_publish")
            result["screenshots"].append(shot(page, out, "06_after_publish"))

            try:
                link = page.locator('a[href*="/pin/"]').first
                if link.count() > 0:
                    href = link.get_attribute("href")
                    if href and "/pin/" in href:
                        result["post_url"] = href if href.startswith("http") \
                            else "https://www.pinterest.com" + href
            except Exception:
                pass
            finish("ok", 0, f"published; post_url={result['post_url']}")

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
