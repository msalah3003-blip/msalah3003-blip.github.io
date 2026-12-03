# -*- coding: utf-8 -*-
"""
fb_post_to_page_v1.py — Post ONE text post (optional image) to ONE Facebook Page
from the owner's Windows laptop automation profile. Wizard-aware.

Flow: open the page -> dismiss setup wizard -> switch into the page (visitor
banner) -> dismiss the "Welcome to your new Page!" modal -> open the composer
-> insert the caption (execCommand insertText, Arabic-safe) -> optionally
attach an image (styled hidden file input) -> ONE click on Post, no retries
-> capture the top post permalink as evidence.

--dry-run opens the composer, inserts the text, attaches the image,
screenshots, and STOPS before Post.

Runs on the owner's Windows laptop (Egyptian IP) via the Muse relay.
Chrome must stay CLOSED on the automation profile while this script runs.

Usage:
  python fb_post_to_page_v1.py --page-url "https://www.facebook.com/LittleHeartsWorldTV/" \
      --text-file "C:\\ops\\captions\\fb01.txt" [--image "C:\\ops\\img\\fb01.png"] [--dry-run]

Exit codes: 0 ok / dry-run ok, 2 not logged in, 3 checkpoint/challenge,
4 step failed, 7 switch_failed (admin view never confirmed),
9 no composer/post control found after switch + modal dismissal.

Requires: pip install playwright ; a local Google Chrome install (channel="chrome").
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


def first_found(page, strategies):
    for make in strategies:
        try:
            loc = make()
            if loc.count() > 0:
                return loc.first
        except Exception:
            continue
    return None


SEL = {
    "login_form": 'input[name="email"], input[data-testid="royal-email"]',
    "composer_open": 'div[role="button"]:has-text("What\'s on your mind"), div[role="button"]:has-text("بم تفكر"), [aria-label*="Create a post" i], [aria-label*="إنشاء منشور" i]',
    "composer_textbox": '[role="dialog"] [contenteditable="true"][role="textbox"], [role="dialog"] [contenteditable="true"]',
    "photo_button": '[role="dialog"] [aria-label*="Photo/video" i], [role="dialog"] [aria-label*="صورة/فيديو" i], [role="dialog"] [aria-label*="Photo" i], [role="dialog"] [aria-label*="صورة" i]',
    "file_input_image": '[role="dialog"] input[type="file"][accept*="image"], input[type="file"][accept*="image"]',
    "post_button": '[role="dialog"] div[role="button"]:has-text("Post"), [role="dialog"] div[role="button"]:has-text("نشر")',
}

CHECKPOINT_MARKERS = [
    "checkpoint", "confirm your identity", "تأكيد هويتك",
    "we've suspended", "تم تقييد", "unusual activity", "نشاط غير معتاد",
    "verify it's you", "تحقق من أنك",
]

WIZARD_MARKERS = [
    "finish setting up your page", "finish setting up",
    "إكمال إعداد صفحتك", "إنهاء إعداد صفحتك", "استكمال إعداد",
]


class Abort(Exception):
    def __init__(self, status, code, detail=""):
        super().__init__(detail or status)
        self.status = status
        self.code = code
        self.detail = detail


def shot(page, out, name):
    path = os.path.join(out, f"{name}.png")
    page.screenshot(path=path, full_page=True)
    return path


def check_checkpoint(page, out, tag):
    url = page.url.lower()
    body = ""
    try:
        body = page.locator("body").inner_text(timeout=5000).lower()
    except Exception:
        pass
    if "checkpoint" in url or any(m in body for m in CHECKPOINT_MARKERS):
        sp = None
        try:
            sp = shot(page, out, f"{tag}_CHECKPOINT")
        except Exception:
            pass
        raise Abort("checkpoint_detected", 3, f"marker at {tag}; screenshot={sp}")


def check_logged_in(page, out):
    if page.locator(SEL["login_form"]).count() > 0:
        sp = None
        try:
            sp = shot(page, out, "NOT_LOGGED_IN")
        except Exception:
            pass
        raise Abort("not_logged_in", 2, f"login form present; screenshot={sp}")


def wizard_present(page):
    try:
        body = page.locator("body").inner_text(timeout=4000).lower()
    except Exception:
        return False
    return any(m in body for m in WIZARD_MARKERS)


def dismiss_wizard(page, out, tag, max_rounds=8):
    dismissed = False
    for _ in range(max_rounds):
        wiz = wizard_present(page)
        ctl = None
        if wiz:
            ctl = first_found(page, [
                lambda: page.locator('[role="dialog"] [aria-label="Close" i], [role="dialog"] [aria-label="إغلاق"]'),
                lambda: page.locator('div[role="button"]:has-text("Not now"), div[role="button"]:has-text("ليس الآن")'),
                lambda: page.locator('div[role="button"]:has-text("Skip"), div[role="button"]:has-text("تخطي")'),
                lambda: page.locator('[aria-label="Close" i], [aria-label="إغلاق"]'),
            ])
        else:
            ctl = first_found(page, [
                lambda: page.locator('[role="dialog"] div[role="button"]:has-text("Skip"), [role="dialog"] div[role="button"]:has-text("تخطي")'),
                lambda: page.locator('[role="dialog"] div[role="button"]:has-text("Not now"), [role="dialog"] div[role="button"]:has-text("ليس الآن")'),
            ])
        if ctl is not None:
            try:
                if ctl.is_visible():
                    human_click(ctl)
                    dismissed = True
                    human_delay(1.5, 3.0)
                    continue
            except Exception:
                pass
        if wiz:
            try:
                page.keyboard.press("Escape")
                dismissed = True
                human_delay(1.0, 2.0)
                continue
            except Exception:
                pass
        break
    return dismissed


def dismiss_welcome_modal(page, out, tag, max_rounds=4):
    dismissed = False
    for _ in range(max_rounds):
        btn = first_found(page, [
            lambda: page.locator('[role="dialog"] div[role="button"]:has-text("Use Page"), [role="dialog"] div[role="button"]:has-text("استخدام الصفحة")'),
            lambda: page.locator('div[role="button"]:has-text("Use Page"), div[role="button"]:has-text("استخدام الصفحة")'),
            lambda: page.locator('[role="dialog"] div[role="button"]:has-text("Get started"), [role="dialog"] div[role="button"]:has-text("ابدأ")'),
            lambda: page.locator('[role="dialog"] div[role="button"]:has-text("Got it"), [role="dialog"] div[role="button"]:has-text("فهمت"), [role="dialog"] div[role="button"]:has-text("حسنًا")'),
            lambda: page.locator('[role="dialog"] [aria-label="Close" i], [role="dialog"] [aria-label="إغلاق"]'),
        ])
        if btn is None:
            break
        try:
            if btn.is_visible():
                human_click(btn)
                dismissed = True
                human_delay(2.0, 3.5)
                continue
        except Exception:
            pass
        break
    return dismissed


def switch_into_page(page, out, tag, timeout_s=25):
    btn = first_found(page, [
        lambda: page.locator('div[role="button"]:has-text("Switch Now"), div[role="button"]:has-text("التبديل الآن")'),
        lambda: page.get_by_role("button", name=re.compile(r"Switch Now|التبديل الآن", re.I)),
    ])
    if btn is None:
        try:
            body = page.locator("body").inner_text(timeout=4000).lower()
        except Exception:
            body = ""
        if "switch into" in body or "التبديل إلى" in body or "بدّل إلى" in body:
            sp = shot(page, out, f"{tag}_SWITCH_FAILED")
            raise Abort("switch_failed", 7,
                        f"switch banner present but no Switch Now button found at {tag}; screenshot={sp}")
        return False
    human_click(btn)
    human_delay(4.0, 7.0)
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            body = page.locator("body").inner_text(timeout=4000).lower()
        except Exception:
            body = ""
        banner_gone = not any(m in body for m in ("switch into", "التبديل إلى", "بدّل إلى"))
        admin_signal = any(s in body for s in (
            "professional dashboard", "insights", "لوحة التحكم الاحترافية", "الرؤى", "what's on your mind", "بم تفكر"))
        if banner_gone or admin_signal:
            return True
        time.sleep(1.2)
    sp = shot(page, out, f"{tag}_SWITCH_FAILED")
    raise Abort("switch_failed", 7,
                f"Switch Now clicked but admin view not confirmed within {timeout_s}s at {tag}; screenshot={sp}")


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--page-url", required=True)
    ap.add_argument("--text", default="")
    ap.add_argument("--text-file", default="")
    ap.add_argument("--image", default="")
    ap.add_argument("--user-data-dir", default=r"C:\browser-automation\profile")
    ap.add_argument("--output-dir", default=r".\fb_post_output")
    ap.add_argument("--slow-mo", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    text = args.text
    if args.text_file:
        with open(args.text_file, "r", encoding="utf-8") as f:
            text = f.read().strip()
    if not text and not args.image:
        ap.error("nothing to post: pass --text / --text-file and/or --image")

    out = os.path.abspath(args.output_dir)
    os.makedirs(out, exist_ok=True)
    result = {
        "script": "fb_post_to_page_v1.py",
        "page_url_arg": args.page_url,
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
            page.goto(args.page_url, wait_until="domcontentloaded", timeout=60000)
            nav_delay()
            check_logged_in(page, out)
            check_checkpoint(page, out, "landing")
            result["screenshots"].append(shot(page, out, "01_landing"))
            result["wizard_dismissed"] = dismiss_wizard(page, out, "landing")
            result["switched_into_page"] = switch_into_page(page, out, "landing")
            check_checkpoint(page, out, "after_switch")
            result["welcome_modal_dismissed"] = dismiss_welcome_modal(page, out, "post_switch")
            human_delay(1.0, 2.0)
            result["screenshots"].append(shot(page, out, "02_ready"))

            # open the composer
            opener = page.locator(SEL["composer_open"]).first
            if not wait_visible_short(opener, timeout_s=10):
                dismiss_wizard(page, out, "composer_wizard")
                dismiss_welcome_modal(page, out, "composer_welcome")
            if not wait_visible_short(opener, timeout_s=8):
                sp = shot(page, out, "03_NO_COMPOSER")
                finish("no_edit_control", 9,
                       f"composer opener not found after switch + modal dismissal; screenshot={sp}")
            human_click(opener)
            human_delay(2.0, 3.5)

            box = page.locator(SEL["composer_textbox"]).first
            if not wait_visible_short(box, timeout_s=10):
                sp = shot(page, out, "03_NO_TEXTBOX")
                finish("no_edit_control", 9, f"composer textbox never appeared; screenshot={sp}")

            if text:
                human_click(box)
                human_delay(0.5, 1.2)
                page.evaluate("t => document.execCommand('insertText', false, t)", text)
                human_delay(1.0, 2.0)

            if args.image:
                photo = page.locator(SEL["photo_button"]).first
                if photo.count() > 0 and photo.is_visible():
                    human_click(photo)
                    human_delay(1.0, 2.0)
                inp = page.locator(SEL["file_input_image"]).first
                inp.wait_for(state="attached", timeout=15000)
                inp.set_input_files(args.image)
                human_delay(3.0, 6.0)

            result["screenshots"].append(shot(page, out, "04_composer_filled"))
            check_checkpoint(page, out, "before_post")

            if args.dry_run:
                finish("dry_run_ok", 0,
                       "composer opened, text/image staged, STOPPED before Post. See 04_composer_filled.png")

            post_btn = page.locator(SEL["post_button"]).first
            if not wait_visible_short(post_btn, timeout_s=10):
                sp = shot(page, out, "05_NO_POST_BUTTON")
                finish("no_edit_control", 9, f"Post button not found in composer; screenshot={sp}")
            human_click(post_btn)
            human_delay(8.0, 14.0)
            check_checkpoint(page, out, "after_post")
            result["screenshots"].append(shot(page, out, "06_after_post"))

            # best-effort: capture the top post permalink after reload
            try:
                page.goto(args.page_url, wait_until="domcontentloaded", timeout=60000)
                nav_delay()
                dismiss_wizard(page, out, "post_publish")
                link = first_found(page, [
                    lambda: page.locator('a[href*="/posts/pfbid"], a[href*="pfbid"]').first,
                    lambda: page.locator('a[href*="/posts/"]').first,
                ])
                if link is not None:
                    href = link.get_attribute("href")
                    if href:
                        result["post_url"] = href if href.startswith("http") else "https://www.facebook.com" + href
            except Exception:
                pass
            result["screenshots"].append(shot(page, out, "07_final"))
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
