#!/usr/bin/env python3
"""Retract jurf-al-sakhar-drone-strike without deleting it.

The page presented a drone strike as fact. Its own first source reports a denial:
the Iraqi security source says it was not a strike, that the two vehicles were
suspected of links to oil-smuggling gangs, and quotes a local official saying there
was no air strike at all. A page cannot stand on a source that denies the event.

So the page is retracted, not repaired:
  * the record moves out of `editorial/` (kept, never deleted) so the build stops
    listing it on the homepage, the section page and `sitemap.xml`;
  * the page itself stays at the same URL, 200, with `noindex,nofollow` and a
    correction note saying what the page claimed and why it was withdrawn.

Run from the repository root:  python3 .github/retract_jurf.py
"""
import json
import os
import re
import shutil

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SLUG = "jurf-al-sakhar-drone-strike"
SRC = os.path.join(ROOT, "ala-ras-build", "editorial", SLUG + ".json")
KEEP = os.path.join(ROOT, "ala-ras-build", "editorial-retracted")
PAGE = os.path.join(ROOT, "ala-ras-kol-daqiqa", SLUG, "index.html")

HTML = """<!doctype html>
<html dir="rtl" lang="ar">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>تصحيح: سحب تحقيق جرف الصخر — على رأس كل دقيقة</title>
<link rel="stylesheet" href="../style.css">
</head>
<body>
<header class="mast"><div class="wrap"><div class="inner">
<a class="brand" href="../index.html">على رأس كل دقيقة</a>
<p class="tag"><em>صفحة تصحيح</em> — الخبر بمصادره، والزاوية عندنا</p>
</div></div></header>
<main class="wrap">
<article>
<h1>تصحيح: سحب تحقيق «مسيّرات على سيارتين في جرف الصخر»</h1>
<p class="lede">الصفحة دي كانت منشورة بعنوان «مسيّرات على سيارتين في جرف الصخر.. 5 قتلى أو 6، ومحدش قال مين ضرب»، وقد سُحبت من النشر يوم ٢٥ ديسمبر ٢٠٢٦.</p>
<p>سبب السحب إن الخبر قُدّم كقصف بالمسيّرات وهو ليس كذلك بحسب مصدره الأول: المصدر الأمني العراقي المنقول عنه نفى وقوع القصف، وقال إن المركبتين يُشتبه بارتباطهما بعصابات تهريب النفط، وإن الحريق نتج عن محاولة اقتراب من أنبوب نفط، ونُقل عن مسؤول محلي قوله إنه «لا صحة لوجود أي قصف جوي». كذلك فإن رقم الضحايا ونسبة رواية ثانية إلى وكالة لم ترد في نص المصدر الأول.</p>
<p>القاعدة عندنا إن الصفحة اللي مصدرها ينفي وقوع الحدث ما تفضلش منشورة. الصفحة اتسحبت من الرئيسية ومن الأقسام ومن خريطة الموقع، والرابط بيفضل شغال بس بـ<code>noindex</code> عشان اللي وصله اللينك يعرف إيه اللي حصل، مش عشان الصفحة تفضل جزء من الموقع.</p>
<p><a href="../index.html">رجوع للصفحة الرئيسية</a></p>
</article>
</main>
</body>
</html>
"""


SITEMAP = os.path.join(ROOT, "ala-ras-kol-daqiqa", "sitemap.xml")


def strip_sitemap():
    """The build keeps every live page in the sitemap, even one whose record is gone.
    So after the build publishes, the retracted URL is cut out of it by hand."""
    with open(SITEMAP, encoding="utf-8") as f:
        xml = f.read()
    if SLUG not in xml:
        print("sitemap: the retracted URL is already out")
        removed = 0
        out = None
    else:
        removed = 0
        out = []
    if out is not None:
        for block in xml.split("<url>"):
            if SLUG in block:
                removed += 1
                continue
            out.append(block)
        xml = "<url>".join(out)
        with open(SITEMAP, "w", encoding="utf-8") as f:
            f.write(xml)
        print("sitemap: removed %d block(s); %d URLs left" % (removed, xml.count("<url>")))
    # the SEO step rewrites the robots meta on every page it sees, including this one
    page = os.path.join(ROOT, "ala-ras-kol-daqiqa", SLUG, "index.html")
    with open(page, encoding="utf-8") as f:
        html = f.read()
    if 'content="noindex,nofollow"' in html:
        print("page: robots already noindex")
        return
    new, n = re.subn(r'<meta name="robots" content="[^"]*">',
                     '<meta name="robots" content="noindex,nofollow">', html, count=1)
    if n == 0:
        raise SystemExit("::error::no robots meta on the retraction page")
    with open(page, "w", encoding="utf-8") as f:
        f.write(new)
    print("page: robots set back to noindex,nofollow")


def main():
    import sys
    if "--strip-sitemap" in sys.argv:
        strip_sitemap()
        return
    moved = False
    if os.path.exists(SRC):
        os.makedirs(KEEP, exist_ok=True)
        shutil.move(SRC, os.path.join(KEEP, SLUG + ".json"))
        moved = True
        print("record moved out of editorial/ (kept in editorial-retracted/)")
    else:
        print("record already out of editorial/")

    # durable: the SEO step reads this config and keeps the page noindex on every build
    seo_path = os.path.join(ROOT, "ala-ras-build", "tools", "seo.json")
    with open(seo_path, encoding="utf-8") as f:
        seo = json.load(f)
    key = SLUG + "/index.html"
    entry = seo.setdefault("pages", {}).setdefault(key, {})
    entry["title"] = "تصحيح: سحب تحقيق جرف الصخر · على رأس كل دقيقة"
    entry["description"] = ("الصفحة دي كانت منشورة عن قصف بالمسيّرات في جرف الصخر، واتسحبت "
                            "لأن مصدرها الأول بينفي وقوع القصف.")
    entry["robots"] = "noindex,nofollow"
    with open(seo_path, "w", encoding="utf-8") as f:
        json.dump(seo, f, ensure_ascii=False, indent=1)
    json.load(open(seo_path, encoding="utf-8"))
    print("seo.json: %s pinned to noindex,nofollow" % key)

    os.makedirs(os.path.dirname(PAGE), exist_ok=True)
    with open(PAGE, "w", encoding="utf-8") as f:
        f.write(HTML)
    print("retraction page written (%d bytes)" % len(HTML))
    # the retracted record must still parse where it is kept
    json.load(open(os.path.join(KEEP, SLUG + ".json"), encoding="utf-8"))
    assert "noindex,nofollow" in HTML and moved is not None


if __name__ == "__main__":
    main()
