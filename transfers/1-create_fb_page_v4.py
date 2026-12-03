# -*- coding: utf-8 -*-
"""
create_fb_page_v4.py — Create ONE Facebook Page with profile picture + cover photo.

v2 fixes from the laptop dry run: the live Create-a-Page form uses a
floating-label "Page name" field (no aria-label), a "Search category" box,
and a "Create a Page" button that stays DISABLED until a name is typed.

v3 adds --fill-only: fills the name, applies the category (types it and
clicks the suggestion), fills the bio if given, observes the Create
button's disabled->enabled transition, screenshots the filled form, then
STOPS before pressing Create. Profile picture and cover cannot be uploaded
in the pre-creation form (Facebook only offers them on the page itself,
after it exists), so --fill-only does not touch them; they are uploaded by
the real run after creation.

v4 adds category guardrails: the suggestion's text is read BEFORE clicking
and must contain the requested category (case-insensitive) or the run
aborts before Create (exit 6, screenshot); if no suggestion appears at all
the run aborts before Create (exit 5, screenshot). The clicked suggestion's
text is printed and recorded in result.json.

Runs on the owner's Windows laptop (Egyptian IP) via the Muse relay.
Chrome must stay CLOSED on the automation profile while this script runs
(profile singleton lock).

Usage (dry run - navigate + detect + screenshot only, NOTHING submitted):
  python create_fb_page_v2.py --name "Architecture Engineer" --category "Architecture" \
      --profile "C:\\fb-assets\\fb_profile_05.png" --cover "C:\\fb-assets\\fb_cover_05.png" \
      --dry-run

Fill-only run (fills the form, screenshots it, STOPS before Create):
  python create_fb_page_v4.py --name "Simple Explainers" --category "Education" \
      --profile "C:\\fb-assets\\fb_profile_06.png" --cover "C:\\fb-assets\\fb_cover_06.png" \
      --fill-only

Real run (only after the fill-only run is confirmed clean):
  python create_fb_page_v4.py --name "Simple Explainers" --category "Education" \
      --profile "C:\\fb-assets\\fb_profile_06.png" --cover "C:\\fb-assets\\fb_cover_06.png"

Exit codes: 0 ok / dry-run ok / fill-only ok, 2 not logged in,
3 checkpoint/challenge detected, 4 step failed,
5 no category suggestion appeared (aborted before Create),
6 category suggestion text mismatch (aborted before Create).
See result JSON + screenshots in output dir.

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


# ---------------- human-like pacing helpers ----------------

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


def human_type(locator, text):
    human_click(locator)
    for ch in text:
        locator.press_sequentially(ch, delay=random.randint(55, 170))
    human_delay(0.5, 1.4)


# ---------------- resilient locator helpers ----------------

def first_found(page, strategies, timeout_each=2500):
    """strategies: list of callables returning a Locator. First with count>0 wins."""
    for make in strategies:
        try:
            loc = make()
            if loc.count() > 0:
                return loc.first
        except Exception:
            continue
    return None


def name_field(page):
    """The floating-label 'Page name' input. Several strategies, EN+AR."""
    return first_found(page, [
        lambda: page.locator(
            'xpath=//*[normalize-space(text())="Page name" or normalize-space(text())="اسم الصفحة"]'
            '/ancestor-or-self::*[self::label or self::div][1]//input'
        ),
        lambda: page.locator(
            'xpath=//*[normalize-space(text())="Page name" or normalize-space(text())="اسم الصفحة"]'
            '/following::input[1]'
        ),
        lambda: page.get_by_label(re.compile(r"Page name|اسم الصفحة", re.I)),
        lambda: page.get_by_placeholder(re.compile(r"Page name|اسم الصفحة", re.I)),
        lambda: page.locator('input[aria-label*="Page name" i], input[aria-label*="اسم الصفحة"]'),
    ])


def category_field(page):
    """The 'Search category' box."""
    return first_found(page, [
        lambda: page.get_by_placeholder(re.compile(r"Search category|ابحث في الفئ|الفئة", re.I)),
        lambda: page.locator(
            'input[aria-label*="Search category" i], input[aria-label*="Category" i],'
            ' input[aria-label*="الفئة"], input[placeholder*="category" i]'
        ),
        lambda: page.locator(
            'xpath=//*[contains(normalize-space(text()),"Category") or contains(normalize-space(text()),"الفئة")]'
            '/following::input[1]'
        ),
        lambda: page.get_by_label(re.compile(r"Category|الفئة", re.I)),
    ])


def bio_field(page):
    return first_found(page, [
        lambda: page.locator('textarea[aria-label*="Bio" i], textarea[aria-label*="نبذة"]'),
        lambda: page.get_by_label(re.compile(r"Bio|نبذة", re.I)),
        lambda: page.locator(
            'xpath=//*[contains(normalize-space(text()),"Bio") or contains(normalize-space(text()),"نبذة")]'
            '/following::*[self::textarea or self::input][1]'
        ),
    ])


def create_button(page):
    """'Create a Page' (live wording) with fallbacks; may be aria-disabled until name typed."""
    return first_found(page, [
        lambda: page.locator(
            'div[role="button"]:has-text("Create a Page"), div[role="button"]:has-text("Create Page"),'
            ' div[role="button"]:has-text("إنشاء صفحة")'
        ),
        lambda: page.get_by_role("button", name=re.compile(r"Create a Page|Create Page|إنشاء صفحة", re.I)),
    ])


def wait_until_enabled(locator, timeout_s=20):
    """FB gates the submit with aria-disabled on a div role=button; poll for it to lift."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            disabled = locator.get_attribute("aria-disabled")
            if disabled in (None, "false"):
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


