#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ONE WORLD block check.

Every blog in the estate loads one shared file, assets/js/oneworld-block.js, with
a single deferred script tag. If a theme is reset, a template is re-saved by
hand, or a blog is added and nobody adds the tag, the block disappears from every
page of that blog and nothing else notices.

This script walks the blog list, reads the home page and one post page of each,
and reports three things per blog: the script tag is there, the page declares a
language the shared file has copy for, and the address answers. It never writes
anything anywhere.

Exit code is 0 when every blog passes, 1 when any blog fails.
"""
import re
import sys
import time
import urllib.error
import urllib.request

BLOGS = [
    "mostaqbal-alalam", "9amazon", "alamaq-albihar", "arabic-animal-world-ar",
    "architecture-engineer", "cairoontheline", "diewelterklaert",
    "dunyaaciklandi", "english-bel-arabiyy", "ghumood-wa-alghaz",
    "hekayat-alnojoom", "lemondeexplique", "little-hearts-world-tv",
    "sekainosetsumei", "sharh-bebasata", "simple-science-explained",
    "tarikh-hadarat", "ulum-basita-science", "ummundoexplicado",
    "unmundoexplicado", "ilmondospiegato",
]

# Languages the shared file carries copy for. A page whose html lang is not in
# this set still shows the line, in English, which is a fallback and not a bug;
# it is reported separately so a missing translation is visible.
LANGS = {"ar", "en", "de", "fr", "pt", "es", "ja", "tr", "it"}

TAG = "oneworld-block.js"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")


class BotCheck(Exception):
    """Google answers a datacenter IP with a CAPTCHA page instead of the blog.
    That page has no script tag, so without this the check would report a
    missing block on a healthy blog. It is a throttle, not a defect."""


def get(url, timeout=25, tries=5):
    """Blogger answers 429 when it is asked for too many pages too fast, and a
    429 is not a missing block. Back off and ask again before calling it a
    failure."""
    last = None
    for attempt in range(tries):
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                text = r.read().decode("utf-8", "replace")
                low = text.lower()
                if "captcha-form" in low or "unusual traffic" in low:
                    raise BotCheck(url)
                return r.status, text
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (429, 500, 502, 503):
                raise
        except Exception as e:
            last = e
        time.sleep(3 * (attempt + 1))
    raise last


def lang_of(html):
    m = re.search(r"<html[^>]*>", html, re.I)
    if not m:
        return ""
    m2 = re.search(r"lang=['\"]([^'\"]+)['\"]", m.group(0))
    return m2.group(1) if m2 else ""


def first_post(html, sub):
    m = re.search(r"https://%s\.blogspot\.com/20\d\d/\d\d/[a-z0-9._-]+\.html"
                  % re.escape(sub), html)
    return m.group(0) if m else ""


def main():
    failures = []
    fallbacks = []
    throttled = []
    print("%-24s %-6s %-6s %-8s %s" % ("blog", "lang", "home", "post", "note"))
    for sub in BLOGS:
        home = "https://%s.blogspot.com/" % sub
        note = ""
        try:
            code, html = get(home)
        except BotCheck:
            throttled.append(sub + " (google bot check)")
            print("%-24s %-6s %-6s %-8s %s" % (sub, "-", "CAPTCHA", "-", "google bot check, not checked"))
            continue
        except urllib.error.HTTPError as e:
            if e.code == 429:
                throttled.append(sub)
                print("%-24s %-6s %-6s %-8s %s" % (sub, "-", 429, "-", "throttled, not checked"))
                continue
            failures.append((sub, "home HTTP %s" % e.code))
            print("%-24s %-6s %-6s %-8s %s" % (sub, "-", e.code, "-", "home does not answer"))
            continue
        except Exception as e:  # network, timeout, dns
            failures.append((sub, "home %s" % type(e).__name__))
            print("%-24s %-6s %-6s %-8s %s" % (sub, "-", "ERR", "-", type(e).__name__))
            continue

        lang = lang_of(html)
        short = lang.split("-")[0].lower()
        if TAG not in html:
            failures.append((sub, "no script tag on home"))
            note = "MISSING TAG"
        if short and short not in LANGS:
            fallbacks.append((sub, lang))
            note = (note + " " if note else "") + "falls back to English"

        time.sleep(1.5)
        post = first_post(html, sub)
        pstate = "-"
        if post:
            try:
                pcode, phtml = get(post)
                if TAG not in phtml:
                    failures.append((sub, "no script tag on post"))
                    pstate = "%s NO TAG" % pcode
                else:
                    pstate = str(pcode)
            except BotCheck:
                throttled.append(sub + " (google bot check)")
                pstate = "CAPTCHA"
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    throttled.append(sub + " (post)")
                    pstate = "429"
                else:
                    failures.append((sub, "post HTTP %s" % e.code))
                    pstate = str(e.code)
            except Exception as e:
                failures.append((sub, "post %s" % type(e).__name__))
                pstate = type(e).__name__
        else:
            pstate = "nopost"

        print("%-24s %-6s %-6s %-8s %s" % (sub, lang or "-", code, pstate, note))

    print()
    print("blogs checked: %d" % len(BLOGS))
    print("failures: %d" % len(failures))
    for sub, why in failures:
        print("  FAIL %s: %s" % (sub, why))
    if throttled:
        print("throttled by Blogger, not checked (re-run later): %s" % ", ".join(throttled))
    if fallbacks:
        print("falling back to English: %s" % ", ".join(s for s, _ in fallbacks))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
