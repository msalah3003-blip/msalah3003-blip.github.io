#!/usr/bin/env python3
"""Recompute the published counts on portfolio/index.html from live sources.

Every number is read from the platform that owns it:
  articles  = Blogger post totals (19 blogs) + WordPress post total
  blogs     = 19 Blogger blogs (the stat label says Blogger, so the
              WordPress site counts in the articles total only)
  pages     = sum of each blog's pages feed (about, contact, privacy)
  sitearticles = article URLs in the five sites' sitemaps, chrome excluded
  videos    = sum of the video count on each YouTube channel's About panel
  channels  = 17 (static: 12 publishing + 5 that have never published; not a live read)

A number is only written when every source behind it answered. If any source
fails, that number keeps its previous value and the "measured on" date does
not move, and the run exits non-zero so the failure is not silent.
"""

import html as html_mod
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone, timedelta

PAGES = ["portfolio/index.html", "portfolio/en/index.html", "index.html", "en/index.html"]  # every page that prints the figures
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
      "Accept-Language": "ar,en;q=0.8"}

BLOGGER = ["tarikh-hadarat", "architecture-engineer", "english-bel-arabiyy", "sharh-bebasata",
           "ulum-basita-science", "little-hearts-world-tv", "mostaqbal-alalam", "arabic-animal-world-ar",
           "ghumood-wa-alghaz", "hekayat-alnojoom", "cairoontheline", "simple-science-explained",
           "lemondeexplique", "unmundoexplicado", "ummundoexplicado", "9amazon",
           "ilmondospiegato", "diewelterklaert", "dunyaaciklandi"]

# كل قناة في الحساب: الـ17 في data/published.json + الأربع قنوات بلغات تانية في
# empire-app/data/channels-registry.json. العدد من القائمة نفسها، مش رقم مكتوب بإيد.
CHANNELS = [
            "UC2NlKF0lTfjAIiQt0AsDnPQ", "UCGavIILx-JwoBVChQlQ4MtA", "UC-IX8wHjWiMW32Fi5Qklj7Q",
            "UCUljN7NrnkK9OjHUHhxjj5Q", "UCu8KZUiwuY6AJrmKolysF7w", "UCU4RDytMW1I-sW8hX7B9zNg",
            "UC9tRFSF5RYQRNxKRxhn0xTQ", "UCcz4HpFQbDJs8GY3yHzL-xw", "UC9N-Y8PuoMHx-WWiqXTM_OQ",
            "UCLhKW7lh5FMIum6b0m42J3g", "UCXpSGa-aMtJcBcqUthHWm2w", "UCR31my52W1u6EO8yaQu4o6g",
            "UCDGHOxXXxwI5JV9GCOWjd4Q", "UCkiM4bCK3LrtddIIUfGrWzA", "UCAyeLRExaX0own-DoW4llLw",
            "UCMUxqlyXamx7oYv5cv4IyKQ", "UCKvRK5kjgwOeOmotrvCTLWg", "UC8IczfO4iR8ExdMYZdBfz2A",
            "UCg4XKiWq6ejDjoOROp4GXEA", "UCho-X62KTMBjgv2keEHR2yg", "UCAnz74k5qQjq9Uk3O66waTA",
]
CHANNEL_TOTAL = len(CHANNELS)

WP_SITE = "oneworldbyai.wordpress.com"

# the sites that publish articles and carry a sitemap; the count is article URLs only
SITES = ["adawatik", "mozakra", "thikaa", "preipo", "ashum"]
SITE_CHROME = ("about", "privacy", "terms", "disclaimer", "contact", "index", "sitemap", "404", "cv")
AR_MONTHS = {1: "يناير", 2: "فبراير", 3: "مارس", 4: "أبريل", 5: "مايو", 6: "يونيو",
             7: "يوليو", 8: "أغسطس", 9: "سبتمبر", 10: "أكتوبر", 11: "نوفمبر", 12: "ديسمبر"}

errors = []


def get(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "replace")


