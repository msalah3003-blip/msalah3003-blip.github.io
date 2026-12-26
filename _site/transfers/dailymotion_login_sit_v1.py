# -*- coding: utf-8 -*-
"""
dailymotion_login_sit_v1.py — Visible-browser sitting for ONE manual Dailymotion
login via the Google button. RESTORE an existing account only; create nothing.

What it does:
  1. Opens VISIBLE Chrome on the automation profile at the Dailymotion login page.
  2. Dismisses a cookie-consent banner if it covers the login form.
  3. Waits until the "Continue with Google" button is on screen, then prints
     GOOGLE_BUTTON_READY (flushed) and saves a screenshot. THAT LINE is the
     signal for the owner to click the button HIMSELF.
  4. NEVER clicks the Google button, NEVER types anything, NEVER creates an
     account. All it does afterwards is watch and report.
  5. Watches for up to --watch-minutes (default 25), across all windows
     (the Google sign-in may open as a popup):
     - LOGIN_SUCCESS      back on dailymotion.com in a logged-in state -> exit 0
     - ALREADY_LOGGED_IN  the profile was already logged in -> exit 0
     - STOP_SIGNUP_SCREEN a signup / username-creation screen appears -> exit 3
     - STOP_VERIFICATION  a phone / code / captcha / identity wall -> exit 5
     - watch timeout      -> exit 4
     - Google button never appears within --wait-button-seconds -> exit 2

Relay: stream stdout lines as they come (they are flushed). The line
GOOGLE_BUTTON_READY must reach the operator immediately — the owner is
waiting to click. Screenshots and result.json land in --output-dir.

Chrome must be FULLY CLOSED on the automation profile before this runs
(profile singleton lock).

Usage:
  python dailymotion_login_sit_v1.py
  python dailymotion_login_sit_v1.py --watch-minutes 30 --output-dir .\\dm_login_output

Exit codes: 0 logged in (or already), 2 Google button never appeared,
3 signup/username screen (stopped), 4 watch timeout, 5 verification wall
(stopped), 6 unexpected error.

Requires: pip install playwright ; a local Google Chrome install (channel="chrome").
"""

import argparse
import json
import os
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

LOGIN_URL = "https://www.dailymotion.com/signin"

SIGNUP_URL_MARKERS = ("register", "signup", "sign-up", "onboarding")
SIGNUP_BODY_MARKERS = (
    "create your username", "choose a username", "choose your username",
    "pick a username", "set your username", "create an account",
    "إنشاء اسم مستخدم", "اختر اسم المستخدم", "اختر اسمًا", "إنشاء حساب",
)
VERIFICATION_MARKERS = (
    "verify it's you", "verify your identity", "2-step verification",
    "enter the code", "enter code", "confirmation code", "security code",
    "i'm not a robot", "recaptcha", "captcha",
    "تحقق من هويتك", "رمز التحقق", "أدخل الرمز", "لست برنامج روبوت",
)


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def shot(page, out, name):
    path = os.path.join(out, f"{name}.png")
    try:
        page.screenshot(path=path, timeout=10000)
        return path
    except Exception:
        return None


def body_text(page):
    try:
        return page.locator("body").inner_text(timeout=4000)
    except Exception:
        return ""


def first_found(page, strategies):
    for make in strategies:
        try:
            loc = make()
            if loc.count() > 0:
                return loc.first
        except Exception:
            continue
    return None


def google_button(page):
    return first_found(page, [
        lambda: page.get_by_role("button", name=re.compile(
            r"Continue with Google|Sign in with Google", re.I)),
        lambda: page.locator(
            'button:has-text("Google"), [data-provider="google"],'
            ' [class*="google" i][role="button"], button[class*="google" i],'
            ' [aria-label*="Google" i]'
        ),
        lambda: page.get_by_text(re.compile(r"Continue with Google", re.I)),
    ])


def dismiss_cookie_banner(page):
    btn = first_found(page, [
        lambda: page.locator('#didomi-notice-agree-button'),
        lambda: page.locator(
            'button:has-text("Accept"), button:has-text("Agree"),'
            ' button:has-text("Allow all"), button:has-text("قبول"),'
            ' button:has-text("السماح")'
        ),
        lambda: page.locator('[aria-label*="Accept" i], [aria-label*="Agree" i]'),
    ])
    if btn is not None:
        try:
            if btn.is_visible():
                btn.click(timeout=4000)
                log("cookie consent dismissed")
                time.sleep(1.5)
        except Exception:
            pass


