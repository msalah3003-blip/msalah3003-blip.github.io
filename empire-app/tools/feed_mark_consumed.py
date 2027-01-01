#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mark the issues whose entry is now in the feed: label `consumed`, comment, close.

Why: an open issue is not evidence that its entry was never read. Issues #4-#8 were consumed
successfully and stayed open, so a week of that would leave a pile of open issues that all worked,
and someone hunting a fault that is not there.

Usage: feed_mark_consumed.py <feed.json> <issue> [<issue> ...]
Exits non-zero if an issue could not be marked, so the run is red instead of silently unclear.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

repo = os.environ.get('GITHUB_REPOSITORY') or 'msalah3003-blip/msalah3003-blip.github.io'
token = os.environ.get('GITHUB_TOKEN') or ''
LABEL = 'consumed'
HDR = {'Authorization': 'Bearer ' + token, 'Accept': 'application/vnd.github+json',
       'User-Agent': 'Mozilla/5.0'}


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request('https://api.github.com' + path, data=data, headers=HDR, method=method)
    if data:
        req.add_header('Content-Type', 'application/json')
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
        return json.loads(raw) if raw else {}


def ensure_label():
    try:
        call('GET', '/repos/%s/labels/%s' % (repo, urllib.parse.quote(LABEL)))
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            raise
        call('POST', '/repos/%s/labels' % repo,
             {'name': LABEL, 'color': 'ededed', 'description': 'its entry is in the construction feed'})


def main():
    feed = json.load(open(sys.argv[1], encoding='utf-8'))
    count, sha = feed.get('entry_count'), feed.get('entries_sha256')
    nums = [int(x) for x in sys.argv[2:] if x.strip().isdigit()]
    if not nums:
        print('nothing to mark')
        return 0
    # A token without label rights still closes and comments; the label is the nicest of the three,
    # not the thing that makes the record true.
    try:
        ensure_label()
    except urllib.error.HTTPError as exc:
        print('note: could not create the label (%s); continuing with comment + close' % exc.code)
    failed = []
    for n in nums:
        try:
            try:
                call('POST', '/repos/%s/issues/%s/labels' % (repo, n), {'labels': [LABEL]})
            except urllib.error.HTTPError as exc:
                print('note: label on #%d refused (%s); continuing' % (n, exc.code))
            call('POST', '/repos/%s/issues/%s/comments' % (repo, n),
                 {'body': 'تم الاستهلاك: الإدخال بقى في `empire-app/data/construction/feed.json` '
                          '(entry_count = %s، entries_sha256 = %s). الـissue بيتقفل عشان «مفتوح» '
                          'مايبقاش معناه «ما دخلش».' % (count, sha)})
            call('PATCH', '/repos/%s/issues/%s' % (repo, n), {'state': 'closed', 'state_reason': 'completed'})
            print('consumed: #%d' % n)
        except urllib.error.HTTPError as exc:
            print('FAILED to mark #%d: %s %s' % (n, exc.code, exc.read()[:200]))
            failed.append(n)
    if failed:
        print('could not mark: %s' % failed)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
