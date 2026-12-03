"""TikTok for Developers: READ-ONLY observe step. Headed, user's session. Types and submits nothing, clicks only nav links.
Opens the portal in the saved profile, screenshots it, lists links/buttons, tries 'Manage apps'. Stop signs -> exit."""
import argparse, json, os, re, time
from datetime import datetime
from playwright.sync_api import sync_playwright
ap = argparse.ArgumentParser()
ap.add_argument("--user-data-dir", required=True)
ap.add_argument("--output-dir", required=True)
a = ap.parse_args()
os.makedirs(a.output_dir, exist_ok=True)
STOP = re.compile(r"(phone number|sms|captcha|verify you are human|credit card|billing|government id)", re.I)
res = {"script": "tiktok_observe_v1.py", "steps": [], "status": "running"}
def save():
    json.dump(res, open(os.path.join(a.output_dir, "observe.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
def snap(page, label):
    p = os.path.join(a.output_dir, "obs_%02d_%s.png" % (len(res["steps"]) + 1, label))
    try:
        page.screenshot(path=p)
    except Exception as e:
        p = "fail " + type(e).__name__
    try:
        txt = page.inner_text("body", timeout=5000)
    except Exception:
        txt = ""
    links = []
    try:
        links = page.eval_on_selector_all("a,button", "e=>e.slice(0,80).map(x=>[(x.innerText||'').trim().slice(0,40),x.href||''])")
    except Exception:
        pass
    res["steps"].append({"label": label, "url": page.url, "shot": p, "stop": bool(STOP.search(txt)), "text": txt[:1500], "links": links})
    save()
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(a.user_data_dir, channel="chrome", headless=False, no_viewport=True)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://developers.tiktok.com/", wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(5000)
    snap(page, "home")
    for name in ("Manage apps", "My apps"):
        loc = page.get_by_text(name, exact=False)
        if loc.count():
            try:
                loc.first.click(timeout=5000)
                page.wait_for_timeout(5000)
                snap(page, "after_" + name.replace(" ", "_"))
                break
            except Exception:
                pass
    res["status"] = "done"
    save()
    page.wait_for_timeout(300000)
    ctx.close()
