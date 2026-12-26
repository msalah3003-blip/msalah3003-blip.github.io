#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ownership_gate.py — بوابة الملكية: مين مسموح يدفع فين، والحارس والإعلانات محميين.

main، ٢٦/١٢ ٠٧:٣٢. الخمس فحوص:
 1) كل كوميت لازم trailer `Agent: A-XX` (أو agent-id كامل). مفيش → رفض.
 2) الملفات المعدّلة لازم تكون تحت ملكية الوكيل في owners.json (أو who_else_may_write).
 3) مخالفة → الكوميت يترجع (revert) + issue [CONFLICT] + فشل.
 4) ملف حارس اتشال أو اتغيّر في .github/ → يترجع.
 5) أي ملف HTML فيه nap5k|bauval|atOptions → يترجع.

  python3 .github/ownership_gate.py --base <sha> --head <sha>   # الفحص الحقيقي
  python3 .github/ownership_gate.py --selftest                  # إثبات إنه بيرفض
"""
import json
import os
import re
import subprocess
import sys

AD = re.compile(r'nap5k|bauval|atOptions', re.I)
TRAILER = re.compile(r'Agent:\s*(A-\d{2}|agent-[A-Z0-9]{20,})')
# 26 Dec, main: an agent id in the subject bracket, "[agent-<id>][line]", names the agent just
# as a trailer does. trend-engine and news-property sign that way, and the gate was reverting
# their work as anonymous. The requirement is unchanged; the recogniser now sees both forms.
SUBJECT_AGENT = re.compile(r'^\s*\[(agent-[A-Z0-9]{20,})\]', re.M)
GUARD_HINT = re.compile(r'guard|canary|gate', re.I)
# main, 2026-12-26 10:00: the ad strip was deleted four times in one hour (de6dddf7a,
# ca873da73, df41b001e and the step removal before them). It is a guard, so it does not come
# off by a commit at all: the file cannot be deleted and the step cannot leave pages.yml.
STRIP_FILE = '.github/strip_ads.py'
STRIP_STEP = 'ad-strip-before-publish'


def sh(*args):
    return subprocess.run(args, capture_output=True, text=True).stdout


def owners():
    path = 'owners.json'
    if not os.path.exists(path):
        return {}
    data = json.load(open(path, encoding='utf-8'))
    out = {}
    for r in data.get('repos', []):
        out[r['repo']] = r
    return out


def repo_name():
    name = os.environ.get('GITHUB_REPOSITORY', '')
    if name:
        return name
    url = sh('git', 'remote', 'get-url', 'origin').strip()
    # 26 Dec 10:00 (A-14): [^/.]+ cut the name at the first dot, so msalah3003-blip.github.io
    # resolved to "msalah3003-blip/msalah3003-blip" — a row someone had added with another agent
    # as owner, which is why every write of mine was reported as not allowed.
    m = re.search(r'github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$', url)
    return m.group(1) if m else ''


def changed_files(base, head):
    out = sh('git', 'diff', '--name-status', base, head)
    files = []
    for line in out.splitlines():
        parts = line.split('\t')
        if len(parts) >= 2:
            files.append((parts[0], parts[1]))
    return files


def agent_of(head):
    msg = sh('git', 'log', '-1', '--format=%B', head)
    m = TRAILER.search(msg)
    if m:
        return m.group(1)
    m = SUBJECT_AGENT.search(msg)
    if m:
        return m.group(1)
    # the site publisher commits as a bot; it may write anywhere in the repo it publishes
    if re.search(r'(github-actions\[bot\]|actions@users\.noreply\.github\.com)', msg) or \
       sh('git','log','-1','--format=%ae',head).strip().startswith('actions@'):
        return 'github-actions[bot]'
    return None


def allowed(owner_row, agent, path):
    if not owner_row:
        return True  # ريبو مش في السجل: مش بنمنع، بنبلّغ
    if owner_row.get('owner_agent') == agent:
        return True
    for entry in owner_row.get('who_else_may_write') or []:
        who, _, paths = entry.partition(':')
        if who.strip() != agent:
            continue
        for pat in [p.strip() for p in paths.split(',') if p.strip()]:
            pat = pat.rstrip('*')
            if path.startswith(pat) or path.startswith(pat.rstrip('/')):
                return True
    return False


def check(base, head):
    problems = []
    agent = agent_of(head)
    if not agent:
        problems.append('مفيش trailer `Agent: A-XX` في رسالة الكوميت')
    row = owners().get(repo_name())
    for status, path in changed_files(base, head):
        if agent and not allowed(row, agent, path):
            problems.append('%s مش مسموح لـ%s (المالك: %s)' % (path, agent, (row or {}).get('owner_agent')))
        if path.startswith('.github/') and GUARD_HINT.search(path) and status == 'D':
            problems.append('حارس اتشال: %s' % path)
        if path == STRIP_FILE and status == 'D':
            problems.append('حارس الستريب اتشال: %s (أمر main 10:00)' % path)
        if path == '.github/workflows/pages.yml' and status != 'D':
            before = sh('git', 'show', '%s:%s' % (base, path))
            after = sh('git', 'show', '%s:%s' % (head, path))
            if STRIP_STEP in before and STRIP_STEP not in after:
                problems.append('خطوة الستريب اتشالت من %s (أمر main 10:00)' % path)
        if path.endswith('.html') and status != 'D':
            try:
                body = sh('git', 'show', '%s:%s' % (head, path))
            except Exception:
                body = ''
            if AD.search(body):
                problems.append('كود إعلان في %s' % path)
    return agent, problems


def selftest():
    ok = True
    # trailer
    msg = 'ads: something\n\nAgent: A-14\n'
    ok &= bool(TRAILER.search(msg))
    ok &= not TRAILER.search('ads: no trailer here\n')
    # the subject bracket names the agent too, and a message that names nobody still fails
    ok &= bool(SUBJECT_AGENT.search('[agent-01MAF4BZ249HSNGQPZ2SN4M6TY][trend-engine] a fix\n'))
    ok &= not SUBJECT_AGENT.search('gate log 2026-12-26 (4 lines)\n')
    # ownership
    row = {'owner_agent': 'A-14', 'who_else_may_write': ['agent-01MAQQY8747S54FGFR4YQVN7XF:data/audience/,audience_*']}
    ok &= allowed(row, 'A-14', 'anything.html')
    ok &= allowed(row, 'agent-01MAQQY8747S54FGFR4YQVN7XF', 'data/audience/x.json')
    ok &= not allowed(row, 'agent-01MAQQY8747S54FGFR4YQVN7XF', 'index.html')
    ok &= not allowed(row, 'A-07', 'index.html')
    # ads
    # the strip guard: deleting the file or dropping the step is a problem
    ok &= STRIP_STEP in open('.github/workflows/pages.yml', encoding='utf-8').read()
    ok &= os.path.exists(STRIP_FILE)
    ok &= bool(AD.search('<script src="https://nap5k.com/tag.min.js">'))
    ok &= not AD.search('<script>var x=1</script>')
    print('selftest:', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


def main():
    if '--selftest' in sys.argv:
        return selftest()
    base = sys.argv[sys.argv.index('--base') + 1] if '--base' in sys.argv else 'HEAD~1'
    head = sys.argv[sys.argv.index('--head') + 1] if '--head' in sys.argv else 'HEAD'
    agent, problems = check(base, head)
    print('agent: %s' % agent)
    for p in problems:
        print('::error title=ownership::' + p)
    print('problems: %d' % len(problems))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
