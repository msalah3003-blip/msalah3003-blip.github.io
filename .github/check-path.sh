#!/bin/sh
# check-path.sh — قبل الكوميت: المسار ده محمي؟ ومحتاج إيه؟
#
#   sh .github/check-path.sh <مسار> [<مسار> ...] [--agent <معرّفك>]
#
# بيقرا نفس البوابة (.github/ownership_gate.py) ونفس owners.json — مش نسخة تانية من القاعدة.
# بيشتغل من جوه clone الريبو (أي مكان).
set -e
exec python3 - "$@" <<'PY'
import importlib.util, json, os, subprocess, sys

args = sys.argv[1:]
agent = ''
paths = []
i = 0
while i < len(args):
    if args[i] == '--agent' and i + 1 < len(args):
        agent = args[i + 1]; i += 2; continue
    paths.append(args[i]); i += 1
if not paths:
    print('الاستخدام: sh .github/check-path.sh <مسار> [<مسار> ...] [--agent <معرّفك>]')
    sys.exit(2)

root = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True).stdout.strip() or os.getcwd()
gate_file = os.path.join(root, '.github', 'ownership_gate.py')
if not os.path.exists(gate_file):
    print('مش لاقي .github/ownership_gate.py — شغّل السكربت من جوه clone الريبو.')
    sys.exit(2)
os.chdir(root)

spec = importlib.util.spec_from_file_location('ownership_gate', gate_file)
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

try:
    row = g.owners().get(g.repo_name())
except Exception:
    row = None

def allowed_agents_for(pat):
    for p, ok in g.DENY:
        if pat == p:
            return sorted(ok)
    return []

for p in paths:
    pat = g.deny_pattern(p)
    print('=== %s' % p)
    if pat:
        ok = allowed_agents_for(pat)
        print('محمي: أيوة — النمط: %s' % pat)
        print('مين يقدر يكتب عليه: %s' % (' · '.join(ok) if ok else 'المالك'))
        if p in g.LOCKED_PATHS or p.startswith('owners.d/'):
            print('محتاج: أمر مسجّل في board/orders.txt + سطر في رسالة الكوميت بالحرف:')
            print('    Order: agentmsg-<ULID>   (أو chatevent-<ULID>)')
            print('والكوميت يخص المسار لوحده لو بيسجّل أمر جديد في board/orders.txt.')
        else:
            print('محتاج: سطر في رسالة الكوميت:  Order: agentmsg-<ULID>')
            print('+ الوكيل يكون مسجّل في owners.json (أو يكون من اللي فوق).')
    else:
        print('محمي: لأ')
        print('محتاج: سطر في رسالة الكوميت:  Agent: <معرّفك>')
        print('+ منحة على المسار في owners.json (owner_agent / who_else_may_write) أو owners.d.')
    if agent:
        try:
            ok = g.allowed(row, agent, p)
        except Exception:
            ok = None
        if ok:
            print('أنت (%s): مسموح ✓' % agent)
        else:
            print('أنت (%s): مش مسموح ✗ — محتاج منحة في owners.json أو أمر.' % agent)
PY
