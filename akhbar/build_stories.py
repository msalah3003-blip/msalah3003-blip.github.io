#!/usr/bin/env python3
"""Per-story pages and an archive for أخبار بخمسة أسطر.

The daily build writes one page with the day's stories on it. That page is a feed: tomorrow's
seven overwrite today's, nothing accumulates, and there is no URL to point at when one story
matters. This script gives every story its own page and keeps an archive of the days.

Run after build.py and after the index has been spliced into the live shell:

    python3 build_stories.py

What it writes, all next to index.html:
  <date>-<id>.html   one page per story, with the five lines, the source and its own URL
  archive.html       every day kept, newest first, each with its stories
  sitemap.xml        the index, about, disclaimer, the archive and every story page

It also links each headline on the index to its story page. That step is idempotent, so it can
run after every rebuild without stacking links.
"""
import html
import json
import os
import re
import sys

I18N = '<script src="https://msalah3003-blip.github.io/i18n.js" defer></script>\n'
ROOT = os.path.dirname(os.path.abspath(__file__))
LRI, PDI = "\u2068", "\u2069"
ISO_RE = re.compile(r"([A-Za-z][A-Za-z0-9 .,:/\-']*[A-Za-z0-9]|[0-9]+(?:[.,:/%][0-9]+)*)")
BASE = "https://msalah3003-blip.github.io/akhbar/"
NAME = "أخبار بخمسة أسطر"
MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def iso(t):
    return ISO_RE.sub(lambda m: LRI + m.group(0) + PDI, str(t))


def esc(t):
    return html.escape(iso(t), quote=False)


def escattr(t):
    # A URL or an attribute value is never wrapped in the RTL isolates: inside an href the isolate
    # marks become part of the URL and the link breaks.
    return html.escape(str(t), quote=True)


def ardate(d):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", d or "")
    return "%d %s %s" % (int(m.group(3)), MONTHS[int(m.group(2)) - 1], m.group(1)) if m else ""


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def shell():
    """The live page's own head, language bar, header and footer, so a story page is the same site
    and not a second design. Taken from index.html, which the daily splice keeps in step."""
    live = read(os.path.join(ROOT, "index.html"))
    body_start = live.index("<body>")
    main_start = live.index("<main")
    top = live[body_start:main_start]
    foot_start = live.index('<footer class="site">')
    foot_end = live.index("</footer>", foot_start) + len("</footer>")
    return top, live[foot_start:foot_end]


def head(title, description, canonical, published=None, source=None):
    ld = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": title,
        "inLanguage": "ar",
        "mainEntityOfPage": canonical,
        "isPartOf": {"@id": "https://msalah3003-blip.github.io/#website"},
        "publisher": {"@id": "https://msalah3003-blip.github.io/#org"},
        "description": description,
    }
    if published:
        ld["datePublished"] = published
    if source:
        ld["citation"] = source
    return """<!doctype html>
<html lang="ar" dir="rtl">
<head>
<link rel="canonical" href="%s">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s · %s · عالم واحد</title>
<meta name="description" content="%s">
<meta property="og:title" content="%s">
<meta property="og:description" content="%s">
<meta property="og:type" content="article">
<link rel="icon" href="https://msalah3003-blip.github.io/assets/brand/favicon-32.png" sizes="32x32" type="image/png"><link rel="icon" href="https://msalah3003-blip.github.io/assets/brand/favicon-192.png" sizes="192x192" type="image/png"><link rel="apple-touch-icon" href="https://msalah3003-blip.github.io/assets/brand/favicon-180.png"><meta property="og:image" content="https://msalah3003-blip.github.io/oneworld-explained/brand/8-og-1200x630-032cd484.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#12263a">
<link rel="stylesheet" href="style.css">
<link rel="icon" type="image/svg+xml" href="assets/brand/favicon.svg">
<link rel="icon" type="image/png" sizes="32x32" href="assets/brand/favicon-32.png">
<link rel="apple-touch-icon" sizes="192x192" href="assets/brand/favicon-192.png">
<script type="application/ld+json">%s</script>
</head>
""" % (escattr(canonical), esc(title), NAME, escattr(description), escattr(title),
       escattr(description), json.dumps(ld, ensure_ascii=False))


