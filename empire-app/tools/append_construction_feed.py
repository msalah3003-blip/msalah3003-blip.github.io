#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Append entries to data/construction/feed.json — the one writer for the construction feed.

Why this exists: the construction lines can read this repository and open issues, but their token
cannot write files. Work that finished there was stuck. This script is the single writer: a line
submits one entry, the script validates it, appends it, and recomputes entry_count and
entries_sha256 so the feed's own integrity fields stay true.

Two ways in:
  1. A drop file: empire-app/data/construction/inbox/<anything>.json holding ONE entry object.
  2. A GitHub issue body that contains one fenced ```json block with the entry object
     (--from-issue N). That is the route a line without file-write access can actually use.

Entry keys, exactly these: date · at · source · title · produced_ar · changed_ar · open_ar · files
  date         YYYY-MM-DD (the day the work belongs to)
  at           ISO timestamp with offset, when it happened
  source       the line that produced it, e.g. «خط برمجة المساحات»
  title        one line, what changed
  produced_ar  list of strings: what was produced
  changed_ar   list of strings: what changed as a result
  open_ar      list of strings: what is still open
  files        list of repository paths the entry talks about

The integrity gate: entries_sha256 must equal sha256 of the compact JSON of the entries before the
append. If it does not, the script refuses and writes nothing — a feed whose checksum does not match
is not a feed to append to.

The checksum is this script's own output, never a number typed into the file by hand. A stored value
that disagrees with the entries is drift, and the only sanctioned repair is --repair-integrity, which
recomputes entry_count and entries_sha256 from the entries and writes them. Anything else editing that
field by hand puts a number in the file that the code checks and nobody generated.

Usage:
  append_construction_feed.py [--feed PATH] [--inbox DIR] [--from-issue N ...] [--repo owner/name] [--dry-run]
  append_construction_feed.py --repair-integrity [--feed PATH] [--dry-run]

--feed and --inbox default to this repository's own paths, resolved from where this file sits, so the
script works from any working directory and on a CI checkout.
"""
import argparse
import datetime
import glob
import hashlib
import json
import os
import re
import sys
import urllib.request

KEYS = ('date', 'at', 'source', 'title', 'produced_ar', 'changed_ar', 'open_ar', 'files')
LIST_KEYS = ('produced_ar', 'changed_ar', 'open_ar', 'files')
WRITER = 'خط التطبيق — كاتب فيد الإنشاء'


def entries_sha(entries):
    """The feed's own checksum: compact JSON, insertion order kept, no trailing newline."""
    return hashlib.sha256(json.dumps(entries, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')


def validate(e, where):
    problems = []
    if not isinstance(e, dict):
        return ['%s: not a JSON object' % where]
    missing = [k for k in KEYS if k not in e]
    if missing:
        problems.append('%s: missing %s' % (where, ', '.join(missing)))
    extra = [k for k in e if k not in KEYS]
    if extra:
        problems.append('%s: unexpected key(s) %s' % (where, ', '.join(extra)))
    if not re.match(r'^\d{4}-\d{2}-\d{2}$', str(e.get('date') or '')):
        problems.append('%s: date must be YYYY-MM-DD' % where)
    at = str(e.get('at') or '')
    if not re.match(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}', at):
        problems.append('%s: at must be an ISO timestamp' % where)
    for k in ('source', 'title'):
        if not str(e.get(k) or '').strip():
            problems.append('%s: %s is empty' % (where, k))
    for k in LIST_KEYS:
        v = e.get(k)
        if v is None:
            continue
        if not isinstance(v, list):
            problems.append('%s: %s must be a list' % (where, k))
            continue
        if k == 'files':
            # the feed carries files as objects: {"name", "file", "kind", "bytes", "url"}. A bare path
            # string is accepted too, but nothing else is.
            bad = [x for x in v if not (isinstance(x, str) or
                                        (isinstance(x, dict) and isinstance(x.get('file'), str)))]
            if bad:
                problems.append('%s: files items must be a path string or an object with a "file" string' % where)
        elif any(not isinstance(x, str) for x in v):
            problems.append('%s: %s must be a list of strings' % (where, k))
    return problems


def from_issue(repo, number, token):
    url = 'https://api.github.com/repos/%s/issues/%s' % (repo, number)
    req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + token,
                                              'Accept': 'application/vnd.github+json',
                                              'User-Agent': 'Mozilla/5.0'})
    d = json.loads(urllib.request.urlopen(req, timeout=30).read())
    body = d.get('body') or ''
    m = re.search(r'```json\s*(.*?)```', body, re.S | re.I)
    if not m:
        # This is the designed behaviour, not a broken workflow: an issue with no entry in it has
        # nothing to append. Say exactly that, so a red run reads as a refusal and not as a fault.
        sys.stderr.write(
            'REFUSED (by design): issue #%s (%s) is open but carries no fenced ```json block, '
            'so there is no entry to append. Nothing was written and the feed is unchanged. '
            'Add one fenced json block holding the entry object, then run this again.\n'
            % (number, (d.get('title') or '')[:40]))
        sys.exit(1)
    try:
        entry = json.loads(m.group(1))
    except json.JSONDecodeError as exc:
        sys.stderr.write(
            'REFUSED (by design): the ```json block in issue #%s is not valid JSON (%s at line %d). '
            'Nothing was written and the feed is unchanged.\n' % (number, exc.msg, exc.lineno))
        sys.exit(1)
    return entry, 'issue #%s (%s)' % (number, d.get('title', '')[:40])


