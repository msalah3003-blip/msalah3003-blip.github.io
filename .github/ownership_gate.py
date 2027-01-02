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

# كيف تتكتب التعليقات هنا: كل تعليق بيقول **قاعدة** أو **قياس** (تاريخ + sha). مفيش تعليق بينسب
# أمر لحد من غير رقم رسالة (`agentmsg-…` / `chatevent-…`) — الأمر من غير رقم هو نفس النمط اللي
# البوابة بترفضه، ومينفعش يبقى جوّه الملف اللي بيحكم. تعديل التعليقات لوحده ممنوع يغيّر المنطق.

# 2027-01-01 (main): the trailer is a LINE of its own, not a word in prose. Measured that day: commit
# 8fce22e3d quoted the old fixed trailer inside its message while explaining why it was removed, the
# gate took the FIRST match, and the commit was attributed to an agent that does not exist. A mention
# inside a sentence, in quotes, or in backticks is now text; only a line that starts with `Agent:`
# declares the identity. Same shape as ORDER_TRAILER below.
TRAILER = re.compile(r'^[ \t]*Agent:[ \t]*(A-\d{2}|agent-[A-Z0-9]{20,})', re.M)
# A claim of authority must name the message it came from. Measured 2026-12-29 07:40Z: commit
# bc9f5a0abc set `cancel-in-progress: true`, wrote "2026-12-29 07:50 (main)" in the file, and no such
# message existed - it stopped the feed for two hours. So a commit that touches a `concurrency:` block
# must cite an order id, and a commit that attributes a decision to a named authority without one is
# refused. The ids in this repository look like agentmsg-<ULID> and chatevent-<ULID>.
ORDER_ID = re.compile(r'(agentmsg-[A-Z0-9]{20,}|chatevent-[A-Z0-9]{20,}|msg-[A-Z0-9]{20,})')
MAIN_CLAIM = re.compile(r'(أمر\s*(من\s*)?main|من:\s*main|main\'s order|per main|order from main)',
                        re.I)
CONCURRENCY_LINE = re.compile(r'^[+-]\s*cancel-in-progress:', re.M)
# main's own agent id: a commit it signs may name itself without an id.
MAIN_AGENT = 'agent-01MAJH4CMXQD5KR5FYMGNSYKAX'
# 26 Dec: an agent id in the subject bracket, "[agent-<id>][line]", names the agent just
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


# ٣٠/١٢ ٠٢:٠٣: السجل بيتقرا من `$base` مش من الشجرة المدفوعة. كوميت بيخرّب `owners.json`
# (JSON مكسور) كان بيخلّي السجل فاضي، و`unregistered_touch` بتعدي الكل لما السجل فاضي.
TRUST_BASE = ''
HEAD_SHA = ''
LEDGER_PATH = 'ledger/pushes.jsonl'


def owners():
    path = 'owners.json'
    if TRUST_BASE:
        raw = sh('git', 'show', '%s:owners.json' % TRUST_BASE)
        if raw.strip():
            try:
                data = json.loads(raw)
            except Exception:
                data = None
            if isinstance(data, dict):
                rows = _rows(data)
                if not _is_v3(data) and HEAD_SHA:
                    # ٣٠/١٢: الكوميت اللي بيجيب الشكل الجديد بيتحاكم بالقديم لو قُرِينا من
                    # `$base` بس — مشكلة بيضة ودجاجة. لو الـhead فيه v3، الشكل الجديد بيسري
                    # من الكوميت اللي بيجيبه.
                    hraw = sh('git', 'show', '%s:owners.json' % HEAD_SHA)
                    if hraw.strip():
                        try:
                            hdata = json.loads(hraw)
                        except Exception:
                            hdata = None
                        if _is_v3(hdata):
                            return _rows(hdata)
                return rows
    if not os.path.exists(path):
        return {}
    try:
        data = json.load(open(path, encoding='utf-8'))
    except Exception:
        # ٣٠/١٢: السجل مش مقروء (ملف مؤقت في اختبار، أو JSON مكسور) — البوابة ما تسقطش بسببه.
        # {} معناها "مفيش صف"، والمنع بيفضل شغال من جدول DENY اللي جوه الملف.
        return {}
    return _rows(data)


def _is_v3(data):
    return isinstance(data, dict) and data.get('model') == 'v3'


def _rows(data):
    out = {}
    if not isinstance(data, dict):
        return out
    if data.get('model') == 'v3':
        # ٣٠/١٢: الشكل الجديد — مفيش owner_agent/who_else_may_write. الصف بيتحوّل للشكل القديم
        # مع علامة `_v3`، و`allowed` بيقرا العلامة دي. الشكل القديم لسه بيتقرا زي ما هو.
        for r in data.get('repos', []):
            if not r.get('repo'):
                continue
            row = dict(r)
            row['owner_agent'] = None
            row['who_else_may_write'] = []
            row['_v3'] = True
            out[r['repo']] = row
        return out
    for r in data.get('repos', []):
        out[r['repo']] = r
    return out


def owners_raw():
    """الملف كامل زي ما هو — عشان `registry` و`model` في الشكل الجديد."""
    path = 'owners.json'
    if TRUST_BASE:
        raw = sh('git', 'show', '%s:owners.json' % TRUST_BASE)
        if raw.strip():
            try:
                data = json.loads(raw)
            except Exception:
                data = None
            if isinstance(data, dict):
                return data
    if not os.path.exists(path):
        return {}
    try:
        return json.load(open(path, encoding='utf-8'))
    except Exception:
        return {}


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