def blogger_posts(sub):
    j = json.loads(get("https://%s.blogspot.com/feeds/posts/default?alt=json&max-results=1" % sub))
    return int(j["feed"]["openSearch$totalResults"]["$t"])


def wordpress_posts():
    j = json.loads(get("https://public-api.wordpress.com/rest/v1.1/sites/%s/posts/?number=1&fields=found" % WP_SITE))
    return int(j["found"])


def blogger_pages(sub):
    j = json.loads(get("https://%s.blogspot.com/feeds/pages/default?alt=json&max-results=50" % sub))
    return len(j["feed"].get("entry", []))


def site_articles(slug):
    xml = get("https://msalah3003-blip.github.io/%s/sitemap.xml" % slug)
    base = "https://msalah3003-blip.github.io/%s/" % slug
    locs = re.findall(r"<loc>([^<]+)</loc>", xml)
    rel = [l.replace(base, "").strip("/") for l in locs]
    return len([r for r in rel if r and not any(c in r.lower() for c in SITE_CHROME)])


NO_COUNT = []  # channels whose About panel prints no video count at all


def channel_videos(cid):
    """Read the count YouTube itself prints on the channel's About panel.

    A channel with nothing published prints no count at all, and that is a real
    zero rather than a failed read. One such channel in a run is normal; several
    means YouTube changed the markup, so the run stops instead of writing zeros.
    """
    h = get("https://www.youtube.com/channel/%s/about" % cid)
    m = re.search(r'"videoCountText":"([^"]+)"', h)
    if not m:
        NO_COUNT.append(cid)
        return 0
    raw = m.group(1)
    digits = re.search(r"(\d+)", raw)
    if digits:
        return int(digits.group(1))
    if "واحد" in raw:
        return 1
    if "مقطعا" in raw or "مقطعان" in raw:
        return 2
    raise ValueError("unreadable video count: %r" % raw)


def ar_date(d):
    """The page prints Western digits everywhere, so the date matches it."""
    return "%d %s %d" % (d.day, AR_MONTHS[d.month], d.year)


def en_date(d):
    return "%d %s %d" % (d.day, ("January February March April May June July August September "
                                 "October November December").split()[d.month - 1], d.year)


def set_key(text, key, value):
    pat = re.compile(r"(<!--count:%s-->)(.*?)(<!--/count:%s-->)" % (key, key), re.S)
    if not pat.search(text):
        raise SystemExit("marker missing from the page: count:%s" % key)
    # every marker with this key gets the same value: the date appears in more than one sentence
    return pat.sub(lambda m: m.group(1) + value + m.group(3), text)


PROSE_CLAIMS = {
    "index.html": [
        ("articles", r"(\d+)[ \t]*مقالاً?[ \t]*منشور"),
        ("blogs", r"(\d+)[ \t]*مدونة?[ \t]*على[ \t]*بلوجر"),
        ("videos", r"(\d+)[ \t]*فيديو[ \t]*منشور"),
        ("channels", r"(\d+)[ \t]*قناة[ \t]*يوتيوب"),
    ],
    "portfolio/index.html": [
        ("articles", r"(\d+)[ \t]*مقالاً?[ \t]*منشور"),
        ("blogs", r"(\d+)[ \t]*مدونة?[ \t]*على[ \t]*بلوجر"),
        ("videos", r"(\d+)[ \t]*فيديو[ \t]*منشور"),
        ("channels", r"(\d+)[ \t]*قناة[ \t]*يوتيوب"),
    ],
    "en/index.html": [
        ("articles", r"(\d+)[ \t]*published[ \t]*articles"),
        ("blogs", r"(\d+)[ \t]*blogs"),
        ("videos", r"(\d+)[ \t]*published[ \t]*videos"),
        ("channels", r"(\d+)[ \t]*YouTube[ \t]*channels"),
    ],
    "portfolio/en/index.html": [
        ("articles", r"(\d+)[ \t]*published[ \t]*articles"),
        ("blogs", r"(\d+)[ \t]*blogs"),
        ("videos", r"(\d+)[ \t]*published[ \t]*videos"),
        ("channels", r"(\d+)[ \t]*YouTube[ \t]*channels"),
    ],
}


