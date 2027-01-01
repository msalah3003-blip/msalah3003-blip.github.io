#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_quality_gate.py - write data/quality-gate.json from checks that actually ran.

Why this file exists: quality-gate.json was a hand-written snapshot from 10 December that the app
screen reads in four places. A file that says "verified" without a check having run is worse than a
missing file, so this writer only ever prints what it measured. A check that cannot run says
"not_running" and why; it never reports pass.

  python3 empire-app/tools/build_quality_gate.py [--out PATH] [--json]

Checks, in order:
  self_test          compliance_check.py --self-test (the gate's own cases)
  syntax             node --check over every <script> block in the app's index.html
  leak_markers       text that must never ship inside the APK
  superseded_values  model numbers a later revision replaced
  repo_vs_tree       the repo's screens against the build tree (android/tools/tree_diff.py)
  content_gate       the gate against a real draft and corpus. Needs a draft, so normally not_running.

Exit 0 when every check that could run passed, 1 when one failed, 3 when the writer itself could
not run.
"""
import argparse, io, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.normpath(os.path.join(HERE, '..'))
REPO = os.path.normpath(os.path.join(APP, '..'))
DATA = os.path.join(APP, 'data')
ASSETS = os.path.join(REPO, 'android', 'app', 'src', 'main', 'assets', 'index.html')
COMPLIANCE = os.path.join(DATA, 'compliance.json')
OUT_DEFAULT = os.path.join(DATA, 'quality-gate.json')

LEAK = ['"has_password_in_vault":false', 'اختبار موضع الشريط', 'app.local', '127.0.0.1',
        'window.__r(', 'harness_no_hub']
SUPERSEDED = {'160.662865': 'v3 concrete m3', '160.66': 'v3 concrete m3 (rounded)',
              '12341': 'v3 steel kg', '12,341': 'v3 steel kg (formatted)'}


def now_iso():
    return time.strftime('%Y-%m-%dT%H:%M:%S+02:00', time.localtime())


def run(cmd, timeout=90, cwd=None):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
        return p.returncode, (p.stdout or '') + (p.stderr or '')
    except FileNotFoundError:
        return 127, 'not found: %s' % cmd[0]
    except subprocess.TimeoutExpired:
        return 124, 'timed out after %ds' % timeout


def read(path):
    with io.open(path, encoding='utf-8') as f:
        return f.read()


def check_self_test():
    rc, out = run([sys.executable, os.path.join(HERE, 'compliance_check.py'), '--self-test'], 120, HERE)
    tail = [l for l in out.strip().splitlines() if l.strip()][-1:] or ['']
    if rc == 0:
        return 'pass', 'الفحوص الذاتية للبوابة عدّت: %s' % tail[0].strip()
    if rc == 127:
        return 'not_running', 'compliance_check.py مش موجود'
    return 'fail', 'الفحوص الذاتية للبوابة فشلت: %s' % tail[0].strip()


def check_syntax():
    if not os.path.exists(ASSETS):
        return 'not_running', 'مفيش نسخة من شاشات التطبيق في الريبو'
    s = read(ASSETS)
    blocks = re.findall(r'<script[^>]*>(.*?)</script>', s, re.S)
    tmp = '/tmp/_qg_gate.js'
    io.open(tmp, 'w', encoding='utf-8').write('\n;\n'.join(blocks))
    rc, out = run(['node', '--check', tmp], 120)
    if rc == 127:
        return 'not_running', 'node مش متاح على الجهاز اللي بيكتب الملف'
    if rc == 0:
        return 'pass', '%d بلوك سكربت اتفحصوا بـnode --check' % len(blocks)
    return 'fail', 'خطأ سينتاكس في شاشات التطبيق: %s' % out.strip().splitlines()[-1][:200]


def check_markers():
    if not os.path.exists(ASSETS):
        return 'not_running', 'مفيش نسخة من شاشات التطبيق في الريبو'
    s = read(ASSETS)
    hits = [m for m in LEAK if m in s]
    if hits:
        return 'fail', 'نصوص ممنوعة في الشاشات: %s' % ', '.join(hits)
    return 'pass', 'مفيش أي من %d علامة تسريب في شاشات التطبيق' % len(LEAK)


def check_superseded():
    if not os.path.exists(ASSETS):
        return 'not_running', 'مفيش نسخة من شاشات التطبيق في الريبو'
    s = read(ASSETS)
    hits = ['%s (%s)' % (k, v) for k, v in SUPERSEDED.items() if k in s]
    if hits:
        return 'fail', 'قيم اتستبدلت ولسه في الشل: %s' % ', '.join(hits)
    return 'pass', 'مفيش قيمة من %d قيمة قديمة في الشل' % len(SUPERSEDED)


def check_tree():
    tool = os.path.join(REPO, 'android', 'tools', 'tree_diff.py')
    tree = os.environ.get('BUILD_TREE', '')
    if not tree:
        return 'not_running', ('مفيش شجرة بناء معلنة (BUILD_TREE)، فمفيش مقارنة. '
                               'الريبو مرآة، والشجرة هي اللي gradle بيبني منها.')
    if not os.path.exists(tree):
        return 'not_running', 'الشجرة المعلنة مش موجودة: %s' % tree
    rc, out = run([sys.executable, tool, '--tree', tree], 120)
    line = [l for l in out.splitlines() if l.startswith('verdict')]
    if rc == 0:
        return 'pass', 'الشجرة مطابقة للريبو (%s)' % (line[0] if line else 'identical')
    if rc == 1:
        return 'fail', 'الشجرة مختلفة عن الريبو: %s' % (line[0] if line else 'DIFFERENT')
    return 'not_running', 'tree_diff مشتغلش: %s' % out.strip()[:160]


def check_content_gate(prev):
    last = (prev or {}).get('last_run_at')
    why = ('البوابة على المحتوى محتاجة مسودة وكوربس، ومحدش شغّلها الساعة دي. '
           'العدادات صفر لأن مفيش فحص اتحصل، مش لأن مفيش مشاكل.')
    if last:
        why += ' آخر تشغيل حقيقي للبوابة: %s.' % last
    return 'not_running', why


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=OUT_DEFAULT)
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()

    prev = None
    if os.path.exists(a.out):
        try:
            prev = json.load(io.open(a.out, encoding='utf-8'))
        except Exception:
            prev = None

    comp = {}
    if os.path.exists(COMPLIANCE):
        try:
            comp = json.load(io.open(COMPLIANCE, encoding='utf-8'))
        except Exception:
            comp = {}
    counts = comp.get('counts') or {}

    checks = []
    for cid, title, fn in [('self_test', 'الفحوص الذاتية للبوابة', check_self_test),
                           ('syntax', 'سينتاكس شاشات التطبيق', check_syntax),
                           ('leak_markers', 'نصوص ممنوع تطلع في التطبيق', check_markers),
                           ('superseded_values', 'قيم قديمة اتستبدلت', check_superseded),
                           ('repo_vs_tree', 'الريبو مقابل شجرة البناء', check_tree)]:
        state, detail = fn()
        checks.append({'id': cid, 'title_ar': title, 'state': state, 'detail_ar': detail})
    state, detail = check_content_gate(prev)
    checks.append({'id': 'content_gate', 'title_ar': 'بوابة المحتوى على مسودة حقيقية',
                   'state': state, 'detail_ar': detail})

    n = {'pass': 0, 'fail': 0, 'not_running': 0}
    for c in checks:
        n[c['state']] = n.get(c['state'], 0) + 1

    doc = {
        'schema': 'empire.quality-gate/1',
        'generated_at': now_iso(),
        'writer': 'empire-app/tools/build_quality_gate.py',
        'state': 'stop' if n['fail'] else 'ok',
        'state_reason_ar': ('فحص أو أكتر فشل: %s' % ', '.join(c['title_ar'] for c in checks if c['state'] == 'fail')
                            if n['fail'] else
                            '%d فحوص اشتغلت وعدّت، %d مش بتشتغل أصلًا (مكتوب ليه تحت).' % (n['pass'], n['not_running'])),
        'rules_total': counts.get('rules'),
        'rules_verified': counts.get('rules_verified'),
        'rules_source': 'empire-app/data/compliance.json (counts)',
        'corpus_size': None,
        'corpus_note_ar': 'مفيش كوربس مقروء في التشغيل ده، فالرقم مش موجود بدل ما يتقدّر.',
        'today': {'checked': 0, 'pass': 0, 'warn': 0, 'block': 0},
        'today_note_ar': 'البوابة على المحتوى متشغلتش في التشغيل ده، فالأصفار دي «مفيش فحص» مش «مفيش مشاكل».',
        'last_run_at': (prev or {}).get('last_run_at'),
        'last_run_note_ar': 'آخر تشغيل حقيقي لبوابة المحتوى، منقول من الملف السابق؛ التشغيل ده مش بيشغّلها.',
        'blocked': [],
        'blocked_note_ar': 'مفيش مسودة اتفحصت في التشغيل ده، فمفيش قائمة محجوبات. القائمة القديمة ما بتتنقلش.',
        'checks': checks,
        'counts': n,
    }
    with io.open(a.out, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
        f.write('\n')

    if a.json:
        print(json.dumps(doc, ensure_ascii=False, indent=1))
    else:
        print('quality-gate: %s | %d pass, %d fail, %d not_running -> %s'
              % (doc['state'], n['pass'], n['fail'], n['not_running'], a.out))
        for c in checks:
            print('  %-18s %-11s %s' % (c['id'], c['state'], c['detail_ar'][:110]))
    return 0 if n['fail'] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
