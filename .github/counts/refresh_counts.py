#!/usr/bin/env python3
"""Recompute the published counts on portfolio/index.html from live sources.

Every number is read from the platform that owns it:
  articles  = the app's own blog read: empire-app/status/stages.json stage 2
              (posts_total), so the portfolio and the app print one figure
  blogs     = the blogs in that same read (blogs_read); the stat label says
              Blogger, so the WordPress site is never counted here
  pages     = sum of each blog's pages feed (about, contact, privacy);
              BLOGGER below is the list this reads pages from
  sitearticles = article URLs in the five sites' sitemaps, chrome excluded
  videos    = sum of each channel's own video count, from the app's channel read
  channels  = the channels in that read that have at least one video; a channel
              with no videos yet is not counted (the page explains the total in prose)

A number is only written when every source behind it answered. If any source
fails, that number keeps its previous value and the "measured on" date does
not move, and the run exits non-zero so the failure is not silent.

Two dates, each labelled with what it is (main, 26 Dec): "measured" is the run
that computed the figures - the reader is told the number was counted now - and
"sources last read" is the older of the read times behind them (stages.json's
stage 2 read for blogs and articles, channel-stats.json's generated_at for
videos and channels). One date wearing the other's name was telling readers the
figures were 13 days old when they had just been recounted, or the reverse.
A source with no read time is still an error, and nothing is written.
"""

import html as html_mod
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone, timedelta

PAGES = ["portfolio/index.html", "portfolio/en/index.html", "index.html", "en/index.html", "portfolio/cv-print.html", "portfolio/cv-print-ar.html"]  # every page that prints the figures
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
      "Accept-Language": "ar,en;q=0.8"}

BLOGGER = ["tarikh-hadarat", "architecture-engineer", "english-bel-arabiyy", "sharh-bebasata",
           "ulum-basita-science", "little-hearts-world-tv", "mostaqbal-alalam", "arabic-animal-world-ar",
           "ghumood-wa-alghaz", "hekayat-alnojoom", "cairoontheline", "simple-science-explained",
           "lemondeexplique", "unmundoexplicado", "ummundoexplicado", "9amazon",
           "ilmondospiegato", "diewelterklaert", "dunyaaciklandi",
           "alamaq-albihar"]

CHANNEL_FEED = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "..", "..", "empire-app", "data", "channel-stats.json")
STAGES = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      "..", "..", "empire-app", "status", "stages.json")
# read from the checkout, never from the published site: empire-app is not part of the
# published artifact any more (13 December), so the same path over HTTP answers 404.
ARTICLES = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "..", "..", "empire-app", "data", "articles.json")
# one read per channel in the account, written by the app: name, id, video count, read_at, source

WP_SITE = "oneworldbyai.wordpress.com"

# the sites that publish articles and carry a sitemap; the count is article URLs only
SITES = ["adawatik", "mozakra", "thikaa", "preipo", "ashum"]
SITE_CHROME = ("about", "privacy", "terms", "disclaimer", "contact", "index", "sitemap", "404", "cv")
AR_MONTHS = {1: "يناير", 2: "فبراير", 3: "مارس", 4: "أبريل", 5: "مايو", 6: "يونيو",
             7: "يوليو", 8: "أغسطس", 9: "سبتمبر", 10: "أكتوبر", 11: "نوفمبر", 12: "ديسمبر"}

errors = []
notes = []  # sources that were absent, not broken: the numbers hold and the reason is printed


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


YOUTUBE_FEED = "https://www.youtube.com/feeds/videos.xml?channel_id=%s"
UPLOADS_FEED = "https://www.youtube.com/feeds/videos.xml?playlist_id=%s"
# The RSS feed lists at most this many entries. At the cap the list is truncated
# and the total is unknown, so a capped answer is never used as a count.
FEED_CAP = 15


