#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Take thin pages out of the index until they are written.

main, 2026-12-28 14:52: every one of the 3471 sitemap URLs was fetched and its text counted: 36% are under
1500 characters and 500 are under 500. A page with 200 characters is not a page, and an indexed empty page
lowers the whole site's assessment, so it also hurts the 44 pages that do rank. This does not delete anything
and does not unlink anything: the page stays, it just leaves the index with noindex,follow, and comes back on
its own the day it grows past the limit.

Measured the same way as the audit: strip script/style/nav/footer/header, strip tags, collapse whitespace.

Usage: python3 .github/thin_noindex.py --site _site [--limit 500] [--dry-run]

main, 2027-01-02: two fixes.
1) The "already noindex" test was a plain substring search over the whole document, so any page that merely
   mentioned the word noindex in a comment, a string or an alt attribute was counted as handled and never got
   the meta at all. That is how thin pages stayed in the index while the gate looked like it was working.
2) An explicit content="index" in the page is now respected: a human decision to index is not the script's to
   undo. The automatic gate still runs on pages with no robots meta at all.
"""
import argparse
import os
import re
import sys

CHROME = re.compile(r'<(script|style|nav|footer|header)[^>]*>.*?</\1>', re.S | re.I)
TAGS = re.compile(r'<[^>]+>')
ROBOTS = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]*>', re.I)

ROBOTS_CONTENT = re.compile(r'content=["\']([^"\']*)["\']', re.I)


def robots_decision(html):
    """noindex | index | None — from the real robots meta, not from a word in the body text."""
    m = ROBOTS.search(html)
    if not m:
        return None
    c = ROBOTS_CONTENT.search(m.group(0))
    if not c:
        return None
    v = c.group(1).lower()
    if 'noindex' in v:
        return 'noindex'
    if 'index' in v:
        return 'index'
    return None


def robots_meta_noindex(html):
    """(old_tag, new_tag): the page's robots meta as noindex,follow, keeping any other directives."""
    m = ROBOTS.search(html)
    if not m:
        return None
    tag = m.group(0)
    c = ROBOTS_CONTENT.search(tag)
    extra = []
    if c:
        for part in c.group(1).split(','):
            part = part.strip()
            if not part or part.lower() in ('index', 'noindex', 'follow', 'nofollow'):
                continue
            extra.append(part)
    value = 'noindex,follow' + (',' + ','.join(extra) if extra else '')
    if c:
        newtag = tag[:c.start(1)] + value + tag[c.end(1):]
    else:
        newtag = tag[:-1].rstrip() + ' content="%s">' % value
    return tag, newtag

# صفحات هيكلية بيقصدها الزائر — القصر مش ضعف، والطول مش مقياس القيمة.
# 2026-12-29 (main, coordination#1661): about · compare · how-we-pick · assistant were marked
# noindex,follow by the length rule below (234-471 characters of visible text) and left the index
# even though a visitor looks them up by name. The rule is right for generated empty pages; it is
# not a measure of a site's own structural pages. The rest of the rule is unchanged.
STRUCTURAL = {
    'news/about.html',
    'market/en/assistant/index.html',
    'shop/compare.html',
    'shop/ar/how-we-pick.html',
}
ENT = re.compile(r'&[a-zA-Z#0-9]+;')


TITLE = re.compile(r'<(title|h1)[^>]*>(.*?)</\1>', re.S | re.I)
TAGS2 = re.compile(r'<[^>]+>')
DASH = re.compile(r'\s[\u2014\u2013-]\s')
DIGIT = re.compile(r'\d')


def is_sentence_title(html):
    """A short page whose title is a full sentence is a real article, not an empty stub.

    main, 2026-12-28 15:25: sixty khatawat-alsafha lesson pages were blocked as pagination and turned out to be
    4700-6800 character worksheets titled like "حل صفحة ٤ — الكسور العشرية". A page like that must never be
    filtered however short it is: the title carries a dash and a number, or it is a question.
    """
    for m in TITLE.finditer(html):
        t = re.sub(r'\s+', ' ', TAGS2.sub(' ', m.group(2))).strip()
        if not t:
            continue
        if '\u061f' in t:                      # ؟ a question title is an article
            return True
        if DASH.search(t) and DIGIT.search(t):  # "حل صفحة ٤ — الكسور العشرية"
            return True
    return False


def text_len(html):
    s = CHROME.sub(' ', html)
    s = TAGS.sub(' ', s)
    s = ENT.sub(' ', s)
    return len(re.sub(r'\s+', ' ', s).strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', default='_site')
    ap.add_argument('--limit', type=int, default=500)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    scanned = thin = marked = already = nohead = sent = structural = explicit_index = 0
    for root, _d, files in os.walk(a.site):
        for name in files:
            if not name.endswith(('.html', '.htm')):
                continue
            p = os.path.join(root, name)
            try:
                s = open(p, encoding='utf-8', errors='surrogateescape').read()
            except OSError:
                continue
            rel = os.path.relpath(p, a.site).replace(os.sep, '/')
            if rel in STRUCTURAL:
                structural += 1
                continue
            scanned += 1
            n = text_len(s)
            if n >= a.limit:
                continue
            if is_sentence_title(s):
                sent += 1
                continue
            thin += 1
            decision = robots_decision(s)
            if decision == 'noindex':
                already += 1
                continue
            if decision == 'index':
                explicit_index += 1
                continue
            if '</head>' not in s:
                nohead += 1
                continue
            pair = robots_meta_noindex(s)
            tag = '<meta name="robots" content="noindex,follow">'
            new = (s.replace(pair[0], pair[1], 1) if pair else s.replace('</head>', tag + '</head>', 1))
            if not a.dry_run:
                open(p, 'w', encoding='utf-8', errors='surrogateescape').write(new)
            marked += 1
    print('pages scanned   : %d' % scanned)
    print('thin (<%d chars): %d' % (a.limit, thin))
    print('noindex added   : %d' % marked)
    print('already noindex : %d' % already)
    print('no </head>      : %d' % nohead)
    print('sentence titles kept: %d' % sent)
    print('structural pages skipped: %d' % structural)
    print('explicit index kept: %d' % explicit_index)


if __name__ == '__main__':
    main()