def looks_logged_in(page):
    """dailymotion.com, not on /signin, no password form, avatar/account hint."""
    try:
        url = page.url.lower()
    except Exception:
        return False
    if "dailymotion.com" not in url or "/signin" in url:
        return False
    if page.locator('input[type="password"]').count() > 0:
        return False
    av = first_found(page, [
        lambda: page.locator('img[alt*="avatar" i]'),
        lambda: page.locator('[aria-label*="my account" i], [aria-label*="profile" i], [aria-label*="حسابي"]'),
        lambda: page.locator('[class*="avatar" i]'),
    ])
    if av is not None:
        return True
    body = body_text(page).lower()
    return ("sign out" in body or "log out" in body or "تسجيل الخروج" in body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user-data-dir", default=r"C:\browser-automation\profile")
    ap.add_argument("--output-dir", default=r".\dm_login_output")
    ap.add_argument("--watch-minutes", type=float, default=25)
    ap.add_argument("--wait-button-seconds", type=float, default=120)
    ap.add_argument("--slow-mo", type=int, default=0)
    args = ap.parse_args()

    out = os.path.abspath(args.output_dir)
    os.makedirs(out, exist_ok=True)
    result = {
        "script": "dailymotion_login_sit_v1.py",
        "started": datetime.now().isoformat(timespec="seconds"),
        "events": [],
        "screenshots": [],
        "status": "started",
        "detail": "",
    }

    def finish(status, code, detail=""):
        result["status"] = status
        result["detail"] = detail
        result["finished"] = datetime.now().isoformat(timespec="seconds")
        with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        log(f"{status}: {detail}")
        print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
        sys.exit(code)

    def event(name, detail=""):
        result["events"].append(
            {"t": datetime.now().isoformat(timespec="seconds"),
             "event": name, "detail": detail})
        log(f"{name} {detail}".strip())

    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=args.user_data_dir,
            channel="chrome",
            headless=False,
            slow_mo=args.slow_mo,
            viewport={"width": 1366, "height": 820},
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto(LOGIN_URL, wait_until="domcontentloaded", timeout=60000)
            time.sleep(5)
            result["screenshots"].append(shot(page, out, "01_login_page"))
            event("login_page_opened", page.url)

            if looks_logged_in(page):
                result["screenshots"].append(shot(page, out, "02_already_logged_in"))
                finish("already_logged_in", 0,
                       "profile is already logged in to Dailymotion; nothing to do")

            dismiss_cookie_banner(page)

            # wait for the Google button
            deadline = time.time() + args.wait_button_seconds
            btn = None
            while time.time() < deadline:
                btn = google_button(page)
                if btn is not None:
                    try:
                        if btn.is_visible():
                            break
                    except Exception:
                        pass
                    btn = None
                time.sleep(2)
            if btn is None:
                result["screenshots"].append(shot(page, out, "02_NO_GOOGLE_BUTTON"))
                finish("google_button_missing", 2,
                       "Continue-with-Google button not found within "
                       f"{args.wait_button_seconds:.0f}s; see 02_NO_GOOGLE_BUTTON.png")

            result["screenshots"].append(shot(page, out, "02_google_button_ready"))
            print("GOOGLE_BUTTON_READY", flush=True)
            event("google_button_ready",
                  "the Google button is on screen and waiting; the owner clicks it himself now")

            # watch phase: never click, never type. Watch every open window.
            seen_urls = {}
            seq = 3
            watch_end = time.time() + args.watch_minutes * 60
            while time.time() < watch_end:
                time.sleep(5)
                for p in list(ctx.pages):
                    try:
                        url = p.url
                    except Exception:
                        continue
                    key = f"page{id(p)}"
                    if seen_urls.get(key) != url:
                        seen_urls[key] = url
                        event("url_changed", url)
                        s = shot(p, out, f"{seq:02d}_transition")
                        if s:
                            result["screenshots"].append(s)
                            seq += 1
                        low = url.lower()
                        if any(m in low for m in SIGNUP_URL_MARKERS):
                            result["screenshots"].append(shot(p, out, "STOP_signup_screen"))
                            finish("stop_signup_screen", 3,
                                   f"signup/username URL detected: {url}; stopped, nothing created")
                    if "dailymotion.com" in url.lower():
                        body = body_text(p).lower()
                        if any(m in body for m in SIGNUP_BODY_MARKERS):
                            result["screenshots"].append(shot(p, out, "STOP_signup_screen"))
                            finish("stop_signup_screen", 3,
                                   "signup/username-creation text on screen; stopped, nothing created")
                        if looks_logged_in(p):
                            result["screenshots"].append(shot(p, out, "03_login_success"))
                            finish("login_success", 0,
                                   f"logged in; landing URL: {url}")
                    low_url = url.lower()
                    on_signin_page = "dailymotion.com" in low_url and "/signin" in low_url
                    # never flag the static login page's own copy as a wall
                    if ("accounts.google.com" in low_url
                            or ("dailymotion.com" in low_url and not on_signin_page)):
                        body = body_text(p).lower()
                        if any(m in body for m in VERIFICATION_MARKERS):
                            result["screenshots"].append(shot(p, out, "STOP_verification_wall"))
                            finish("stop_verification_wall", 5,
                                   "phone/code/captcha/identity wall on screen; stopped for the operator")

            result["screenshots"].append(shot(page, out, "watch_TIMEOUT"))
            finish("watch_timeout", 4,
                   f"no login completion within {args.watch_minutes:.0f} minutes; "
                   "browser closing, session state unchanged")

        except SystemExit:
            raise
        except Exception as e:
            try:
                result["screenshots"].append(shot(page, out, "ERROR"))
            except Exception:
                pass
            finish("error", 6, f"{type(e).__name__}: {e}")
        finally:
            try:
                ctx.close()
            except Exception:
                pass


if __name__ == "__main__":
    main()
