#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_guard.py — الباني يشتغل بنسخة صاحبه، مش بنسخة أي حد كتب فوقه.

2026-12-28 19:35 (قرار main): الحماية قبل النشر، مش بعده.
البوابة (`ownership_gate.py`) بتشتغل على `push` — يعني بعد ما الكوميت بقى على main — وبتسجّل
وتفتح issue، ومش بترجّع حاجة. النهاردة ده كلّف تلات مرات: بلوك `page-sections` اتمسح ١٨:٥٥،
باتش ١٩ اتمسح مرتين (١٩:٢٩ و١٩:٣٢)، وجدول الأقسام اتمسح ١٩:٢٩ — كل مرة حد كتب `gen.py` من
نسخة محلية قديمة.

الطريقة: بصمة `ala-ras-build/gen.py.sha256` بيكتبها مالك الملف في نفس الكوميت اللي بيعدّل الملف.
لو البصمة مش مطابقة، الملف بيرجع لآخر كوميت بصمته مطابقة، **والبناء بيكمل**. الشغل الحقيقي اللي
جنبه ما يتلمسش، ومفيش revert لكوميت كامل، ومفيش بناء بيقف.

  python3 .github/gen_guard.py            # فحص واسترجاع لو لزم
  python3 .github/gen_guard.py --check    # فحص بس، من غير أي كتابة
"""
import hashlib
import json
import re
import os
import subprocess
import sys
import urllib.request

TARGET = 'ala-ras-build/gen.py'
PIN = 'ala-ras-build/gen.py.sha256'
# 2026-12-28 19:38 (main, الخيار أ): المرجع هو **مالك الملف**، مش ملف بصمة جنبه. ملف البصمة
# أي حد بيدفع في الريبو يقدر يكتبه مع نسخته القديمة — يعني بيحمي من اللي مش عارف، مش من اللي
# بيكتب فوق. المرجع بقى آخر كوميت على الملف **موقّع بوكيل الترند**.
OWNER = 'agent-01MAVAQEGFY027E91946DHW2GY'  # 2026-12-29 08:36 (main): المالك بقى وكيل الموقع، مطابق لـowners.json.
# الحارس اللي مرجعه مالك تاني بيرجّع ملف سليم لنسخة قديمة ويسمي ده حماية — ده اللي مسح hub_apply في 25c07dd.
LOOK_BACK = 400


def sh(*args):
    return subprocess.run(args, capture_output=True, text=True)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pinned():
    """بصمة نسخة المالك: آخر كوميت على الملف موقّع بـOWNER. ملف البصمة بديل مؤقت بس."""
    agent_re = re.compile(r'Agent:\s*(A-\d{2}|agent-[A-Z0-9]{20,})')
    subject_re = re.compile(r'^\s*\[(agent-[A-Z0-9]{20,})\]', re.M)
    log = sh('git', 'log', '--format=%H', '-%d' % LOOK_BACK, '--', TARGET).stdout.split()
    for sha in log:
        body = sh('git', 'log', '-1', '--format=%B', sha).stdout
        m = agent_re.search(body) or subject_re.search(body)
        if not m or m.group(1) != OWNER:
            continue
        blob = sh('git', 'show', '%s:%s' % (sha, TARGET))
        if blob.returncode == 0:
            print('gen_guard: المرجع كوميت %s (موقّع بوكيل الترند)' % sha[:9])
            return digest(blob.stdout.encode('utf-8'))
    # مؤقت: لحد ما مالك الملف يوقّع كوميت على الملف، بنستخدم ملف البصمة لو موجود.
    try:
        first = open(PIN, encoding='utf-8').read().split()[0]
    except (OSError, IndexError):
        return ''
    if len(first) == 64:
        print('gen_guard: مفيش كوميت موقّع للمالك — باستخدام %s مؤقتًا' % PIN)
        return first
    return ''


def restore(expected):
    """آخر كوميت الملف فيه بالبصمة دي — نرجّع منه. (كوميت، مصدر الاسترجاع)."""
    log = sh('git', 'log', '--format=%H', '-%d' % LOOK_BACK, '--', TARGET)
    for sha in log.stdout.split():
        blob = sh('git', 'show', '%s:%s' % (sha, TARGET))
        if blob.returncode != 0:
            continue
        if digest(blob.stdout.encode('utf-8')) == expected:
            return sha
    return ''


def say_issue(expected, actual, from_sha):
    """issue واحدة بالاسم والوقت — بس لو التوكن موجود. الفشل هنا مش فشل البناء."""
    tok = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    repo = os.environ.get('GITHUB_REPOSITORY')
    if not tok or not repo:
        return
    body = ('**الملف:** `%s`\n\n'
            '**البصمة المتوقعة:** `%s`\n**اللي كان على الشجرة:** `%s`\n\n'
            '**اترجّع من:** `%s`\n\n'
            'البناء كمّل بنسخة صاحب الملف. اللي كتب الملف من نسخة قديمة: البصمة بتتكتب في نفس '
            'الكوميت اللي بيعدّل الملف، ومالك الملف هو اللي بيحدّثها.\n' % (TARGET, expected, actual, from_sha or '—'))
    req = urllib.request.Request(
        'https://api.github.com/repos/%s/issues' % repo,
        data=json.dumps({'title': '[BUILD GUARD] %s اتكتب من نسخة مش بتاعة صاحبه — اترجع' % TARGET,
                         'body': body}).encode(),
        headers={'Authorization': 'Bearer ' + tok, 'Accept': 'application/vnd.github+json',
                 'User-Agent': 'gen-guard', 'Content-Type': 'application/json'})
    try:
        urllib.request.urlopen(req, timeout=20).read()
    except Exception as exc:  # noqa: BLE001
        print('::warning::ماقدرتش أفتح issue (%s) — السطر في اللوج كفاية' % type(exc).__name__)


def main(argv):
    expected = pinned()
    if not expected:
        print('::warning::مفيش %s — الحارس مش شغال. مالك الملف يكتبها.' % PIN)
        return 0
    try:
        actual = digest(open(TARGET, 'rb').read())
    except OSError as exc:
        print('::warning::%s مش موجود (%s)' % (TARGET, type(exc).__name__))
        return 0
    if actual == expected:
        print('gen_guard: البصمة مطابقة (%s)' % expected[:12])
        return 0
    from_sha = restore(expected)
    print('gen_guard: البصمة مش مطابقة — متوقع %s، لقيت %s' % (expected[:12], actual[:12]))
    if not from_sha:
        print('::warning::مفيش كوميت في آخر %d فيه البصمة دي — الملف اتساب زي ما هو، والبناء كمّل'
              % LOOK_BACK)
        say_issue(expected, actual, '')
        return 0
    if '--check' in argv:
        print('gen_guard --check: هيرجع من %s (مش بيكتب حاجة)' % from_sha[:9])
        return 0
    got = sh('git', 'checkout', from_sha, '--', TARGET)
    if got.returncode != 0:
        print('::warning::الاسترجاع فشل: %s' % got.stderr.strip()[:200])
        return 0
    now = digest(open(TARGET, 'rb').read())
    print('gen_guard: اترجع من %s — البصمة بقت %s' % (from_sha[:9], now[:12]))
    say_issue(expected, actual, from_sha)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
