#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""guard_guards.py — a guard for the guards.

main, 2026-12-26 12:03: «حد عنده admin بيعطّل الحماية. ده مش تعارض محتوى، ده تجاوز …
حارس للحراس: دورة كل ٣٠ دقيقة … أي واحد `disabled_manually` → `enable` فورًا + issue `[TAMPER]`
بالوقت والـid … وقيس كام مرة اتعطلوا في ٢٤ ساعة.»

What it does, in order:
 1. GET /repos/{repo}/actions/workflows and look at the four guards that keep ad code off the
    served site and keep every commit attributable.
 2. Any guard in a non-active state is re-enabled at once (PUT .../enable) and recorded.
 3. Every re-enable writes a [TAMPER] issue with the workflow id, the state it was found in, the
    time, and how many times the guards were found off in the last 24 hours.
 4. The ledger (data/guard-tamper.json) is what that count is computed from; the workflow commits
    it back.

Exit codes: 0 = every guard was active, 1 = something was found off (the run goes red on purpose:
a silently disabled guard is the failure mode this exists for).

Usage:  python3 .github/guard_guards.py [--dry-run]
Env:    GITHUB_TOKEN, GITHUB_REPOSITORY
"""
import datetime as dt
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

# main, 2026-12-26 12:39: «سيب ad-strip-source.yml مسح … خليه يتابع التلاتة الباقيين بس …
# وأي ملف جديد يضيفه في قائمة تلقائيًا.» So the core three are fixed, and any workflow whose
# name marks it as a guard is picked up from the live list without an edit here. ad-strip-source
# is deliberately not in the core list: it was deleted, and a guard that fails on a missing file
# teaches nothing.
CRITICAL = [
    '.github/workflows/pages.yml',
    '.github/workflows/ad-strip-gh-pages.yml',
    '.github/workflows/ownership_gate.yml',
]
# a file added later with one of these in its name is a guard too
GUARD_PATTERN = re.compile(r'(ad-strip|guard|ownership_gate|canary)', re.I)
LEDGER = pathlib.Path('data/guard-tamper.json')
API = 'https://api.github.com'


def call(method, path, token, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method)
    req.add_header('Authorization', 'Bearer ' + token)
    req.add_header('Accept', 'application/vnd.github+json')
    if data:
        req.add_header('Content-Type', 'application/json')
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as e:
        return e.code, {'error': e.read().decode()[:300]}


def now():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')


def load_ledger():
    if not LEDGER.exists():
        return []
    try:
        data = json.loads(LEDGER.read_text(encoding='utf-8'))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def main():
    dry = '--dry-run' in sys.argv
    token = os.environ.get('GITHUB_TOKEN', '')
    repo = os.environ.get('GITHUB_REPOSITORY', '')
    if not token or not repo:
        print('::error title=guards::GITHUB_TOKEN or GITHUB_REPOSITORY is missing')
        return 1

    status, data = call('GET', '/repos/%s/actions/workflows?per_page=100' % repo, token)
    if status != 200:
        print('::error title=guards::cannot read the workflow list (http %s) %s'
              % (status, data.get('error', '')))
        return 1
    by_path = {w.get('path'): w for w in data.get('workflows') or []}
    for path in list(by_path):
        if GUARD_PATTERN.search(path) and path not in CRITICAL and path.startswith('.github/workflows/'):
            CRITICAL.append(path)

    ledger = load_ledger()
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=24)
    off, missing, fixed = [], [], []

    for path in CRITICAL:
        w = by_path.get(path)
        if not w:
            missing.append(path)
            continue
        if w.get('state') == 'active':
            continue
        off.append((path, w.get('id'), w.get('state')))
        if dry:
            fixed.append((path, w.get('id'), 'dry-run'))
            continue
        st, _ = call('PUT', '/repos/%s/actions/workflows/%s/enable' % (repo, w.get('id')), token)
        entry = {'ts': now(), 'id': w.get('id'), 'path': path,
                 'found': w.get('state'), 'enable_http': st}
        ledger.append(entry)
        fixed.append((path, w.get('id'), 'http %s' % st))

    recent = 0
    for e in ledger:
        try:
            ts = dt.datetime.fromisoformat(e['ts'].replace('Z', '+00:00'))
        except Exception:
            continue
        if ts >= cutoff:
            recent += 1

    if not dry:
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        LEDGER.write_text(json.dumps(ledger[-200:], ensure_ascii=False, indent=1) + '\n',
                          encoding='utf-8')

    for path, wid, how in fixed:
        found = dict((p, s) for p, i, s in off).get(path, 'unknown')
        # main, 2026-12-26 12:07: «أي [TAMPER] جديد في الريبو العام يبقى سطر واحد بلا تفاصيل
        # (وقت + اسم الملف بس). التفاصيل في data/guard-tamper.json.» The public repo carries the
        # fact, not the forensics: the ledger holds the id, the state found and the enable result.
        title = '[TAMPER] %s was %s' % (path.split('/')[-1], found)
        body = '%s · %s · %s · details in data/guard-tamper.json' % (
            now(), path.split('/')[-1], found)
        if dry:
            print('[dry-run] would open: %s' % title)
            continue
        st, res = call('POST', '/repos/%s/issues' % os.environ.get('ISSUE_REPO', repo), token,
                       {'title': title, 'body': body})
        print('issue for %s -> http %s %s' % (path, st, res.get('html_url', '')))

    for path in missing:
        print('::warning title=guards::%s is not in the workflow list' % path)
    print('guards off: %d | re-enabled: %d | off in the last 24h: %d'
          % (len(off), len([f for f in fixed if f[2] != 'dry-run']), recent))
    return 1 if off else 0


if __name__ == '__main__':
    sys.exit(main())