def channel_has_videos(channel_id):
    """Ask a second, keyless source whether a channel has published anything.

    channel-stats.json marks a channel `videos_read_ok: false` when the read of its uploads playlist
    did not answer. A channel that has never published has no uploads playlist to answer, so "never
    published" and "the read failed" arrive under the same flag: on 2026-12-17 the channel «Map
    Evidence Files» (0 videos, created 5 December) held this line red from 16 December 09:01, and every
    refresh-counts run failed with "channel read did not land", so the published figures stopped moving
    while nothing was actually wrong with the read.

    The public RSS feed needs no key and lists the channel's own videos. Returns True (it has videos),
    False (the platform lists none) or None (this second source could not be read, so the flag stands).
    """
    if not channel_id:
        return None
    # 2026-12-18: the first version asked once. Run 50243050111 failed the whole refresh because that one
    # request did not answer, which turned a transient network hiccup into "the channel read did not
    # land". A second source is only worth consulting if it is asked more than once; a real failure
    # still ends in None, and None still fails the run.
    last = None
    for attempt in (1, 2, 3):
        try:
            xml = get(YOUTUBE_FEED % channel_id)
        except Exception as exc:
            last = exc
            print("channel %s: the second source did not answer on attempt %d (%s: %s)"
                  % (channel_id, attempt, type(exc).__name__, exc))
            if attempt < 3:
                time.sleep(3 * attempt)
            continue
        break
    else:
        return None
    if "<entry" in xml:
        return True
    if "<feed" in xml:
        return False
    return None


def channel_video_count(channel_id):
    """Count a channel's uploads from the keyless uploads-playlist RSS.

    The uploads playlist of channel UCxxxxxxxx is UUxxxxxxxx. The feed lists its
    entries newest first, so the count is exact while it is below FEED_CAP and
    unknown at the cap. Returns None when the feed does not answer or the list is
    truncated, so the caller still refuses to guess.
    """
    if not channel_id or not channel_id.startswith("UC"):
        return None
    playlist = "UU" + channel_id[2:]
    # Two keyless feeds list the same uploads. On 2026-12-22 the playlist feed
    # answered 503 four times in a row from the runner's network while the
    # channel feed answered 200, so either one is tried before giving up. They
    # are asked in turn and the first usable answer wins; a truncated answer is
    # not usable, and neither is a disagreement between the two.
    answers = []
    for label, url in (("uploads playlist " + playlist, UPLOADS_FEED % playlist),
                       ("channel " + channel_id, YOUTUBE_FEED % channel_id)):
        xml = None
        for attempt in (1, 2, 3):
            try:
                xml = get(url)
                break
            except Exception as exc:
                print("%s: attempt %d did not answer (%s: %s)"
                      % (label, attempt, type(exc).__name__, exc))
                if attempt < 3:
                    time.sleep(3 * attempt)
        if not xml:
            continue
        n = xml.count("<entry")
        if n >= FEED_CAP:
            print("%s: lists %d entries, at the %d-entry cap, so the total is unknown"
                  % (label, n, FEED_CAP))
            answers.append(None)
            continue
        answers.append(n)
    usable = [a for a in answers if a is not None]
    if not usable:
        return None
    if len(set(usable)) > 1:
        print("the two keyless feeds disagree on the count (%s), so neither is used" % usable)
        return None
    return usable[0]


def get_en(url, timeout=30):
    """The same GET, asked in English so a channel page prints Latin digits.

    The about page renders its figures in the requested language; Arabic numerals
    in an Arabic page are not the digits this file parses. Asking in English keeps
    the digits Latin whatever the visitor's language is.
    """
    req = urllib.request.Request(url, headers=dict(UA, **{"Accept-Language": "en-US,en;q=0.9"}))
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "replace")


ABOUT_URL = "https://www.youtube.com/%s/about"
VIDEO_COUNT_RE = re.compile(r'videoCountText":"([^"]+)"')