def prose_text(page):
    """The page as a reader sees it, with the marked figures taken out."""
    t = re.sub(r"<!--count:(\w+)-->.*?<!--/count:\1-->", " ", page, flags=re.S)
    t = re.sub(r"<(script|style).*?</\1>", " ", t, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", "\n", t)
    t = html_mod.unescape(t)
    return t.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))


def check_prose(path, page, values):
    """A figure in the prose that claims a total must match the page's own figure.

    Narrow on purpose: it looks for the same wording the stat labels use
    ("N مقالاً منشوراً", "N فيديو منشور", "N مدونة على بلوجر", "N قناة يوتيوب"),
    so a per-field count, a year, or a price never trips it.
    """
    text = prose_text(page)
    for key, pat in PROSE_CLAIMS[path]:
        expected = values.get(key)
        if expected is None:
            continue
        for m in re.finditer(pat, text):
            if m.group(1) != str(expected):
                errors.append("prose says %s where the page shows %s: %s"
                              % (m.group(1), expected, " ".join(m.group(0).split())))


def ensure_channels_marker(text):
    """One-time: give the channel figure a marker like the other three have.

    Added when the channel count stopped being a bare number on the page. Once
    the marker is there this does nothing.
    """
    if "<!--count:channels-->" in text:
        return text
    old = '<div class="stat"><b>%d</b><i>قناة يوتيوب</i></div>' % CHANNEL_TOTAL
    new = ('<div class="stat"><b><!--count:channels-->%d<!--/count:channels--></b>'
           '<i>قناة يوتيوب</i></div>' % CHANNEL_TOTAL)
    if old in text:
        print("adding the marker around the channel figure", file=sys.stderr)
        return text.replace(old, new, 1)
    return text


def main():
    check_only = "--check" in sys.argv
    pages = {}
    for path in PAGES:
        pages[path] = open(path, encoding="utf-8").read()
    values = {}

    # articles and blogs
    total = 0
    for sub in BLOGGER:
        try:
            total += blogger_posts(sub)
        except Exception as e:
            errors.append("blogger %s: %s" % (sub, e))
    try:
        wp = wordpress_posts()
    except Exception as e:
        wp = None
        errors.append("wordpress: %s" % e)
    if not errors:
        values["articles"] = str(total + wp)
        values["blogs"] = str(len(BLOGGER))  # the label says Blogger, so the WordPress site is not counted here

    # videos
    vids, failed = 0, False
    for cid in CHANNELS:
        try:
            vids += channel_videos(cid)
        except Exception as e:
            failed = True
            errors.append("youtube %s: %s" % (cid, e))
    if len(NO_COUNT) > 1:
        failed = True
        errors.append("no video count on %d channels, which looks like a markup change: %s"
                      % (len(NO_COUNT), ", ".join(NO_COUNT)))
    if not failed:
        values["videos"] = str(vids)

    values["channels"] = str(CHANNEL_TOTAL)

    # static pages: every blog's own pages feed
    pgs, failed = 0, False
    for sub in BLOGGER:
        try:
            pgs += blogger_pages(sub)
        except Exception as e:
            failed = True
            errors.append("blogger pages %s: %s" % (sub, e))
    if not failed:
        values["pages"] = str(pgs)

    # articles on the sites: article URLs in the sitemaps, chrome pages excluded
    arts, failed = 0, False
    for slug in SITES:
        try:
            arts += site_articles(slug)
        except Exception as e:
            failed = True
            errors.append("site %s: %s" % (slug, e))
    if not failed:
        values["sitearticles"] = str(arts)

    for path in PAGES:
        check_prose(path, pages[path], values)

    print(json.dumps({"computed": values, "errors": errors}, ensure_ascii=False, indent=2))

    if check_only:
        return 1 if errors else 0

    if errors:
        print("not updating: something failed, so the pages stay exactly as they were", file=sys.stderr)
        return 1

    for path in PAGES:
        text = ensure_channels_marker(pages[path])
        for k, v in values.items():
            text = set_key(text, k, v)
        now = datetime.now(timezone(timedelta(hours=2)))
        stamp = ar_date(now) if path in ("portfolio/index.html", "index.html") else en_date(now)
        text = set_key(text, "date", stamp)
        open(path, "w", encoding="utf-8").write(text)
    print("updated: %s" % values)

    # The two CV PDFs are prints of these two pages, so they carry the same
    # figures and must be reprinted in the same run, or the PDF drifts from the
    # page it claims to be. Then everything is staged here, because the workflow
    # commits whatever is staged: the pages, the PDFs, one commit.
    reprint_pdfs_and_stage()
    record_pageviews_and_stage()
    return 0


