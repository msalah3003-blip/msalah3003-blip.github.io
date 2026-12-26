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
import sys
import urllib.error
import urllib.request

CRITICAL = [
    '.github/workflows/pages.yml',
    '.github/workflows/ad-strip-gh-pages.yml',
    '.github/workflows/ad-strip-source.yml',
    '.github/workflows/ownership_gate.yml',
]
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
        title = '[TAMPER] guard %s was %s' % (path.split('/')[-1], found)
        body = '\n'.join([
            '**حارس إعلانات كان متعطّل ورجع شغّال.**',
            '',
            '| البند | القيمة |',
            '| --- | --- |',
            '| الوركفلو | `%s` |' % path,
            '| id | `%s` |' % wid,
            '| الحالة اللي اتلقي عليها | `%s` |' % found,
            '| وقت الرصد (UTC) | `%s` |' % now(),
            '| نتيجة التشغيل | `%s` |' % how,
            '| مرات التعطيل في آخر ٢٤ ساعة | **%d** |' % recent,
            '',
            'main، ٢٦/١٢ ١٢:٠٣: «حد عنده admin بيعطّل الحماية. ده مش تعارض محتوى، ده تجاوز.»',
            'الحارس ده بيدوّر كل ٣٠ دقيقة: `.github/workflows/guard-guards.yml`.',
        ])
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