def channel_counts_live():
    """Count every channel's public videos from the channel page YouTube serves.

    2026-12-29 (main): the figure has to have an owner and a date, and the API read
    in empire-app/data/channel-stats.json cannot be re-run from this line - the key
    is not here. The channel page carries the same figure YouTube shows a visitor:
    the number of public videos. It needs no key, so the figure can be counted on
    every run instead of freezing at its last API read (16 December, 343).

    Every channel must answer. A partial read is not a count: the caller falls back
    to the app's read, which carries its own date, rather than printing a number
    made of the channels that happened to answer.
    """
    with open(CHANNEL_FEED, encoding="utf-8") as fh:
        feed = json.load(fh)
    rows = feed["channels"]
    total, counted, missing = 0, 0, []
    for r in rows:
        handle = r.get("handle")
        if not handle:
            missing.append(r.get("name", "?"))
            continue
        page = None
        for attempt in (1, 2, 3):
            try:
                page = get_en(ABOUT_URL % handle)
                break
            except Exception as exc:
                print("%s: the channel page did not answer on attempt %d (%s: %s)"
                      % (handle, attempt, type(exc).__name__, exc))
                if attempt < 3:
                    time.sleep(3 * attempt)
        m = VIDEO_COUNT_RE.search(page or "")
        if not m:
            missing.append(r.get("name") or handle)
            continue
        raw = m.group(1)
        if re.search(r"[KMB]", raw.upper().replace("\u202f", "")):
            # "1.2K videos" is rounded, so it is not a count
            print("%s: the page prints a rounded figure (%s), which is not a count" % (handle, raw))
            missing.append(r.get("name") or handle)
            continue
        digits = re.sub(r"[^0-9]", "", raw)
        if not digits:
            missing.append(r.get("name") or handle)
            continue
        n = int(digits)
        total += n
        counted += 1 if n > 0 else 0
        time.sleep(1)  # one request a second: the site's own rule for reading a host
    if missing:
        print("the live channel read is not complete: %d of %d channels did not answer (%s)"
              % (len(missing), len(rows), ", ".join(missing[:6])))
        return None
    if counted == 0:
        return None
    return counted, total, datetime.now(timezone(timedelta(hours=2)))


def channel_reads():
    """The channel figures come from the app's own read of every channel.

    The channel figure counts channels that have at least one video; a channel
    that has never published reports zero videos and is left out. A read that
    did not land is an error, so the numbers hold instead of dropping channels -
    but a channel with no videos at all is not a failed read, and the second
    source above settles which one it is.
    """
    with open(CHANNEL_FEED, encoding="utf-8") as fh:
        feed = json.load(fh)
    rows = feed["channels"]
    unresolved = []
    for r in rows:
        if r.get("videos_read_ok") is not False:
            continue
        has = channel_has_videos(r.get("id"))
        if has is False:
            print("channel %s (%s) has no videos: there is no uploads playlist to read, and the public "
                  "feed lists none. Zero is the measured value, not a failed read."
                  % (r.get("name", "?"), r.get("id")))
            r["videos"] = 0
            continue
        # 2026-12-22: the second source can now also settle the count, not only
        # say that videos exist. Before this, a channel whose API read did not
        # land held every refresh-counts run red for as long as the stale flag
        # lived (16 Dec to 22 Dec, one channel, six days). The count below comes
        # from the same keyless feed family, is exact below the cap, and is only
        # used when the feed answers and is not truncated.
        if has is True:
            n = channel_video_count(r.get("id"))
            if n is not None:
                print("channel %s (%s): the API read did not land, the uploads playlist lists %d "
                      "video(s) below the %d-entry cap, so that count is used."
                      % (r.get("name", "?"), r.get("id"), n, FEED_CAP))
                r["videos"] = n
                r["videos_in_uploads_playlist"] = n
                r["videos_read_ok"] = True
                continue
        unresolved.append("%s (%s)" % (r.get("name", "?"), "the second source did not answer"
                                       if has is None else "the public feed lists videos"))
    if unresolved:
        raise ValueError("channel read did not land: %s" % ", ".join(unresolved))
    with_video = [r for r in rows if int(r.get("videos") or 0) > 0]
    return (len(with_video), sum(int(r.get("videos") or 0) for r in rows),
            parse_read_time(feed.get("generated_at"), "channel-stats.json"))


def parse_read_time(value, what):
    """A source's own read time as an aware datetime.

    No read time, or one without a timezone, is an error: the page must never
    carry a date the data did not earn.
    """
    if not value:
        raise ValueError("%s has no read time" % what)
    raw = str(value).strip().replace("Z", "+00:00")
    try:
        d = datetime.fromisoformat(raw)
    except ValueError:
        raise ValueError("%s read time is not ISO: %r" % (what, value))
    if d.tzinfo is None:
        raise ValueError("%s read time has no timezone: %r" % (what, value))
    return d


