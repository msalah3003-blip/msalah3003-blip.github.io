#!/usr/bin/env python3
"""يبني صفحة فهرس سلسلة من empire-app/data/series.json.

الاستخدام:
    python3 empire-app/tools/series_page.py voynich --site-dir /tmp/repos/mystery-puzzles
    python3 empire-app/tools/series_page.py voynich --site-dir /tmp/repos/mystery-puzzles --check-only

بيقرا ستايل وهيدر وفوتر الموقع من <repo>/<site>/index.html عشان الصفحة تطلع بنفس شكل الموقع،
وبيكتب <repo>/<site>/series/<id>/index.html.
بيرفض يكتب لو أي لينك مقال أو فيديو مش فاتح (200)، أو لو الأجزاء مش مرقّمة 1..N من غير فجوة.
"""
import argparse, json, re, sys, urllib.request, urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
REG = HERE.parent / "data" / "series.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"

EXTRA_CSS = """<style>
.series-head{padding:34px 0 4px}
.series-head h1{font-size:clamp(24px,4vw,38px);line-height:1.3;margin:0 0 10px}
.series-head p{color:var(--muted);font-size:clamp(15px,1.7vw,18px);margin:0}
ol.parts{list-style:none;padding:0;margin:18px 0 0;display:grid;gap:16px}
li.part{display:flex;gap:16px;background:var(--card);border:1px solid var(--line);border-radius:var(--radius);padding:18px 20px}
.pnum{flex:0 0 44px;height:44px;border-radius:50%;background:var(--accent);color:#1B0F2B;font-weight:800;font-size:20px;display:flex;align-items:center;justify-content:center}
.pbody h3{margin:0 0 6px;font-size:clamp(17px,2.1vw,20px)}
.pbody p{margin:0 0 10px;color:#EDEAE6}
.plinks{display:flex;gap:10px;flex-wrap:wrap;margin:0}
@media(max-width:520px){li.part{gap:12px;padding:16px}.pnum{flex-basis:36px;height:36px;font-size:17px}}
</style>"""


def load(series_id):
    reg = json.loads(REG.read_text(encoding="utf-8"))
    for s in reg["series"]:
        if s["id"] == series_id:
            return s
    sys.exit(f"مفيش سلسلة بالمعرف ده في {REG}: {series_id}")


def check_parts(series):
    ns = sorted(p["n"] for p in series["parts"])
    if ns != list(range(1, len(ns) + 1)):
        sys.exit(f"ترقيم الأجزاء مش متصل: {ns}")
    fmts = {p.get("format") for p in series["parts"] if p.get("format")}
    if len(fmts) > 1:
        sys.exit(f"الأجزاء مش بنفس الشكل ({sorted(fmts)}) — السلسلة لازم تكون يا كلها شورتس يا كلها طويلة")
    bad = []
    for p in series["parts"]:
        for key in ("article_url", "video_url"):
            url = p.get(key) or ""
            if not url:
                bad.append((p["n"], key, "فاضي"))
                continue
            try:
                if "youtube.com/watch" in url:
                    probe = ("https://www.youtube.com/oembed?format=json&url="
                             + urllib.parse.quote(url, safe=""))
                else:
                    probe = url
                req = urllib.request.Request(probe, headers={"User-Agent": UA}, method="GET")
                with urllib.request.urlopen(req, timeout=20) as r:
                    if r.status != 200:
                        bad.append((p["n"], key, f"HTTP {r.status}"))
            except Exception as e:
                bad.append((p["n"], key, str(e)[:80]))
    return bad


def meta_desc(series, limit=160):
    if series.get("meta"):
        return series["meta"]
    txt = series["intro"]
    if len(txt) <= limit:
        return txt
    cut = txt[:limit].rsplit(" ", 1)[0]
    return cut + "…"


def render(series, site_index_html):
    style = re.search(r"<style>.*?</style>", site_index_html, re.S).group(0)
    header = re.search(r'<header class="top">.*?</header>', site_index_html, re.S).group(0)
    footer = re.search(r"<footer>.*?</footer>", site_index_html, re.S).group(0)
    langnav = re.search(r'<nav class="ow-lang".*?</nav>', site_index_html, re.S)
    langnav = langnav.group(0) if langnav else ""
    items = []
    for p in series["parts"]:
        items.append(
            f"""  <li class="part">
    <div class="pnum">{p['n']}</div>
    <div class="pbody">
      <h3>الجزء {p['n']}: {p['title']}</h3>
      <p>{p['desc']}</p>
      <p class="plinks"><a class="btn ghost" href="{p['article_url']}">المقال</a><a class="btn primary" href="{p['video_url']}" target="_blank" rel="noopener">الفيديو على يوتيوب</a></p>
    </div>
  </li>"""
        )
    playlist_block = ""
    if series.get("playlist_url"):
        playlist_block = ('<p class="plinks" style="margin-top:18px">'
                          f'<a class="btn ghost" href="{series["playlist_url"]}" target="_blank" rel="noopener">'
                          'البلاي ليست كاملة على يوتيوب</a></p>')
    return f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{series['title']} · غموض وألغاز · عالم واحد</title>
<meta name="description" content="{meta_desc(series)}">
<meta property="og:title" content="{series['title']}">
<meta property="og:description" content="{meta_desc(series)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{series['index_url']}">
<meta name="theme-color" content="#1B0F2B">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;800&amp;family=Inter:wght@400;600;800&amp;display=swap" rel="stylesheet">
<meta property="og:image" content="https://msalah3003-blip.github.io/mystery-puzzles/assets/brand/header-dark-1500.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/mystery-puzzles/assets/brand/favicon.svg" type="image/svg+xml">
<link rel="canonical" href="{series['index_url']}">
{style}
{EXTRA_CSS}
</head>
<body>
{langnav}
{header}
<main class="wrap">
<section class="series-head">
  <h1>{series['title']}</h1>
  <p>{series['intro']}</p>
</section>
<section>
  <h2>الأجزاء</h2>
  <ol class="parts">
{chr(10).join(items)}
  </ol>
  {playlist_block}
</section>
</main>
{footer}
<script src="https://msalah3003-blip.github.io/i18n.js" defer></script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("series_id")
    ap.add_argument("--site-dir", required=True, help="مجلد الموقع نفسه بعد الـ clone (اللي فيه index.html)")
    ap.add_argument("--check-only", action="store_true", help="افحص اللينكات من غير كتابة")
    a = ap.parse_args()
    series = load(a.series_id)
    bad = check_parts(series)
    if bad:
        for n, key, why in bad:
            print(f"لينك مش فاتح: الجزء {n} {key}: {why}")
        sys.exit("وقفت: فيه لينكات مش فاتحة، متكتبش صفحة بلينكات ميتة")
    print(f"كل اللينكات فاتحة ({len(series['parts'])} جزء × 2)")
    if a.check_only:
        return
    site_dir = Path(a.site_dir)
    src = (site_dir / "index.html").read_text(encoding="utf-8")
    out = site_dir / "series" / series["id"] / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(series, src), encoding="utf-8")
    print(f"كتبت {out} ({out.stat().st_size} بايت)")


if __name__ == "__main__":
    main()
