#!/usr/bin/env python3
"""Scan the live site for dead internal links and orphan pages.

Method (the one that produced the 14 Dec 2026 baseline):
  1. every .html in this repo -> its live URL, fetched and kept in memory
  2. every <a href> that points at this host is resolved against the page URL
  3. each unique target is requested once; anything not 200 is a dead link
  4. a page with zero inbound internal links is an orphan

Exit code 1 when a dead link is found or an orphan appears outside the known
non-content set, so a scheduled run can gate on it.
"""
import os, re, sys, html, json
import time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit, unquote, urljoin, urlunsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://msalah3003-blip.github.io'
HOSTS = {'msalah3003-blip.github.io', 'www.msalah3003-blip.github.io'}
UA = {'User-Agent': 'Mozilla/5.0 (compatible; one-world-link-scan/1.0)'}

# Pages that are not navigable content: build fragments, Android WebView assets,
# OAuth plumbing, a one-off thanks page. Their being unlinked is not a defect.
NON_CONTENT = ('ai-sehha/_src/', 'android/app/src/main/assets/', 'data/tmp/',
               'oauth2callback/', 'shop/ar/alraqam-book/thanks/')
# Links that only exist inside JS string concatenation in a WebView asset page.
JS_ARTIFACTS = ('android/app/src/main/assets/',)

A_RE = re.compile(r'<a\b[^>]*?href\s*=\s*(["\'])(.*?)\1', re.I | re.S)


def pages():
    out = []
    for dp, dn, fn in os.walk(ROOT):
        if '.git' in dp.split(os.sep):
            continue
        for f in fn:
            if f.endswith('.html'):
                out.append(os.path.relpath(os.path.join(dp, f), ROOT).replace('\\', '/'))
    return sorted(out)


def page_url(rel):
    u = SITE + '/' + rel
    return u[:-len('index.html')] if rel == 'index.html' or rel.endswith('/index.html') else u


def fetch(url, attempts=3):
    code = 0
    for i in range(attempts):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
                return r.status, r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            code = e.code
            if code not in (429, 500, 502, 503, 504):
                return code, ''
        except Exception:
            code = 0
        time.sleep(2 + 3 * i)
    return code, ''


def status(url, attempts=3):
    """HTTP status of a URL. 429/5xx are retried with a pause; a status that stays
    429 or 0 is returned as-is and the caller treats it as unknown, not dead, so a
    rate-limited scan never reports phantom dead links."""
    code = 0
    for i in range(attempts):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
                return r.status
        except urllib.error.HTTPError as e:
            code = e.code
            if code not in (429, 500, 502, 503, 504):
                return code
        except Exception:
            code = 0
        time.sleep(2 + 3 * i)
    return code


def main():
    rels = pages()
    with ThreadPoolExecutor(4) as ex:
        fetched = dict(zip(rels, ex.map(lambda r: fetch(page_url(r)), rels)))
    live = {r: body for r, (code, body) in fetched.items()
            if code == 200 and 'noindex' not in body[:3000].lower()}

    url2rel = {}
    for r in live:
        url2rel[page_url(r)] = r
        url2rel[SITE + '/' + r] = r

    links = []
    for r, body in live.items():
        base = page_url(r)
        for m in A_RE.finditer(body):
            raw = html.unescape(m.group(2)).strip()
            if not raw or raw.startswith(('#', 'mailto:', 'tel:', 'javascript:', 'data:')):
                continue
            u = urlsplit(raw)
            if u.scheme in ('http', 'https'):
                if u.netloc not in HOSTS:
                    continue
                target = urlunsplit(('https', 'msalah3003-blip.github.io', unquote(u.path), u.query, ''))
            elif u.scheme:
                continue
            else:
                target = urljoin(base, raw)
            links.append((r, raw, target))

    targets = sorted({t for _, _, t in links})
    with ThreadPoolExecutor(4) as ex:
        codes = dict(zip(targets, ex.map(status, targets)))

    unknown = sorted(t for t, c in codes.items() if c in (0, 429))
    dead = [(s, h, t, codes[t]) for s, h, t in links
            if codes.get(t) not in (200, 0, 429) and not s.startswith(JS_ARTIFACTS)]

    inbound = {r: 0 for r in live}
    for s, h, t in links:
        r = url2rel.get(t)
        if r and r != s:
            inbound[r] += 1
    orphans = sorted(r for r, n in inbound.items() if n == 0 and not r.startswith(NON_CONTENT))

    print(f'live pages {len(live)} · internal links {len(links)} · unique targets {len(targets)}')
    if unknown:
        print(f'UNKNOWN (rate limited or unreachable, not counted as dead): {len(unknown)}')
    print(f'dead internal links: {len(dead)}')
    for s, h, t, c in dead:
        print(f'  {c} {s} -> {h}')
    print(f'orphans (content): {len(orphans)}')
    for o in orphans:
        print('  ' + o)
    return 1 if dead or orphans else 0


if __name__ == '__main__':
    sys.exit(main())
