#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ownership_gate.py — بوابة الملكية: مين مسموح يدفع فين، والحارس والإعلانات محميين.

main، ٢٦/١٢ ٠٧:٣٢. الخمس فحوص:
 1) كل كوميت لازم trailer `Agent: A-XX` (أو agent-id كامل). مفيش → رفض.
 2) الملفات المعدّلة لازم تكون تحت ملكية الوكيل في owners.json (أو who_else_may_write).
 3) مخالفة → الكوميت يترجع (revert) + issue [CONFLICT] + فشل.
 4) ملف حارس اتشال في .github/ → يترجع. وتعديل محتواه مسموح لمالكه بس.
 5) مسارات محمية (DENY): gen.py · owners.json · .github/ · sitemap* — تُفحص قبل المنحة.
 6) مفيش فحص لكود الإعلانات: مواقع جيت هاب بتاخد إعلانات بأمر محمد `259812050`،
    وقرار main #763 ألغى `agentmsg-01MARDS00SMJNEEHQ2V6CBE5FB`.

  python3 .github/ownership_gate.py --base <sha> --head <sha>   # الفحص الحقيقي
  python3 .github/ownership_gate.py --selftest                  # إثبات إنه بيرفض
"""
import fnmatch
import json
import os
import re
import subprocess
import sys

TRAILER = re.compile(r'Agent:\s*(A-\d{2}|agent-[A-Z0-9]{20,})')
# 2026-12-29 07:40Z (main): an order attributed to main must name the message it came from. Measured
# that morning: commit bc9f5a0abc set `cancel-in-progress: true`, wrote in the file "2026-12-29 07:50
# (main)", and no such message existed - it stopped the feed for two hours. So a commit that touches a
# `concurrency:` block must cite an order id, and a commit that attributes anything to main without one
# is refused. The ids in this repository look like agentmsg-<ULID> and chatevent-<ULID>.
ORDER_ID = re.compile(r'(agentmsg-[A-Z0-9]{20,}|chatevent-[A-Z0-9]{20,}|msg-[A-Z0-9]{20,})')
MAIN_CLAIM = re.compile(r'(أمر\s*(من\s*)?main|من:\s*main|main\'s order|per main|order from main)',
                        re.I)
CONCURRENCY_LINE = re.compile(r'^[+-]\s*cancel-in-progress:', re.M)
# main's own agent id: a commit it signs may name itself without an id.
MAIN_AGENT = 'agent-01MAJH4CMXQD5KR5FYMGNSYKAX'
# 26 Dec, main: an agent id in the subject bracket, "[agent-<id>][line]", names the agent just
# as a trailer does. trend-engine and news-property sign that way, and the gate was reverting
# their work as anonymous. The requirement is unchanged; the recogniser now sees both forms.
SUBJECT_AGENT = re.compile(r'^\s*\[(agent-[A-Z0-9]{20,})\]', re.M)
GUARD_HINT = re.compile(r'guard|canary|gate', re.I)
# 26 Dec: a push made with a workflow's GITHUB_TOKEN does not trigger workflows, so this gate never
# runs on one. Two token identities were also granted '*' in owners.json - every path - which is how
# a self-deleting workflow stripped 1296 files with nobody judging it. Token pushes keep writing site
# content, because the publishers need that, but they may not touch the guard, this gate, its
# registry, or any script: those are the paths that decide what everyone else may do.
TOKEN_EMAILS = ('actions@users.noreply.github.com', 'github-actions[bot]')
# 29 Dec, A-21: the repository owner's own GitHub account is not an agent and has no agent id to
# sign with. Every push made from that account was reverted for a missing trailer, which filled the
# board with [CONFLICT] issues and undid the owner's own publishes. The owner may write anywhere in
# their own repository, so the trailer rule does not apply to them.
OWNER_EMAILS = ('349231611+msalah3003-blip@users.noreply.github.com',)
TOKEN_DENY_PREFIX = ('.github/',)
TOKEN_DENY_EXACT = ('owners.json',)
TOKEN_DENY_SUFFIX = ('.py',)


def sh(*args):
    return subprocess.run(args, capture_output=True, text=True).stdout


def owners():
    path = 'owners.json'
    if not os.path.exists(path):
        return {}
    try:
        data = json.load(open(path, encoding='utf-8'))
    except Exception:
        # ٣٠/١٢: السجل مش مقروء (ملف مؤقت في اختبار، أو JSON مكسور) — البوابة ما تسقطش بسببه.
        # {} معناها "مفيش صف"، والمنع بيفضل شغال من جدول DENY اللي جوه الملف.
        return {}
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
    # 2026-12-27 (A-14): a file name with Arabic in it comes back from git quoted and
    # octal-escaped ("ala-ras-build/editorial/trend-\331\205..."), so the leading quote stopped
    # every prefix match and the gate refused a path its grant covers. Measured on commit 566e9dd:
    # the trend engine held the grant for ala-ras-build/editorial/ and was refused on every
    # non-ASCII file name in it. Ask git for raw names instead.
    out = sh('git', '-c', 'core.quotePath=false', 'diff', '--name-status', base, head)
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
    author = sh('git','log','-1','--format=%ae',head).strip()
    committer = sh('git','log','-1','--format=%ce',head).strip()
    if author in TOKEN_EMAILS or committer in TOKEN_EMAILS or \
       re.search(r'(github-actions\[bot\]|actions@users\.noreply\.github\.com)', msg):
        return 'github-actions[bot]'
    return None


def token_denied(path):
    if path in TOKEN_DENY_EXACT:
        return True
    if any(path.startswith(pfx) for pfx in TOKEN_DENY_PREFIX):
        return True
    return any(path.endswith(sfx) for sfx in TOKEN_DENY_SUFFIX)


# 2026-12-28 19:00 (main order, coordination#1459 thread): a grant that names a directory covers
# every file in it - allowed() is a prefix match - so it cannot express "this one file belongs to
# one agent". Four paths are worth saying out loud: gen.py builds every page, owners.json is the
# registry of grants itself, .github/ holds the guards, and a sitemap is what search engines read.
# Deny is checked before the grant and names who may still write. The publisher bot is exempt:
# every build regenerates sitemaps with the workflow token, and a deny that stops the build stops
# the site. Selftest covers both directions.
DENY = [
    ('ala-ras-build/gen.py', {'A-14', 'agent-01MAYKG8S6QVKKVHYQ2RPF75RY',
                              'agent-01MAQN0BFQZGTQ4FY8KG1AEMK3'}),
    ('owners.json', {'A-14', 'agent-01MAQN0BFQZGTQ4FY8KG1AEMK3'}),
    # 2026-12-28 19:38: بصمة الباني. الحارس بيقارن بنسخة المالك من الكوميتات الموقّعة، والملف
    # بديل مؤقت لحد أول كوميت من المالك — ومينفعش يكون هو نفسه بلا حماية.
    ('ala-ras-build/gen.py.sha256', {'A-14', 'agent-01MAYKG8S6QVKKVHYQ2RPF75RY',
                                     'agent-01MAQN0BFQZGTQ4FY8KG1AEMK3'}),
    ('.github/', {'A-14', 'agent-01MAN1KX8Q4ECPHZF1DPH49SP1', 'agent-01MAVAQEGFY027E91946DHW2GY',
                  'agent-01MAYKG8643C94FSDXBBDX2ZYV', 'agent-01MAQN0BFQZGTQ4FY8KG1AEMK3'}),
    ('sitemap*.xml', {'A-14', 'A-08', 'agent-01M9SJKDCYXAN7SS1GYZMKA83K',
                      'agent-01MAQN0BFQZGTQ4FY8KG1AEMK3'}),
    ('sitemap*.py', {'A-14', 'agent-01M9SJKDCYXAN7SS1GYZMKA83K',
                     'agent-01MAQN0BFQZGTQ4FY8KG1AEMK3'}),
]


def deny_hit(path, agent):
    """The deny pattern that stops this agent on this path, or ''. Empty means not denied."""
    base = path.rsplit('/', 1)[-1]
    for pat, ok in DENY:
        if path.startswith(pat) or fnmatch.fnmatch(base, pat) or fnmatch.fnmatch(path, pat):
            if agent not in ok:
                return pat
    return ''


def deny_pattern(path):
    """The DENY pattern this path matches, whatever the agent — '' when it is not protected."""
    base = path.rsplit('/', 1)[-1]
    for pat, _ok in DENY:
        if path.startswith(pat) or fnmatch.fnmatch(base, pat) or fnmatch.fnmatch(path, pat):
            return pat
    return ''


def allowed(owner_row, agent, path):
    if agent == 'github-actions[bot]':
        return not token_denied(path)
    if not owner_row:
        return True  # ريبو مش في السجل: مش بنمنع، بنبلّغ
    if deny_hit(path, agent):
        return False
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


def pusher(head):
    """Who actually pushed it: the author recorded on the commit, not the trailer it claims."""
    return sh('git', 'log', '-1', '--format=%an <%ae>', head).strip()


def parents(rev):
    return sh('git', 'rev-list', '--parents', '-n', '1', rev).split()[1:]


def commit_patch(rev):
    return sh('git', '-c', 'core.quotePath=false', 'show', '--format=', '-c', rev)


def commit_files(rev):
    """What one commit changed on its own (first-parent view)."""
    out = sh('git', '-c', 'core.quotePath=false', 'show', '--format=', '--name-status', rev)
    files = []
    for line in out.splitlines():
        parts = line.split('\t')
        if len(parts) >= 2:
            files.append((parts[0], parts[1]))
    return files


def merge_own_files(rev):
    """What a merge commit wrote itself: the combined diff against both parents.

    A clean merge writes nothing of its own and this is empty. A conflict resolution, or a merger
    editing a file the branch already touched, shows up here as a file that differs from both
    parents. This is a tree comparison, not a list of paths: the earlier path-set check let a merge
    rewrite a file the branch had touched, because the path was already in the set.
    """
    out = sh('git', '-c', 'core.quotePath=false', 'show', '--format=', '--name-status', '-c', rev)
    files = []
    for line in out.splitlines():
        parts = line.split('\t')
        if len(parts) >= 2:
            files.append((parts[0], parts[-1]))
    return files


def order_source_problems(rev, agent):
    """An order attributed to main must name the message it came from.

    main, 2026-12-29 07:40Z, after bc9f5a0abc: "any commit that changes `concurrency` must cite the
    order's message id, and any commit that attributes something to main without an id is refused."
    The rule reads the commit message and the patch, never the author's word.
    """
    out = []
    if agent == MAIN_AGENT:
        return out
    message = sh('git', 'log', '-1', '--format=%B', rev)
    if ORDER_ID.search(message):
        return out
    if MAIN_CLAIM.search(message):
        out.append('%s: الكوميت بينسب أمرًا لـmain من غير رقم رسالة (%s) — رقم الرسالة إلزامي'
                   % (rev[:9], 'agentmsg-…/chatevent-…'))
    patch = commit_patch(rev)
    files = [p for _, p in commit_files(rev)]
    if any(p.startswith('.github/workflows/') and p.endswith(('.yml', '.yaml')) for p in files) \
            and CONCURRENCY_LINE.search(patch):
        out.append('%s: الكوميت بيغيّر concurrency من غير رقم رسالة الأمر (%s)'
                   % (rev[:9], 'agentmsg-…/chatevent-…'))
    return out


def check_merge(base, head):
    """27 Dec, main (10:00Z): the gate judges a merge on the commits it brings, one by one.

    A merge commit introduces no content of its own, so it carries no trailer and is exempt.
    Each commit it brings must name its own agent, and that agent must be allowed every path that
    commit itself touched. Reading the merge commit's trailer instead is what let a merger sign
    another agent's work: ecb4ea96 on 27 Dec passed with `Agent: A-14` while its 1284 files were
    authored by an agent with no row in owners.json, and that `success` proved nothing.
    """
    problems = []
    row = owners().get(repo_name())
    everything = sh('git', 'rev-list', '%s..%s' % (base, head)).split()
    commits = [c for c in everything if len(parents(c)) <= 1]
    inner = [c for c in everything if len(parents(c)) > 1 and c != head]
    agents = []
    if not everything:
        problems.append('merge %s لا يجلب أي كوميت (base=%s) — مش هحكم على مدى فاضي'
                        % (head[:9], base[:9]))
    for c in commits:
        who = pusher(c)
        agent = agent_of(c)
        files = commit_files(c)
        if not agent:
            if any(e in who for e in OWNER_EMAILS):
                continue  # the repository owner's own account, not an agent
            problems.append('مفيش trailer `Agent: A-XX` في الكوميت %s — الدافع: %s' % (c[:9], who))
            continue
        agents.append(agent)
        problems.extend(order_source_problems(c, agent))
        for status, path in files:
            if not allowed(row, agent, path):
                hit = deny_hit(path, agent)
                problems.append('%s: %s %s لـ%s — الدافع: %s'
                                % (c[:9], path, ('محمي' if hit else 'مش مسموح') + (' (%s)' % hit if hit else ''),
                                   agent, who))
            if path.startswith('.github/') and GUARD_HINT.search(path) and status == 'D':
                problems.append('حارس اتشال في %s: %s — الدافع: %s' % (c[:9], path, who))
    # a merge inside the branch that writes content of its own (a conflict resolved there)
    for m in inner:
        own = merge_own_files(m)
        if own:
            problems.append('merge جوّه الفرع %s بيكتب محتوى بنفسه: %s'
                            % (m[:9], ', '.join(p for _, p in own[:3])))
    # and the merge commit itself, against both of its parents
    own = merge_own_files(head)
    if own:
        problems.append('الmerge %s بيكتب محتوى بنفسه (combined diff ضد الأبوين): %d ملف — أولهم: %s'
                        % (head[:9], len(own), ', '.join(p for _, p in own[:3])))
    return (','.join(sorted(set(agents))) or 'merge'), problems


def resolve_range(base, head):
    """Return an error string when the pushed range cannot be trusted.

    On workflow_dispatch `github.event.before` is empty, so the old gate saw an empty range, read
    it as "this merge brings nothing", and reverted a good merge. A boundary that is missing or
    does not name a commit that exists here is an error: the gate fails loudly and touches nothing.
    """
    def is_commit(rev):
        if not rev:
            return False
        out = subprocess.run(('git', 'rev-parse', '--verify', '--quiet', rev + '^{commit}'),
                             capture_output=True, text=True)
        return out.returncode == 0

    if not base or set(base) == {'0'}:
        return 'base فاضي — مفيش مدى أتحكم عليه (workflow_dispatch؟ لازم base صريح)'
    if not is_commit(base):
        return 'base مش مرجع لكوميت موجود في الريبو: %r' % (base,)
    if not head:
        return 'head فاضي'
    if not is_commit(head):
        return 'head مش مرجع لكوميت موجود في الريبو: %r' % (head,)
    return None


def registry_agents():
    """كل معرّف وكيل مسجّل في owners.json — صاحب صف أو ممنوح له مسار."""
    ids = set()
    for row in owners().values():
        if row.get('owner_agent'):
            ids.add(row['owner_agent'])
        for entry in row.get('who_else_may_write') or []:
            who = entry.partition(':')[0].strip()
            if who:
                ids.add(who)
    return ids


def unregistered_touch(rev):
    """وكيل مش مسجّل في owners.json بيمسّ owners.json أو .github/ — مرفوض قبل أي حاجة.

    ٣٠/١٢ ٠١:٥٠ (main): وكيل مجهول رجّع شغل غيره ٣ مرات. الرد مش ريفورت تاني — الرد إن
    كوميته ما يدخلش أصلاً على الملفين اللي بيحكموا الصلاحيات. التسجيل في owners.json هو
    السجل؛ معرّف مش موجود فيه = مش مسؤول عن أي مسار، فمينفعش يكتب في السجل نفسه.
    """
    agent = agent_of(rev)
    if not agent or agent == 'github-actions[bot]':
        return None
    reg = registry_agents()
    paths = [p for _, p in commit_files(rev)]
    hit = [p for p in paths if p == 'owners.json' or p.startswith('.github/')]
    if not reg:
        # ٣٠/١٢ ٠٢:٠١ (order agentmsg-01MB2405RYZDXJPPMW30MXM8AR): سجل مش مقروء = مفيش حكم
        # = ثقب. البوابة بتمنع، مش بتعدّي.
        if hit:
            return ('%s: owners.json مش مقروء أو فاضي — مفيش سجل، والمسارات المحمية مرفوضة (%s)'
                    % (rev[:9], ', '.join(hit[:3])))
        return None
    if agent in reg:
        return None
    if hit:
        return ('%s: وكيل غير مسجّل في owners.json (%s) بيلمس %s — مرفوض'
                % (rev[:9], agent, ', '.join(hit[:3])))
    return None


def check(base, head):
    problems = []
    who = pusher(head)
    # A-14, 2026-12-27 09:42: the gate must not judge its own commits. Its revert carried no
    # trailer, so the next run saw a trailerless commit and reverted the revert - which restores
    # the commit it had just removed and starts the same argument again. The tool is exempt.
    if 'ownership-gate@users.noreply.github.com' in who or \
       'ownership-gate@users.noreply.github.com' in sh('git', 'log', '-1', '--format=%ce', head):
        return 'ownership-gate', []
    # 27 Dec, main: a merge commit is exempt from the trailer; the commits it brings are judged
    # one by one, each against its own author and its own paths.
    if len(parents(head)) > 1:
        return check_merge(base, head)
    agent = agent_of(head)
    if not agent:
        problems.append('مفيش trailer `Agent: A-XX` في رسالة الكوميت — الدافع: %s' % who)
    unreg = unregistered_touch(head)
    if unreg:
        problems.append(unreg)
    problems.extend(order_source_problems(head, agent))
    row = owners().get(repo_name())
    for status, path in changed_files(base, head):
        if agent and not allowed(row, agent, path):
            hit = deny_hit(path, agent)
            problems.append('%s %s لـ%s — الدافع: %s'
                            % (path, ('محمي' if hit else 'مش مسموح') + (' (%s)' % hit if hit else ''),
                               agent, who))
        if path.startswith('.github/') and GUARD_HINT.search(path) and status == 'D':
            problems.append('حارس اتشال: %s — الدافع: %s' % (path, who))
    return agent, problems


def _git(*args, cwd=None):
    return subprocess.run(('git',) + args, cwd=cwd, capture_output=True, text=True)


def _write(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path) or root, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(text)


def selftest_merge():
    """27 Dec, main (10:15Z, extended 10:25Z): eight end-to-end cases on a throwaway repo.

    A merge that brings commits with the right trailers on their own paths passes; a commit whose
    path is outside its agent's grant inside a merge is refused; a commit with no trailer is
    refused; a path only the merge commit itself wrote is refused; and a direct push is judged
    exactly as it was before this rule.
    """
    import tempfile
    import shutil
    ok = True
    old_cwd = os.getcwd()
    old_repo = os.environ.get('GITHUB_REPOSITORY')
    tmp = tempfile.mkdtemp(prefix='gate-selftest-')
    good = 'agent-01MAQQY8747S54FGFR4YQVN7XF'
    try:
        os.environ['GITHUB_REPOSITORY'] = 'selftest/repo'
        os.chdir(tmp)
        g = lambda *a: _git(*a, cwd=tmp)
        g('init', '-q', '-b', 'main')
        g('config', 'user.name', 'selftest')
        g('config', 'user.email', 'selftest@example.invalid')
        _write(tmp, 'owners.json', json.dumps({'repos': [{
            'repo': 'selftest/repo', 'owner_agent': 'A-14',
            'who_else_may_write': [good + ':site/']}]}))
        _write(tmp, 'site/a.html', 'one\n')
        _write(tmp, 'site/b.html', 'one\n')
        _write(tmp, 'index.html', 'one\n')
        g('add', '-A')
        g('commit', '-q', '-m', 'base')
        c0 = g('rev-parse', 'HEAD').stdout.strip()

        def commit_on(branch, base, edits, trailer=True):
            g('checkout', '-q', '-B', branch, base)
            for rel, text in edits:
                _write(tmp, rel, text)
            g('add', '-A')
            body = 'selftest: %s\n' % ','.join(r for r, _ in edits)
            body += ('\nAgent: %s\n' % good) if trailer else '\n'
            g('commit', '-q', '-m', body)
            return g('rev-parse', 'HEAD').stdout.strip()

        def merge_into_main(branch, base):
            g('checkout', '-q', 'main')
            g('reset', '-q', '--hard', base)
            g('merge', '-q', '--no-ff', '-m', 'Merge branch %s' % branch, branch)
            return g('rev-parse', 'HEAD').stdout.strip()

        a1 = commit_on('pr1', c0, [('site/a.html', 'two\n')])
        commit_on('pr1', a1, [('site/b.html', 'two\n')])
        m1 = merge_into_main('pr1', c0)
        n = len(check(c0, m1)[1])
        ok &= (n == 0)
        print('selftest merge, right trailers on their own paths: %d problems' % n)

        commit_on('pr2', m1, [('index.html', 'two\n')])
        m2 = merge_into_main('pr2', m1)
        n = len(check(m1, m2)[1])
        ok &= (n > 0)
        print('selftest merge, a commit outside its grant inside a merge: %d problems' % n)

        # 29 Dec: a commit that attributes a change to main must name the message it came from.
        g('checkout', '-q', '-B', 'pr-claim', m2)
        _write(tmp, 'site/a.html', 'six\n')
        g('add', '-A')
        g('commit', '-q', '-m', 'site: a change per main\n\nAgent: %s\n' % good)
        c_claim = g('rev-parse', 'HEAD').stdout.strip()
        n = len(check(m2, c_claim)[1])
        ok &= (n > 0)
        print('selftest an order attributed to main without a message id: %d problems' % n)

        g('checkout', '-q', '-B', 'pr-cited', m2)
        _write(tmp, 'site/a.html', 'seven\n')
        g('add', '-A')
        g('commit', '-q', '-m', 'site: a change per main\n\nAgent: %s\nOrder: agentmsg-01MAZXE4ZBXWM6AYC1NJV68724\n' % good)
        c_cited = g('rev-parse', 'HEAD').stdout.strip()
        n = len(check(m2, c_cited)[1])
        ok &= (n == 0)
        print('selftest the same order with its message id: %d problems' % n)

        commit_on('pr3', m2, [('site/a.html', 'three\n')], trailer=False)
        m3 = merge_into_main('pr3', m2)
        n = len(check(m2, m3)[1])
        ok &= (n > 0)
        print('selftest merge, a commit with no trailer inside a merge: %d problems' % n)

        # the reviewer's case: a merge that rewrites a file the branch already touched. The old
        # path-set check passed it, because the path was already in the branch's set.
        commit_on('pr4', m3, [('site/a.html', 'five\n')])
        g('checkout', '-q', 'main')
        g('reset', '-q', '--hard', m3)
        g('merge', '-q', '--no-ff', '--no-commit', 'pr4')
        _write(tmp, 'site/a.html', 'six\n')
        g('add', '-A')
        g('commit', '-q', '-m', 'Merge branch pr4')
        m4 = g('rev-parse', 'HEAD').stdout.strip()
        n = len(check(m3, m4)[1])
        ok &= (n > 0)
        print('selftest merge, a merge that rewrites a branch file: %d problems' % n)

        # and a merge that writes a path no branch commit wrote at all
        commit_on('pr5', m4, [('site/b.html', 'seven\n')])
        g('checkout', '-q', 'main')
        g('reset', '-q', '--hard', m4)
        g('merge', '-q', '--no-ff', '--no-commit', 'pr5')
        _write(tmp, 'site/sneaked.html', 'x\n')
        g('add', '-A')
        g('commit', '-q', '-m', 'Merge branch pr5')
        m5 = g('rev-parse', 'HEAD').stdout.strip()
        n = len(check(m4, m5)[1])
        ok &= (n > 0)
        print('selftest merge, a path only the merge commit wrote: %d problems' % n)

        # workflow_dispatch: an empty or unknown boundary is an error, never a refusal, never a revert
        bad = resolve_range('', m5)
        ok &= (bad is not None)
        print('selftest empty base: %s' % ('error, nothing judged' if bad else 'PASSED (wrong)'))
        bad = resolve_range('no-such-ref-here', m5)
        ok &= (bad is not None)
        print('selftest unknown base: %s' % ('error, nothing judged' if bad else 'PASSED (wrong)'))
        bad = resolve_range(c0, m5)
        ok &= (bad is None)
        print('selftest real boundaries: %s' % ('accepted' if bad is None else 'refused (wrong)'))

        d1 = commit_on('main', m5, [('site/a.html', 'four\n')])
        n = len(check(m5, d1)[1])
        ok &= (n == 0)
        print('selftest direct push, right trailer: %d problems' % n)

        d2 = commit_on('main', d1, [('site/b.html', 'four\n')], trailer=False)
        n = len(check(d1, d2)[1])
        ok &= (n > 0)
        print('selftest direct push, no trailer: %d problems' % n)
    except Exception as exc:
        ok = False
        print('selftest merge: EXCEPTION %r' % (exc,))
    finally:
        os.chdir(old_cwd)
        if old_repo is None:
            os.environ.pop('GITHUB_REPOSITORY', None)
        else:
            os.environ['GITHUB_REPOSITORY'] = old_repo
        shutil.rmtree(tmp, ignore_errors=True)
    return ok



def selftest_quoted_paths():
    """2026-12-27 (A-14): a file name with Arabic in it must reach the ownership check unquoted.

    Commit 566e9dd was reverted on every ala-ras-build/editorial/trend-<arabic>.json although the
    grant covered that path: git answered with the name quoted and octal-escaped, so no prefix
    matched. This builds a throwaway repo with one such file and asserts the name comes back raw.
    """
    import shutil
    import subprocess
    import tempfile
    tmp = tempfile.mkdtemp()
    try:
        def git(*a):
            return subprocess.run(('git',) + a, cwd=tmp, capture_output=True, text=True).stdout.strip()
        git('init', '-q')
        git('config', 'user.email', 'selftest@example.invalid')
        git('config', 'user.name', 'selftest')
        open(os.path.join(tmp, 'a.txt'), 'w').write('1')
        git('add', 'a.txt')
        git('commit', '-qm', 'one')
        base = git('rev-parse', 'HEAD')
        name = 'trend-مشروعات-مياه.json'
        open(os.path.join(tmp, name), 'w').write('2')
        git('add', name)
        git('commit', '-qm', 'two')
        head = git('rev-parse', 'HEAD')
        old = os.getcwd()
        os.chdir(tmp)
        try:
            files = [path for _, path in changed_files(base, head)]
        finally:
            os.chdir(old)
        return any(path == name for path in files)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def selftest_authority():
    """2026-12-29 13:06 (main): the four cases, and none of them reads prose."""
    import shutil
    import tempfile
    ok = True
    old_cwd = os.getcwd()
    tmp = tempfile.mkdtemp(prefix='gate-authority-')
    me = 'agent-01M9SJKDCYXAN7SS1GYZMKA83K'
    order = 'Order: agentmsg-01MB0PY37T7EQTAAG5A9ADNBTK'
    try:
        os.chdir(tmp)
        g = lambda *a: _git(*a, cwd=tmp)
        g('init', '-q', '-b', 'main')
        g('config', 'user.email', 'x@example.com')
        g('config', 'user.name', 'x')
        _write(tmp, 'README.md', 'root')
        g('add', 'README.md')
        g('commit', '-qm', 'root')

        _n = [0]

        def registry_text():
            # السجل بيتقرا من الشجرة، فالكوميت اللي بيمسّ owners.json لازم يكتب سجل صالح
            # ومختلف كل مرة — وإلا الكوميت يطلع فاضي والاختبار بيقيس الكوميت اللي قبله.
            _n[0] += 1
            return json.dumps({'repos': [{'repo': 'selftest/repo', 'owner_agent': me,
                                          'who_else_may_write': []}], 'n': _n[0]})

        def commit(path, msg):
            _write(tmp, path, registry_text() if path == 'owners.json' else msg)
            g('add', path)
            g('commit', '-qm', msg)
            return g('rev-parse', 'HEAD').stdout.strip()

        trailer = 'subject\n\nAgent: %s\n' % me
        # 1. a permission path with no Order trailer -> reverted
        ok &= authority_action(commit('owners.json', trailer), me) == 'revert'
        # 2. the same path with a valid Order trailer -> passes
        ok &= authority_action(commit('owners.json', trailer + order + '\n'), me) == ''
        # 3. a content path with no trailer -> passes
        ok &= authority_action(commit('index.html', trailer), me) == ''
        # 4. the case that broke today: prose claiming main, no trailer, permission path -> reverted
        claim = trailer + '\u0628\u0623\u0645\u0631 main 29/12 12:27\n'
        ok &= authority_action(commit('.github/workflows/x.yml', claim), me) == 'revert'
        # 5. the repository owner's own commit on a permission path, no Order trailer -> passes
        g('config', 'user.email', OWNER_EMAILS[0])
        g('config', 'user.name', 'owner')
        ok &= authority_action(commit('owners.json', 'owner push 1\n\n'), '') == ''
        ok &= authority_action(commit('.github/workflows/y.yml', 'owner push 2\n\n'), '') == ''
        g('config', 'user.email', 'x@example.com')
        g('config', 'user.name', 'x')
        # 6. and an agent commit on the same path still gets reverted
        ok &= authority_action(commit('owners.json', trailer), me) == 'revert'
        # 7. الإعفاء للإنسان بس. دفع بحساب المالك ومعه `Agent:` = وكيل.
        g('config', 'user.email', OWNER_EMAILS[0])
        g('config', 'user.name', 'owner')
        ok &= authority_action(commit('.github/workflows/z.yml', trailer), me) == 'revert'
        ok &= authority_action(commit('owners.json', trailer + order + '\n'), me) == ''
        g('config', 'user.email', 'x@example.com')
        g('config', 'user.name', 'x')
        # 8. سجل مكسور: مفيش حكم = ثقب. `Order:` مش بينفع مع سجل مش مقروء.
        _write(tmp, 'owners.json', 'not json at all')
        g('add', 'owners.json')
        g('commit', '-qm', 'corrupt registry\n\nAgent: %s\n%s\n' % (me, order))
        ok &= authority_action(g('rev-parse', 'HEAD').stdout.strip(), me) == 'revert'
        # 9. سجل مش موجود خالص: نفس الرفض على المسارات المحمية.
        g('rm', '-q', 'owners.json')
        g('commit', '-qm', 'no registry')
        _write(tmp, '.github/workflows/w.yml', 'x')
        g('add', '.github/workflows/w.yml')
        g('commit', '-qm', 'touch a guard with no registry\n\nAgent: %s\n%s\n' % (me, order))
        ok &= authority_action(g('rev-parse', 'HEAD').stdout.strip(), me) == 'revert'
        print('selftest authority: %s' % ('PASS' if ok else 'FAIL'))
    finally:
        os.chdir(old_cwd)
        shutil.rmtree(tmp, ignore_errors=True)
    return ok


def selftest():
    ok = True
    # trailer
    msg = 'ads: something\n\nAgent: A-14\n'
    ok &= bool(TRAILER.search(msg))
    ok &= not TRAILER.search('ads: no trailer here\n')
    # the subject bracket names the agent too, and a message that names nobody still fails
    ok &= bool(SUBJECT_AGENT.search('[agent-01MAF4BZ249HSNGQPZ2SN4M6TY][trend-engine] a fix\n'))
    ok &= not SUBJECT_AGENT.search('gate log 2026-12-26 (4 lines)\n')
    # a token push writes site content but never the gate, its registry, or a script
    ok &= allowed({'owner_agent': 'A-14'}, 'github-actions[bot]', 'shop/index.html')
    ok &= not allowed({'owner_agent': 'A-14'}, 'github-actions[bot]', '.github/ownership_gate.py')
    ok &= not allowed({'owner_agent': 'A-14'}, 'github-actions[bot]', 'owners.json')
    ok &= not allowed({'owner_agent': 'A-14'}, 'github-actions[bot]', 'ala-ras-build/gen.py')
    # ownership
    row = {'owner_agent': 'A-14', 'who_else_may_write': ['agent-01MAQQY8747S54FGFR4YQVN7XF:data/audience/,audience_*']}
    ok &= allowed(row, 'A-14', 'anything.html')
    ok &= allowed(row, 'agent-01MAQQY8747S54FGFR4YQVN7XF', 'data/audience/x.json')
    ok &= not allowed(row, 'agent-01MAQQY8747S54FGFR4YQVN7XF', 'index.html')
    ok &= not allowed(row, 'A-07', 'index.html')
    ok &= selftest_merge()
    # a non-ASCII file name must survive git's listing unquoted (see selftest_quoted_paths)
    ok &= selftest_quoted_paths()
    ok &= selftest_authority()
    print('selftest:', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


# 2026-12-29 13:06 (main): a gate must not read prose. The first version of this rule looked for
# "an order attributed to main" in the message, and on its first live run it read a commit that was
# describing the incident as the incident itself. Wording is not evidence: a line that says an order
# was missing and a line that claims one look the same to a regex, and every word-based exemption is
# a hole with a name. The rule is one sentence with no language in it:
#
#   a commit that touches a path deciding who may write, and carries no `Order: agentmsg-…` /
#   `Order: chatevent-…` trailer, is reverted.
#
# The path is the judge. The trailer is the permit. Nothing else is read.
SENSITIVE = ('owners.json', '.github/ownership_gate.py', '.github/gen_guard.py',
             '.github/workflows/', 'board/rules.json', 'RULES.md')

ORDER_TRAILER = re.compile(r'^\s*Order:\s*((?:agentmsg|chatevent)-[A-Z0-9]{20,})\s*$', re.M)


def order_trailer(rev):
    """The commit's own permit: an `Order:` trailer naming the message it came from."""
    m = ORDER_TRAILER.search(sh('git', 'log', '-1', '--format=%B', rev))
    return m.group(1) if m else ''


