#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_ops_log.py - the operations log: who writes each served record, and when it last happened.

The founding reference Mohamed sent on 12 December lists «سجل العمليات» among the criteria an
automated system has to meet. This is that log, and it exists because of a concrete failure: served
files described acts nobody performed (`queue-facebook.json`, `queue-social.json`, `queue-manual.json`,
`quality-gate.json`, `construction.json`, `landscape.json`), and nothing on any screen showed it.

The source is never this script's memory. Three sources, each with its own state:
  git        the last commit that touched the path (`git log -1 --format=%cI -- <path>`)
  workflows  the last GitHub Actions run for the repository (API, read-only)
  writers    the `WRITERS.md` table: file -> writer

A row is red for either reason, and the two are separate:
  no_writer     the file is fetched by the app and has no row in WRITERS.md. This is the original
                defect: a record nobody owns. It is red whatever its age.
  stale         it has a writer row, and its last commit is older than its window.

If a source cannot be read, the affected field is `not_measured` with the reason. A field that could
not be measured is never shown as green.

  python3 empire-app/tools/build_ops_log.py [--out PATH] [--json]
  exit 0 = nothing red, 1 = at least one red row, 3 = the writer itself could not run
"""
import argparse, io, json, os, re, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.normpath(os.path.join(HERE, '..'))
REPO = os.path.normpath(os.path.join(APP, '..'))
DATA = os.path.join(APP, 'data')
WRITERS = os.path.join(DATA, 'WRITERS.md')
ASSETS = os.path.join(REPO, 'android', 'app', 'src', 'main', 'assets', 'index.html')
OUT_DEFAULT = os.path.join(DATA, 'ops-log.json')

# freshness window per served record, in hours. Anything not listed gets DEFAULT_WINDOW.
WINDOWS = {
    'channel-stats.json': 3, 'stages.json': 3, 'plan2.json': 3, 'queue-blogs.json': 3,
    'property-publications.json': 3, 'channels-registry.json': 3, 'quality-gate.json': 6,
    'production-line.json': 6, 'feed.json': 6, 'today.json': 6, 'articles.json': 28,
    'numbers-history.json': 30, 'channel-stats-history.json': 6, 'gaps.json': 12,
    'gap-runs.json': 12, 'evolution.json': 12, 'compliance.json': 168, 'ops-log.json': 3,
}
# 28 hours, not 24 (Main, 13 December): a writer that lands an hour late is not a stopped writer,
# and a red that stays red for being slightly late teaches everyone to ignore red.
DEFAULT_WINDOW = 28

# Paths the screens ask for but do not need: a second URL tried only when the first fails, or a
# state file whose absence the screen already handles in words. They are not records and are not
# red. Every entry here is a decision written down, not a silence.
OPTIONAL = {}  # empty on purpose: the four entries that lived here were wrong paths in the
               # screens, fixed on 13 December, not records that needed writing

# Not every record is on a clock. These are the states that are neither green-by-freshness nor red:
# red means a line is cut, and nothing else (Main, 13 December). Each entry says which it is.
EVENT_DRIVEN = {
    'empire-app/data/products.json': 'بيتحدث لما منتج أو سعر يتغير — حدث، مش ساعة',
}
STOPPED_BY_ORDER = {
    'empire-app/status/plan4.json': 'موقوف بأمر — ممنوع يتلمس من غير أمر صريح',
}
EXTERNAL = {
    'data/published.json': 'مفيش سكربت في الريبو بيكتبه؛ بيتغذى من برّه الريبو',
    'empire-app/f/5ff76c8ac0e01bc44da6570841859bb1/p.json': 'اتدمج بإيد؛ مفيش سكربت في الريبو بيكتبه',
    'empire-app/status/register.json': 'بيتغذى من برّه الريبو؛ build_compliance.py بيقراه كمدخل بس',
}


def now_iso():
    return time.strftime('%Y-%m-%dT%H:%M:%S+02:00', time.localtime())


def run(cmd, timeout=60, cwd=REPO):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
        return p.returncode, (p.stdout or '') + (p.stderr or '')
    except FileNotFoundError:
        return 127, 'not found: %s' % cmd[0]
    except subprocess.TimeoutExpired:
        return 124, 'timed out'
    except Exception as e:  # noqa: BLE001 - the log must record a broken source, not crash on it
        return 1, str(e)


# ---------------------------------------------------------------- sources

def read_writers():
    """Return {basename-or-relative-path: writer text} from the WRITERS.md table."""
    if not os.path.exists(WRITERS):
        return None, 'WRITERS.md مش موجود في %s' % WRITERS
    rows = {}
    for line in io.open(WRITERS, encoding='utf-8').read().splitlines():
        if not line.startswith('|'):
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if len(cells) < 2 or cells[0] in ('الملف', '---') or set(cells[0]) <= set('-: '):
            continue
        names = cells[0].replace('`', '')
        writer = cells[1].replace('**', '')
        for part in re.split(r'·', names):
            part = part.strip()
            part = re.sub(r'\s*\(.*?\)\s*', '', part).strip()
            if part:
                rows[part] = writer
    if not rows:
        return None, 'جدول WRITERS.md مقروء بس مفيش صفوف فيه'
    return rows, None


def read_git():
    rc, out = run(['git', 'rev-parse', '--is-inside-work-tree'])
    if rc != 0 or 'true' not in out:
        return None, 'مفيش مستودع git مقروء من %s' % REPO
    rc2, sh = run(['git', 'rev-parse', '--is-shallow-repository'])
    if rc2 == 0 and sh.strip() == 'true':
        # depth-1 history answers every path with the tip commit, so every file would look new.
        # Refusing the source is the only honest answer; fetch-depth: 0 in the workflow fixes it.
        return None, ('المستودع shallow (depth 1)، فـgit log بيرجّع نفس الكوميت لكل مسار وكل الملفات '
                      'تبان جديدة. المصدر ده مش مقيس لحد ما الـcheckout يجيب التاريخ كامل')
    return True, None


def last_commit(path):
    rc, out = run(['git', 'log', '-1', '--format=%cI|%h|%s', '--', path])
    line = out.strip().splitlines()[0] if out.strip() else ''
    if rc != 0 or not line or '|' not in line:
        return None
    at, sha, subject = line.split('|', 2)
    return {'at': at, 'sha': sha, 'subject': subject[:160]}


def read_workflows():
    """The last workflow run per workflow name, read-only. No token -> not measured."""
    tok = os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN') or ''
    if not tok:
        return None, 'مفيش توكن قراءة للـworkflow runs في البيئة (GITHUB_TOKEN)، فالمصدر ده مش مقيس'
    url = 'https://api.github.com/repos/msalah3003-blip/msalah3003-blip.github.io/actions/runs?per_page=30'
    try:
        req = urllib.request.Request(url, headers={'Authorization': 'Bearer %s' % tok,
                                                   'Accept': 'application/vnd.github+json',
                                                   'User-Agent': 'ops-log'})
        with urllib.request.urlopen(req, timeout=25) as r:
            d = json.loads(r.read().decode('utf-8'))
    except Exception as e:  # noqa: BLE001
        return None, 'قراءة الـworkflow runs فشلت: %s' % str(e)[:120]
    out = {}
    for w in d.get('workflow_runs') or []:
        name = w.get('name') or w.get('path') or '?'
        if name in out:
            continue
        out[name] = {'at': w.get('updated_at') or w.get('created_at'),
                     'conclusion': w.get('conclusion'), 'event': w.get('event'),
                     'html_url': w.get('html_url')}
    return out, None


# ---------------------------------------------------------------- what the app fetches

def app_fetches():
    """The JSON paths the app's screens read, taken only from full URLs written in the screens.

    A bare filename in the screens is a path the code builds from a variable, and guessing its
    directory is how an inventory gets a wrong answer (the lesson already recorded in WRITERS.md).
    So this reads the URLs, nothing else.
    """
    if not os.path.exists(ASSETS):
        return None, 'مفيش نسخة من شاشات التطبيق في الريبو'
    s = io.open(ASSETS, encoding='utf-8').read()
    found = set(re.findall(r"https://msalah3003-blip\.github\.io/([A-Za-z0-9_\-./]+\.json)", s))
    return sorted(found), None


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=OUT_DEFAULT)
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()

    writers, writers_err = read_writers()
    git_ok, git_err = read_git()
    flows, flows_err = read_workflows()
    fetched, fetched_err = app_fetches()

    rows = []
    seen = set()

    def add_row(rel):
        if rel in seen:
            return
        seen.add(rel)
        base = os.path.basename(rel)
        writer = None
        if writers:
            writer = writers.get(base) or writers.get(rel)
            if writer is None:
                for key, val in writers.items():
                    if '…' in key:
                        pre, suf = key.split('…', 1)
                        if pre in rel and rel.endswith(suf):
                            writer = val
                            break
        kind = 'authored' if (writer and 'بإيد' in writer) else 'generated'
        w = None if kind == 'authored' else WINDOWS.get(base, DEFAULT_WINDOW)
        row = {
            'file': rel,
            'writer': writer,
            'in_writers_md': bool(writer),
            'window_hours': w,
            'last_commit_at': None,
            'last_commit_sha': None,
            'age_hours': None,
            'state': 'not_measured',
            'reason_ar': '',
        }
        if git_ok:
            c = last_commit(rel)
            if c:
                row['last_commit_at'] = c['at']
                row['last_commit_sha'] = c['sha']
                try:
                    import datetime as _dt
                    t = _dt.datetime.fromisoformat(c['at'])
                    now = _dt.datetime.now(t.tzinfo or _dt.timezone.utc)
                    row['age_hours'] = round((now - t).total_seconds() / 3600.0, 1)
                except Exception:  # noqa: BLE001
                    row['age_hours'] = None
        if rel in STOPPED_BY_ORDER:
            row['state'] = 'stopped_by_order'
            row['reason_ar'] = STOPPED_BY_ORDER[rel]
        elif rel in EVENT_DRIVEN:
            row['state'] = 'event_driven'
            row['reason_ar'] = EVENT_DRIVEN[rel]
        elif rel in EXTERNAL:
            row['state'] = 'external'
            row['reason_ar'] = EXTERNAL[rel] + (' — آخر تحديث %s' % row['last_commit_at'][:10] if row['last_commit_at'] else '')
        elif rel in OPTIONAL:
            row['state'] = 'optional'
            row['reason_ar'] = OPTIONAL[rel]
        elif not os.path.exists(os.path.join(REPO, rel)):
            row['state'] = 'missing'
            row['reason_ar'] = 'الشاشة بتطلب المسار ده ومفيش ملف منشور عليه، فالرقم اللي بتعرضه مش من ملف'
        elif not writer:
            row['state'] = 'no_writer'
            row['reason_ar'] = 'التطبيق بيقرا الملف ده ومفيش له صف في WRITERS.md، فمحدش مسؤول عنه'
        elif not git_ok:
            row['state'] = 'not_measured'
            row['reason_ar'] = 'الكاتب معروف بس عمر آخر كتابة مش مقيس: %s' % (git_err or 'git مش متاح')
        elif row['age_hours'] is None:
            row['state'] = 'not_measured'
            row['reason_ar'] = 'مفيش كوميت مسجّل للمسار ده، فمفيش عمر يتقاس'
        elif kind == 'authored':
            row['state'] = 'ok'
            row['reason_ar'] = 'مكتوب بإيد، آخر تعديل %s ساعة — مفيش نافذة تجديد عليه' % row['age_hours']
        elif row['age_hours'] > w:
            row['state'] = 'stale'
            row['reason_ar'] = 'آخر كتابة %s ساعة، والنافذة %d ساعة' % (row['age_hours'], w)
        else:
            row['state'] = 'ok'
            row['reason_ar'] = 'آخر كتابة %s ساعة، والنافذة %d ساعة' % (row['age_hours'], w)
        rows.append(row)

    for rel in (fetched or []):
        add_row(rel)
    if writers:
        for name in writers:
            if '…' in name:
                continue
            for base in ('empire-app/data/', 'empire-app/status/', 'data/posts/', ''):
                cand = base + name
                if os.path.exists(os.path.join(REPO, cand)):
                    add_row(cand)
                    break
            else:
                # named in the table but the path does not resolve from the repo root
                add_row(name)

    counts = {'ok': 0, 'stale': 0, 'no_writer': 0, 'missing': 0, 'not_measured': 0, 'optional': 0,
              'event_driven': 0, 'stopped_by_order': 0, 'external': 0}
    for r in rows:
        counts[r['state']] = counts.get(r['state'], 0) + 1
    rows.sort(key=lambda r: ({'no_writer': 0, 'missing': 1, 'stale': 2, 'not_measured': 3,
                              'external': 4, 'optional': 5, 'stopped_by_order': 6,
                              'event_driven': 7, 'ok': 8}.get(r['state'], 9),
                             r['file']))

    doc = {
        'schema': 'empire.ops-log/1',
        'generated_at': now_iso(),
        'writer': 'empire-app/tools/build_ops_log.py',
        'sources': {
            'git': {'state': 'ok' if git_ok else 'not_measured', 'detail_ar': git_err or 'آخر كوميت لكل مسار من git log'},
            'workflows': {'state': 'ok' if flows else 'not_measured',
                          'detail_ar': flows_err or '%d workflow، آخر تشغيل لكل واحد' % len(flows),
                          'runs': flows or {}},
            'writers_md': {'state': 'ok' if writers else 'not_measured',
                           'detail_ar': writers_err or '%d صف في جدول الكتاب' % len(writers)},
            'app_fetches': {'state': 'ok' if fetched else 'not_measured',
                            'detail_ar': fetched_err or '%d مسار JSON بتقراه الشاشات' % len(fetched)},
        },
        'counts': counts,
        'state': 'stop' if (counts['no_writer'] or counts['stale'] or counts['missing']) else 'ok',
        'rule_ar': ('أحمر لحاجتين مختلفتين: ملف بتقراه الشاشات ومالوش صف في WRITERS.md (محدش مسؤول عنه)، '
                    'أو ملف له كاتب وآخر كتابة ليه عدّت نافذته. اللي مصدره مش مقروء بيتكتب «مش مقيس»، '
                    'ومش بيتحسب أخضر.'),
        'rows': rows,
    }
    with io.open(a.out, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write('\n')

    if a.json:
        print(json.dumps(doc, ensure_ascii=False, indent=1))
    else:
        print('ops-log: %s | ok %d, stale %d, no_writer %d, missing %d, not_measured %d, optional %d -> %s'
              % (doc['state'], counts['ok'], counts['stale'], counts['no_writer'],
                 counts['missing'], counts['not_measured'], counts['optional'], a.out))
        for r in rows:
            if r['state'] != 'ok':
                print('  %-11s %-52s %s' % (r['state'], r['file'][:52], r['reason_ar'][:90]))
    return 0 if doc['state'] == 'ok' else 1


if __name__ == '__main__':
    sys.exit(main())
