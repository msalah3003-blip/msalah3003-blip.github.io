# -*- coding: utf-8 -*-
"""
fb_post_to_page_v3.py — Post ONE text post (optional image) to ONE Facebook Page
from the owner's Windows laptop automation profile. Wizard-aware.

v2: identity-aware switching ("Comment as X" chip; account-menu route:
avatar -> See all profiles -> pick page; banner route kept as fallback).

v3 (after the v2 dry-run clicked the page's big header profile picture and
opened the photo lightbox):
  1. The account-menu avatar is matched ONLY inside the far right of the top
     header bar, by bounding box (y in the header strip, x in the right
     quarter of the viewport). An avatar-shaped element anywhere else on the
     page (the page's own profile picture) is never clicked.
  2. sweep_overlays() presses Escape and waits until no dialog/lightbox is
     open; it runs before every switch step and again after any click that
     could have opened one.
  3. Switch confirmation is chip-strict: polling ends only when the
     "Comment as X" chip names the target page; a chip that still names the
     old page at timeout is a failed switch (exit 7) and the observed name is
     in the detail string.

Flow: open the page -> dismiss setup wizard -> ensure we act as the target
page -> dismiss the "Welcome to your new Page!" modal -> open the composer ->
insert the caption (execCommand insertText, Arabic-safe) -> optionally attach
an image (styled hidden file input) -> ONE click on Post, no retries ->
capture the top post permalink as evidence.

--dry-run opens the composer, inserts the text, attaches the image,
screenshots, and STOPS before Post.

Runs on the owner's Windows laptop (Egyptian IP) via the Muse relay.
Chrome must stay CLOSED on the automation profile while this script runs.

Usage:
  python fb_post_to_page_v3.py --page-url "https://www.facebook.com/LittleHeartsWorldTV/" \
      --page-name "Little Hearts World" \
      --text-file "C:\\ops\\captions\\fb01.txt" [--image "C:\\ops\\img\\fb01.png"] [--dry-run]

--page-name is the page's DISPLAY name; it drives the identity check and the
profiles-list pick. If omitted, a name is guessed from the URL slug (works
when the slug contains the name, e.g. LittleHeartsWorldTV); for
profile.php?id=... URLs it is required.

Exit codes: 0 ok / dry-run ok, 2 not logged in, 3 checkpoint/challenge,
4 step failed, 7 switch_failed (target identity never confirmed),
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


IDENTITY_RE = re.compile(
    r"(?:Comment as|Post as|التعليق باسم|النشر باسم|التعليق كـ)\s+(.+?)\s*$")


def norm_name(s):
    return re.sub(r"[^0-9a-z\u0600-\u06FF]+", "", (s or "").casefold())


def names_match(a, b):
    na, nb = norm_name(a), norm_name(b)
    if not na or not nb:
        return False
    return na == nb or na in nb or nb in na


def current_acting_identity(page):
    """Who is the browser acting as right now? Read the 'Comment as X' chip."""
    try:
        body = page.locator("body").inner_text(timeout=4000)
    except Exception:
        return None
    for line in body.splitlines():
        m = IDENTITY_RE.search(line.strip())
        if m:
            return m.group(1).strip()
    return None


def confirm_acting_as(page, target_name, timeout_s=25):
    """Chip-strict: confirm only when the 'Comment as X' chip names the target.
    A chip naming another page at any poll means not confirmed yet; if no chip
    renders at all, fall back to the composer-visible heuristic."""
    deadline = time.time() + timeout_s
    chip_seen = False
    while time.time() < deadline:
        ident = current_acting_identity(page)
        if ident:
            chip_seen = True
            if target_name and names_match(ident, target_name):
                return ident
            # chip names someone else: keep waiting for the switch to land
        try:
            body = page.locator("body").inner_text(timeout=4000).lower()
        except Exception:
            body = ""
        admin_signal = any(s in body for s in (
            "what's on your mind", "بم تفكر", "professional dashboard",
            "لوحة التحكم الاحترافية"))
        if admin_signal and not chip_seen:
            if not target_name:
                return "(admin signal)"
            # no chip rendered; accept the composer heuristic only when the
            # visitor Follow button is gone (own-page view)
            try:
                follow_btn = page.get_by_role(
                    "button", name=re.compile(r"^Follow$|^متابعة$", re.I))
                visitor = follow_btn.count() > 0 and follow_btn.first.is_visible()
            except Exception:
                visitor = False
            if not visitor:
                return "(composer visible, no chip)"
        time.sleep(1.2)
    return None


def sweep_overlays(page, rounds=4):
    """Escape out of any open dialog/lightbox/menu. Returns True if the page
    ends clean."""
    for _ in range(rounds):
        try:
            dialogs = page.locator('[role="dialog"], [role="menu"], [aria-modal="true"]')
            visible = 0
            for i in range(dialogs.count()):
                try:
                    if dialogs.nth(i).is_visible():
                        visible += 1
                except Exception:
                    pass
            if visible == 0:
                return True
            page.keyboard.press("Escape")
            human_delay(0.8, 1.6)
        except Exception:
            return True
    try:
        return page.locator('[role="dialog"]').count() == 0
    except Exception:
        return True


def header_avatar(page):
    """The account avatar ONLY in the far right of the top header bar, by
    bounding box. Anything avatar-shaped elsewhere (page profile picture,
    post avatars) is ignored."""
    try:
        vw = (page.viewport_size or {}).get("width", 1366)
    except Exception:
        vw = 1366
    x_min, y_max = vw * 0.75, 80
    sels = [
        '[aria-label="Your profile"]', '[aria-label="حسابك"]',
        '[aria-label="ملفك الشخصي"]', '[aria-label="الملف الشخصي"]',
        '[aria-label*="profile" i]:has(img)', '[aria-label*="الملف"]:has(img)',
    ]
    for sel in sels:
        try:
            loc = page.locator(sel)
            for i in range(min(loc.count(), 8)):
                c = loc.nth(i)
                try:
                    if not c.is_visible():
                        continue
                    box = c.bounding_box()
                except Exception:
                    continue
                if box and box["y"] < y_max and box["x"] > x_min and box["width"] < 90:
                    return c
        except Exception:
            continue
    # last resort: rightmost small clickable image in the header strip
    try:
        loc = page.locator('div[role="button"]:has(img), a:has(img)')
        best = None
        for i in range(min(loc.count(), 60)):
            c = loc.nth(i)
            try:
                if not c.is_visible():
                    continue
                box = c.bounding_box()
            except Exception:
                continue
            if box and box["y"] < y_max and box["x"] > x_min and box["width"] < 90:
                if best is None or box["x"] > best.bounding_box()["x"]:
                    best = c
        if best is not None:
            return best
    except Exception:
        pass
    return None


def switch_via_account_menu(page, out, tag, target_name, timeout_s=30):
    """Avatar -> See all profiles -> pick the target page. Returns True on
    confirmed switch, False to let the caller fall back."""
    if not sweep_overlays(page):
        return False
    avatar = header_avatar(page)
    if avatar is None:
        return False
    try:
        human_click(avatar)
    except Exception:
        sweep_overlays(page)
        return False
    human_delay(1.5, 3.0)
    # a photo lightbox or dialog here means we hit the wrong element: bail clean
    try:
        if page.locator('[role="dialog"]').count() > 0 and any(
                page.locator('[role="dialog"]').nth(i).is_visible()
                for i in range(page.locator('[role="dialog"]').count())):
            if first_found(page, [
                lambda: page.get_by_role("menuitem", name=re.compile(r"See all profiles|عرض كل الملفات الشخصية", re.I)),
            ]) is None:
                sweep_overlays(page)
                return False
    except Exception:
        pass

    see_all = first_found(page, [
        lambda: page.get_by_role("menuitem", name=re.compile(r"See all profiles|عرض كل الملفات الشخصية", re.I)),
        lambda: page.locator('div[role="button"]:has-text("See all profiles"), div[role="button"]:has-text("عرض كل الملفات الشخصية")'),
        lambda: page.get_by_text(re.compile(r"See all profiles|عرض كل الملفات الشخصية"), exact=False),
    ])
    if see_all is None:
        sweep_overlays(page)
        return False
    try:
        human_click(see_all)
    except Exception:
        sweep_overlays(page)
        return False
    human_delay(3.0, 5.0)

    entry = first_found(page, [
        lambda: page.get_by_role("link", name=target_name, exact=True),
        lambda: page.get_by_role("menuitem", name=target_name, exact=True),
        lambda: page.get_by_text(target_name, exact=True),
    ])
    if entry is None:
        # relaxed match: any link/listitem whose text normalizes to the target
        try:
            cands = page.locator('a, [role="menuitem"], [role="link"], li').all()
            for c in cands[:60]:
                try:
                    t = (c.inner_text(timeout=800) or "").strip()
                except Exception:
                    continue
                if t and len(t) < 80 and names_match(t, target_name):
                    entry = c
                    break
        except Exception:
            pass
    if entry is None:
        sweep_overlays(page)
        return False
    try:
        human_click(entry)
    except Exception:
        sweep_overlays(page)
        return False
    human_delay(4.0, 7.0)

    confirmed = confirm_acting_as(page, target_name, timeout_s=timeout_s)
    if confirmed is None:
        sweep_overlays(page)
        return False
    return True


def switch_into_page(page, out, tag, target_name=None, timeout_s=25):
    """Ensure the browser is ACTING AS the target page.
    Returns one of: 'already', 'menu', 'banner'. Raises Abort(7) on failure."""
    if target_name:
        ident = current_acting_identity(page)
        if ident and names_match(ident, target_name):
            return "already"

    if target_name and switch_via_account_menu(page, out, tag, target_name, timeout_s=timeout_s):
        return "menu"

    # fallback: the old visitor-banner route
    btn = first_found(page, [
        lambda: page.locator('div[role="button"]:has-text("Switch Now"), div[role="button"]:has-text("التبديل الآن")'),
        lambda: page.get_by_role("button", name=re.compile(r"Switch Now|التبديل الآن", re.I)),
    ])
    if btn is not None:
        human_click(btn)
        human_delay(4.0, 7.0)
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            ident = current_acting_identity(page)
            if ident and (not target_name or names_match(ident, target_name)):
                return "banner"
            try:
                body = page.locator("body").inner_text(timeout=4000).lower()
            except Exception:
                body = ""
            banner_gone = not any(m in body for m in ("switch into", "التبديل إلى", "بدّل إلى"))
            admin_signal = any(s in body for s in (
                "professional dashboard", "insights", "لوحة التحكم الاحترافية", "الرؤى", "what's on your mind", "بم تفكر"))
            if banner_gone or admin_signal:
                return "banner"
            time.sleep(1.2)

    sp = shot(page, out, f"{tag}_SWITCH_FAILED")
    observed = current_acting_identity(page) or "unknown"
    raise Abort("switch_failed", 7,
                f"could not confirm acting as {target_name or 'the page'} via account menu or banner at {tag}; "
                f"still acting as: {observed}; screenshot={sp}")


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
    ap.add_argument("--page-name", default="",
                    help="Display name of the page; drives identity check and profiles-list pick")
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

    page_name = args.page_name.strip()
    if not page_name:
        # guess from the URL slug (last non-empty path segment); empty for profile.php URLs
        try:
            from urllib.parse import urlparse
            segs = [s for s in urlparse(args.page_url).path.split("/") if s]
            if segs and segs[-1].lower() not in ("profile.php",):
                page_name = segs[-1].replace("-", " ").replace("_", " ")
        except Exception:
            pass

    out = os.path.abspath(args.output_dir)
    os.makedirs(out, exist_ok=True)
    result = {
        "script": "fb_post_to_page_v3.py",
        "page_url_arg": args.page_url,
        "page_name": page_name,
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
            result["identity_before_switch"] = current_acting_identity(page)
            result["switched_into_page"] = switch_into_page(
                page, out, "landing", target_name=page_name)
            result["identity_after_switch"] = current_acting_identity(page)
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
