#!/usr/bin/env python3
"""تغطية عدّاد الزيارات على صفحات الموقع — تقرير وحقن.

  python3 tools/counter_coverage.py report [YYYY-MM-DD]
      يعدّ كل ملفات HTML، ويقسمها: بيحمّل i18n.js · عدّاد inline · عدّاد تاني · بلا عدّاد.
      المخرج JSON على stdout.

  python3 tools/counter_coverage.py add <section> [--apply]
      يحقن عدّاد inline (زي اللي في ala-ras-kol-daqiqa/app.js) قبل </body> في كل صفحة
      ناقصة جوّه القسم. من غير --apply بيقول هيعمل إيه وبس.

المفتاح `pv-<المسار كامل بشرطات>` — مش أول جزء من المسار، عشان قسمين مش
يتشاركوا مفتاح واحد. والحقن idempotent: لو الصفحة فيها عدّاد، مبيتلمسش.
"""
import datetime
import json
import os
import re
import sys

LOAD = re.compile(r'<script[^>]+src="[^"]*i18n\.js"')
OTHER = re.compile(r'googletagmanager|gtag\(|goatcounter|cloudflareinsights|plausible|umami|matomo', re.I)
SNIPPET = """<script>/* عدّاد الصفحات — مفتاح pv-<المسار> على abacus.jasoncameron.dev */
(function(){try{var p=location.pathname.replace(/^\\/+|\\/+$/g,'').replace(/\\//g,'-').replace(/\\.html$/,'')||'home';
var k='pv-'+p.replace(/[^a-z0-9_-]/gi,'').toLowerCase();
new Image().src='https://abacus.jasoncameron.dev/hit/oneworld-evo/'+k+'?t='+Date.now();}catch(e){}})();
</script>
"""


def html_files():
    for root, dirs, files in os.walk('.'):
        if '/.git' in root or root.startswith('./.git'):
            continue
        for f in files:
            if f.endswith('.html'):
                yield os.path.join(root, f)


def classify(path):
    try:
        s = open(path, encoding='utf-8', errors='replace').read(300000)
    except Exception:
        return 'unread'
    if LOAD.search(s) or 'abacus.jasoncameron.dev' in s:
        return 'counted'
    if OTHER.search(s):
        return 'other'
    return 'none'


def report(day):
    from collections import Counter
    tot = 0
    by = Counter()
    miss = {}
    for p in html_files():
        tot += 1
        k = classify(p)
        by[k] += 1
        if k in ('none', 'other'):
            top = os.path.relpath(p, '.').split('/')[0] if '/' in os.path.relpath(p, '.') else '(root)'
            miss.setdefault(top, []).append(os.path.relpath(p, '.'))
    data = {
        'schema': 'audience/page-coverage/1', 'date': day,
        'source': 'كل ملفات .html في الريبو — تحميل i18n.js أو عدّاد inline = متغطي',
        'totals': {'html': tot, 'counted': by['counted'], 'other_counter': by['other'],
                   'none': by['none'], 'unread': by['unread'],
                   'coverage_pct': round(100.0 * by['counted'] / tot, 1) if tot else None},
        'uncovered_by_section': {k: len(v) for k, v in sorted(miss.items(), key=lambda x: -len(x[1]))},
    }
    print(json.dumps(data, ensure_ascii=False, indent=1))
    return 0


def add(section, apply):
    base = section.rstrip('/')
    changed = skipped = 0
    for p in html_files():
        rel = os.path.relpath(p, '.')
        if not (rel == base + '.html' or rel.startswith(base + '/')):
            continue
        if classify(p) == 'counted':
            skipped += 1
            continue
        s = open(p, encoding='utf-8', errors='replace').read()
        if '</body>' not in s:
            print('  SKIP (مفيش </body>): %s' % rel); skipped += 1; continue
        new = s.replace('</body>', SNIPPET + '</body>', 1)
        if apply:
            open(p, 'w', encoding='utf-8').write(new)
        changed += 1
        if changed <= 3:
            print('  %s %s' % ('حقن' if apply else 'هيحقن', rel))
    print('%s: %d صفحة، %d اتلمست، %d اتخطّت%s'
          % (base, changed + skipped, changed, skipped, '' if apply else ' (dry-run — زوّد --apply)'))
    return 0


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'report'
    if mode == 'report':
        day = sys.argv[2] if len(sys.argv) > 2 else datetime.date.today().isoformat()
        sys.exit(report(day))
    if mode == 'add':
        if len(sys.argv) < 3:
            print('الاستخدام: counter_coverage.py add <section> [--apply]', file=sys.stderr); sys.exit(2)
        sys.exit(add(sys.argv[2], '--apply' in sys.argv))
    print('mode غير معروف: %s' % mode, file=sys.stderr); sys.exit(2)