def record_pageviews_and_stage():
    """Store today's pageview snapshot. Needs a Blogger token; without one it
    records nothing and says so, and the rest of the run is unaffected."""
    script = os.path.join("tools", "pageviews.py")
    if not os.path.exists(script):
        print("no tools/pageviews.py: pageviews not recorded", file=sys.stderr)
        return
    try:
        r = subprocess.run([sys.executable, script], capture_output=True, text=True, timeout=300)
        for line in (r.stdout or "").splitlines():
            print(line)
        for line in (r.stderr or "").splitlines():
            print(line, file=sys.stderr)
    except Exception as e:
        print("pageviews run failed: %s" % e, file=sys.stderr)
        return
    try:
        subprocess.run(["git", "add", "data/pageviews"], check=True, capture_output=True)
        print("staged: data/pageviews")
    except Exception as e:
        print("could not stage data/pageviews: %s" % e, file=sys.stderr)


PDFS = [("portfolio/index.html", "portfolio/cv.pdf", ()),
        ("portfolio/en/index.html", "portfolio/en/cv.pdf", ()),
        ("portfolio/index.html", "portfolio/cv-ar.pdf", ("--lang=ar-EG", "--accept-lang=ar-EG,ar"))]


SITE = "https://msalah3003-blip.github.io/"


def print_source(page):
    """A copy of the page carrying an absolute <base>, so the links inside the
    printed PDF are real web addresses instead of paths on the build machine."""
    src = open(page, encoding="utf-8").read()
    if "<base" in src or "<head>" not in src:
        return page
    folder = os.path.dirname(page)
    base = SITE + (folder + "/" if folder else "")
    src = src.replace("<head>", '<head>\n<base href="%s">' % base, 1)
    tmp = page + ".print.html"
    open(tmp, "w", encoding="utf-8").write(src)
    return tmp


def reprint_pdfs_and_stage():
    if not os.path.isdir(".git"):
        print("not a git work tree: nothing staged", file=sys.stderr)
        return
    chrome = next((c for c in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")
                   if shutil.which(c)), None)
    if chrome:
        for page, pdf, extra in PDFS:
            src = page
            try:
                src = print_source(page)
                subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-sandbox",
                                "--no-pdf-header-footer", "--virtual-time-budget=12000"]
                               + list(extra)
                               + ["--print-to-pdf=" + pdf, "file://" + os.path.abspath(src)],
                               check=True, capture_output=True, timeout=180)
                print("reprinted %s" % pdf)
            except Exception as e:
                errors.append("pdf %s: %s" % (pdf, e))
                print("PDF FAILED: %s (%s)" % (pdf, e), file=sys.stderr)
            finally:
                if src != page:
                    os.remove(src)
    else:
        print("no Chrome here: the PDFs are left alone and stay at their previous figures", file=sys.stderr)
    files = ["portfolio/index.html", "portfolio/en/index.html"]
    if chrome and not errors:
        files += [pdf for _, pdf, _ in PDFS]
    try:
        subprocess.run(["git", "add"] + files, check=True, capture_output=True)
        print("staged: %s" % ", ".join(files))
    except Exception as e:
        print("git add failed: %s" % e, file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