SEL = {
    "login_form": 'input[name="email"], input[data-testid="royal-email"]',
    "profile_pic_button": '[aria-label*="Add profile picture" i], [aria-label*="إضافة صورة للملف الشخصي" i], [aria-label*="Profile picture actions" i]',
    "upload_photo_option": '[role="menuitem"]:has-text("Upload photo"), [role="menuitem"]:has-text("رفع صورة"), div[role="button"]:has-text("Upload photo"), div[role="button"]:has-text("رفع صورة")',
    "cover_button": '[aria-label*="Add cover photo" i], [aria-label*="إضافة صورة غلاف" i], [aria-label*="Edit cover photo" i], [aria-label*="تعديل صورة الغلاف" i]',
    "save_button": 'div[role="button"]:has-text("Save"), div[role="button"]:has-text("حفظ"), [aria-label="Save" i], [aria-label="حفظ"]',
    "file_input_image": 'input[type="file"][accept*="image"]',
}

CHECKPOINT_MARKERS = [
    "checkpoint", "confirm your identity", "تأكيد هويتك",
    "we've suspended", "تم تقييد", "unusual activity", "نشاط غير معتاد",
    "verify it's you", "تحقق من أنك",
]


class Abort(Exception):
    def __init__(self, status, code, detail=""):
        super().__init__(detail or status)
        self.status = status
        self.code = code
        self.detail = detail


def check_checkpoint(page, out, tag):
    url = page.url.lower()
    body = ""
    try:
        body = page.locator("body").inner_text(timeout=5000).lower()
    except Exception:
        pass
    if "checkpoint" in url or any(m in body for m in CHECKPOINT_MARKERS):
        shot = os.path.join(out, f"{tag}_CHECKPOINT.png")
        try:
            page.screenshot(path=shot, full_page=True)
        except Exception:
            shot = None
        raise Abort("checkpoint_detected", 3, f"marker at {tag}; screenshot={shot}")


def check_logged_in(page, out):
    if page.locator(SEL["login_form"]).count() > 0:
        shot = os.path.join(out, "NOT_LOGGED_IN.png")
        try:
            page.screenshot(path=shot)
        except Exception:
            pass
        raise Abort("not_logged_in", 2, f"login form present; screenshot={shot}")


def shot(page, out, name):
    path = os.path.join(out, f"{name}.png")
    page.screenshot(path=path, full_page=True)
    return path


