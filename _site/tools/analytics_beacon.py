#!/usr/bin/env python3
"""Prepare the Cloudflare Web Analytics beacon for the GitHub Pages estate.

Nothing here runs on its own: the beacon needs a site token that only exists
after the Cloudflare account is created and the hostname added. This script is
what makes "yes" the only missing step.

  python3 tools/analytics_beacon.py --check
      Report which pages already carry the beacon and which do not. No token needed.

  python3 tools/analytics_beacon.py --token-file /path/to/cf_site_token --apply
      Insert the beacon immediately before </body> on every page that lacks it.
      Idempotent: a page that already carries the token is left alone.

One property covers the whole hostname (msalah3003-blip.github.io), so every
page under it is measured as one site: the hub, preipo, ashum, awraq, akhbar,
portfolio, empire-app, videos. The other repos (adawatik, mozakra, thikaa, laab,
simple-explainers, oneworld-explained) serve under the same hostname but live in
their own repos and need the same line added there.

Cloudflare matches hostnames by postfix, so this token only reports pages served
under the hostname the site was created for. The beacon is cookieless, stores
nothing on the device, and needs no consent banner; it is also blocked by some
ad-blockers, so it undercounts, which is why the pageviews report says so.
"""
import glob
import os
import re
import sys

MARK = "cloudflareinsights.com/beacon.min.js"
SNIPPET = ('<!-- Cloudflare Web Analytics: cookieless, no consent banner needed -->\n'
           '<script defer src="https://static.cloudflareinsights.com/beacon.min.js" '
           "data-cf-beacon='{{\"token\": \"%s\"}}'></script>\n")


I18N = ('<!-- page counter: /i18n.js counts one page open per load, key from the path -->\n'
        '<script src="https://msalah3003-blip.github.io/i18n.js" defer></script>\n')


def counter_pages():
    """Pages in this repo that do not load /i18n.js, which is where the counter lives.

    A page that opens and is not counted reads as no traffic at all, so this is
    the difference between "nobody came" and "nothing is wired". 277 of 849 on
    13 Dec, and the rest looked like silence.
    """
    return sorted(p for p in glob.glob("**/*.html", recursive=True)
                  if not p.startswith((".git/", "node_modules/", "empire-app/")) and "/_src/" not in p
                  and "i18n.js" not in pathlib_read(p))


def pathlib_read(page):
    with open(page, encoding="utf-8", errors="replace") as f:
        return f.read()


def insert_counter(page):
    body = pathlib_read(page)
    if "i18n.js" in body:
        return False
    if "</body>" not in body:
        print("no </body> in %s: skipped" % page, file=sys.stderr)
        return False
    with open(page, "w", encoding="utf-8") as f:
        f.write(body.replace("</body>", I18N + "</body>", 1))
    return True


def pages():
    return sorted(p for p in glob.glob("**/*.html", recursive=True)
                  if not p.startswith((".git/", "node_modules/")))


def has(page):
    with open(page, encoding="utf-8", errors="replace") as f:
        return MARK in f.read()


def insert(page, token):
    with open(page, encoding="utf-8", errors="replace") as f:
        body = f.read()
    if MARK in body:
        return False
    if "</body>" not in body:
        print("no </body> in %s: skipped" % page, file=sys.stderr)
        return False
    body = body.replace("</body>", SNIPPET % token + "</body>", 1)
    with open(page, "w", encoding="utf-8") as f:
        f.write(body)
    return True


def main():
    token = None
    for i, a in enumerate(sys.argv):
        if a == "--token-file" and i + 1 < len(sys.argv):
            with open(sys.argv[i + 1], encoding="utf-8") as f:
                token = f.read().strip()
    if "--counter" in sys.argv:
        todo = counter_pages()
        print("%d pages here do not load /i18n.js, so they are not counted" % len(todo))
        if "--apply" not in sys.argv:
            for p in todo[:5]:
                print("  would patch %s" % p)
            if len(todo) > 5:
                print("  ... and %d more" % (len(todo) - 5))
            return 0
        patched = [p for p in todo if insert_counter(p)]
        print("patched %d pages" % len(patched))
        return 0

    apply_ = "--apply" in sys.argv
    todo = [p for p in pages() if not has(p)]
    done = [p for p in pages() if has(p)]
    print("%d pages, %d already carry the beacon, %d do not" % (len(pages()), len(done), len(todo)))
    if not apply_:
        for p in todo[:5]:
            print("  would patch %s" % p)
        if len(todo) > 5:
            print("  ... and %d more" % (len(todo) - 5))
        return 0
    if not token:
        print("--apply needs --token-file: the site token comes from the Cloudflare dashboard", file=sys.stderr)
        return 2
    patched = [p for p in todo if insert(p, token)]
    print("patched %d pages" % len(patched))
    return 0


if __name__ == "__main__":
    sys.exit(main())