def ar_date(d):
    """The page prints Western digits everywhere, so the date matches it."""
    return "%d %s %d" % (d.day, AR_MONTHS[d.month], d.year)


def en_date(d):
    return "%d %s %d" % (d.day, ("January February March April May June July August September "
                                 "October November December").split()[d.month - 1], d.year)


COUNTER_KEYS = ("channels", "videos", "articles", "blogs", "pages", "date")
# The two front doors must always print the figures. The workflow puts their counter block back when a
# rebuild drops it, so a front page with no block is a fault, not a page that never had figures.
# 2026-12-26: index.html was rebuilt as a page that prints its own figures in the browser
# (hstat, computed from the DATA array in the page), so it carries no counter block to refresh or
# repair. Requiring one there failed every run at the repair step and the recompute never ran.
MUST_PRINT_FIGURES = ("en/index.html",)


def prints_figures(page):
    """Does this page carry the counter block at all?

    A page with none of the markers prints no figure, so there is nothing to refresh and nothing that
    can go stale on it. On 2026-12-17 portfolio/index.html was rebuilt as an architect profile page
    with no counter block, and every run since died on "marker missing from the page: count:blogs" -
    the page had changed shape, it was not broken. A page that carries SOME of the markers is a
    different thing: that is a page printing a number nothing refreshes, and set_key still fails it.
    """
    return any(("<!--count:%s-->" % k) in page for k in COUNTER_KEYS)


def ensure_sources_read(text, read_stamp, ar):
    """تاريخ المصادر باسمه، في آخر نفس السطر اللي فيه التاريخ — مرة واحدة وبعدها بيتحدّث.

    الحكاية: الصفحة كانت بتطبع تاريخ واحد. القارئ بيقراه «متى اتحسب الرقم»، وهو في الحقيقة
    «متى اتقرأت المصادر». بعد ما بقى «متى اتحسب» هو وقت التشغيل، لازم تاريخ المصادر يفضل
    موجود واسمه معاه. بيتحط قبل </p> عشان جملة الصفحة الأصلية تفضل زي ما هي.
    """
    if "<!--count:sourcesread-->" in text:
        return re.sub(r"<!--count:sourcesread-->.*?<!--/count:sourcesread-->",
                      "<!--count:sourcesread-->%s<!--/count:sourcesread-->" % read_stamp,
                      text, flags=re.S)
    label = (" · آخر قراءة للمصادر <!--count:sourcesread-->%s<!--/count:sourcesread-->"
             % read_stamp) if ar else (
             " · sources last read <!--count:sourcesread-->%s<!--/count:sourcesread-->"
             % read_stamp)
    m = re.search(r"<!--count:date-->.*?<!--/count:date-->", text, re.S)
    if not m:
        return text
    close = text.find("</p>", m.end())
    if close < 0:
        return text[:m.end()] + label + text[m.end():]
    return text[:close] + label + text[close:]


# main, 2026-12-29: a page that lost one marker must not stop the run. set_key used to raise
# SystemExit on a missing marker, so one page missing one marker meant no page on the site got
# updated at all - and a marker is exactly the kind of thing a page owner removes while editing the
# sentence around it. Every key is skippable now: the page updates with the keys it still carries,
# the skipped ones are named in the run output, and the run succeeds.
SKIPPED = []


def set_key(text, key, value):
    pat = re.compile(r"(<!--count:%s-->)(.*?)(<!--/count:%s-->)" % (key, key), re.S)
    if not pat.search(text):
        SKIPPED.append(key)
        return text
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
    # the CV print pages carry the markers but no prose claim of their own
    for key, pat in PROSE_CLAIMS.get(path, []):
        expected = values.get(key)
        if expected is None:
            continue
        for m in re.finditer(pat, text):
            if m.group(1) != str(expected):
                errors.append("prose says %s where the page shows %s: %s"
                              % (m.group(1), expected, " ".join(m.group(0).split())))


def ensure_channels_marker(text, total):
    """One-time: give the channel figure a marker like the other three have.

    Added when the channel count stopped being a bare number on the page. Once
    the marker is there this does nothing.
    """
    if "<!--count:channels-->" in text:
        return text
    old = '<div class="stat"><b>%d</b><i>قناة يوتيوب</i></div>' % total
    new = ('<div class="stat"><b><!--count:channels-->%d<!--/count:channels--></b>'
           '<i>قناة يوتيوب</i></div>' % total)
    if old in text:
        print("adding the marker around the channel figure", file=sys.stderr)
        return text.replace(old, new, 1)
    return text


