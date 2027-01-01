#!/usr/bin/env python3
"""فحص أوصاف الفيديوهات: كل قناة ليها صفحة /go/sub/<slug>/ لازم سطرها يبقى في الوصف.

بيقرا خريطة الهاندل → slug من صفحات `go/sub/*/index.html` نفسها (مش قايمة
مكتوبة بإيد)، وبعدها لكل قناة: /about → channelId → RSS → يعدّ الفيديوهات
اللي في وصفها اللينك.

قواعد القياس:
- الـfeed اللي بيرجع فاضي = **unread** مش صفر (يوتيوب بيعمل throttle).
- القناة اللي ملهاش صفحة اشتراك = **no_page** ومش بتتحسب في النسبة.
- المخرج JSON على stdout، والسكربت بيفشل (exit 1) **بس** لو مفيش أي قناة اتقرأت.

  python3 tools/check_descriptions.py [YYYY-MM-DD]
"""
import datetime
import json
import os
import re
import subprocess
import sys

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")
HOST = os.environ.get('SITE_HOST', 'msalah3003-blip.github.io')


def curl(url, timeout=20):
    p = subprocess.run(['curl', '-s', '-m', str(timeout), '-A', UA, url],
                       capture_output=True, text=True)
    return p.stdout or ''


def handle_to_slug():
    """(هاندل أو channel-id) → slug صفحة الاشتراك، من صفحات go/sub نفسها.

    بعض الصفحات بتحوّل على `@handle` وبعضها على `channel/UC…` — لازم الاتنين،
    وإلا القنوات اللي صفحتها بالـID تتحسب «ملهاش صفحة» وهي ليها.
    """
    base = os.path.join('go', 'sub')
    out = {}
    if not os.path.isdir(base):
        return out
    for slug in sorted(os.listdir(base)):
        p = os.path.join(base, slug, 'index.html')
        if not os.path.isfile(p):
            continue
        body = open(p, encoding='utf-8', errors='replace').read()
        m = re.search(r'youtube\.com/(@[A-Za-z0-9_-]+)', body)
        if m:
            out[m.group(1).lower()] = slug
        for cid in re.findall(r'youtube\.com/channel/(UC[\w-]{22})', body):
            out[cid.lower()] = slug
    return out


def handles():
    src = open(os.path.join('tools', 'audience_snapshot.py'), encoding='utf-8').read()
    m = re.search(r'HANDLES\s*=\s*\[(.*?)\]', src, re.S)
    return re.findall(r'"([^"]+)"', m.group(1)) if m else []


def main():
    day = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()
    h2s = handle_to_slug()
    rows, unread, no_page = [], [], []
    for h in handles():
        slug = h2s.get(('@' + h).lower())
        about = curl('https://www.youtube.com/@%s/about' % h)
        m = re.search(r'"channelId":"(UC[\w-]{22})"', about) or re.search(r'externalId":"(UC[\w-]{22})"', about)
        if not slug:
            if not m:
                no_page.append('@' + h)
                continue
            slug = h2s.get(m.group(1).lower())
            if not slug:
                no_page.append('@' + h)
                continue
        if not m:
            unread.append('@' + h)
            continue
        feed = curl('https://www.youtube.com/feeds/videos.xml?channel_id=' + m.group(1))
        entries = re.findall(r'<entry>.*?</entry>', feed, re.S)
        if not entries:
            unread.append('@' + h)
            continue
        want = 'go/sub/%s/' % slug
        with_link = sum(1 for e in entries if want in e)
        rows.append({'handle': '@' + h, 'slug': slug, 'entries': len(entries),
                     'with_subscribe_link': with_link,
                     'missing': len(entries) - with_link})
    tot = sum(r['entries'] for r in rows)
    ok = sum(r['with_subscribe_link'] for r in rows)
    data = {
        'schema': 'audience/descriptions/1', 'date': day,
        'source': 'RSS media:description لكل قناة · خريطة الهاندل→slug من go/sub',
        'totals': {'channels_read': len(rows), 'channels_unread': len(unread),
                   'channels_no_page': len(no_page), 'entries': tot,
                   'with_subscribe_link': ok, 'missing': tot - ok,
                   'coverage_pct': round(100.0 * ok / tot, 1) if tot else None},
        'unread': unread, 'no_page': no_page, 'channels': rows,
    }
    for r in rows:
        if r['missing']:
            print('::warning::%s: %d من %d فيديو مفيهمش لينك %s/go/sub/%s/'
                  % (r['handle'], r['missing'], r['entries'], HOST, r['slug']), file=sys.stderr)
    if unread:
        print('::warning::%d قناة ما اتقرأتش (unread مش صفر): %s'
              % (len(unread), ', '.join(unread)), file=sys.stderr)
    print(json.dumps(data, ensure_ascii=False, indent=1))
    return 0 if rows else 1


if __name__ == '__main__':
    sys.exit(main())
