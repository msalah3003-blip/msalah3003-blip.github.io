#!/usr/bin/env python3
"""عدّاد زيارات صفحات الاشتراك /go/sub/<slug>/ — يومي.

كل صفحة بتبعت ضربة على abacus.jasoncameron.dev من داخل الـHTML بتاعها،
فالسكربت بيقرا المفتاح من الصفحة نفسها (مش من قايمة مكتوبة بإيد) ويسأل
abacus عن قيمته. المفتاح اللي مش موجود = الصفحة عمرها ما اتزورت.

بيسجّل كمان أي مفتاح متكرر بين صفحتين — ده كان سبب باج ٢٥/١٢:
٣ صفحات اتولدت بمفتاح `sub-alaamaqar` فزياراتهم كانت بتتحسب على الأعماق.

  python3 tools/sub_counters.py [YYYY-MM-DD]
"""
import datetime
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HIT = re.compile(r'abacus\.jasoncameron\.dev/hit/oneworld-evo/([A-Za-z0-9_-]+)')
GET = 'https://abacus.jasoncameron.dev/get/oneworld-evo/%s'


def pages():
    base = os.path.join(ROOT, 'go', 'sub')
    if not os.path.isdir(base):
        return []
    out = []
    for slug in sorted(os.listdir(base)):
        p = os.path.join(base, slug, 'index.html')
        if not os.path.isfile(p):
            continue
        body = open(p, encoding='utf-8', errors='replace').read()
        m = HIT.search(body)
        out.append({'slug': slug, 'key': m.group(1) if m else None})
    return out


def value(key):
    """None = المفتاح مش موجود (صفر زيارة). 'unread' = الخدمة ما ردّتش."""
    if not key:
        return 'unread'
    p = subprocess.run(['curl', '-s', '-m', '20', '-w', '\n%{http_code}', GET % key],
                       capture_output=True, text=True)
    lines = (p.stdout or '').strip().splitlines()
    if not lines:
        return 'unread'
    code = lines[-1].strip()
    body = '\n'.join(lines[:-1])
    if code == '200':
        try:
            return int(json.loads(body)['value'])
        except Exception:
            return 'unread'
    if code == '404':
        return None
    return 'unread'


def main():
    day = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()
    rows = pages()
    for r in rows:
        r['opens'] = value(r['key'])
        r['visits'] = r['opens']  # اسم قديم، للتوافق — المعنى: فتح صفحة التحويل
    seen = {}
    for r in rows:
        if r['key']:
            seen.setdefault(r['key'], []).append(r['slug'])
    dup = {k: v for k, v in seen.items() if len(v) > 1}
    visited = [r for r in rows if isinstance(r['visits'], int) and r['visits'] > 0]
    unread = [r['slug'] for r in rows if r['visits'] == 'unread']
    data = {
        'schema': 'audience/sub-counters/1',
        'date': day,
        'source': 'abacus.jasoncameron.dev — المفتاح مقروء من HTML الصفحة نفسها',
        'totals': {
            'pages': len(rows),
            'pages_with_visits': len(visited),
            'opens_sum': sum(r['opens'] for r in visited),
            'visits_sum': sum(r['opens'] for r in visited),  # اسم قديم
            'pages_never_visited': sum(1 for r in rows if r['visits'] is None),
            'pages_unread': len(unread),
        },
        'duplicate_keys': dup,
        'pages': rows,
    }
    if dup:
        print('::error::مفتاح عدّاد متكرر بين صفحات: %s' % json.dumps(dup, ensure_ascii=False), file=sys.stderr)
    if unread:
        print('::warning::صفحات ما اتقرأتش: %s' % ', '.join(unread), file=sys.stderr)
    print(json.dumps(data, ensure_ascii=False, indent=1))
    return 1 if dup else 0


if __name__ == '__main__':
    sys.exit(main())