WILDCARD_PASSES = []


def wildcard_entry(row, agent):
    """The grant row that carries `*` for this agent, or '' when the grant is narrower."""
    if not row or not agent:
        return ''
    for entry in row.get('who_else_may_write') or []:
        who, _, paths = entry.partition(':')
        if who.strip() == agent and any(p.strip() == '*' for p in paths.split(',')):
            return entry
    return ''


def authority_action(rev, agent):
    # ٣٠/١٢ (main): الوكيل اللي عنده `*` بيعدي على كل ملف — وده مقصود، بس لازم يتسجل.
    # كل مسار محمي في الكوميت بيتكتب في gate-wildcards.json، والوركفلو بيحطه في صف
    # gate-exits.jsonl. تسجيل مش منع، وبيحصل قبل أي `return` عشان مايفوتش كوميت عليه Order:.
    try:
        _row = owners().get(repo_name())
        if wildcard_entry(_row, agent):
            for _st, _p in commit_files(rev):
                _pat = deny_pattern(_p)
                if _pat:
                    WILDCARD_PASSES.append({'agent': agent, 'path': _p, 'pattern': _pat,
                                            'commit': rev})
    except Exception:
        pass
    """'revert' | '' - decided by the path and the trailer, never by the message's prose."""
    # the gate must never judge its own commits: its revert carries no order and reverting it would
    # restore the commit it just removed and start the same argument again.
    if 'ownership-gate@users.noreply.github.com' in sh('git', 'log', '-1', '--format=%ce', rev):
        return ''
    # ٢٩/١٢ ٢٠:٤٣ (main): المالك مش وكيل. كوميت من حساب محمد على مسار صلاحيات من غير Order
    # كان بيترجّع، والبوابة اللي بتمنع المالك من ملفاته عطل مش حماية. نفس OWNER_EMAILS اللي
    # بتُستخدم في فحص trailer الـAgent فوق، وبنفس المقارنة: على الدافع الحقيقي مش على الادعاء.
    # ٣٠/١٢ ٠٠:٤٥: ناشر الموقع (بوت الإكشنز) مش وكيل — كل بناء بيكتب sitemap.xml،
    # ومنع البوت بيوقف البناء ويوقف الموقع. مينفعش يترجع أبدًا.
    if agent == 'github-actions[bot]':
        return ''
    # ٣٠/١٢ ٠١:٥٠: الإعفاء ده لمحمد بنفسه — كوميت من حسابه **بلا أي هوية وكيل**.
    # كوميت من حسابه وفيه هوية وكيل (trailer أو وسم في العنوان) = وكيل بيدفع بحسابه،
    # وبيلاقي نفس القواعد. ده اللي كان بيخلي وكيل مجهول يرجّع شغل باسم المالك.
    if not agent and any(e in pusher(rev) for e in OWNER_EMAILS) and not TRAILER.search(
            sh('git', 'log', '-1', '--format=%B', rev)):
        return ''
    # ٣٠/١٢ ٠١:٥٢: وكيل غير مسجّل على `owners.json`/`.github/` مرفوض **قبل** فحص الـOrder،
    # لأن الـOrder سطر في رسالة الكوميت — أي وكيل يقدر يكتبه. الرفض لازم يسبق أي شيء يقدر يزوّره.
    if unregistered_touch(rev):
        return 'revert'
    if len(parents(rev)) > 1:
        return ''
    if order_trailer(rev):
        return ''
    # ٢٩/١٢ ٢٣:٢٠ (main): المنع يضيق لسؤال واحد — كوميت بيعدّل ملف **مملوك لوكيل تاني**
    # من غير `Order:` trailer. أي حاجة تانية بتتسجل وبتعدي: كوميتات المالك، كوميتات البوابة،
    # ملفات الكاتب نفسه، والملفات الجديدة. المنع على ملكية الملف (DENY) مش على "مسار حساس".
    # ٣٠/١٢ ٠٢:٠١ (order agentmsg-01MB2405RYZDXJPPMW30MXM8AR): الملكية في owners.json
    # مش إذن. المسار المحمي بيفضل محتاج `Order:` مهما كانت المنح — المنح بترجّع نفس
    # المسارات اللي الأمر ده اتشال عشانها.
    paths = [p for _, p in commit_files(rev)]
    foreign = [p for p in paths if deny_hit(p, agent or '')]
    if not foreign:
        return ''
    return 'revert'