def upload_image(page, out, file_path, tag):
    """Set an image file on FB's hidden image input, then save any crop dialog."""
    inp = page.locator(SEL["file_input_image"]).first
    inp.wait_for(state="attached", timeout=15000)
    inp.set_input_files(file_path)
    human_delay(2.5, 5.0)
    save = page.locator(SEL["save_button"]).first
    if save.count() > 0 and save.is_visible():
        human_click(save)
        human_delay(3.0, 6.0)
    return shot(page, out, f"{tag}_after_upload")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--category", default="")
    ap.add_argument("--bio", default="")
    ap.add_argument("--profile", default="")
    ap.add_argument("--cover", default="")
    ap.add_argument("--user-data-dir", default=r"C:\browser-automation\profile")
    ap.add_argument("--output-dir", default=r".\fb_run_output")
    ap.add_argument("--slow-mo", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--fill-only", action="store_true")
    args = ap.parse_args()

    out = os.path.abspath(args.output_dir)
    os.makedirs(out, exist_ok=True)
    result = {
        "mode": "dry_run" if args.dry_run else ("fill_only" if args.fill_only else "real"),
        "script": "create_fb_page_v4.py",
        "page_name": args.name,
        "started": datetime.now().isoformat(timespec="seconds"),
        "screenshots": [],
        "status": "started",
        "page_url": None,
        "detail": "",
    }

    def finish(status, code, detail=""):
        result["status"] = status
        result["detail"] = detail
        result["finished"] = datetime.now().isoformat(timespec="seconds")
        rp = os.path.join(out, "result.json")
        with open(rp, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(code)

    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=args.user_data_dir,
            channel="chrome",
            headless=True,
            slow_mo=args.slow_mo,
            viewport={"width": 1366, "height": 768},
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto("https://www.facebook.com/pages/create",
                      wait_until="domcontentloaded", timeout=60000)
            nav_delay()
            check_logged_in(page, out)
            check_checkpoint(page, out, "create_flow")
            result["screenshots"].append(shot(page, out, "01_create_flow"))

            name_loc = name_field(page)
            cat_loc = category_field(page)
            create_btn = create_button(page)
            result["create_flow_fields"] = {
                "name_input": name_loc is not None,
                "category_input": cat_loc is not None,
                "bio_input": bio_field(page) is not None,
                "create_button": create_btn is not None,
                "create_button_enabled_at_detection": (
                    create_btn.get_attribute("aria-disabled") in (None, "false")
                    if create_btn is not None else None
                ),
            }

            if args.dry_run:
                result["screenshots"].append(shot(page, out, "02_dry_run_final"))
                finish("dry_run_ok", 0,
                       "Navigated to create-page flow, fields probed, screenshot taken, nothing filled or submitted.")

            if name_loc is None:
                finish("step_failed", 4, "Page-name input not found; see 01_create_flow.png")

            human_type(name_loc, args.name)
            category_clicked = False
            category_chosen_text = None
            if args.category and cat_loc is not None:
                human_type(cat_loc, args.category)
                human_delay(1.5, 3.0)
                opt = page.locator(
                    '[role="option"], [role="listbox"] li, ul[role="listbox"] li'
                ).first
                if opt.count() > 0 and opt.is_visible():
                    try:
                        category_chosen_text = opt.inner_text(timeout=3000).strip()
                    except Exception:
                        category_chosen_text = ""
                    result["category_chosen_text"] = category_chosen_text
                    print(f"category suggestion text: {category_chosen_text!r}")
                    if args.category.lower() not in category_chosen_text.lower():
                        result["screenshots"].append(shot(page, out, "03_category_MISMATCH"))
                        finish("category_mismatch", 6,
                               f"suggestion text '{category_chosen_text}' does not contain "
                               f"'{args.category}'; NOT clicked, aborted before Create. "
                               f"See 03_category_MISMATCH.png")
                    human_click(opt)
                    category_clicked = True
                else:
                    result["screenshots"].append(shot(page, out, "03_category_NO_SUGGESTION"))
                    finish("category_no_suggestion", 5,
                           f"no suggestion appeared after typing '{args.category}'; "
                           f"aborted before Create. See 03_category_NO_SUGGESTION.png")
            if args.bio:
                bio = bio_field(page)
                if bio is not None:
                    human_type(bio, args.bio)
            result["screenshots"].append(shot(page, out, "02_filled"))
            check_checkpoint(page, out, "before_submit")

            if args.fill_only:
                create_btn = create_button(page)
                enabled = (wait_until_enabled(create_btn, timeout_s=20)
                           if create_btn is not None else None)
                result["fill_only"] = {
                    "name_filled": args.name,
                    "category_typed": args.category if cat_loc is not None else None,
                    "category_suggestion_clicked": category_clicked,
                    "category_chosen_text": category_chosen_text,
                    "bio_filled": bool(args.bio),
                    "create_button_found": create_btn is not None,
                    "create_button_enabled_after_fill": enabled,
                    "profile_cover_note": (
                        "Facebook only offers profile-picture and cover upload on the "
                        "page itself AFTER it exists; they cannot be filled in this form."
                    ),
                }
                result["screenshots"].append(shot(page, out, "03_fill_only_ready"))
                finish("fill_only_ok", 0,
                       "Filled name/category, observed Create button state, "
                       "STOPPED before pressing Create. See 02_filled.png and 03_fill_only_ready.png")

            create_btn = create_button(page)
            if create_btn is None:
                finish("step_failed", 4, "Create a Page button not found; see 02_filled.png")
            if not wait_until_enabled(create_btn, timeout_s=20):
                result["screenshots"].append(shot(page, out, "03_button_stayed_disabled"))
                finish("step_failed", 4,
                       "Create a Page button stayed disabled 20s after typing the name; see 03_button_stayed_disabled.png")
            human_click(create_btn)
            human_delay(8.0, 14.0)  # page creation can take a while
            check_checkpoint(page, out, "after_create")
            result["page_url"] = page.url
            result["screenshots"].append(shot(page, out, "04_page_created"))

            # A setup wizard may appear; skip optional steps until the page header shows.
            for _ in range(6):
                skip = page.locator(
                    'div[role="button"]:has-text("Skip"), div[role="button"]:has-text("تخطي"),'
                    ' [aria-label="Close" i], [aria-label="إغلاق"]'
                ).first
                try:
                    if skip.count() > 0 and skip.is_visible():
                        human_click(skip)
                        human_delay(1.5, 3.0)
                        continue
                except Exception:
                    pass
                break
            nav_delay()
            result["page_url"] = page.url

            if args.profile:
                btn = page.locator(SEL["profile_pic_button"]).first
                btn.wait_for(state="visible", timeout=20000)
                human_click(btn)
                human_delay(1.0, 2.0)
                opt = page.locator(SEL["upload_photo_option"]).first
                if opt.count() > 0 and opt.is_visible():
                    human_click(opt)
                    human_delay(1.0, 2.0)
                result["screenshots"].append(upload_image(page, out, args.profile, "05_profile"))

            if args.cover:
                btn = page.locator(SEL["cover_button"]).first
                btn.wait_for(state="visible", timeout=20000)
                human_click(btn)
                human_delay(1.0, 2.0)
                opt = page.locator(SEL["upload_photo_option"]).first
                if opt.count() > 0 and opt.is_visible():
                    human_click(opt)
                    human_delay(1.0, 2.0)
                result["screenshots"].append(upload_image(page, out, args.cover, "06_cover"))

            human_delay(2.0, 4.0)
            page.reload(wait_until="domcontentloaded")
            nav_delay()
            check_checkpoint(page, out, "final")
            result["page_url"] = page.url
            result["screenshots"].append(shot(page, out, "07_final_page"))
            finish("ok", 0, f"page created: {page.url}")

        except Abort as a:
            try:
                result["page_url"] = page.url
            except Exception:
                pass
            finish(a.status, a.code, a.detail)
        except Exception as e:
            try:
                result["screenshots"].append(shot(page, out, "ERROR"))
                result["page_url"] = page.url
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
