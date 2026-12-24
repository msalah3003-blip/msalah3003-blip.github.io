#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_fallback.py — لوحة الصورة البديلة: صورة مصممة بتتحط لما مفيش صورة مرخّصة.

    python3 tools/make_fallback.py --site site

بتولّد img/fallback-panel-1200/800/400.webp بنفس هوية الموقع (خطوط الموقع نفسها)،
عشان الكروت وصور المشاركة والبيانات المنظّمة تشتغل من غير صورة من ناشر.
"""
import argparse
import json
import os
import subprocess
import tempfile

# Pillow is only needed when the panel actually has to be drawn. The Action runs
# on a bare python3, so importing it here would fail the whole build even when
# the panel files are already committed. Imported lazily inside main().

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

HTML = """<!doctype html><html dir="rtl" lang="ar"><head><meta charset="utf-8">
<style>
@font-face{{font-family:'PlexAr';src:url('file://{fonts}/plex-ar-700.woff2') format('woff2');font-weight:700}}
@font-face{{font-family:'PlexAr';src:url('file://{fonts}/plex-ar-400.woff2') format('woff2');font-weight:400}}
@font-face{{font-family:'Naskh';src:url('file://{fonts}/naskh-ar-400.woff2') format('woff2')}}
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1200px;height:800px;background:#faf7f0;color:#1c1c18;
  font-family:'PlexAr',sans-serif;display:flex;align-items:center;justify-content:center}}
.panel{{width:1200px;height:800px;position:relative;display:flex;flex-direction:column;
  align-items:center;justify-content:center;gap:26px;
  background:repeating-linear-gradient(135deg,#faf7f0 0 26px,#f4efe3 26px 52px)}}
.mark{{width:190px;height:190px;border-radius:50%;background:#8a1c1c;color:#faf7f0;
  font-family:'Naskh',serif;font-size:120px;display:flex;align-items:center;justify-content:center;
  line-height:1;padding-bottom:12px}}
h1{{font-size:44px;font-weight:700;letter-spacing:-.5px}}
p{{font-family:'PlexAr';font-weight:400;font-size:24px;color:#5a5a52;max-width:760px;text-align:center;line-height:1.7}}
.brand{{position:absolute;top:38px;right:52px;font-weight:700;font-size:26px;color:#8a1c1c}}
.rule{{position:absolute;bottom:0;left:0;right:0;height:10px;background:#8a1c1c}}
</style></head><body><div class="panel">
<div class="brand">على رأس كل دقيقة</div>
<div class="mark">ع</div>
<h1>لا توجد صورة متاحة بترخيص</h1>
<p>الخبر منشور بمصادره، والصور في الموقع من مصادر مرخّصة فقط. لما مفيش صورة نضيفة، بنسيب المكان للوحة دي بدل صورة مش من حقنا.</p>
<div class="rule"></div>
</div></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=os.path.join(ROOT, "site"))
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    site = os.path.abspath(args.site)
    imgdir = os.path.join(site, "img")
    os.makedirs(imgdir, exist_ok=True)
    target = os.path.join(imgdir, "fallback-panel-1200.webp")
    if os.path.exists(target) and not args.force:
        print("  · لوحة البديل موجودة")
        return 0

    chrome = None
    for c in ("google-chrome", "chromium", "chromium-browser"):
        from shutil import which
        chrome = which(c)
        if chrome:
            break
    if not chrome:
        print("  ! مفيش Chrome — مش هينفع أولّد اللوحة")
        return 1

    tmp = tempfile.mkdtemp()
    html_path = os.path.join(tmp, "panel.html")
    open(html_path, "w", encoding="utf-8").write(HTML.format(fonts=os.path.join(site, "fonts")))
    png = os.path.join(tmp, "panel.png")
    subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                    "--force-device-scale-factor=1", "--window-size=1200,800",
                    f"--screenshot={png}", f"file://{html_path}"],
                   capture_output=True, timeout=120)
    if not os.path.exists(png):
        print("  ! فشل رسم اللوحة")
        return 1
    try:
        from PIL import Image
    except ImportError:
        print("  ! مفيش Pillow — مش هينفع أولّد اللوحة")
        return 1
    im = Image.open(png).convert("RGB")
    for w in (1200, 800, 400):
        h = int(round(w * 2 / 3))
        im.resize((w, h), Image.LANCZOS).save(os.path.join(imgdir, f"fallback-panel-{w}.webp"),
                                             "WEBP", quality=84, method=5)
    credits_path = os.path.join(imgdir, "credits.json")
    credits = json.load(open(credits_path, encoding="utf-8")) if os.path.exists(credits_path) else {}
    credits["_fallback"] = {"license": "لوحة بديلة من تصميم الموقع", "page": "",
                            "artist": "على رأس كل دقيقة", "credit": "لوحة بديلة من تصميم الموقع",
                            "widths": [1200, 800, 400],
                            "files": {str(w): f"fallback-panel-{w}.webp" for w in (1200, 800, 400)}}
    json.dump(credits, open(credits_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("  ✓ اتولّدت لوحة البديل: img/fallback-panel-1200.webp")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