def story_body(n, checked, first=False):
    tag = "h1" if first else "h2"
    out = ['<article class="item">']
    out.append("<%s>%s<span class=\"cat\">%s</span></%s>" % (tag, esc(n["title"]), esc(n["cat"]), tag))
    out.append("<ol>%s</ol>" % "".join("<li>%s</li>" % esc(l) for l in n["lines"]))
    out.append('<p class="src">المصدر: <a href="%s" rel="noopener nofollow">%s</a> <span class="checked">قُرئ ونُشر %s · %s</span></p>' % (
        html.escape(n["url"], quote=True), esc(n["source"]), esc(checked), esc(n.get("time") or "")))
    # an item may carry an expanded body under the five lines (sport does: match data and a
    # no-prediction section). It is written as HTML by whoever filed the story and is passed
    # through as-is, so it must be authored, never scraped.
    if n.get("body"):
        out.append(n["body"])
    out.append("</article>")
    return "".join(out)


def slug_of(date, n):
    return "%s-%s" % (date, re.sub(r"[^a-z0-9\-]+", "-", str(n["id"]).lower()).strip("-"))


def main():
    news = json.load(open(os.path.join(ROOT, "content", "news.json"), encoding="utf-8"))
    date = news["updated"]
    checked = ardate(news.get("checked") or date)
    top, foot = shell()

    arch_dir = os.path.join(ROOT, "content", "archive")
    os.makedirs(arch_dir, exist_ok=True)

    # Each story keeps the day it was read, not the day the feed was last rebuilt: an item that
    # carries over into a later feed must not get a second URL on the new date, or the same story
    # ends up at two addresses and the archive lists it twice.
    def item_date(n):
        return str(n.get("date") or date)

    groups = {}
    for n in news["items"]:
        groups.setdefault(item_date(n), []).append(n)
    for d, items in groups.items():
        keep = os.path.join(arch_dir, "%s.json" % d)
        if os.path.exists(keep):
            kept = json.load(open(keep, encoding="utf-8"))
            # the feed is the source of truth for its own items: a corrected headline or
            # category replaces the archived copy, and a new item is added at the top
            order = [k.get("id") for k in kept.get("items", [])]
            by_id = {k.get("id"): k for k in kept.get("items", [])}
            for n in items:
                if n.get("id") not in by_id:
                    order.insert(0, n.get("id"))
                by_id[n.get("id")] = n
            kept["items"] = [by_id[i] for i in order]
            kept["updated"] = d
            write(keep, json.dumps(kept, ensure_ascii=False, indent=1))
        else:
            write(keep, json.dumps({"updated": d, "checked": d, "items": items},
                                   ensure_ascii=False, indent=1))

    # one page per story
    made = []
    for n in news["items"]:
        idate = item_date(n)
        ichecked = ardate(idate)
        slug = slug_of(idate, n)
        url = BASE + slug + ".html"
        page = head(n["title"], n["lines"][0] if n["lines"] else n["title"], url,
                    published=idate, source=n["url"])
        page += top
        page += '<main class="wrap">\n<p class="stamp"><a href="./">أخبار بخمسة أسطر</a> · <a href="archive.html">الأرشيف</a> · %s</p>\n' % esc(ichecked)
        page += story_body(n, ichecked, first=True)
        page += ('<div class="box"><h2>عن هذا الخبر</h2><ul>'
                 '<li>الأسطر الخمسة مكتوبة بكلماتنا بعد قراءة المقال الأصلي كاملًا، وليست نقلًا ولا قصًا ولصقًا.</li>'
                 '<li>كل رقم أو تصريح منسوب لصاحبه كما ورد في المصدر، ورابط المقال كامل عند صاحبه.</li>'
                 '<li>الخبر بتاريخ %s، وقد يتغير بعد ذلك عند صاحبه.</li>'
                 '</ul></div>\n' % esc(ardate(idate)))
        page += "</main>\n" + foot + "\n" + I18N + "</body>\n</html>\n"
        # the footer stamp says when this page's content was last checked, so it follows the
        # story's own date and does not get re-dated every time the feed is rebuilt
        page = re.sub(r'(<span class="spacer">آخر تحديث: )[^<]*(</span>)',
                      lambda m: m.group(1) + html.escape(ardate(idate), quote=False) + m.group(2),
                      page)
        write(os.path.join(ROOT, slug + ".html"), page)
        made.append((slug, n["title"], n["cat"]))

    # archive: every day kept, newest first
    days = sorted((f[:-5] for f in os.listdir(arch_dir) if f.endswith(".json")), reverse=True)
    rows = []
    for d in days:
        data = json.load(open(os.path.join(arch_dir, d + ".json"), encoding="utf-8"))
        items = "".join('<li><a href="%s">%s</a> <span class="cat">%s</span></li>' % (
            escattr(slug_of(d, n) + ".html"), esc(n["title"]), esc(n["cat"])) for n in data["items"])
        rows.append('<div class="box"><h2>%s</h2><ul>%s</ul></div>' % (esc(ardate(d)), items))
    page = head("أرشيف أخبار بخمسة أسطر", "كل خبر نُشر هنا، بتاريخه، من أول يوم.", BASE + "archive.html")
    page += top
    page += ('<main class="wrap">\n<h1>الأرشيف</h1>\n'
             '<p class="lead">كل خبر نُشر في هذا الموقع، لكل خبر صفحته وتاريخه. الأحدث أولًا.</p>\n'
             + "".join(rows) + "</main>\n" + foot + "\n" + I18N + "</body>\n</html>\n")
    write(os.path.join(ROOT, "archive.html"), page)

    # link each headline on the index to its story page (idempotent)
    index = read(os.path.join(ROOT, "index.html"))
    linked = 0
    for n in news["items"]:
        slug = slug_of(item_date(n), n) + ".html"
        title = esc(n["title"])
        plain = "<h2>%s<span class=\"cat\">" % title
        if plain in index:
            index = index.replace(plain, '<h2><a href="%s">%s</a><span class="cat">' % (slug, title), 1)
            linked += 1
    if linked:
        write(os.path.join(ROOT, "index.html"), index)

    # sitemap: index, the two standing pages, the archive and every story
    urls = [BASE, BASE + "about.html", BASE + "disclaimer.html", BASE + "archive.html"]
    urls += [BASE + s + ".html" for s, _, _ in made]
    for d in days:
        if d == date:
            continue
        data = json.load(open(os.path.join(arch_dir, d + ".json"), encoding="utf-8"))
        urls += [BASE + slug_of(d, n) + ".html" for n in data["items"]]
    seen, ordered = set(), []
    for u in urls:
        if u not in seen:
            seen.add(u)
            ordered.append(u)
    # lastmod is the date that URL's own content was last checked: the standing pages and the
    # feed follow the feed date, a story page keeps its own date
    def lastmod(u):
        m = re.search(r"/(\d{4}-\d{2}-\d{2})-", u)
        return m.group(1) if m else date
    write(os.path.join(ROOT, "sitemap.xml"),
          '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join('  <url><loc>%s</loc><lastmod>%s</lastmod></url>\n' % (u, lastmod(u)) for u in ordered)
          + "</urlset>\n")

    print("stories:", len(made), "| days kept:", len(days), "| index headlines linked:", linked,
          "| sitemap urls:", len(ordered))
    return 0


if __name__ == "__main__":
    sys.exit(main())
