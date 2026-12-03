"""TikTok for Developers: signup stage (playbook step 1). Headed, runs in the user's desktop session.
Never reads, stores or types a password. The user types the password and presses the submit button himself.
Hard stops (screenshot, result.json, exit) on phone/SMS, captcha, ID, payment signs.
A one-time email verification code is read from <output-dir>\\code.txt if it appears (written by the operator).
Create <output-dir>\\stop.txt to abort."""
import argparse, json, os, re, sys, time
from datetime import datetime
from playwright.sync_api import sync_playwright

STRONG_STOP = re.compile(r"(enter (your )?phone number|send (a )?(sms|text)|sms code|verification code (was )?sent to (your )?phone|captcha|drag the slider|verify you are human|puzzle|credit card|card number|billing|government id|upload (your )?id|identity verification)", re.I)

ap = argparse.ArgumentParser()
ap.add_argument("--user-data-dir", required=True)
ap.add_argument("--output-dir", required=True)
ap.add_argument("--email", required=True)
ap.add_argument("--password-wait-seconds", type=int, default=600)
ap.add_argument("--code-wait-seconds", type=int, default=900)
a = ap.parse_args()
os.makedirs(a.output_dir, exist_ok=True)
res = {"script": "tiktok_signup_v1.py", "started": datetime.now().isoformat(timespec="seconds"),
       "status": "running", "steps": [], "stop_reason": None, "final_url": None, "final_title": None}
n = [0]

def save():
    with open(os.path.join(a.output_dir, "result.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)

def shot(page, label):
    n[0] += 1
    p = os.path.join(a.output_dir, "%02d_%s.png" % (n[0], label))
    try:
        page.screenshot(path=p)
    except Exception as e:
        p = "screenshot_failed: %s" % type(e).__name__
    res["steps"].append({"step": label, "url": page.url, "screenshot": p, "at": datetime.now().isoformat(timespec="seconds")})
    save()

def body(page):
    try:
        return page.inner_text("body", timeout=5000)
    except Exception:
        return ""

def check_stop(page, label):
    m = STRONG_STOP.search(body(page))
    if m:
        shot(page, "STOP_" + label)
        res["status"] = "stopped"
        res["stop_reason"] = "stop sign on page (matched: %s)" % m.group(0)[:40]
        save()
        return True
    return False

def aborted():
    return os.path.exists(os.path.join(a.output_dir, "stop.txt"))

def finish(ctx, status=None):
    if status:
        res["status"] = status
    res["finished"] = datetime.now().isoformat(timespec="seconds")
    save()
    try:
        ctx.close()
    except Exception:
        pass
    sys.exit(0)

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(a.user_data_dir, channel="chrome", headless=False, no_viewport=True)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://developers.tiktok.com/", wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(4000)
    shot(page, "landing")
    if check_stop(page, "landing"):
        finish(ctx)
    # already signed in? look for a Manage apps / profile hint
    txt = body(page)
    res["landing_signed_in_hint"] = bool(re.search(r"manage apps|my apps", txt, re.I)) and not re.search(r"\bsign up\b|\blog in\b", txt, re.I)
    save()
    if res["landing_signed_in_hint"]:
        shot(page, "already_signed_in")
        finish(ctx, "already_signed_in")
    # open sign up / log in
    clicked = False
    for pat in (r"^\s*sign up\s*$", r"^\s*log in\s*$", r"^\s*get started\s*$"):
        loc = page.get_by_role("link", name=re.compile(pat, re.I)).or_(page.get_by_role("button", name=re.compile(pat, re.I)))
        if loc.count():
            loc.first.click()
            clicked = True
            break
    page.wait_for_timeout(4000)
    shot(page, "after_signup_click")
    if not clicked:
        finish(ctx, "no_signup_control_found")
    if check_stop(page, "signup_page"):
        finish(ctx)
    # choose email option if offered
    for pat in (r"use (phone|email)[^a-z]*(/|or)?[^a-z]*(email|username)", r"sign up with email", r"log in with email", r"^\s*email\s*$"):
        loc = page.get_by_text(re.compile(pat, re.I))
        if loc.count():
            try:
                loc.first.click(timeout=5000)
                page.wait_for_timeout(2500)
            except Exception:
                pass
            break
    shot(page, "email_option")
    if check_stop(page, "email_option"):
        finish(ctx)
    # fill the email only
    filled = False
    for sel in ('input[type="email"]', 'input[name*="email" i]', 'input[placeholder*="email" i]'):
        loc = page.locator(sel)
        if loc.count():
            loc.first.fill(a.email)
            filled = True
            break
    res["email_filled"] = filled
    shot(page, "email_filled")
    if not filled:
        finish(ctx, "email_field_not_found")
    # PAUSE: the user types the password himself and presses the portal's own submit button.
    res["status"] = "waiting_for_user_password"
    res["note"] = "User types the password and submits in the visible window. Script does not touch it."
    save()
    deadline = time.time() + a.password_wait_seconds
    code_box = None
    while time.time() < deadline:
        if aborted():
            finish(ctx, "aborted")
        if check_stop(page, "wait_password"):
            finish(ctx)
        loc = page.locator('input[autocomplete="one-time-code"], input[name*="code" i], input[placeholder*="code" i]')
        if loc.count():
            code_box = loc.first
            break
        time.sleep(3)
    shot(page, "after_password_wait")
    if code_box is None:
        finish(ctx, "no_code_prompt_seen_before_timeout")
    res["status"] = "waiting_for_email_code"
    save()
    code_path = os.path.join(a.output_dir, "code.txt")
    deadline = time.time() + a.code_wait_seconds
    while time.time() < deadline:
        if aborted():
            finish(ctx, "aborted")
        if os.path.exists(code_path):
            code = open(code_path, encoding="utf-8").read().strip()
            if re.fullmatch(r"[0-9]{4,8}", code):
                code_box.fill(code)
                try:
                    os.remove(code_path)
                except Exception:
                    pass
                for pat in (r"^\s*(sign up|next|continue|verify|submit|confirm)\s*$",):
                    b = page.get_by_role("button", name=re.compile(pat, re.I))
                    if b.count():
                        b.first.click()
                        break
                break
        time.sleep(3)
    page.wait_for_timeout(6000)
    shot(page, "after_code")
    if check_stop(page, "after_code"):
        finish(ctx)
    # organization step if asked: only report, do not create (needs a decision on exact fields)
    res["final_url"] = page.url
    res["final_title"] = page.title()
    res["page_text_head"] = re.sub(r"\s+", " ", body(page))[:600]
    finish(ctx, "signup_stage_done")