def main():
    if '--selftest' in sys.argv:
        return selftest()
    base = sys.argv[sys.argv.index('--base') + 1] if '--base' in sys.argv else ''
    head = sys.argv[sys.argv.index('--head') + 1] if '--head' in sys.argv else ''
    error = resolve_range(base, head)
    if error:
        # exit 2 is "cannot judge": the workflow must fail loudly and revert nothing
        print('cannot judge: %s' % error)
        print('::error title=ownership::البوابة مش قادرة تحكم على الدفع ده (base=%r head=%r): %s'
              % (base, head, error))
        print('problems: -1')
        return 2
    try:
        agent, problems = check(base, head)
    except Exception as exc:
        print('cannot judge: exception %r' % (exc,))
        print('::error title=ownership::استثناء جوه البوابة — مش بحكم ومش برجّع حاجة: %r' % (exc,))
        print('problems: -1')
        return 2
    print('agent: %s' % agent)
    print('pusher: %s' % pusher(head))
    print('head: %s' % head)
    for p in problems:
        print('::error title=ownership::' + p)
    acts = []
    for rev in (sh('git', 'rev-list', '%s..%s' % (base, head)).split() if base else [head]):
        action = authority_action(rev, agent_of(rev))
        if action:
            acts.append((rev, action))
            print('authority-action: %s %s' % (action, rev))
    print('authority-revert: %d' % sum(1 for _, a in acts if a == 'revert'))
    print('authority-fail: %d' % sum(1 for _, a in acts if a == 'fail'))
    print('problems: %d' % len(problems))
    try:
        if WILDCARD_PASSES:
            json.dump(WILDCARD_PASSES[:100], open('gate-wildcards.json', 'w', encoding='utf-8'),
                      ensure_ascii=False)
            for w in WILDCARD_PASSES[:100]:
                print('wildcard-grant: %s %s' % (w['agent'], w['path']))
        elif os.path.exists('gate-wildcards.json'):
            os.remove('gate-wildcards.json')
    except Exception:
        pass
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
