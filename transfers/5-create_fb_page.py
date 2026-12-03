# -*- coding: utf-8 -*-
"""
create_fb_page.py — Create ONE Facebook Page with profile picture + cover photo.

Pilot for FB page 05 (Architecture Engineer). Designed to run on the owner's
Windows laptop (Egyptian IP) via the Muse relay. Chrome must stay CLOSED on
the automation profile while this script runs (profile singleton lock).

Usage (dry run - navigate + screenshot only, NOTHING submitted):
  python create_fb_page.py --name "Architecture Engineer" --category "Architecture" \
      --profile "C:\\fb-assets\\fb_profile_05.png" --cover "C:\\fb-assets\\fb_cover_05.png" \
      --dry-run

Real run (only after dry run is confirmed clean):
  python create_fb_page.py --name "Architecture Engineer" --category "Architecture" \
      --profile "C:\\fb-assets\\fb_profile_05.png" --cover "C:\\fb-assets\\fb_cover_05.png"

Options:
  --user-data-dir   Chrome automation profile dir (default C:\\fb-automation\\chrome-profile)
  --output-dir      Screenshots + result JSON (default .\\fb_run_output)
  --bio             Optional page bio (skipped when empty)
  --slow-mo         Extra Playwright slow_mo ms (default 0; pacing is handled in code)

Exit codes: 0 ok / dry-run ok, 2 not logged in, 3 checkpoint/challenge detected,
4 step failed (see result JSON + screenshots in output dir).

Requires: pip install playwright ; a local Google Chrome install (channel="chrome").
"""

import argparse
import json
import os
import random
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


# ---------------- selectors (desktop facebook.com, EN + AR) ----------------

SEL = {
    "name_input": 'input[aria-label*="Page name" i], input[aria-label*="اسم الصفحة"]',
    "category_input": 'input[aria-label*="Category" i], input[aria-label*="الفئة"]',
    "bio_input": 'textarea[aria-label*="Bio" i], textarea[aria-label*="نبذة"]',
    "create_button": 'div[role="button"]:has-text("Create Page"), div[role="button"]:has-text("إنشاء صفحة")',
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
    ap.add_argument("--user-data-dir", default=r"C:\fb-automation\chrome-profile")
    ap.add_argument("--output-dir", default=r".\fb_run_output")
    ap.add_argument("--slow-mo", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    out = os.path.abspath(args.output_dir)
    os.makedirs(out, exist_ok=True)
    result = {
        "mode": "dry_run" if args.dry_run else "real",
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
            args=["--disable-blink-features=AutomationControlled"],
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto("https://www.facebook.com/pages/create",
                      wait_until="domcontentloaded", timeout=60000)
            nav_delay()
            check_logged_in(page, out)
            check_checkpoint(page, out, "create_flow")
            result["screenshots"].append(shot(page, out, "01_create_flow"))

            name_loc = page.locator(SEL["name_input"]).first
            name_found = name_loc.count() > 0
            result["create_flow_fields"] = {
                "name_input": name_found,
                "category_input": page.locator(SEL["category_input"]).count() > 0,
                "bio_input": page.locator(SEL["bio_input"]).count() > 0,
                "create_button": page.locator(SEL["create_button"]).count() > 0,
            }

            if args.dry_run:
                result["screenshots"].append(shot(page, out, "02_dry_run_final"))
                finish("dry_run_ok", 0,
                       "Navigated to create-page flow, screenshot taken, nothing filled or submitted.")

            if not name_found:
                finish("step_failed", 4, "Page-name input not found; see 01_create_flow.png")

            human_type(name_loc, args.name)
            if args.category:
                cat = page.locator(SEL["category_input"]).first
                if cat.count() > 0:
                    human_type(cat, args.category)
                    human_delay(1.5, 3.0)
                    opt = page.locator('[role="option"]').first
                    if opt.count() > 0 and opt.is_visible():
                        human_click(opt)
            if args.bio:
                bio = page.locator(SEL["bio_input"]).first
                if bio.count() > 0:
                    human_type(bio, args.bio)
            result["screenshots"].append(shot(page, out, "02_filled"))
            check_checkpoint(page, out, "before_submit")

            create_btn = page.locator(SEL["create_button"]).first
            if create_btn.count() == 0:
                finish("step_failed", 4, "Create Page button not found; see 02_filled.png")
            human_click(create_btn)
            human_delay(8.0, 14.0)  # page creation can take a while
            check_checkpoint(page, out, "after_create")
            result["page_url"] = page.url
            result["screenshots"].append(shot(page, out, "03_page_created"))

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
                result["screenshots"].append(upload_image(page, out, args.profile, "04_profile"))

            if args.cover:
                btn = page.locator(SEL["cover_button"]).first
                btn.wait_for(state="visible", timeout=20000)
                human_click(btn)
                human_delay(1.0, 2.0)
                opt = page.locator(SEL["upload_photo_option"]).first
                if opt.count() > 0 and opt.is_visible():
                    human_click(opt)
                    human_delay(1.0, 2.0)
                result["screenshots"].append(upload_image(page, out, args.cover, "05_cover"))

            human_delay(2.0, 4.0)
            page.reload(wait_until="domcontentloaded")
            nav_delay()
            check_checkpoint(page, out, "final")
            result["page_url"] = page.url
            result["screenshots"].append(shot(page, out, "06_final_page"))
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
