# -*- coding: utf-8 -*-
"""
create_fb_page_v7.py — Create ONE Facebook Page, or finish/verify an existing one.

v2 fixes from the laptop dry run: the live Create-a-Page form uses a
floating-label "Page name" field (no aria-label), a "Search category" box,
and a "Create a Page" button that stays DISABLED until a name is typed.

v3 adds --fill-only: fills the name, applies the category (types it and
clicks the suggestion), fills the bio if given, observes the Create
button's disabled->enabled transition, screenshots the filled form, then
STOPS before pressing Create.

v4 adds category guardrails: the suggestion's text is read BEFORE clicking
and must contain the requested category (case-insensitive) or the run
aborts before Create (exit 6, screenshot); if no suggestion appears at all
the run aborts before Create (exit 5, screenshot). The clicked suggestion's
text is printed and recorded in result.json.

v5 fixes from the 06 real run (page created, script died afterwards):
1. stdout/stderr are forced to UTF-8 (errors=replace) so an Arabic detail
   string can never turn a successful run into a cp1252 console crash
   (exit 1) after result.json was written.
2. New --finish mode: takes --page-url, works on the page itself (NOT the
   create form), dismisses or leaves the "Finish setting up your Page"
   wizard instead of waiting on controls that are not there, then uploads
   the profile picture (Edit profile picture -> Upload photo -> save crop)
   and the cover photo, and screenshots the finished page. Also used
   internally by the real-run path after Create.
3. New --read-category mode: READ-ONLY. Lands on the page (dismissing the
   wizard if present), prints the page name (h1), the header lines right
   under it (where Facebook shows the category), and an About-tab sample,
   and reports whether the --category string appears. No form is filled
   and nothing is submitted.

v6 fixes from the 06 finish run (page opened in VISITOR view):
1. --finish now detects the visitor banner "Switch into <Page>'s Page to
   start managing it" and clicks "Switch Now" (EN+AR), then waits for the
   admin view (banner gone or an admin signal like Settings/Insights /
   professional dashboard visible) before looking for the edit controls.
   If the switch never produces an admin view it aborts (exit 7,
   screenshot) instead of timing out on controls that are not there.
2. --read-category now reads ONLY from the page's own URL: it clicks the
   page's own About tab, falling back to appending sk=about to the SAME
   page URL, and aborts (exit 8, screenshot) if no About tab is
   reachable. It never navigates to a personal profile or any other URL.
3. The UTF-8 stdout/stderr fix and everything else from v5 is unchanged.

v7 fixes from the 06 finish retry (switch worked, then blocked):
1. After switching into the page, Facebook shows a "Welcome to your new
   Page!" modal whose only button is "Use Page" and whose scrim swallows
   every click. v7 dismisses that modal first (Use Page / Get started /
   Got it / Close, EN+AR) and confirms it is gone before touching the
   edit controls. The same dismissal runs in the create path after Create.
2. If, after the switch and modal dismissal, there is still no editable
   profile-picture or cover control, the run aborts with a DISTINCT code
   (exit 9, screenshot) after a short probe instead of waiting 30s on a
   control that is not there.
3. The switch handling, category guardrails and UTF-8 fix are unchanged.

Runs on the owner's Windows laptop (Egyptian IP) via the Muse relay.
Chrome must stay CLOSED on the automation profile while this script runs
(profile singleton lock).

Usage (dry run - navigate + detect + screenshot only, NOTHING submitted):
  python create_fb_page_v7.py --name "Architecture Engineer" --category "Architecture" \
      --profile "C:\\fb-assets\\fb_profile_05.png" --cover "C:\\fb-assets\\fb_cover_05.png" \
      --dry-run

Fill-only run (fills the form, screenshots it, STOPS before Create):
  python create_fb_page_v7.py --name "Simple Explainers" --category "Education" \
      --profile "C:\\fb-assets\\fb_profile_06.png" --cover "C:\\fb-assets\\fb_cover_06.png" \
      --fill-only

Real run (only after the fill-only run is confirmed clean):
  python create_fb_page_v7.py --name "Simple Explainers" --category "Education" \
      --profile "C:\\fb-assets\\fb_profile_06.png" --cover "C:\\fb-assets\\fb_cover_06.png"

Finish an ALREADY-CREATED page (wizard-safe profile + cover upload):
  python create_fb_page_v7.py --finish --page-url "https://www.facebook.com/<page>" \
      --profile "C:\\fb-assets\\fb_profile_06.png" --cover "C:\\fb-assets\\fb_cover_06.png"

Read the page's category (read-only verification):
  python create_fb_page_v7.py --read-category --page-url "https://www.facebook.com/<page>" \
      --category "Education"

Exit codes: 0 ok / dry-run ok / fill-only ok / finish ok / read ok,
2 not logged in, 3 checkpoint/challenge detected, 4 step failed,
5 no category suggestion appeared (aborted before Create),
6 category suggestion text mismatch (aborted before Create),
7 'Switch into Page' clicked but admin view never confirmed (aborted),
8 page has no reachable About tab (read-category aborted),
9 no editable profile-picture/cover control after switch + modal dismissal.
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

# v5 fix 1: never let a non-ASCII (e.g. Arabic) string crash the console.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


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
    "profile_pic_button": '[aria-label*="Add profile picture" i], [aria-label*="إضافة صورة للملف الشخصي" i], [aria-label*="Profile picture actions" i], [aria-label*="Edit profile picture" i], [aria-label*="تعديل صورة الملف الشخصي" i]',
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


def wizard_present(page):
    try:
        body = page.locator("body").inner_text(timeout=4000).lower()
    except Exception:
        return False
    return any(m in body for m in WIZARD_MARKERS)


def dismiss_wizard(page, out, tag, max_rounds=8):
    """v5 fix 2: close or leave the post-creation 'Finish setting up your Page'
    wizard instead of waiting on controls that are not there. Returns True if
    a wizard was seen and a dismiss control was used."""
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
            # a dialog with Skip/Not now but no wizard text: still a setup dialog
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


def switch_into_page(page, out, tag, timeout_s=25):
    """v6 fix 1: pages created under the personal profile open in VISITOR view
    with a 'Switch into <Page>' banner. Click Switch Now and wait for the admin
    view. Returns True if a switch happened, False if no banner was present.
    Aborts (exit 7) if the banner is there but the admin view never comes up."""
    btn = first_found(page, [
        lambda: page.locator(
            'div[role="button"]:has-text("Switch Now"), div[role="button"]:has-text("التبديل الآن")'
        ),
        lambda: page.get_by_role("button", name=re.compile(r"Switch Now|التبديل الآن", re.I)),
    ])
    if btn is None:
        try:
            body = page.locator("body").inner_text(timeout=4000).lower()
        except Exception:
            body = ""
        if "switch into" in body or "التبديل إلى" in body or "بدّل إلى" in body:
            shotp = shot(page, out, f"{tag}_SWITCH_FAILED")
            raise Abort("switch_failed", 7,
                        f"switch banner present but no Switch Now button found at {tag}; "
                        f"screenshot={shotp}")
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
            "professional dashboard", "insights", "لوحة التحكم الاحترافية", "الرؤى"))
        if banner_gone or admin_signal:
            return True
        time.sleep(1.2)
    shotp = shot(page, out, f"{tag}_SWITCH_FAILED")
    raise Abort("switch_failed", 7,
                f"Switch Now clicked but admin view not confirmed within {timeout_s}s "
                f"at {tag}; screenshot={shotp}")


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


def dismiss_welcome_modal(page, out, tag, max_rounds=4):
    """v7 fix 1: the 'Welcome to your new Page!' modal (only button: 'Use Page')
    has a scrim that swallows every click. Click through it and equivalents
    (Get started / Got it / Close, EN+AR) until no such dialog button remains.
    Returns True if anything was clicked."""
    dismissed = False
    for _ in range(max_rounds):
        btn = first_found(page, [
            lambda: page.locator('[role="dialog"] div[role="button"]:has-text("Use Page"), [role="dialog"] div[role="button"]:has-text("استخدام الصفحة")'),
            lambda: page.locator('div[role="button"]:has-text("Use Page"), div[role="button"]:has-text("استخدام الصفحة")'),
            lambda: page.locator('[role="dialog"] div[role="button"]:has-text("Get started"), [role="dialog"] div[role="button"]:has-text("ابدأ"), [role="dialog"] div[role="button"]:has-text("البداية")'),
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


def upload_via_button(page, out, button_sel, file_path, tag, what="picture"):
    """Click the on-page edit/add-photo button, choose 'Upload photo' if a menu
    opens, set the file, save the crop. v7 fix 2: short probe first; on a miss,
    dismiss the wizard / welcome modal once and re-probe; if there is still no
    editable control, abort with exit 9 + screenshot instead of a long wait."""
    def attempt(atag):
        btn = page.locator(button_sel).first
        if not wait_visible_short(btn, timeout_s=8):
            return None
        human_click(btn)
        human_delay(1.0, 2.0)
        opt = page.locator(SEL["upload_photo_option"]).first
        if opt.count() > 0 and opt.is_visible():
            human_click(opt)
            human_delay(1.0, 2.0)
        return upload_image(page, out, file_path, atag)

    p = attempt(tag)
    if p is None:
        dismiss_wizard(page, out, tag + "_wizard")
        dismiss_welcome_modal(page, out, tag + "_welcome")
        human_delay(1.0, 2.0)
        p = attempt(tag + "_retry")
    if p is None:
        shotp = shot(page, out, f"{tag}_NO_EDIT_CONTROL")
        raise Abort("no_edit_control", 9,
                    f"no editable {what} control after switch + modal dismissal; "
                    f"screenshot={shotp}")
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="")
    ap.add_argument("--category", default="")
    ap.add_argument("--bio", default="")
    ap.add_argument("--profile", default="")
    ap.add_argument("--cover", default="")
    ap.add_argument("--page-url", default="")
    ap.add_argument("--finish", action="store_true",
                    help="Upload profile+cover on an ALREADY-CREATED page (needs --page-url).")
    ap.add_argument("--read-category", action="store_true",
                    help="Read-only: print the page's category info (needs --page-url).")
    ap.add_argument("--user-data-dir", default=r"C:\browser-automation\profile")
    ap.add_argument("--output-dir", default=r".\fb_run_output")
    ap.add_argument("--slow-mo", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--fill-only", action="store_true")
    args = ap.parse_args()

    if args.finish or args.read_category:
        if not args.page_url:
            ap.error("--page-url is required with --finish / --read-category")
    elif not args.name:
        ap.error("--name is required unless --finish or --read-category is used")

    mode = ("read_category" if args.read_category else
            "finish" if args.finish else
            "dry_run" if args.dry_run else
            "fill_only" if args.fill_only else "real")

    out = os.path.abspath(args.output_dir)
    os.makedirs(out, exist_ok=True)
    result = {
        "mode": mode,
        "script": "create_fb_page_v7.py",
        "page_name": args.name,
        "started": datetime.now().isoformat(timespec="seconds"),
        "screenshots": [],
        "status": "started",
        "page_url": args.page_url or None,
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
            # ---------------- finish / read-category: work on an existing page ----------------
            if args.finish or args.read_category:
                page.goto(args.page_url, wait_until="domcontentloaded", timeout=60000)
                nav_delay()
                check_logged_in(page, out)
                check_checkpoint(page, out, "page_landing")
                result["screenshots"].append(shot(page, out, "01_page_landing"))
                result["wizard_dismissed"] = dismiss_wizard(page, out, "landing")
                # re-land on the page itself after dismissing the wizard
                page.goto(args.page_url, wait_until="domcontentloaded", timeout=60000)
                nav_delay()
                check_checkpoint(page, out, "after_wizard")
                result["page_url"] = page.url
                # v6 fix 1: the page opens in VISITOR view until we switch into it.
                result["switched_into_page"] = switch_into_page(page, out, "landing")
                check_checkpoint(page, out, "after_switch")
                # v7 fix 1: dismiss the 'Welcome to your new Page!' modal BEFORE
                # touching any edit control; its scrim swallows clicks.
                result["welcome_modal_dismissed"] = dismiss_welcome_modal(page, out, "post_switch")
                human_delay(1.0, 2.0)
                result["screenshots"].append(shot(page, out, "02_after_switch"))

                if args.read_category:
                    info = {"h1": None, "header_lines": [],
                            "category_arg": args.category or None,
                            "category_seen": None, "about_lines_sample": []}
                    try:
                        h1 = page.locator("h1").first
                        if h1.count() > 0:
                            info["h1"] = h1.inner_text(timeout=4000).strip()
                            anc = h1.locator("xpath=ancestor::div[5]")
                            txt = anc.inner_text(timeout=4000)
                            info["header_lines"] = [l.strip() for l in txt.splitlines() if l.strip()][:25]
                    except Exception as e:
                        info["header_error"] = f"{type(e).__name__}: {e}"
                    # v6 fix 2: read ONLY from the page's own URL. Click the page's
                    # own About tab; fall back to sk=about on the SAME page URL;
                    # abort if neither works. Never navigate anywhere else.
                    about_ok = False
                    about_tab = first_found(page, [
                        lambda: page.get_by_role("link", name=re.compile(r"^About$|^حول$", re.I)),
                        lambda: page.locator('a[role="tab"]:has-text("About"), a[role="tab"]:has-text("حول")'),
                    ])
                    if about_tab is not None:
                        try:
                            human_click(about_tab)
                            nav_delay()
                            check_checkpoint(page, out, "about")
                            about_ok = True
                        except Abort:
                            raise
                        except Exception:
                            about_ok = False
                    if not about_ok:
                        sep = "&" if "?" in args.page_url else "?"
                        page.goto(args.page_url + sep + "sk=about",
                                  wait_until="domcontentloaded", timeout=45000)
                        nav_delay()
                        check_checkpoint(page, out, "about")
                        if "about" in page.url.lower():
                            about_ok = True
                    if not about_ok:
                        result["screenshots"].append(shot(page, out, "03_about_MISSING"))
                        finish("about_tab_missing", 8,
                               "the page has no reachable About tab on its own URL; "
                               "read nothing else. See 03_about_MISSING.png")
                    body = page.locator("body").inner_text(timeout=5000)
                    lines = [l.strip() for l in body.splitlines() if l.strip()]
                    info["about_lines_sample"] = lines[:40]
                    result["screenshots"].append(shot(page, out, "03_about"))
                    result["category_info"] = info
                    hay = "\n".join([info["h1"] or ""] + info["header_lines"]
                                    + info["about_lines_sample"]).lower()
                    if args.category:
                        info["category_seen"] = args.category.lower() in hay
                    print("h1:", info["h1"])
                    print("header lines:")
                    for l in info["header_lines"]:
                        print("  |", l)
                    print("category", repr(args.category), "seen:", info["category_seen"])
                    finish("read_ok", 0,
                           f"read-only category check; category_seen={info['category_seen']}")

                # --finish: upload profile picture then cover on the page itself
                if not args.profile and not args.cover:
                    finish("step_failed", 4, "--finish needs at least one of --profile / --cover")
                if args.profile:
                    result["screenshots"].append(
                        upload_via_button(page, out, SEL["profile_pic_button"], args.profile, "05_profile", what="profile picture"))
                    check_checkpoint(page, out, "after_profile")
                if args.cover:
                    result["screenshots"].append(
                        upload_via_button(page, out, SEL["cover_button"], args.cover, "06_cover", what="cover photo"))
                    check_checkpoint(page, out, "after_cover")
                human_delay(2.0, 4.0)
                page.reload(wait_until="domcontentloaded")
                nav_delay()
                check_checkpoint(page, out, "final")
                result["page_url"] = page.url
                result["screenshots"].append(shot(page, out, "07_final_page"))
                finish("finish_ok", 0, f"profile/cover uploaded on: {page.url}")

            # ---------------- create path (v4 flow + v5 wizard handling) ----------------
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

            # v5: dismiss or leave the 'Finish setting up your Page' wizard.
            result["wizard_dismissed"] = dismiss_wizard(page, out, "post_create")
            # v7: then the 'Welcome to your new Page!' modal (Use Page button).
            result["welcome_modal_dismissed"] = dismiss_welcome_modal(page, out, "post_create")
            nav_delay()
            result["page_url"] = page.url

            if args.profile:
                result["screenshots"].append(
                    upload_via_button(page, out, SEL["profile_pic_button"], args.profile, "05_profile", what="profile picture"))
                check_checkpoint(page, out, "after_profile")

            if args.cover:
                result["screenshots"].append(
                    upload_via_button(page, out, SEL["cover_button"], args.cover, "06_cover", what="cover photo"))
                check_checkpoint(page, out, "after_cover")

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