def main():
    # Defaults are relative to THIS file, not to the shell's working directory and not to one
    # machine's absolute paths: the script runs on a CI runner whose checkout is somewhere else,
    # and it runs from a laptop whose clone is somewhere else again. An absolute default works in
    # exactly one place and dies with FileNotFoundError everywhere else.
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap = argparse.ArgumentParser()
    ap.add_argument('--feed', default=os.path.join(repo_root, 'empire-app/data/construction/feed.json'))
    ap.add_argument('--inbox', default=os.path.join(repo_root, 'empire-app/data/construction/inbox'))
    # repeatable: one run can take every open entry issue, so a scheduled run does not need one
    # dispatch per issue (and a forgotten dispatch cannot strand an entry)
    ap.add_argument('--from-issue', type=int, action='append', default=[])
    ap.add_argument('--repo', default='msalah3003-blip/msalah3003-blip.github.io')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--repair-integrity', action='store_true',
                    help='recompute entry_count and entries_sha256 from the entries and write them back; '
                         'the only sanctioned repair for a drifted checksum')
    args = ap.parse_args()

    feed = json.load(open(args.feed, encoding='utf-8'))
    entries = feed.get('entries') or []
    before_count = feed.get('entry_count')
    before_sha = feed.get('entries_sha256')

    real_sha = entries_sha(entries)
    print('before: entry_count=%s entries=%d entries_sha256=%s' % (before_count, len(entries), before_sha))

    if args.repair_integrity:
        # The repair runs the same computation the append runs, so the number that lands in the file
        # is the number this script produces, not one copied from a report.
        if before_sha == real_sha and before_count == len(entries):
            print('integrity already correct: entries=%d entries_sha256=%s (nothing to repair)'
                  % (len(entries), real_sha))
            return 0
        print('repair: entry_count %s -> %d, entries_sha256 %s -> %s'
              % (before_count, len(entries), before_sha, real_sha))
        feed['entry_count'] = len(entries)
        feed['entries_sha256'] = real_sha
        feed['generated_at'] = now_iso()
        feed['writer'] = WRITER
        if args.dry_run:
            print('dry run: nothing written')
            return 0
        with open(args.feed, 'w', encoding='utf-8') as f:
            json.dump(feed, f, ensure_ascii=False, indent=1)
        # read it back: the file on disk must verify against itself, or the repair did not land
        again = json.load(open(args.feed, encoding='utf-8'))
        check = entries_sha(again.get('entries') or [])
        if again.get('entries_sha256') != check or again.get('entry_count') != len(again.get('entries') or []):
            print('REPAIR FAILED: after writing, the file reads back as count %s sha %s'
                  % (again.get('entry_count'), again.get('entries_sha256')))
            return 3
        print('repaired and verified on disk: entry_count=%d entries_sha256=%s'
              % (again['entry_count'], again['entries_sha256']))
        return 0

    if before_sha != real_sha or before_count != len(entries):
        print('REFUSED: the feed is already inconsistent (stored sha %s, recomputed %s; stored count %s, actual %d). '
              'Nothing was appended. The checksum belongs to this script, so repair it with '
              '--repair-integrity, which recomputes it from the entries; never type it in by hand.'
              % (before_sha, real_sha, before_count, len(entries)))
        return 3

    incoming = []
    if args.from_issue:
        # in CI the run carries its own token; locally it comes from the vault
        token = os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN') or ''
        if not token:
            # local runs: the vault copy, looked up from HOME rather than from one machine's layout
            vault = os.path.expanduser('~/.vault/github-publishing-token-m-salah3003-2477cd/password')
            if os.path.exists(vault):
                token = open(vault).read().strip()
            else:
                raise SystemExit('--from-issue needs a token: set GITHUB_TOKEN (CI does this) or keep one '
                                 'in the vault at %s' % vault)
        for num in args.from_issue:
            e, where = from_issue(args.repo, num, token)
            incoming.append((e, where))
    for path in sorted(glob.glob(os.path.join(args.inbox, '*.json'))):
        incoming.append((json.load(open(path, encoding='utf-8')), path))

    if not incoming:
        print('nothing to append: no drop files in %s and no --from-issue' % args.inbox)
        return 0

    problems = []
    for e, where in incoming:
        problems += validate(e, where)
    if problems:
        for p in problems:
            print('REFUSED: ' + p)
        print('nothing written')
        return 2

    seen_at = {str(e.get('at')) for e in entries}
    appended = 0
    for e, where in incoming:
        if str(e.get('at')) in seen_at:
            print('skip (same at already in the feed): %s' % where)
            continue
        entries.append({k: e.get(k) for k in KEYS})
        seen_at.add(str(e.get('at')))
        appended += 1
        print('append: %s | %s | %s' % (e['date'], e['source'], e['title'][:60]))

    if not appended:
        print('nothing appended')
        return 0

    feed['entries'] = entries
    feed['entry_count'] = len(entries)
    feed['entries_sha256'] = entries_sha(entries)
    feed['generated_at'] = now_iso()
    feed['writer'] = WRITER

    print('after:  entry_count=%s entries=%d entries_sha256=%s generated_at=%s'
          % (feed['entry_count'], len(entries), feed['entries_sha256'], feed['generated_at']))
    print('appended %d of %d submitted' % (appended, len(incoming)))

    if args.dry_run:
        print('dry run: nothing written')
        return 0
    with open(args.feed, 'w', encoding='utf-8') as f:
        json.dump(feed, f, ensure_ascii=False, indent=1)
    done = os.path.join(args.inbox, 'done')
    os.makedirs(done, exist_ok=True)
    for path in glob.glob(os.path.join(args.inbox, '*.json')):
        os.replace(path, os.path.join(done, os.path.basename(path)))
    again = json.load(open(args.feed, encoding='utf-8'))
    if entries_sha(again.get('entries') or []) != again.get('entries_sha256'):
        print('WROTE A FEED THAT DOES NOT VERIFY: %s' % args.feed)
        return 3
    print('feed written and verified on disk; drop files moved to %s' % done)
    return 0


if __name__ == '__main__':
    sys.exit(main())
