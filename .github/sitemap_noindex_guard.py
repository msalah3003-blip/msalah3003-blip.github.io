#!/usr/bin/env python3
"""Fail when a sitemap lists a page whose own <meta name="robots"> says noindex.

A noindex url inside a sitemap is a contradictory signal: the map promises a page the page
itself asks Google not to index (main, coordination#1298 - "a loc is a promise").
gen_sitemap_all.py already filters noindex, but that filter runs on one set at one moment;
anything that re-enters the map afterwards (ALWAYS, the build hubs, sitemap_finalize) is
covered by convention only. This file measures the final set instead of trusting the filter.

coordination#2130 (2027-01-02): sitemap-all.xml served 4,747 locs and a 40-url systematic
sample (every 118th loc, 8s apart) found 2 noindex pages in it, both under ala-ras-kol-daqiqa/.

Exit codes: 0 clean · 3 noindex locs found (listed by name) · 2 sitemap unreadable.
"""
import argparse
import os
import re
import subprocess
import sys
import urllib.parse

HOST = 'https://msalah3003-blip.github.io'
LOC = re.compile(r'<loc>\s*([^<\s]+)\s*</loc>')
ROBOTS_NOINDEX = re.compile(
    r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', re.I)
HEAD_BYTES = 4000


def loc_paths(u):
    """Every spelling of a loc's path that names the same page.

    The map mixes directory style (/section/slug/), the index.html spelling and
    percent-encoded Arabic; the tree lists raw file names. Comparing one spelling
    only is how a noindex page stayed in the map on 2026-12-27.
    """
    path = u.split(HOST, 1)[-1].split('?', 1)[0].split('#', 1)[0]
    out = {path}
    if path.endswith('/index.html'):
        out.add(path[:-len('index.html')])
    if path.endswith('/'):
        out.add(path + 'index.html')
    out.add(urllib.parse.unquote(path))
    if path.endswith('/'):
        out.add(urllib.parse.unquote(path) + 'index.html')
    return out


def noindex_paths_from_tree(root='.'):
    """Paths of tracked *.html whose own head says noindex, in both spellings."""
    try:
        names = subprocess.run(
            ['git', '-c', 'core.quotePath=false', 'ls-files', '-z', '*.html'],
            cwd=root, capture_output=True, text=True, check=True).stdout.split('\0')
    except (OSError, subprocess.CalledProcessError) as exc:
        sys.exit('guard: cannot list tracked html (%s) - run inside the repo' % exc)
    paths = set()
    for f in names:
        if not f:
            continue
        try:
            head = open(os.path.join(root, f), encoding='utf-8', errors='ignore').read(HEAD_BYTES)
        except OSError:
            continue
        if ROBOTS_NOINDEX.search(head):
            paths.add('/' + f)
            if f.endswith('/index.html'):
                paths.add('/' + f[:-len('index.html')])
    return paths


def offending(urls, noindex):
    """The locs that name a noindex page, in the order they appear."""
    return [u for u in urls if loc_paths(u) & noindex]


def main(argv=None):
    ap = argparse.ArgumentParser(description='Fail when a sitemap lists a noindex page.')
    ap.add_argument('--sitemap', default='sitemap-all.xml')
    ap.add_argument('--root', default='.')
    a = ap.parse_args(argv)
    try:
        text = open(a.sitemap, encoding='utf-8', errors='ignore').read()
    except OSError as exc:
        sys.exit('guard: cannot read %s (%s)' % (a.sitemap, exc))
    urls = [u for u in LOC.findall(text) if u.startswith('http')]
    bad = offending(urls, noindex_paths_from_tree(a.root))
    if bad:
        print('guard: %d of %d locs in %s are noindex pages:' % (len(bad), len(urls), a.sitemap))
        for u in bad[:50]:
            print('  ' + u)
        if len(bad) > 50:
            print('  ... and %d more' % (len(bad) - 50))
        return 3
    print('guard: %d locs in %s, none noindex' % (len(urls), a.sitemap))
    return 0


if __name__ == '__main__':
    sys.exit(main())