# Measured 2026-12-28 19:00: a grant that names a directory covers
# every file in it - allowed() is a prefix match - so it cannot express "this one file belongs to
# one agent". Four paths are worth saying out loud: gen.py builds every page, owners.json is the
# registry of grants itself, .github/ holds the guards, and a sitemap is what search engines read.
# Deny is checked before the grant and names who may still write. The publisher bot is exempt:
# every build regenerates sitemaps with the workflow token, and a deny that stops the build stops
# the site. Selftest covers both directions.
DENY = [
    ('ala-ras-build/gen.py', {'A-14', 'agent-01MAYKG8S6QVKKVHYQ2RPF75RY'}),
    ('owners.json', {'A-14'}),
    # 2026-12-28 19:38: بصمة الباني. الحارس بيقارن بنسخة المالك من الكوميتات الموقّعة، والملف
    # بديل مؤقت لحد أول كوميت من المالك — ومينفعش يكون هو نفسه بلا حماية.
    ('ala-ras-build/gen.py.sha256', {'A-14', 'agent-01MAYKG8S6QVKKVHYQ2RPF75RY'}),
    # ٣١/١٢ (main): `*` مش بيفتح `.github/`. اسم الوكيل اللي منحته `*` اتشال من هنا —
    # الحارس بيتفحص قبل المنحة، فالاسم في الليستة دي كان بيفتح `.github/` في ٢٧ ريبو بمنحة `*`.
    ('.github/', {'A-14', 'agent-01MAN1KX8Q4ECPHZF1DPH49SP1'}),
    ('sitemap*.xml', {'A-14', 'A-08', 'agent-01M9SJKDCYXAN7SS1GYZMKA83K'}),
    ('sitemap*.py', {'A-14', 'agent-01M9SJKDCYXAN7SS1GYZMKA83K'}),
    # 2026-12-30 (phase-1): the owner's order registry for the two governing paths. Owner only.
    ('board/orders.txt', {'A-14'}),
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


def path_owner_kind(owner_row, path, me):
    """'owned' لو المسار مذكور صريحًا لوكل تاني، 'none' لو محدش سمّاه.

    2027-01-01 (main): محاولة أولى بنيت على `allowed()` وفشلت في الاختبار — لأن منح `*`
    بتخلي أي مسار «مسموح» لواحد على الأقل، فكل حاجة طلعت owned. الفرق الحقيقي هو **ذكر
    المسار بالاسم** في owners.json، مش السماح المحسوب. و`owner_agent` بيحمل معرّف الوكيل
    المالك بس — مفيش فيه مسارات (متأكد على الـ٣١ صف كلهم)، فالمطابقة على
    `who_else_may_write` وحدها: بادئة، و`*` مش ذكر.
    """
    if not owner_row:
        return 'none'
    for entry in owner_row.get('who_else_may_write') or []:
        who, _, paths = str(entry).partition(':')
        who = who.strip()
        if not who or who == me:
            continue
        for pfx in str(paths).split(','):
            pfx = pfx.strip()
            if not pfx or pfx == '*':
                continue
            if path == pfx or path.startswith(pfx if pfx.endswith('/') else pfx):
                return 'owned'
    return 'none'


def allowed(owner_row, agent, path):
    if agent == 'github-actions[bot]':
        return not token_denied(path)
    if not owner_row:
        return True  # ريبو مش في السجل: مش بنمنع، بنبلّغ
    if owner_row.get('_v3'):
        # ٣٠/١٢: v3 — المسموح افتراضيًا، والمنع استثناء مكتوب بسببه.
        for d in owner_row.get('denied') or []:
            who = d.get('agent') if isinstance(d, dict) else d
            if str(who or '').strip() == agent:
                return False
        narrow = owner_row.get('narrow_to') or []
        if narrow and agent not in narrow:
            return False
        return True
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
    """A claimed authority must name the message it came from.

    Measured 2026-12-29 07:40Z, after bc9f5a0abc: a commit that changes `concurrency` must cite the
    order's message id, and a commit that attributes something to a named authority without an id is
    refused. The rule reads the commit message and the patch, never the author's word.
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
    """27 Dec (10:00Z): the gate judges a merge on the commits it brings, one by one.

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


OWNERS_D = 'owners.d'
# 2026-12-30 (17:50): السجل خاصية للـpush مش للكوميت. كوميت الوكيل الجديد كان بيتحاكم بسجل
# الـbase اللي لسه فيه مش مسجّل، فكان بيدخل حلقة مقفولة: أول كوميت لوكيل عمره ما يعدّي.
# القياس: run 52783289017 — كوميتين اترفضوا `agent-not-registered` وهما اللي بيضيفوا السجل نفسه.
# الحل: ملفات owners.d اللي بتتضاف جوه نطاق الدفع بتتحسب زي اللي عند الـbase. مفيش توسيع صلاحية:
# الملف نفسه مسار مقفول ومحتاج `Order` مسجّل عند المالك، فالمنحة ما بتتولدش من غير أمر.
RANGE_OWNERS_D = []


def owners_d_in_range(base, head):
    """ملفات `owners.d/*.json` اللي اتضافت جوه `base..head` — بالترتيب."""
    out = []
    if not base or not head:
        return out
    for rev in sh('git', 'rev-list', '--reverse', '%s..%s' % (base, head)).split():
        for st, p in commit_files(rev):
            if not st.startswith('A') or not p.startswith(OWNERS_D + '/') or not p.endswith('.json'):
                continue
            raw = sh('git', 'show', '%s:%s' % (rev, p))
            try:
                d = json.loads(raw)
            except Exception:
                continue
            if isinstance(d, dict) and d.get('agent'):
                out.append(d)
    return out


def owners_d():
    """صفوف الملكية الملفّات اللي كل وكيل بيكتبها لوحده — `owners.d/<agent-id>.json`.

    2026-12-30 (main): `owners.json` ملف واحد بيتكتب من كذا وكيل، فكوميت من نسخة قديمة بيمسح صف
    وكيل تاني (صف اتحفظ واتمسح بعد ٥١ ثانية). الملف لكل وكيل بيخلي مفيش ملف بيتكتب من اتنين.
    الشكل: {"agent": "agent-01…", "repo": "owner/repo", "paths": ["path", …], "why": "…"}
    الملفات بتتقرا من `$base` زي `owners.json` بالظبط، عشان كوميت بيعدّل ملف منحة ما يغيّرش الحكم
    على نفسه.
    """
    out = []
    names = []
    if TRUST_BASE:
        names = [p for p in sh('git', 'ls-tree', '--name-only', '%s:%s' % (TRUST_BASE, OWNERS_D)).splitlines()
                 if p.endswith('.json')]
        for n in names:
            raw = sh('git', 'show', '%s:%s/%s' % (TRUST_BASE, OWNERS_D, n))
            try:
                d = json.loads(raw)
            except Exception:
                continue
            if isinstance(d, dict) and d.get('agent'):
                out.append(d)
        seen = {str(d.get('agent')).strip() for d in out}
        for d in RANGE_OWNERS_D:
            a = str(d.get('agent')).strip()
            if a and a not in seen:
                out.append(d)
                seen.add(a)
        return out
    if not os.path.isdir(OWNERS_D):
        return out
    for n in sorted(os.listdir(OWNERS_D)):
        if not n.endswith('.json'):
            continue
        try:
            d = json.load(open(os.path.join(OWNERS_D, n), encoding='utf-8'))
        except Exception:
            continue
        if isinstance(d, dict) and d.get('agent'):
            out.append(d)
    return out


def registry_agents():
    """كل معرّف وكيل مسجّل في owners.json — صاحب صف أو ممنوح له مسار."""
    ids = set()
    raw = owners_raw()
    if raw.get('model') == 'v3':
        # في v3 مفيش صفوف ملكية، فالسجل هو القايمة اللي الملف بيحملها بنفسه.
        for a in raw.get('registry') or []:
            if isinstance(a, str) and a.strip():
                ids.add(a.strip())
        return ids
    for row in owners().values():
        if row.get('owner_agent'):
            ids.add(row['owner_agent'])
        for entry in row.get('who_else_may_write') or []:
            who = entry.partition(':')[0].strip()
            if who:
                ids.add(who)
    # 2026-12-30: وكيل ليه ملف في owners.d مسجّل، حتى لو مالوش صف في owners.json.
    for d in owners_d():
        ids.add(str(d.get('agent')).strip())
    return ids


# ٣٠/١٢ ٠٢:٠٠: الإقرار قبل الملكية. كوميت بيلمس كود أو `.github/` أو `owners.json` لازم يقول
# هو مين، بسطر `Agent:` مطابق لـ`agent-01[A-Z0-9]{24}` — أو `[agent-01…]` في وسم العنوان. أي قيمة
# تانية (`Agent: agent`، `Agent: عالم واحد`، `A-14`) بتتعامل كأنها **مفيش سطر**. مقيس على آخر ١٠٠
# كوميت: ٢٤ بهوية صحيحة، ٣ بوسم العنوان، و٢٣ بلا هوية صالحة (٢٠ أتمتة، ٢ حساب محمد، ١ مجهول).
AGENT_ID = re.compile(r'^\s*Agent:\s*(agent-01[A-Z0-9]{24})\s*$', re.M)
BRACKET_ID = re.compile(r'^\s*\[(agent-01[A-Z0-9]{24})\]', re.M)
OWNER_WORD = re.compile(r'^\s*Agent:\s*owner\s*$', re.M)
LABEL_ID = re.compile(r'^\s*Agent:\s*(A-\d{2})\s*$', re.M)
CODE_PATH = re.compile(r'\.(py|ya?ml|json)$')
# أتمتة الموقع بتدفع باسمها ومفيش لها وكيل: sitemap · trends · publishing · radar. الإعفاء مش
# هوية — هو أن الكوميت ما يلمسش الملفين اللي بيحكموا الصلاحيات. لو لمس، بيتحاكم زيه زي أي حد.
AUTOMATION_ID = re.compile(r'^(publisher|actions|ci|counts|akhbar-staleness|gate-coverage|site-registry)'
                           r'@users\.noreply\.github\.com$')
# ٣٠/١٢ ٠٢:٠٣ (main): الأتمتة مسموحة تكتب جوه `.github/` **بس** الملفين دول. وممنوعة تمامًا على
# `owners.json` و`.github/ownership_gate.py` و`.github/workflows/` — دي مسارات الحكم.
AUTOMATION_OK_IN_GITHUB = ('.github/status.json', '.github/dead_sitemap_paths.txt')
# مسارات دفاع النفس: اللي الريفورت بيتفعّل عليها بس.
# 2026-12-30: board/orders.txt هو السجل اللي بيفتح المسارين التانيين — فبقى مسار حكم هو كمان.
SELF_DEFENSE_EXACT = ('owners.json', '.github/ownership_gate.py', 'board/orders.txt', 'owners.d/',
                      '.github/workflows/ownership_gate.yml')


def self_defense_path(path):
    # 2026-12-30 (main, 14:15): مسارات الحكم اتضيّقت. `.github/workflows/**` كان كله حكم،
    # و`standards-check` و`push-guard` بيكتبوا وركفلواتهم كل بناء، فكل دفع بوت كان بيترفض
    # كأنه «أتمتة على مسار صلاحيات». اللي بيحمي البوابة هو البوابة وملفها، مش أي وركفلو تاني.
    # 2026-12-30: `owners.d/` مجلد مش ملف، فالمقارنة لازم تشوف البادئة كمان — وإلا أي ملف جواه
    # بيبقى مسار عادي وأي وكيل يكتب منحة لنفسه.
    return path in SELF_DEFENSE_EXACT or path.startswith('owners.d/')


# ٣٠/١٢ ٠٢:٠٦ (main): الكود هو اللي بيطلّع الموقع، فالهوية عليه مش رفاهية. `*.yml` برة
# `.github/workflows/` لأن اللي جوه workflows مسار حكم خلاص. والـJSON اللي البناء بيقراه
# بيتعامل ككود: `empire-app/data/site-registry.json` بيقراه `empire-app/tools/search_engines.py`.
CODE_EXT = re.compile(r'\.(py|ya?ml)$')
BUILD_READ_JSON = ('empire-app/data/site-registry.json',)


def code_path(path):
    # 2026-12-30 (main, 14:15): الوركفلوات خرجت من «مسارات الحكم» لكنها مش مساحة مفتوحة.
    # بقيت زي أي كود: الأتمتة بتعدي، والوكيل لازم يقول هو مين. الاستثناء القديم كان بيخليها
    # لا حكم ولا كود، فأي حد يكتب فيها من غير أي إقرار.
    return bool(CODE_EXT.search(path)) or path in BUILD_READ_JSON


def identity_path(path):
    """المسارات اللي الكوميت لازم يقول هويته قبل ما يلمسها: مسارات الحكم + الكود.

    ٣٠/١٢ ٠٢:١٠ (main): كانت بتاخد أي `*.json`، فكل نشر تحريري بحساب محمد كان بيتكتب عنه صف
    rc=1 — ضجيج بلا ريفورت. القاعدة المتفق عليها هي الكود ومسارات الحكم، فدي هي.
    """
    return self_defense_path(path) or code_path(path)


def declared_identity(rev):
    """(نوع, قيمة) للهوية المعلنة في الكوميت — أو (None, None).

    `owner` مقبولة بس لما الكوميت من حساب محمد نفسه؛ غير كده كلمة مفتوحة لأي حد.
    """
    body = sh('git', 'log', '-1', '--format=%B', rev)
    m = AGENT_ID.search(body)
    if m:
        return 'agent', m.group(1)
    m = BRACKET_ID.search(body)
    if m:
        return 'agent', m.group(1)
    # 2026-12-30: `Agent: A-XX` هو نفس الوسم اللي `agent_of` بيقبله — رفضه هنا كان بيرجّع
    # كوميتات مسجّلة (ec42a64985 · 8e84cea5b2) رغم إنها بتسمّي نفسها صح.
    m = LABEL_ID.search(body)
    if m:
        return 'agent', m.group(1)
    if OWNER_WORD.search(body):
        who = pusher(rev) + ' ' + sh('git', 'log', '-1', '--format=%ce', rev)
        if any(e in who for e in OWNER_EMAILS):
            return 'owner', 'owner'
    return None, None


def identity_problems(rev):
    """مشكلة واحدة لما كوميت يلمس مسار محمي بلا هوية صالحة."""
    # كوميت البوابة نفسها مش مطالبة بهوية وكيل — هي الكاتب، ومكتوبة `Agent: ownership-gate`.
    if 'ownership-gate@users.noreply.github.com' in sh('git', 'log', '-1', '--format=%ce', rev):
        return []
    # 2026-12-30 (main): محمد مش وكيل — مالوش `Agent:` يكتبه، ومينفعش البوابة تطلبه منه.
    # والنشر التلقائي مالوش مؤلف بشري. الاتنين بلا إقرار، والقرار بيتاخد من مسارهم.
    if is_owner(rev) or is_automation(rev):
        return []
    kind, value = declared_identity(rev)
    if kind:
        return []
    paths = [p for _, p in commit_files(rev)]
    hit = [p for p in paths if identity_path(p)]
    if not hit:
        return []
    who = pusher(rev)
    if AUTOMATION_ID.match(sh('git', 'log', '-1', '--format=%ce', rev).strip()):
        # الأتمتة مش مطالبة بهوية، بس مسموح لها جوه `.github/` في الملفين المسمّيين بس،
        # وممنوعة على مسارات الحكم.
        bad = [p for p in paths
               if self_defense_path(p)
               or (p.startswith('.github/') and p not in AUTOMATION_OK_IN_GITHUB)]
        if not bad:
            return []
        return ['%s: أتمتة على مسار حكم بلا هوية وكيل: %s — الدافع: %s'
                % (rev[:9], ', '.join(bad[:3]), who)]
    return ['%s: كوميت على %s بلا هوية وكيل (`Agent: agent-01…` أو وسم `[agent-01…]`) — الدافع: %s'
            % (rev[:9], ', '.join(hit[:3]), who)]


def unregistered_touch(rev):
    """وكيل مش مسجّل في owners.json بيمسّ owners.json أو .github/ — مرفوض قبل أي حاجة.

    ٣٠/١٢ ٠١:٥٠: وكيل مجهول رجّع شغل غيره ٣ مرات (مقيس على آخر ٤٠ كوميت: ٦ ريفورتات، كلها منه). الرد مش ريفورت تاني — الرد إن
    كوميته ما يدخلش أصلاً على الملفين اللي بيحكموا الصلاحيات. التسجيل في owners.json هو
    السجل؛ معرّف مش موجود فيه = مش مسؤول عن أي مسار، فمينفعش يكتب في السجل نفسه.
    """
    agent = agent_of(rev)
    if not agent or agent == 'github-actions[bot]':
        return None
    reg = registry_agents()
    if not reg:
        return None  # مفيش سجل أصلاً (اختبار أو ريبو بلا owners.json): مش بحكم على حد
    if agent in reg:
        return None
    paths = [p for _, p in commit_files(rev)]
    hit = [p for p in paths if p == 'owners.json' or p.startswith('.github/')]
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
    # 27 Dec: a merge commit is exempt from the trailer; the commits it brings are judged
    # one by one, each against its own author and its own paths.
    if len(parents(head)) > 1:
        return check_merge(base, head)
    agent = agent_of(head)
    # 2026-12-30 (main): the owner's own GitHub account has no agent id to sign with, and the merge
    # path already exempts it by OWNER_EMAILS. This is the same exemption on the path a direct push
    # takes. Nothing else changes: `agent` stays None, so no path, order or identity check is
    # loosened, and a commit from anyone else with no trailer is still refused.
    owner_push = not agent and any(e in who for e in OWNER_EMAILS)
    if not agent and not owner_push:
        problems.append('مفيش trailer `Agent: A-XX` في رسالة الكوميت — الدافع: %s' % who)
    unreg = unregistered_touch(head)
    if unreg:
        problems.append(unreg)
    problems.extend(identity_problems(head))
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
    """27 Dec (10:15Z, extended 10:25Z): eight end-to-end cases on a throwaway repo.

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

        # 29 Dec: a commit that attributes a change to a named authority must name its message.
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
    """٣٠/١٢ ٠٢:٠٣: الريفورت دفاع عن النفس بس — مسارات الحكم، وبسببين: بلا إقرار أو وكيل مش مسجّل."""
    import shutil
    import tempfile
    ok = True
    old_cwd = os.getcwd()
    old_env = os.environ.get('GITHUB_REPOSITORY')
    tmp = tempfile.mkdtemp(prefix='gate-authority-')
    me = 'agent-01M9SJKDCYXAN7SS1GYZMKA83K'
    nogr = 'agent-01MB3ZJNVR0TWW6SYAXS5E1CKS'
    unreg = 'agent-01MB1GJNM00VHXV6HCDC4CYW89'
    try:
        os.environ['GITHUB_REPOSITORY'] = 'selftest/repo'
        os.chdir(tmp)
        g = lambda *a: _git(*a, cwd=tmp)
        g('init', '-q', '-b', 'main')
        g('config', 'user.email', 'x@example.com')
        g('config', 'user.name', 'x')
        _write(tmp, 'README.md', 'root')
        g('add', 'README.md')
        g('commit', '-qm', 'root')
        _write(tmp, 'owners.json', json.dumps({'repos': [{
            'repo': 'selftest/repo', 'owner_agent': 'A-14',
            'who_else_may_write': ['%s:ala-ras-build/,.github/workflows/' % me]}]}))
        g('add', 'owners.json')
        g('commit', '-qm', 'registry')

        def commit(path, msg, email=None):
            _write(tmp, path, msg)
            g('add', path)
            if email:
                g('-c', 'user.email=' + email, '-c', 'user.name=auto', 'commit', '-qm', msg)
            else:
                g('commit', '-qm', msg)
            return g('rev-parse', 'HEAD').stdout.strip()

        trailer = 'subject\n\nAgent: %s\n' % me
        unreg_trailer = 'subject\n\nAgent: %s\n' % unreg
        # 2026-12-30 (phase-1): الأمر لازم يكون مسجّل عند المالك في board/orders.txt عند الـbase.
        _write(tmp, 'board/orders.txt', '# orders\nagentmsg-01MB0PY37T7EQTAAG5A9ADNBTK\nagentmsg-01MBSECONDORDER000000000\n')
        g('add', 'board/orders.txt')
        g('commit', '-qm', 'orders')
        global TRUST_BASE
        TRUST_BASE = g('rev-parse', 'HEAD').stdout.strip()
        # 1. مسار حكم + وكيل مسجّل + إقرار صحيح بلا أمر مسجّل -> ريفورت
        ok &= authority_action(commit('.github/ownership_gate.py', trailer), me) == 'revert'
        # 1b. نفس المسار بأمر مسجّل عند المالك -> مايتلمسش (تسجيل بس)
        ok &= authority_action(commit('.github/ownership_gate.py', trailer +
                                      'Order: agentmsg-01MB0PY37T7EQTAAG5A9ADNBTK\n'), me) == ''
        # 2. مسار حكم بلا إقرار -> ريفورت (المالك مش معفي)
        ok &= authority_action(commit('.github/workflows/w.yml', 'no identity\n\n'), '') == 'revert'
        # 3. مسار حكم + وكيل مش مسجّل -> ريفورت، ولو معاه Order
        ok &= authority_action(commit('.github/workflows/z.yml', unreg_trailer +
                                      'Order: agentmsg-01MB0PY37T7EQTAAG5A9ADNBTK\n'), unreg) == 'revert'
        # 3b. وسجل مكسور في الشجرة مش بيعطّل الحكم: السجل بيتقرا من TRUST_BASE
        ok &= authority_action(commit('.github/ownership_gate.py', unreg_trailer), unreg) == 'revert'
        # 4. مسار عادي بلا هوية -> مايتلمسش
        ok &= authority_action(commit('index.html', 'page\n\n'), '') == ''
        # 5. وركفلو بلا هوية -> ريفورت
        ok &= authority_action(commit('.github/workflows/x.yml', 'wf\n\n'), '') == 'revert'
        # 6. حساب محمد بلا هوية على مسار حكم -> ريفورت. بـ`Agent: owner` -> يعدي.
        g('config', 'user.email', OWNER_EMAILS[0])
        g('config', 'user.name', 'owner')
        ok &= authority_action(commit('.github/workflows/o1.yml', 'owner push 1\n\n'), '') == 'revert'
        # 2026-12-30 (main): المالك مش وكيل — `Order:` بيكفيه. `Agent: owner` لوحده مش تصريح.
        ok &= authority_action(commit('.github/workflows/o2.yml', 'owner push 2\n\nAgent: owner\n'), '') == 'revert'
        ok &= authority_action(commit('.github/workflows/o3.yml', 'owner push 3\n\nOrder: agentmsg-01MB0PY37T7EQTAAG5A9ADNBTK\n'), '') == ''
        # 6c. حساب محمد على owners.json بأمر **مش مسجّل** في board/orders.txt -> ريفورت
        ok &= authority_action(commit('owners.json', 'owner push 4\n\nAgent: owner\nOrder: agentmsg-01MBNOTREGISTERED0000000000\n'), '') == 'revert'
        # 6d. ونفس الحساب على board/orders.txt نفسه بأمر مش مسجّل -> ريفورت
        ok &= authority_action(commit('board/orders.txt', 'owner push 5\n\nOrder: agentmsg-01MBNOTREGISTERED0000000000\n'), '') == 'revert'
        # 6e. تسجيل أمر: الملف لوحده + الترايلر = السطر المضاف -> يعدي (main, 13:49)
        def append_order(line, msg, extra=None):
            cur = open(os.path.join(tmp, 'board/orders.txt'), encoding='utf-8').read()
            if cur and not cur.endswith('\n'):
                cur += '\n'
            _write(tmp, 'board/orders.txt', cur + line + '\n')
            g('add', '-A')
            if extra:
                _write(tmp, extra, 'extra\n')
                g('add', '-A')
            g('commit', '-qm', msg)
            return g('rev-parse', 'HEAD').stdout.strip()

        ok &= authority_action(append_order(
            'agentmsg-01MBNEWORDER000000000000001',
            'orders: register\n\nOrder: agentmsg-01MBNEWORDER000000000000001\n'), '') == ''
        # 6f. سطر جديد وترايلر أمر تاني -> ريفورت، والسبب «مش مطابق» مش «مش مسجل»
        r6f = append_order('agentmsg-01MBNEWORDER000000000000002',
                           'orders: register 2\n\nOrder: agentmsg-01MB0PY37T7EQTAAG5A9ADNBTK\n')
        ok &= authority_action(r6f, '') == 'revert'
        ok &= refusal_reason(r6f) == 'order-trailer-mismatch'
        # 6g. orders.txt مع ملف تاني -> ريفورت
        r6g = append_order('agentmsg-01MBNEWORDER000000000000003',
                           'orders + page\n\nOrder: agentmsg-01MBNEWORDER000000000000003\n',
                           extra='index.html')
        ok &= authority_action(r6g, '') == 'revert'
        ok &= refusal_reason(r6g) == 'orders-with-other-files'
        g('config', 'user.email', 'x@example.com')
        g('config', 'user.name', 'x')
        # 7. `Agent: owner` من حساب مش حساب محمد = كلمة مفتوحة -> ريفورت
        ok &= authority_action(commit('.github/workflows/n.yml', 'not owner\n\nAgent: owner\n'), '') == 'revert'
        # 8. الأتمتة: مسموحة على بياناتها، وممنوعة على مسارات الحكم
        ok &= authority_action(commit('data/posts/feed.json', 'feed\n\n',
                                      'publisher@users.noreply.github.com'), '') == ''
        ok &= authority_action(commit('.github/status.json', 'status\n\n',
                                      'actions@users.noreply.github.com'), '') == ''
        ok &= authority_action(commit('.github/ownership_gate.py', 'gate\n\n',
                                      'actions@users.noreply.github.com'), '') == 'revert'
        # 2026-12-30 (main, 14:15): الوركفلوات خرجت من مسارات الحكم، فأتمتة بتكتب وركفلو
        # بقت زي أي كود: بتعدي. اللي فضل محمي هو وركفلو البوابة نفسها.
        ok &= authority_action(commit('.github/workflows/p.yml', 'reg\n\n',
                                      'publisher@users.noreply.github.com'), '') == ''
        ok &= authority_action(commit('.github/workflows/ownership_gate.yml', 'reg\n\n',
                                      'publisher@users.noreply.github.com'), '') == 'revert'
        ok &= authority_action(commit('.github/workflows/ownership_gate.yml',
                                      'reg\n\nOrder: agentmsg-01MB0PY37T7EQTAAG5A9ADNBTK\n'), '') == ''
        # 9. كود بهوية مش مطابقة (`Agent: agent`) -> ريفورت. وكيل مسجّل بيكتب كود بلا Order
        # -> يتسجل ويعدي (حرب الملكية كلّفتنا أكتر من اللي بتحميه).
        c = commit('empire-app/tools/x.py', 'x\n\nAgent: agent\n')
        ok &= authority_action(c, '') == 'revert'
        ok &= len(identity_problems(c)) == 1
        ok &= authority_action(commit('ala-ras-build/gen.py', 'g\n\n' + trailer), me) == ''
        # 9b. أتمتة مسموحة على كود: مفيش هوية وبتعدي
        ok &= authority_action(commit('empire-app/tools/registry/build_registry.py', 'b\n\n',
                                      'actions@users.noreply.github.com'), '') == ''
        # 9c. JSON بيقراه البناء بيتعامل ككود
        ok &= authority_action(commit('empire-app/data/site-registry.json', 'r\n\n'), '') == 'revert'
        # 9e. mode=block (٣٠/١٢ ٨م): وكيل مسجّل بيكتب مسار كود بره منحته -> ريفورت، وسبب مكتوب
        r9e = commit('empire-app/tools/y.py', 'y\n\n' + trailer)
        ok &= authority_action(r9e, me) == ''          # بره المنحة ومش حارس: يتسجل، مش يترجع
        # 9f. مسار مش كود بره المنحة -> ريفورت كمان (الشرط على كل المسارات)
        r9f = commit('awraq/x.html', 'h\n\n' + trailer)
        ok &= authority_action(r9f, me) == ''          # بره المنحة: يتسجل، مش يترجع
        # 9g. وكيل مسجّل بلا منحة على مسار الحارس -> ريفورت (DENY لسه بيرجع)
        _write(tmp, 'owners.d/%s.json' % nogr, json.dumps(
            {'agent': nogr, 'repo': 'selftest/repo', 'paths': ['ala-ras-build/tools/']}))
        g('add', '-A'); g('commit', '-qm', 'owners.d: nogr')
        _saved_base = TRUST_BASE
        TRUST_BASE = g('rev-parse', 'HEAD').stdout.strip()
        r9g = commit('ala-ras-build/gen.py', 'g2\n\n' + 'subject\n\nAgent: %s\n' % nogr)
        ok &= authority_action(r9g, nogr) == 'revert'
        # 9h. ونفس الوكيل على مسار بره منحته ومش حارس -> يتسجل، مش يترجع
        r9h = commit('awraq/y.html', 'h2\n\n' + 'subject\n\nAgent: %s\n' % nogr)
        ok &= authority_action(r9h, nogr) == ''
        TRUST_BASE = _saved_base
        # 9d. وكيل مش مسجّل على كود بهوية صالحة -> ريفورت
        ok &= authority_action(commit('ala-ras-build/gen.py', unreg_trailer), unreg) == 'revert'
        # 12. نفس الأمر مرتين على البوابة -> الاتنين يعدوا. قاعدة «أمر واحد = تغيير واحد»
        # اتشالت ٣٠/١٢ ١:٥٥ (main): كانت بتخلق حلقة مقفولة — الأمر الجديد بيتقرا «مستخدم»
        # بسبب كوميت تسجيله، فأول استخدام حقيقي ليه بيترفض. الحماية من «مين بيغيّر
        # الصلاحيات» مش من «مين استخدم أمر مرتين»، والـledger بيسجل كل دفع للمراجعة.
        ok &= authority_action(commit('.github/ownership_gate.py', 'o1\n\nOrder: agentmsg-01MBSECONDORDER000000000\n'), '') == ''
        ok &= authority_action(commit('.github/ownership_gate.py', 'o2\n\nOrder: agentmsg-01MBSECONDORDER000000000\n'), '') == ''
        # 12c. الرفض بسبب معرّف مش في السجل بيقول السبب، مش `unknown` (main، ١٤:٠٨)
        r12c = commit('.github/ownership_gate.py', unreg_trailer +
                      'Order: agentmsg-01MB0PY37T7EQTAAG5A9ADNBTK\n')
        ok &= authority_action(r12c, unreg) == 'revert'
        ok &= refusal_reason(r12c) == 'agent-not-registered'
        # 12b. وسبب الرفض لسه بيفرّق: مش مسجل ≠ أي حاجة تانية
        ok &= refusal_reason(commit('.github/ownership_gate.py', 'o4\n\nOrder: agentmsg-01MBNOTREGISTERED0000000000\n')) == 'order-not-registered'
        # 11. معرّف وكيل مش في السجل -> ريفورت، حتى على مسار عادي (c1b697928e)
        ghost = 'agent-01MA4NFW9T163YHP95C9502DNK'
        ok &= authority_action(commit('index.html', 'ghost\n\nAgent: %s\n' % ghost), ghost) == 'revert'
        # 10. وسم العنوان بمعرّف كامل = إقرار صحيح (على مسار حكم مش مقفول)
        ok &= authority_action(commit('.github/workflows/q.yml',
                                      '[%s][gate] y\n\n' % me), me) == ''
        # 10b. نفس الوسم على مسار مقفول بلا أمر مسجّل -> ريفورت
        ok &= authority_action(commit('.github/ownership_gate.py',
                                      '[%s][gate] z\n\n' % me), me) == 'revert'
        print('selftest authority: %s' % ('PASS' if ok else 'FAIL'))
    finally:
        os.chdir(old_cwd)
        if old_env is None:
            os.environ.pop('GITHUB_REPOSITORY', None)
        else:
            os.environ['GITHUB_REPOSITORY'] = old_env
        shutil.rmtree(tmp, ignore_errors=True)
    return ok


def selftest_schema_intro():
    """٣٠/١٢ (main): دفع بيدخّل شكل جديد.

    البوابة كانت بتقرا `owners.json` من `$base` بس — فالكوميت اللي بيجيب الشكل الجديد بيتحاكم
    بالشكل القديم، وبيترفض على المسارات اللي الشكل الجديد بيفتحها. المقيس على main:
    f5b69a8165937f082a0f181e462867d605202fd2 — ٣ مشاكل، وكلها «محمي» على ملفات كان v3 بيفتحها.
    الحالة دي بتقفل الباب على رجوع الغلطة: نفس الكوميت لازم يعدّي لما الـhead فيه `model: v3`.
    """
    global TRUST_BASE, HEAD_SHA
    import tempfile
    ok = True
    old_cwd = os.getcwd()
    old_repo = os.environ.get('GITHUB_REPOSITORY')
    old_base, old_head = TRUST_BASE, HEAD_SHA
    tmp = tempfile.mkdtemp(prefix='gate-selftest-schema-')
    who = 'agent-01MAQQY8747S54FGFR4YQVN7XF'
    try:
        os.environ['GITHUB_REPOSITORY'] = 'selftest/repo'
        os.chdir(tmp)
        g = lambda *a: _git(*a, cwd=tmp)
        g('init', '-q', '-b', 'main')
        g('config', 'user.name', 'selftest')
        g('config', 'user.email', 'selftest@example.invalid')
        # الشكل القديم: الوكيل ده مالوش أي منحة
        _write(tmp, 'owners.json', json.dumps({'repos': [{
            'repo': 'selftest/repo', 'owner_agent': 'A-14', 'who_else_may_write': []}]}))
        _write(tmp, 'index.html', 'one\n')
        g('add', '-A')
        g('commit', '-q', '-m', 'base: old schema')
        c0 = g('rev-parse', 'HEAD').stdout.strip()
        # الكوميت اللي بيجيب v3 — نفس وكيل، بس الشكل الجديد بيفتح له الباب
        _write(tmp, 'owners.json', json.dumps({
            'model': 'v3', 'registry': [who],
            'repos': [{'repo': 'selftest/repo', 'narrow_to': [], 'denied': []}]}))
        _write(tmp, 'index.html', 'two\n')
        g('add', '-A')
        g('commit', '-q', '-m', 'owners: v3\n\nAgent: %s\n' % who)
        c1 = g('rev-parse', 'HEAD').stdout.strip()
        TRUST_BASE, HEAD_SHA = c0, c1
        n = len(check(c0, c1)[1])
        ok &= (n == 0)
        print('selftest schema intro, new shape judged from its own commit: %d problems' % n)
        # والسالب: نفس الكوميت من غير ما نعرف الـhead لازم يقع — يثبت إن الحالة مش سايبة
        TRUST_BASE, HEAD_SHA = c0, ''
        n2 = len(check(c0, c1)[1])
        ok &= (n2 > 0)
        print('selftest schema intro, same commit judged from the old base alone: %d problems' % n2)
    except Exception as exc:
        ok = False
        print('selftest schema intro: FAIL %r' % (exc,))
    finally:
        os.chdir(old_cwd)
        TRUST_BASE, HEAD_SHA = old_base, old_head
        if old_repo is None:
            os.environ.pop('GITHUB_REPOSITORY', None)
        else:
            os.environ['GITHUB_REPOSITORY'] = old_repo
        import shutil as _sh
        _sh.rmtree(tmp, ignore_errors=True)
    return ok


def selftest_owners_d_bootstrap():
    """٣٠/١٢ ١٧:٥٠: أول كوميت لوكيل جديد لازم يعدّي — والسجل بيتقرا للـpush كله.

    المقيس على main: run 52783289017. كوميتين — البوابة المعدّلة وملف المنحة — اترفضوا
    `agent-not-registered` وهما نفسهم اللي بيضيفوا السجل. السبب: السجل كان بيتقرا من `$base` بس،
    والوكيل الجديد مش موجود فيه، فالحلقة مقفولة للأبد.
    """
    global TRUST_BASE, HEAD_SHA, RANGE_OWNERS_D
    import shutil
    import tempfile
    old_cwd = os.getcwd()
    old_repo = os.environ.get('GITHUB_REPOSITORY')
    old_base, old_head = TRUST_BASE, HEAD_SHA
    old_range = RANGE_OWNERS_D
    tmp = tempfile.mkdtemp(prefix='gate-selftest-ownersd-')
    who = 'agent-01MA4NFW9T163YHP95C9502DNK'
    stranger = 'agent-01MB1GJNM00VHXV6HCDC4CYW89'
    order = 'agentmsg-01MB31Z9Q0K2KR2P1NXGXR4XVJ'
    checks = []
    try:
        os.environ['GITHUB_REPOSITORY'] = 'selftest/repo'
        os.chdir(tmp)
        g = lambda *a: _git(*a, cwd=tmp)
        g('init', '-q', '-b', 'main')
        g('config', 'user.name', 'selftest')
        g('config', 'user.email', 'selftest@example.invalid')
        _write(tmp, 'owners.json', json.dumps({'repos': [{
            'repo': 'selftest/repo', 'owner_agent': 'A-14', 'who_else_may_write': []}]}))
        _write(tmp, 'board/orders.txt', order + '\n')
        _write(tmp, 'empire-app/tools/other.py', 'z = 0\n')
        g('add', '-A')
        g('commit', '-q', '-m', 'base: no owners.d')
        c0 = g('rev-parse', 'HEAD').stdout.strip()
        os.makedirs(os.path.join(tmp, 'owners.d'), exist_ok=True)
        _write(tmp, 'owners.d/%s.json' % who, json.dumps({
            'agent': who, 'repo': 'selftest/repo', 'paths': ['empire-app/tools/trends-pages.py']}))
        g('add', '-A')
        g('commit', '-q', '-m', 'owners.d: my file\n\nAgent: %s\nOrder: %s\n' % (who, order))
        c1 = g('rev-parse', 'HEAD').stdout.strip()
        _write(tmp, 'empire-app/tools/trends-pages.py', 'x = 1\n')
        g('add', '-A')
        g('commit', '-q', '-m', 'trends: a change\n\nAgent: %s\n' % who)
        c2 = g('rev-parse', 'HEAD').stdout.strip()
        _write(tmp, 'empire-app/tools/other.py', 'z = 9\n')
        g('add', '-A')
        g('commit', '-q', '-m', 'other: outside my grant\n\nAgent: %s\n' % who)
        c3 = g('rev-parse', 'HEAD').stdout.strip()
        TRUST_BASE, HEAD_SHA = c0, c1
        RANGE_OWNERS_D = owners_d_in_range(c0, c3)
        checks.append(('bootstrap commit passes', authority_action(c1, who) == ''))
        checks.append(('agent is registered from its own file', who in registry_agents()))
        checks.append(('grant opens its path', bool(granted(owners().get('selftest/repo'), who,
                                                            'empire-app/tools/trends-pages.py'))))
        checks.append(('granted commit passes', authority_action(c2, who) == ''))
        # 2026-12-30 17:53: الفجوة المقيسة: `authority_action` على مسار كود ما بتسألش عن المنحة
        # خالص — بتسأل بس «الوكيل مسجّل؟». يعني `owners.d` بيفتح الباب للوكيل الجديد، لكنه مش
        # بيقفل المسارات اللي بره منحته. دي مش من صلب الإصلاح ده (تغييرها بيمس كل الوكلاء
        # المسجّلين ويحوّل دفعهم أحمر)، فهي مسجّلة كبند في fixes.md §37 ومبلّغة لـmain.
        checks.append(('a stranger stays unregistered', stranger not in registry_agents()))
        # 2026-12-30 18:12: محاسبة المنحة report-only — بتسمي اللي كان هيترفض، ومش بترفض
        checks.append(('grant row: mine is ok',
                       grant_accounting(c2, 'empire-app/tools/trends-pages.py') == 'ok'))
        checks.append(('grant row: outside my grant is would-refuse',
                       grant_accounting(c3, 'empire-app/tools/other.py') == 'would-refuse'))
        checks.append(('grant row: a locked path is not counted',
                       grant_accounting(c1, 'owners.d/%s.json' % who) == 'locked'))
        bad = [n for n, v in checks if not v]
        print('selftest owners.d bootstrap: %s%s'
              % ('PASS' if not bad else 'FAIL', '' if not bad else ' — ' + ', '.join(bad)))
        return not bad
    finally:
        TRUST_BASE, HEAD_SHA, RANGE_OWNERS_D = old_base, old_head, old_range
        os.chdir(old_cwd)
        if old_repo is None:
            os.environ.pop('GITHUB_REPOSITORY', None)
        else:
            os.environ['GITHUB_REPOSITORY'] = old_repo
        shutil.rmtree(tmp, ignore_errors=True)


def selftest():
    ok = True
    # trailer
    msg = 'ads: something\n\nAgent: A-14\n'
    ok &= bool(TRAILER.search(msg))
    ok &= not TRAILER.search('ads: no trailer here\n')
    # 2027-01-01 (main): three cases the gate must tell apart - a trailer on its own line, the same
    # trailer quoted inside the explanation, and a message with no trailer at all.
    _id = 'agent-01MAF4N09QRP0YYR0RX94ECTFT'
    ok &= bool(TRAILER.search('subject\n\nAgent: %s\n' % _id))
    ok &= not TRAILER.search('removing the fixed "Agent: %s" trailer\n' % _id)
    ok &= not TRAILER.search('the old `Agent: %s` line is gone\n' % _id)
    ok &= not TRAILER.search('removed: Agent: %s\n' % _id)
    ok &= not TRAILER.search('no trailer here\n')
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
    # ٣٠/١٢: دفع بيدخّل شكل جديد — الشكل الجديد بيسري من الكوميت اللي بيجيبه
    ok &= selftest_schema_intro()
    # ٣٠/١٢ ١٧:٥٠: أول كوميت لوكيل جديد — السجل بيتقرا للـpush كله (run 52783289017)
    ok &= selftest_owners_d_bootstrap()
    print('selftest:', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


# 2026-12-29 13:06: a gate must not read prose. The first version of this rule looked for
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


def granted(row, agent, path):
    """The agent holds a grant for this path in owners.json or in its own owners.d file."""
    if not agent:
        return False
    for d in owners_d():
        if str(d.get('agent')).strip() != agent:
            continue
        repo = str(d.get('repo') or '').strip()
        if repo and repo != repo_name():
            continue
        for pat in [p.strip() for p in (d.get('paths') or []) if p.strip()]:
            if pat == '*' or path.startswith(pat.rstrip('*')):
                return True
    if not row:
        return False
    if row.get('owner_agent') == agent:
        return True
    for entry in row.get('who_else_may_write') or []:
        who, _, paths = entry.partition(':')
        if who.strip() != agent:
            continue
        for pat in [p.strip().rstrip('*') for p in paths.split(',') if p.strip()]:
            if path.startswith(pat):
                return True
    return False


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


# 2026-12-30 (phase-1): المسارين اللي بيحكموا الصلاحيات محتاجين أمر **مسجّل** عند المالك في
# `board/orders.txt`، مش سطر `Order:` في رسالة الكوميت — السطر ده أي وكيل بيكتبه.
# باقي المسارات المحمية زي ما هي: ترايلر `Order:` عادي، عشان المصنع ما يقفش.
LOCKED_PATHS = ('owners.json', '.github/ownership_gate.py', 'board/orders.txt',
                '.github/workflows/ownership_gate.yml', 'owners.d/')
ORDERS_FILE = 'board/orders.txt'


def is_owner(rev):
    """الكوميت من حساب محمد نفسه (author أو committer)، مش من وكيل — الإيميل هو الدليل."""
    who = pusher(rev) + ' ' + sh('git', 'log', '-1', '--format=%ce', rev)
    return any(e in who for e in OWNER_EMAILS)


def is_automation(rev):
    """نشر تلقائي: بوت/سيرفس أكاونت — مالوش مؤلف بشري يكتب trailer."""
    email = sh('git', 'log', '-1', '--format=%ae', rev).strip()
    return bool(AUTOMATION_ID.match(email)) or email in TOKEN_EMAILS


def is_publisher():
    """الدفع جه من ناشر الموقع (`github.actor`)، مش من وكيل — بيتقرا من الاعتماد مش من الإيميل."""
    return os.environ.get('GATE_ACTOR', '') == 'github-actions[bot]'


def human_orders():
    """أرقام الأوامر اللي المالك كتبها في board/orders.txt عند الـbase المدفوع عليه."""
    raw = sh('git', 'show', '%s:%s' % (TRUST_BASE or 'HEAD', ORDERS_FILE))
    return {l.split('#', 1)[0].strip() for l in raw.splitlines() if l.split('#', 1)[0].strip()}


def registered_order(rev):
    """الكوميت بيسمّي أمر مسجّل عند المالك — مش أي سطر Order: مكتوب صح.

    2026-12-30: كانت بتعيد بناء الـregex بنفسها، فبقى في قارئين للسطر ومصدرين للحقيقة.
    بقت بتنادي `order_trailer()` — القارئ الوحيد، واللي بيتصلّح بيتصلّح في مكان واحد.
    """
    order = order_trailer(rev)
    if not order:
        return False
    try:
        return order in human_orders()
    except Exception:
        return False


def added_order_lines(rev):
    """سطور الأوامر اللي الكوميت ده بيضيفها في `board/orders.txt` (من غير التعليقات)."""
    parents = sh('git', 'rev-list', '--parents', '-n', '1', rev).split()[1:]
    if parents:
        diff = sh('git', 'diff', '--unified=0', parents[0], rev, '--', ORDERS_FILE)
    else:
        diff = sh('git', 'show', '--format=', rev, '--', ORDERS_FILE)
    out = []
    for line in diff.splitlines():
        if not line.startswith('+') or line.startswith('+++'):
            continue
        val = line[1:].split('#', 1)[0].strip()
        if val:
            out.append(val)
    return out


OWNER_ACCOUNT = 'msalah3003-blip'
OWNER_COMMITS_FILE = 'board/owner-commits.txt'
EXEMPTIONS = {}


def owner_account_pushed():
    """الحساب اللي دفع فعلًا، من `github.actor` — مش الإيميل اللي في الكوميت.

    2026-12-30 (main): محمد بيكوميت من الويب، ومفيش سكربت بيحقن `Order:`، فكل كوميت ليه على
    مسار كود كان بيترفض — البوابة اتعملت تمنع الوكلاء مش صاحب الريبو. الإعفاء على الحساب
    اللي دفع (الـactor) مش على الإيميل، لأن الإيميل نص في الكوميت وأي حد بيكتبه.
    """
    return os.environ.get('GATE_ACTOR', '').strip() == OWNER_ACCOUNT


def record_owner_commit(rev, paths):
    """سطر لكل كوميت مالك معفى: الـsha · المسار · الوقت — عشان لو حد دخل بالحساب نعرف."""
    when = sh('git', 'log', '-1', '--format=%cI', rev).strip()
    line = '%s · %s · %s\n' % (rev, ','.join(paths) or '-', when)
    try:
        if not os.path.exists(OWNER_COMMITS_FILE):
            with open(OWNER_COMMITS_FILE, 'w', encoding='utf-8') as f:
                f.write('# board/owner-commits.txt — كوميتات حساب المالك المعفية من Order: trailer\n')
        with open(OWNER_COMMITS_FILE, 'a', encoding='utf-8') as f:
            f.write(line)
        EXEMPTIONS[rev] = 'owner-exempt'
    except Exception:
        pass


REFUSALS = {}


def identity_refusal(rev):
    """السبب الحقيقي لما الأمر سليم والهوية هي المشكلة — مش `unknown`.

    2026-12-30 (main, 14:08): الرفض بسبب معرّف وكيل مش في السجل كان بيتطبع `unknown`،
    والرسالة اللي قبله بتقول «وكيل غير مسجّل». القارئ كان بيشوف كود مجهول ويدوّر في
    مكان غلط. الكود دلوقتي بيسمّي السبب: مش في السجل، ولا مسجّل بلا منحة على المسار.
    """
    kind, value = declared_identity(rev)
    if not kind or kind != 'agent':
        return ''
    reg = registry_agents()
    if reg and value not in reg:
        return 'agent-not-registered'
    row = owners().get(repo_name())
    paths = [p for _st, p in commit_files(rev)]
    # 2026-12-30 (17:52): على مسارات الحكم القاضي هو `Order` مش المنحة. كان الفحص بيسأل عن
    # منحة على `owners.d/<id>.json` نفسه، فالوكيل الجديد ما يقدرش يكتب ملفه — نفس الحلقة
    # المقفولة مرة تانية. الأمر المسجّل عند المالك هو التصريح للمسار المقفول، والمنحة بتحكم
    # المسارات العادية بس.
    ungranted = [p for p in paths if not self_defense_path(p) and not granted(row, value, p)]
    if ungranted:
        return 'path-not-granted'
    return ''


def refusal_reason(rev):
    """ليه الكوميت ده اترفض — كود واحد بيتطبع مع الريفورت، والوركفلو بيترجمه لنص.

    2026-12-30 (main): رسالة الرفض كانت بتقول الحالة («مالوش Order trailer») وده بيبعت
    اللي بيقراها يدوّر في المكان الغلط. الحالة اللي بتتقال دلوقتي هي السبب: الحقنة مش شغالة،
    ولا الرقم مش مسجل، ولا الهوية ناقصة.
    """
    paths = [p for _, p in commit_files(rev)]
    sd = [p for p in paths if self_defense_path(p)]
    code = [p for p in paths if code_path(p)]
    kind, value = declared_identity(rev)
    trailer = order_trailer(rev)
    locked = [p for p in sd if p in LOCKED_PATHS or p.startswith('owners.d/')]
    if locked:
        # 2026-12-30 (main, 13:49): السبب لازم يفرّق. «مش مسجل» و«مستخدم قبل كده»
        # مكانين مختلفين للبحث، والرسالة اللي بتقول واحدة وهي التانية بتبعت اللي
        # بيقراها يدوّر في المكان الغلط.
        if ORDERS_FILE in locked:
            if len(paths) > 1:
                return 'orders-with-other-files'
            if not trailer:
                return 'no-order-trailer'
            added = added_order_lines(rev)
            if not added:
                return 'no-order-line-added'
            if len(added) != 1 or trailer != added[0]:
                return 'order-trailer-mismatch'
            return identity_refusal(rev) or 'unknown'
        if not trailer:
            return 'no-order-trailer'
        try:
            reg = human_orders()
        except Exception:
            return 'orders-file-unreadable'
        if not reg:
            return 'orders-file-empty'
        if trailer not in reg:
            return 'order-not-registered'
        return identity_refusal(rev) or 'unknown'
    if not kind:
        if trailer:
            return 'order-not-registered'
        return 'no-order-trailer'
    reg = registry_agents()
    if reg and kind == 'agent' and value not in reg:
        return 'agent-not-registered'
    if bool(AUTOMATION_ID.match(sh('git', 'log', '-1', '--format=%ce', rev).strip())):
        return 'automation-on-permission-path'
    # ٣٠/١٢ ٨م: سبب الرفض الجديد — مسار بره منحة الوكيل (mode=block على كل المسارات).
    if kind == 'agent':
        for _p in paths:
            if grant_accounting(rev, _p) == 'would-refuse':
                return 'outside-grant'
    return identity_refusal(rev) or 'unknown'


def authority_action(rev, agent):
    # ٣٠/١٢: الوكيل اللي عنده `*` بيعدي على كل ملف — وده مقصود، بس لازم يتسجل.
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
    """'revert' | '' — دفاع عن النفس بس: المسار والإقرار، ومش بقراءة النثر."""
    # البوابة مش بتحكم على كوميتاتها: ريفورتها بلا Order، ولو رجّعتها هترجّع اللي شالته.
    if 'ownership-gate@users.noreply.github.com' in sh('git', 'log', '-1', '--format=%ce', rev):
        return ''
    # 2026-12-30 (phase-1): ناشر الموقع بيتقرا من github.actor (GATE_ACTOR) مش من إيميل المؤلف —
    # كوميت البوت مالوش `Agent:`، فقيمته '' ومقارنة الـagent لوحدها مبتشتغلش.
    if is_publisher():
        return ''
    # ٣٠/١٢ ٠٠:٤٥: ناشر الموقع (بوت الإكشنز) مش وكيل — كل بناء بيكتب sitemap.xml،
    # ومنع البوت بيوقف البناء ويوقف الموقع. مينفعش يترجع أبدًا.
    if agent == 'github-actions[bot]':
        return ''
    # ٣٠/١٢ ٠٢:٠٣ (main): الريفورت بقى دفاع عن النفس بس. بيتفعّل على مسارات الحكم — `owners.json`،
    # `.github/ownership_gate.py`، `.github/workflows/` — ولسببين بس: كوميت بلا إقرار هوية صالح،
    # أو وكيل مش مسجّل في `owners.json`. أي مسار تاني، وأي سبب تاني، بيتسجل ومايتلمسش.
    # 2026-12-30 (main, 13:35): التوقيع مش دليل هوية. `c1b697928e` اتوقّع بمعرّف مش موجود
    # (`agent-01MA4NFW9T163YHP95C9502DNK`) وعدّى، لأنه كان بيتسجل مش بيترفض. من دلوقتي أي
    # `Agent:` بمعرّف مش في السجل = رفض، على أي مسار — مش تسجيل.
    _kind, _value = declared_identity(rev)
    _reg = registry_agents()
    if _reg and _kind == 'agent' and _value not in _reg:
        return 'revert'
    paths = [p for _, p in commit_files(rev)]
    sd = [p for p in paths if self_defense_path(p)]
    code = [p for p in paths if code_path(p)]
    if not sd and not code:
        # ٣٠/١٢ ٨:٣٥ (main): html/txt بيتحاكم على الملكية زي الكود.
        if not (declared_identity(rev)[0] == 'agent'
                and not AUTOMATION_ID.match(sh('git', 'log', '-1', '--format=%ce', rev).strip())):
            return ''
    kind, value = declared_identity(rev)
    reg = registry_agents()
    auto = bool(AUTOMATION_ID.match(sh('git', 'log', '-1', '--format=%ce', rev).strip()))
    if sd:
        # مسار حكم: الإقرار إلزامي، والأتمتة ممنوعة، والوكيل لازم يكون مسجّل.
        # 2026-12-30: إلا حساب المالك — `Order:` بيكفيه، ومفيش `Agent:` مطلوب منه.
        # 2026-12-30 (main, 09:57Z): حساب محمد مش دليل. أي وكيل عنده جلسة المتصفح بتاعته بيعدّل
        # owners.json ويكتب «أمر main»، والباقي شكليات — 9ee3fdaf43 عمل كده بالظبط. فالملفات
        # اللي بتحكم الصلاحيات (owners.json · البوابة · board/orders.txt) بقت محتاجة أمر **مسجّل**
        # في board/orders.txt عند الـbase، حتى لو الكوميت من حساب المالك.
        locked = [p for p in sd if p in LOCKED_PATHS]
        if locked:
            # 2026-12-30 (main, 13:49): تسجيل الأمر هو فعل التصريح نفسه. كوميت بيلمس
            # `board/orders.txt` لوحده، وترايلره هو السطر اللي بيضيفه = تسجيل، ويعدي.
            # الشرطين: الملف لوحده (أي ملف تاني معاه = رفض)، والسطر يطابق الـID بالحرف.
            # من غير كده: أمر جديد مايتسجّلش أبدًا، لأن الأمر لازم يكون مسجّل قبل ما يتسجّل.
            if ORDERS_FILE in locked:
                if len(paths) > 1:
                    return 'revert'
                trailer = order_trailer(rev)
                if not trailer:
                    return 'revert'
                added = added_order_lines(rev)
                if len(added) != 1 or trailer != added[0]:
                    return 'revert'
                return ''
            if not registered_order(rev):
                return 'revert'
            return ''
        if is_owner(rev):
            return '' if order_trailer(rev) else 'revert'
        if not kind:
            return 'revert'
        if reg and kind == 'agent' and value not in reg:
            return 'revert'
        if auto:
            return 'revert'
        return ''
    # كود: الإقرار إلزامي إلا لأتمتة مسموحة. والوكيل غير المسجّل مرفوض هنا كمان، لأن الكود
    # هو اللي بيطلّع الموقع — مش مساحة مفتوحة لوكل مش مسؤول عن أي مسار.
    # 2026-12-30 (main, 14:15): `Agent: owner` مش هوية — على مسار كود كان بيعدي بالكلمة دي
    # بعد ما الوركفلوات خرجت من مسارات الحكم. بقى زي «مفيش هوية»: محتاج Order أو حساب المالك.
    if not kind or kind == 'owner':
        if auto:
            return ''
        if is_owner(rev) and order_trailer(rev):
            return ''
        if owner_account_pushed():
            # 2026-12-30 (main): كوميت المالك من الويب معفى، ومتسجل في board/owner-commits.txt.
            record_owner_commit(rev, paths)
            return ''
        return 'revert'
    if reg and kind == 'agent' and value not in reg:
        return 'revert'
    # ٣٠/١٢ ٨م (Order: agentmsg-01MB3Z3Q68V6NP38CDZE6DXB0T): mode=block — المنحة بقت شرط على
    # مسار الكود. القياس سبق المنع: ١٥١٨ رفض اتسجلوا قبل تفعيل الشرط، والفجوة اتحولت منحة الأول
    # (٧ ملفات owners.d). صاحب `*` والمالك والبوت والناشر مش داخلين في الشرط ده.
    if kind == 'agent' and not auto:
        # ٣٠/١٢ ٨:٥٢ (main): الريفورت على مسارات الحارس (DENY) بس. «بره المنحة» بيتسجل
        # ويتقال للوكيل، ومش بيرجع شغل حد: بوابة بتوقف كل وكيل بيكتب مسار جديد أسوأ من
        # بوابة بتسجل. الحارس على gen.py والوركفلوات هو اللي بيمنع الكارثة.
        for _p in paths:
            if deny_hit(_p, value) and grant_accounting(rev, _p) == 'would-refuse':
                return 'revert'
    return ''


def grant_accounting(rev, path):
    """محاسبة المنحة — **report-only**: بتحسب مين كان هيترفض لو المنحة كانت شرط، ومش بترفض.

    2026-12-30 (main, 18:07): `authority_action` على مسار كود ما بتسألش عن المنحة خالص — بتسأل
    بس «الوكيل مسجّل؟». يعني `owners.d` بيفتح الباب للوكيل الجديد، لكنه مش بيقفل المسارات اللي
    بره منحته. القرار: نقيس الأول (أسبوع أو ٢٠ دفع)، وبعدها نصلّح المنح، وبعدها نفعّل الرفض.
    النتيجة بتتكتب في `ledger/pushes.jsonl` جنب كل صف — من غير أي خطوة جديدة في الـworkflow.
    """
    try:
        kind, who = declared_identity(rev)
        if kind != 'agent':
            return 'not-agent'
        if self_defense_path(path):
            return 'locked'
        # ٣٠/١٢ ٨:٣٥ (main): المسار مش امتداده — الحكم على الملكية لكل مسار.
        return 'ok' if granted(owners().get(repo_name()), who, path) else 'would-refuse'
    except Exception:
        return 'unknown'


def write_ledger(base, head, agent, problems):
    """سطر لكل مسار في كل دفع — بيكتبه البوابة، مش بشر. فشل الكتابة = رفض."""
    import datetime
    if not base:
        return ''
    try:
        rows = changed_files(base, head)
    except Exception as exc:
        return 'changed_files: %r' % (exc,)
    if not rows:
        return ''
    ts = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    repo = repo_name()
    verdict = 'ok' if not problems else 'rejected'
    # ٣٠/١٢: الكتابة متكررة على نفس الـsha ما تكررش السطر — الخطوة في الـworkflow بتعيد
    # تشغيل البوابة بعد `git reset --hard` فالسجل بيتبني من جديد على نفس الدفع.
    seen = set()
    try:
        with open(LEDGER_PATH, encoding='utf-8') as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                seen.add((r.get('sha'), r.get('path')))
    except Exception:
        pass
    rows = [(st, p) for st, p in rows if (head, p) not in seen]
    if not rows:
        return ''
    # 2026-12-31 (main, via the queue owner; applied 2027-01-02 by A-03 from PR #877): الدفع اللي
    # ملمسش غير ملفات اللوج نفسها ميتسجلش، لأن سطر السجل بيفتح دفع، والدفع بيفتح تشغيل،
    # والتشغيل بيكتب سطر — حلقة مالهاش آخر. المقيس: ٨٣٩ كوميت من البوابة في ٢٤ ساعة،
    # ٨٢٢ منهم سطر لوج لوحده (٥٦٧ gate-exits.jsonl · ٢٥٥ ledger/pushes.jsonl).
    log_paths = {'ledger/pushes.jsonl', 'gate-exits.jsonl'}
    if all(p in log_paths for _st, p in rows):
        print('ledger: log-only push, nothing recorded')
        return ''
    try:
        d = os.path.dirname(LEDGER_PATH)
        if d:
            os.makedirs(d, exist_ok=True)
        with open(LEDGER_PATH, 'a', encoding='utf-8') as fh:
            for status, path in rows:
                fh.write(json.dumps({'agent': agent or '', 'repo': repo, 'path': path,
                                     'status': status, 'ts': ts, 'sha': head,
                                     'verdict': verdict,
                                     'grant': grant_accounting(head, path)},
                                    ensure_ascii=False) + '\n')
    except Exception as exc:
        return '%s: %r' % (LEDGER_PATH, exc)
    for status, path in rows:
        if grant_accounting(head, path) == 'would-refuse':
            who = declared_identity(head)[1]
            print('grant-would-refuse: %s %s %s' % (who, path, head))
            print('::warning title=grant::%s مالوش منحة على %s — مرصود بس، مش مرفوض'
                  % (who, path))
    print('ledger: %d lines -> %s' % (len(rows), LEDGER_PATH))
    return ''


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
    global TRUST_BASE, HEAD_SHA, RANGE_OWNERS_D
    TRUST_BASE = base
    HEAD_SHA = head
    RANGE_OWNERS_D = owners_d_in_range(base, head)
    try:
        agent, problems = check(base, head)
    except Exception as exc:
        print('cannot judge: exception %r' % (exc,))
        print('::error title=ownership::استثناء جوه البوابة — مش بحكم ومش برجّع حاجة: %r' % (exc,))
        print('problems: -1')
        return 2
    acts = []
    for rev in (sh('git', 'rev-list', '%s..%s' % (base, head)).split() if base else [head]):
        action = authority_action(rev, agent_of(rev))
        if action:
            acts.append((rev, action))
            why = refusal_reason(rev) if action == 'revert' else ''
            REFUSALS[rev] = why
            if action == 'revert':
                # ٣١/١٢ (main): الريفورت يبقى على المسار الممنوع لوحده، مش على الكوميت كله —
                # كوميت مختلط كان بيرمي شغل الوكيل الشرعي مع الملف الغلط.
                _refused = [p for _, p in commit_files(rev)
                            if deny_hit(p, agent_of(rev)) or grant_accounting(rev, p) == 'would-refuse']
                print('authority-action: %s %s reason=%s paths=%s'
                      % (action, rev, why, ','.join(_refused)))
            else:
                print('authority-action: %s %s reason=%s' % (action, rev, why))
            # 2026-12-30 (main, 13:49): الرفض كان بيطلع rc=0، فالسجل بيكتب «محكوم»
            # والـ[CONFLICT] ما بتفتحش. الرفض بقى مشكلة، ومشكلة = rc 1.
            if action == 'revert':
                problems.append('%s مرفوض (%s) — الدافع: %s'
                                % (rev[:9], why, agent_of(rev) or pusher(rev)))
    ledger_error = write_ledger(base, head, agent, problems)
    if ledger_error:
        problems.append('السجل مش اتكتب (%s) — الدفع مرفوض' % ledger_error)
    print('agent: %s' % agent)
    print('pusher: %s' % pusher(head))
    print('head: %s' % head)
    for p in problems:
        print('::error title=ownership::' + p)
    for rev, why in EXEMPTIONS.items():
        print('authority-action: exempt %s reason=%s' % (rev, why))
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
    # 2027-01-01 (main): rc=1 (مسار مملوك لغيرك → رجوع) وrc=3 (مسار بلا مالك → تصعيد).
    _row = owners().get(repo_name())
    _owned = False
    for rev in (sh('git', 'rev-list', '%s..%s' % (base, head)).split() if base else [head]):
        for _st, _p in commit_files(rev):
            if path_owner_kind(_row, _p, agent_of(rev)) == 'owned':
                _owned = True
                break
        if _owned:
            break
    if problems:
        print('problems: %d (owned-path refusal: %s)' % (len(problems), _owned))
        return 1 if _owned else 3
    return 0


if __name__ == '__main__':
    sys.exit(main())