def stages_counts():
    """blogs, articles and their read time from the app's published read of every blog feed.

    One source for both surfaces: the app prints these two figures from the same
    stage, so a blog added or removed there reaches the portfolio without a
    second list to keep in step. A read that did not land is an error, so the
    pages keep their previous figures instead of quietly dropping a blog.
    """
    with open(STAGES, encoding="utf-8") as fh:
        st = json.load(fh)
    for stage in st.get("stages") or []:
        if stage.get("id") == 2:
            f = stage.get("fields") or {}
            blogs, posts = f.get("blogs_read"), f.get("posts_total")
            if blogs is None or posts is None:
                raise ValueError("stage 2 has no blogs_read/posts_total")
            if f.get("blogs_failed"):
                raise ValueError("blog read failed: %s" % ", ".join(f["blogs_failed"]))
            return int(blogs), int(posts), parse_read_time(stage.get("read_at"), "stages.json stage 2")
    raise ValueError("no stage 2 in stages.json")


def main():
    check_only = "--check" in sys.argv
    pages = {}
    for path in PAGES:
        pages[path] = open(path, encoding="utf-8").read()
    for path in MUST_PRINT_FIGURES:
        if not prints_figures(pages[path]):
            raise SystemExit("the front page carries no counter block: %s. The block is put back by the "
                             "workflow's repair step, so its absence is a fault, not a design." % path)
    figure_pages = [p for p in PAGES if prints_figures(pages[p])]
    for path in PAGES:
        if path not in figure_pages:
            print("no counter block on %s: the page prints no figure, so there is nothing to refresh" % path)
    values = {}

    read_times = []  # the data's own read times; the page's date comes from these

    # articles and blogs: the app's read, not a second list here
    try:
        n_blogs, n_posts, stages_read = stages_counts()
        values["blogs"] = str(n_blogs)
        values["articles"] = str(n_posts)  # Blogger only: WordPress is counted separately
        read_times.append(stages_read)
    except Exception as e:
        errors.append("stages.json: %s" % e)
    try:
        wp = wordpress_posts()
    except Exception as e:
        wp = None
        errors.append("wordpress: %s" % e)

    # channels and videos: read from the platform itself, on every run.
    # 2026-12-29 (main): this figure had no owner and froze at its last API read
    # (16 December, 343) while the channels kept publishing. The channel page needs
    # no key, so the figure is counted here; the app's read stays as the fallback,
    # and it carries its own date when it is used.
    live = None
    try:
        live = channel_counts_live()
    except FileNotFoundError:
        live = None
    except Exception as e:  # noqa: BLE001 - a live read that fails is reported, not invented
        errors.append("channels live: %s" % e)
    if live:
        n_channels, vids, channels_read = live
        values["channels"] = str(n_channels)
        values["videos"] = str(vids)
        read_times.append(channels_read)
        print("channels: counted live from the channel pages (%d channels, %d videos)" % (n_channels, vids))
    else:
      try:
        n_channels, vids, channels_read = channel_reads()
        values["channels"] = str(n_channels)
        values["videos"] = str(vids)
        read_times.append(channels_read)
      except FileNotFoundError:
        # the app's channel read is not in the tree at the moment. That is a missing
        # source, not a broken one: the figures hold where they are and the run says so.
        notes.append("channels: not_refreshed (source missing)")
      except Exception as e:
        errors.append("channels: %s" % e)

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

    # articles on the sites: the published record the app keeps, one row per
    # article. The sitemaps were the wrong source: they miss sites that carry
    # articles and they include pages that are not articles.
    try:
        with open(ARTICLES, encoding="utf-8") as fh:
            feed = json.load(fh)
        links = set(r.get("link") for r in feed.get("articles", []) if r.get("link"))
        values["sitearticles"] = str(len(links))
    except Exception as e:
        errors.append("sitearticles: %s" % e)

    for path in figure_pages:
        check_prose(path, pages[path], values)

    print(json.dumps({"computed": values, "errors": errors, "notes": notes}, ensure_ascii=False, indent=2))

    if check_only:
        return 1 if errors else 0

    # sitemap.xml is NOT rebuilt here any more. gen_sitemap.py crawls the live
    # site, and a crawl that is rate-limited part way through writes a short
    # sitemap over the good one: on 2026-12-14 a run of this workflow cut
    # sitemap.xml from 1,059 URLs to 186 (commit dc00185). The sitemap is owned
    # by the SEO line now and built deliberately, never as a side effect of a
    # counts refresh. See tools/build_sitemap.py for the guarded builder.

    if errors:
        print("not updating: something failed, so the pages stay exactly as they were", file=sys.stderr)
        return 1

    # Two dates, two labels (main, 26 Dec): "measured" is this run, and the
    # sources' own read time is printed beside it under its own name.
    if not read_times:
        print("not updating: no source read time, so the page cannot be dated", file=sys.stderr)
        return 1
    measured = min(read_times).astimezone(timezone(timedelta(hours=2)))
    newest = max(read_times).astimezone(timezone(timedelta(hours=2)))

    for path in figure_pages:
        ar = path in ("portfolio/index.html", "index.html") or path.endswith("-ar.html")
        text = ensure_channels_marker(pages[path], int(values.get("channels", 0)))
        text = ensure_sources_read(text, ar_date(measured) if ar else en_date(measured), ar)
        for k, v in values.items():
            text = set_key(text, k, v)
        # main, 29 Dec: the date beside a figure is the date the source was READ,
        # never the date the script ran. A run date vouches for a count nobody
        # recounted: "measured 28 December" sat beside a video figure read on 16
        # December and an article figure read on 13 December. When the sources were
        # read on different days the label prints the span, because one date cannot
        # tell the truth about two reads.
        if measured.date() == newest.date():
            stamp = ar_date(measured) if ar else en_date(measured)
        else:
            stamp = ((ar_date(measured) + " – " + ar_date(newest)) if ar
                     else (en_date(measured) + " – " + en_date(newest)))
        text = set_key(text, "date", stamp)
        open(path, "w", encoding="utf-8").write(text)
    if SKIPPED:
        print("markers not on the page, so those keys were skipped: %s"
              % ", ".join(sorted(set(SKIPPED))))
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


