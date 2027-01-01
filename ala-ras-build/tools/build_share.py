#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Adds working sharing to every article of the على رأس كل دقيقة build, and generates
a share card per article (1200x630 link card + 1080x1920 WhatsApp story card).

Re-runnable: point --site at any build of the site (the first pass, the design pass,
or a later one) and it injects the same share system, using that build's own CSS
tokens, fonts and article markup.

  python3 build_share.py --site /downloads/src/ala-ras --site-url https://example.org/

Writes into the site:
  share.css, share.js, share/*.jpg, share-cards.html
and edits every article page: head meta, share block, phone dock + sheet.
"""
import argparse, html, json, os, re, shutil, subprocess, sys, tempfile
from urllib.parse import quote

from bs4 import BeautifulSoup
from PIL import Image

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
SITE_NAME = "على رأس كل دقيقة"

WA_ICON = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12.04 2C6.6 2 2.2 6.4 2.2 11.84c0 1.94.54 3.75 1.48 5.3L2 22l4.98-1.63a9.8 9.8 0 0 0 5.06 1.4c5.44 0 9.84-4.4 9.84-9.84S17.48 2 12.04 2Zm5.7 13.9c-.24.68-1.4 1.3-1.94 1.35-.54.06-1.05.24-3.53-.9-2.98-1.37-4.83-4.5-4.98-4.7-.15-.2-1.18-1.6-1.18-3.05 0-1.45.76-2.16 1.03-2.45.27-.3.58-.37.78-.37.2 0 .4 0 .57.01.18.01.43-.07.67.51.24.6.83 2.05.9 2.2.07.15.12.32.02.52-.1.2-.15.32-.3.5-.15.17-.31.38-.44.51-.15.15-.3.31-.13.6.17.3.76 1.25 1.63 2.03 1.12 1 2.06 1.31 2.36 1.46.3.15.47.13.65-.08.17-.2.74-.86.94-1.16.2-.3.4-.25.67-.15.27.1 1.72.81 2.02.96.3.15.5.22.57.35.07.12.07.72-.17 1.4Z"/></svg>')
TG_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21.9 4.3 18.8 19c-.2 1-.8 1.3-1.7.8l-4.6-3.4-2.2 2.1c-.2.2-.4.4-.9.4l.3-4.6 8.4-7.6c.4-.3-.1-.5-.6-.2L7.2 12.4l-4.4-1.4c-1-.3-1-.9.2-1.4l17.2-6.6c.8-.3 1.5.2 1.7 1.3Z"/></svg>'
FB_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 9h3V6h-3c-2.2 0-4 1.8-4 4v2H8v3h2v7h3v-7h3l1-3h-4v-2c0-.6.4-1 1-1Z"/></svg>'
X_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M17.5 3h3l-6.6 7.6L21.8 21h-5.9l-4.3-5.6L6.5 21H3.4l7-8.1L2.6 3h6l3.9 5.2L17.5 3Zm-1 16h1.7L7.6 4.7H5.8L16.5 19Z"/></svg>'
COPY_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 3h9a2 2 0 0 1 2 2v9h-2V5H9V3Zm-3 4h9a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2Zm0 2v10h9V9H6Z"/></svg>'
SHARE_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M18 16a3 3 0 0 0-2.2 1l-6.6-3.8a3.1 3.1 0 0 0 0-2.4L15.8 7A3 3 0 1 0 15 5.2l-6.6 3.8a3 3 0 1 0 0 6l6.6 3.8A3 3 0 1 0 18 16Z"/></svg>'
CARD_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4h16a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1h-6l-2 3-2-3H4a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1Zm2 4v2h12V8H6Zm0 4v2h8v-2H6Z"/></svg>'


def esc(s):
    return html.escape(s or "", quote=True)


def wa_link(text, url):
    return "https://wa.me/?text=" + quote(f"{text}\n{url}", safe="")


def tg_link(text, url):
    return "https://t.me/share/url?url=" + quote(url, safe="") + "&text=" + quote(text, safe="")


def fb_link(url):
    return "https://www.facebook.com/sharer/sharer.php?u=" + quote(url, safe="")


def x_link(text, url):
    return "https://x.com/intent/post?text=" + quote(text, safe="") + "&url=" + quote(url, safe="")


# --------------------------------------------------------------- card render

CARD_CSS = """
@font-face{font-family:'PlexAr';src:url('FONTS/plex-ar-400.woff2') format('woff2');font-weight:400}
@font-face{font-family:'PlexAr';src:url('FONTS/plex-ar-600.woff2') format('woff2');font-weight:600}
@font-face{font-family:'PlexAr';src:url('FONTS/plex-ar-700.woff2') format('woff2');font-weight:700}
@font-face{font-family:'NaskhAr';src:url('FONTS/naskh-ar-400.woff2') format('woff2');font-weight:400}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:#faf7f0;color:#15191f;font-family:'PlexAr',system-ui,sans-serif;
  -webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
.card{position:relative;background:#faf7f0;overflow:hidden}
.accent{position:absolute;top:0;inset-inline:0;background:#8c1d18}
.brandrow{display:flex;align-items:center;gap:14px}
.mark{display:grid;place-items:center;border:2.5px solid #15191f;color:#15191f;font-weight:700;line-height:1}
.brandname{font-weight:700;letter-spacing:0}
.meta{margin-inline-start:auto;text-align:left;color:#5f5a4e;line-height:1.45}
.kicker{color:#8c1d18;font-weight:700;letter-spacing:.4px}
.hl{font-weight:700;line-height:1.24;color:#15191f;text-wrap:balance}
.dek{font-family:'NaskhAr',serif;color:#3a3a35;line-height:1.6}
.photo{object-fit:cover;background:#e8e2d4}
.foot{display:flex;align-items:center;gap:10px;color:#5f5a4e;border-top:1px solid #ded4bf}
.foot .dot{width:7px;height:7px;border-radius:50%;background:#8c1d18;flex:0 0 7px}
.foot .u{letter-spacing:.3px}
.foot .src{margin-inline-start:auto;text-align:left;max-width:52%;overflow:hidden;
  text-overflow:ellipsis;white-space:nowrap}
"""


def card_html(a, size, fonts_dir, img_src):
    """a: dict with title, kicker, date, credit, dek. size: 'wide' | 'story'."""
    hl = a["title"]
    n = len(hl)
    dek = (a.get("dek") or "").strip()
    if size == "wide":
        dek_block = (f'<div class="dek" style="font-size:24px;margin-top:16px;max-height:120px;overflow:hidden">'
                     f'{esc(dek[:180])}</div>') if dek else ""
        fs = 62 if n <= 46 else 54 if n <= 66 else 46 if n <= 88 else 40 if n <= 110 else 35
        html_ = f"""
<div class="card" style="width:1200px;height:630px;padding:38px 44px 26px">
  <div class="accent" style="height:7px"></div>
  <div class="brandrow" style="margin:14px 0 22px">
    <div class="mark" style="width:52px;height:52px;font-size:26px">ع</div>
    <div class="brandname" style="font-size:27px">{esc(SITE_NAME)}</div>
    <div class="meta" style="font-size:15px">
      <div class="kicker">{esc(a['kicker'])}</div>
      <div>{esc(a['date'])}</div>
    </div>
  </div>
  <div style="display:flex;gap:34px;height:392px">
    <div style="flex:1 1 auto;display:flex;flex-direction:column">
      <div class="hl" style="font-size:{fs}px">{esc(hl)}</div>
      {dek_block}
      <div style="margin-top:auto">
        <div class="foot" style="padding-top:12px;font-size:14px">
          <span class="dot"></span>
          <span class="u">ala-ras-kol-daqiqa</span>
          <span class="src">{esc(a['credit'])}</span>
        </div>
      </div>
    </div>
    <img class="photo" src="{esc(img_src)}" style="width:400px;height:392px;flex:0 0 400px;border:1px solid #ded4bf">
  </div>
</div>"""
    else:
        dek_block = (f'<div class="dek" style="font-size:31px;margin-top:26px;max-height:200px;overflow:hidden">'
                     f'{esc(dek[:230])}</div>') if dek else ""
        fs = 66 if n <= 60 else 56 if n <= 88 else 48 if n <= 115 else 42
        html_ = f"""
<div class="card" style="width:1080px;height:1920px">
  <div class="accent" style="height:10px"></div>
  <img class="photo" src="{esc(img_src)}" style="width:1080px;height:1010px;display:block">
  <div style="padding:44px 52px 0">
    <div class="brandrow" style="margin:0 0 26px">
      <div class="mark" style="width:62px;height:62px;font-size:31px">ع</div>
      <div class="brandname" style="font-size:33px">{esc(SITE_NAME)}</div>
      <div class="meta" style="font-size:17px">
        <div class="kicker">{esc(a['kicker'])}</div>
        <div>{esc(a['date'])}</div>
      </div>
    </div>
    <div class="hl" style="font-size:{fs}px">{esc(hl)}</div>
    {dek_block}
  </div>
  <div style="position:absolute;inset-inline:52px;bottom:52px">
    <div class="foot" style="padding-top:18px;font-size:19px">
      <span class="dot" style="width:9px;height:9px;flex:0 0 9px"></span>
      <span class="u">ala-ras-kol-daqiqa</span>
      <span class="src">{esc(a['credit'])}</span>
    </div>
  </div>
</div>"""
    css = CARD_CSS.replace("FONTS", "file://" + fonts_dir)
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<style>{css}</style></head><body>{html_}</body></html>"""


def render(html_path, out_png, w, h):
    cmd = ["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu",
           "--hide-scrollbars", "--allow-file-access-from-files",
           "--force-device-scale-factor=1", f"--window-size={w},{h}",
           f"--screenshot={out_png}", "--virtual-time-budget=4000",
           "file://" + html_path]
    subprocess.run(cmd, check=True, capture_output=True, timeout=90)


def to_jpg(png, jpg, quality=88):
    im = Image.open(png).convert("RGB")
    im.save(jpg, "JPEG", quality=quality, optimize=True, progressive=True)
    return os.path.getsize(jpg)


# --------------------------------------------------------------- injection

def share_block(a, base, card_rel, story_rel):
    url = a["url"]
    cp, sp = "../" + card_rel, "../" + story_rel
    text = a["title"]
    return f"""
<section class="shares" data-share data-url="{esc(url)}" data-title="{esc(a['title'])}"
  data-text="{esc(a['title'])}" data-img="{esc(a['img_abs'])}"
  data-card="{esc(base + card_rel)}" data-card-story="{esc(base + story_rel)}">
  <div class="sh-head">
    <h2>شارك الصفحة</h2>
    <span class="sh-note">{esc(a['date'])}</span>
  </div>
  <div class="sh-grid">
    <a class="sh-btn wa" href="{esc(wa_link(text, url))}" target="_blank" rel="noopener">{WA_ICON}<span>واتساب</span></a>
    <a class="sh-btn" href="{esc(tg_link(text, url))}" target="_blank" rel="noopener">{TG_ICON}<span>تلجرام</span></a>
    <a class="sh-btn" href="{esc(fb_link(url))}" target="_blank" rel="noopener">{FB_ICON}<span>فيسبوك</span></a>
    <a class="sh-btn" href="{esc(x_link(text, url))}" target="_blank" rel="noopener">{X_ICON}<span>X</span></a>
    <button class="sh-btn" type="button" data-sh="native">{SHARE_ICON}<span>مشاركة…</span></button>
    <button class="sh-btn ghost" type="button" data-sh="copy">{COPY_ICON}<span>نسخ اللينك</span></button>
  </div>
  <div class="sh-card">
    <a class="sh-thumb" href="{esc(cp)}" download><img src="{esc(cp)}" alt="كارت مشاركة الصفحة" width="176" height="92" loading="lazy"></a>
    <div class="sh-card-t">
      <b>كارت المشاركة جاهز</b>
      <p>صورة فيها العنوان والصورة والعلامة، جاهزة للواتساب.</p>
      <div class="sh-minis">
        <a class="sh-mini" href="{esc(cp)}" download>نزّل الكارت</a>
        <a class="sh-mini" href="{esc(sp)}" download>مقاس ستوري</a>
        <button class="sh-mini" type="button" data-sh="card">ابعت الصورة</button>
      </div>
    </div>
  </div>
</section>"""


def dock_and_sheet(a, base, card_rel):
    url = a["url"]
    cp = "../" + card_rel
    text = a["title"]
    return f"""
<div class="sh-dock" role="group" aria-label="مشاركة الصفحة">
  <a class="sh-btn wa" href="{esc(wa_link(text, url))}" target="_blank" rel="noopener">{WA_ICON}<span>واتساب</span></a>
  <button class="sh-btn" type="button" data-sh="sheet">{SHARE_ICON}<span>مشاركة</span></button>
</div>
<div class="sh-sheet-wrap">
  <div class="sh-sheet-bg" data-sh-close></div>
  <div class="sh-sheet" role="dialog" aria-modal="true" aria-label="مشاركة الصفحة">
    <div class="sh-grab"></div>
    <div class="sh-preview">
      <img src="{esc(cp)}" alt="">
      <p>{esc(a['title'][:90])}</p>
    </div>
    <h3>ابعت الصفحة</h3>
    <div class="sh-opts">
      <a class="sh-btn wa" href="{esc(wa_link(text, url))}" target="_blank" rel="noopener" data-sh="close">{WA_ICON}<span>واتساب</span></a>
      <a class="sh-btn" href="{esc(tg_link(text, url))}" target="_blank" rel="noopener" data-sh="close">{TG_ICON}<span>تلجرام</span></a>
      <a class="sh-btn" href="{esc(fb_link(url))}" target="_blank" rel="noopener" data-sh="close">{FB_ICON}<span>فيسبوك</span></a>
      <a class="sh-btn" href="{esc(x_link(text, url))}" target="_blank" rel="noopener" data-sh="close">{X_ICON}<span>X</span></a>
      <button class="sh-btn" type="button" data-sh="native">{SHARE_ICON}<span>مشاركة الجهاز</span></button>
      <button class="sh-btn" type="button" data-sh="copy">{COPY_ICON}<span>نسخ اللينك</span></button>
      <button class="sh-btn" type="button" data-sh="card">{CARD_ICON}<span>ابعت الكارت</span></button>
    </div>
    <button class="sh-close" type="button" data-sh="close">إغلاق</button>
  </div>
</div>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--site-url", default="https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/")
    ap.add_argument("--render", default="yes")
    ap.add_argument("--force-render", action="store_true",
                    help="أعد رسم الكروت حتى لو موجودة (الافتراضي: الكارت الموجود بيتساب)")
    a = ap.parse_args()
    site = os.path.abspath(a.site)
    base = a.site_url if a.site_url.endswith("/") else a.site_url + "/"
    fonts = os.path.join(site, "fonts")
    os.makedirs(os.path.join(site, "share"), exist_ok=True)
    shutil.copy(os.path.join(ASSETS, "share.css"), os.path.join(site, "share.css"))
    shutil.copy(os.path.join(ASSETS, "share.js"), os.path.join(site, "share.js"))

    arts = []
    for name in sorted(os.listdir(site)):
        p = os.path.join(site, name, "index.html")
        if not os.path.isdir(os.path.join(site, name)) or not os.path.exists(p):
            continue
        s = BeautifulSoup(open(p, encoding="utf-8").read(), "html.parser")
        if not s.select_one("article.post"):
            continue
        h1 = s.select_one("article.post h1")
        if not h1:
            continue
        kick = s.select_one("article.post .kicker")
        dek = s.select_one("article.post .dek")
        meta = s.select_one(".postmeta .mi")
        hero = s.select_one("figure.hero img")
        cap = s.select_one("figure.hero figcaption")
        credit = ""
        out = s.select_one(".sources .out")
        if out:
            credit = "صورة: " + " ".join(out.get_text(" ").split())
        elif cap:
            parts = [x.strip() for x in " ".join(cap.get_text(" ").split()).split("·")[0].split("—")]
            credit = "صورة: " + parts[-1].replace("صورة الناشر", "").strip()
        img_rel = ""
        if hero and hero.get("src"):
            img_rel = hero["src"].replace("../", "")
            img_rel = re.sub(r"-800\.webp$", "-1200.webp", img_rel)
        arts.append(dict(
            slug=name, path=p,
            title=" ".join(h1.get_text(" ").split()),
            kicker=" ".join(kick.get_text(" ").split()) if kick else "",
            dek=" ".join(dek.get_text(" ").split()) if dek else "",
            date=" ".join(meta.get_text(" ").split()).split("·")[0].strip() if meta else "",
            credit=credit, img_rel=img_rel,
            url=base + name + "/",
            img_abs=base + img_rel if img_rel else "",
        ))
    print(f"[share] {len(arts)} articles")

    tmp = tempfile.mkdtemp()
    for art in arts:
        art["card_rel"] = f"share/{art['slug']}-card.jpg"
        art["story_rel"] = f"share/{art['slug']}-story.jpg"

    made = 0
    if a.render == "yes":
        from concurrent.futures import ThreadPoolExecutor
        jobs = []
        for art in arts:
            img_src = "file://" + os.path.join(site, art["img_rel"])
            for size, w, h, rel in (("wide", 1200, 630, art["card_rel"]),
                                    ("story", 1080, 1920, art["story_rel"])):
                jobs.append((art, size, w, h, rel, img_src))

        def one(job):
            art, size, w, h, rel, img_src = job
            dest = os.path.join(site, rel)
            if os.path.exists(dest) and not a.force_render:
                return os.path.getsize(dest) // 1024
            hp = os.path.join(tmp, f"{art['slug']}-{size}.html")
            open(hp, "w", encoding="utf-8").write(card_html(art, size, fonts, img_src))
            png = os.path.join(tmp, f"{art['slug']}-{size}.png")
            render(hp, png, w, h)
            return to_jpg(png, os.path.join(site, rel)) // 1024

        with ThreadPoolExecutor(max_workers=4) as ex:
            for kb in ex.map(one, jobs):
                made += 1
        print(f"[share] rendered {made} card images")

    for art in arts:
        card_rel, story_rel = art["card_rel"], art["story_rel"]
        raw = open(art["path"], encoding="utf-8").read()
        s = BeautifulSoup(raw, "html.parser")
        head = s.head
        for old in head.find_all("meta", attrs={"property": "og:image"}):
            old.decompose()
        for old in head.find_all("meta", attrs={"name": "twitter:image"}):
            old.decompose()
        for old in head.find_all("meta", attrs={"property": "og:url"}):
            old.decompose()
        card_abs = base + card_rel
        for prop, val in (("og:image", card_abs), ("og:image:width", "1200"),
                          ("og:image:height", "630"),
                          ("og:image:alt", art["title"][:110]),
                          ("og:url", art["url"])):
            m = s.new_tag("meta"); m["property"] = prop; m["content"] = val; head.append(m)
        m = s.new_tag("meta"); m["name"] = "twitter:image"; m["content"] = card_abs; head.append(m)
        if not head.find("link", href=re.compile(r"(\.\./)?share\.css$")):
            l = s.new_tag("link", rel="stylesheet", href="../share.css"); head.append(l)
        for old in s.select(".postmeta .share"):
            old.decompose()
        for old in s.select("section.shares, .sh-dock, .sh-sheet-wrap"):
            old.decompose()
        for old in s.find_all("script", src=re.compile(r"(\.\./)?share\.js$")):
            old.decompose()
        anchor = (s.select_one("article.post .pubbox") or s.select_one("article.post .sources")
                  or s.select_one("article.post"))
        anchor.insert_after(BeautifulSoup(share_block(art, base, card_rel, story_rel), "html.parser"))
        body = s.body
        body.append(BeautifulSoup(dock_and_sheet(art, base, card_rel), "html.parser"))
        body.append(s.new_tag("script", src="../share.js", defer="defer"))
        open(art["path"], "w", encoding="utf-8").write(str(s))

    # ---- card gallery, built on the home page shell so nav/footer stay identical
    home = os.path.join(site, "index.html")
    s = BeautifulSoup(open(home, encoding="utf-8").read(), "html.parser")
    main_el = s.select_one("main")
    if main_el is not None:
        figs = "".join(
            f'<figure><a href="{x["card_rel"]}" download><img src="{x["card_rel"]}" alt="{esc(x["title"])}" loading="lazy"></a>'
            f'<figcaption><a href="{x["slug"]}/index.html">{esc(x["title"][:95])}</a> · '
            f'<a href="{x["story_rel"]}" download>ستوري</a></figcaption></figure>'
            for x in arts)
        inner = ('<h1 style="font-size:26px;margin:18px 0 6px">كروت المشاركة</h1>'
                 '<p style="font-family:var(--serif);font-size:16px;color:var(--muted);margin:0 0 14px">'
                 'كل صفحة ليها كارتها: العنوان والصورة والعلامة، 1200×630 للّينك و1080×1920 للستوري. '
                 'اضغط على أي صورة تنزّلها.</p>'
                 f'<div class="gallery">{figs}</div>')
        main_el.clear()
        main_el.append(BeautifulSoup(inner, "html.parser"))
        s.title.string = "كروت المشاركة · " + SITE_NAME
        # 2027-01-01 (main): الصفحة دي بتتنسخ من الرئيسية، فبتورث وسمها index,follow,max-image-preview.
        # هي صفحة أدوات مش محتوى، والفهرسة بتحسبها صفحة رقيقة. الوسم بيتكتب هنا في المولّد نفسه
        # بدل ما يعتمد على thin_noindex.py في البناء — سكربت ممكن يتغيّر أو ما يشتغلش.
        _rb = s.find("meta", attrs={"name": "robots"})
        if _rb is None:
            _rb = s.new_tag("meta")
            _rb["name"] = "robots"
            (s.head or s).append(_rb)
        _rb["content"] = "noindex,follow"
        open(os.path.join(site, "share-cards.html"), "w", encoding="utf-8").write(str(s))
        print("[share] wrote share-cards.html")

    json.dump(arts, open(os.path.join(site, "share", "index.json"), "w"), ensure_ascii=False, indent=1)
    print(f"[share] done: {len(arts)} pages, {made} cards")
    return 0


if __name__ == "__main__":
    sys.exit(main())