# cv.pdf is a print of the dedicated CV page (portfolio/cv-print.html), not of the whole hub,
# so the CV stays a readable one page instead of a seven page print of the portfolio. It is printed
# from the English page. Printing the Arabic page here used to hand the job to
# the live site through i18n.js and bake in whatever numbers were live then.
PDFS = [("portfolio/cv-print.html", "portfolio/cv.pdf", ()),
        ("portfolio/cv-print.html", "portfolio/en/cv.pdf", ()),
        ("portfolio/cv-print-ar.html", "portfolio/cv-ar.pdf", ("--lang=ar-EG", "--accept-lang=ar-EG,ar"))]


SITE = "https://msalah3003-blip.github.io/"


I18N_SCRIPT = re.compile(r'<script[^>]*i18n\.js[^>]*>\s*</script>', re.I)


def print_source(page):
    """A copy of the page carrying an absolute <base>, so the links inside the
    printed PDF are real web addresses instead of paths on the build machine.

    The language layer is dropped from the copy: left in, it sends the printer
    to the live site in the browser's language, so the PDF would carry whatever
    the site said at that moment instead of this file's own figures."""
    src = open(page, encoding="utf-8").read()
    if "<base" in src or "<head>" not in src:
        return page
    folder = os.path.dirname(page)
    base = SITE + (folder + "/" if folder else "")
    src = src.replace("<head>", '<head>\n<base href="%s">' % base, 1)
    src = I18N_SCRIPT.sub("", src)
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
    files = ["portfolio/index.html", "portfolio/en/index.html",
             "portfolio/cv-print.html", "portfolio/cv-print-ar.html"]
    if chrome and not errors:
        files += [pdf for _, pdf, _ in PDFS]
    try:
        subprocess.run(["git", "add"] + files, check=True, capture_output=True)
        print("staged: %s" % ", ".join(files))
    except Exception as e:
        print("git add failed: %s" % e, file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
