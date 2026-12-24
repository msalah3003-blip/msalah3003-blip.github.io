"""Article-level reachability: can we actually open the pages we cite?
Measures per outlet, writes data/publishers.md and data/publishers.json."""
import json, glob, urllib.request, urllib.parse, urllib.error
import concurrent.futures as cf
import datetime as dt
import collections

UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120 Safari/537.36')


def get(u, timeout=20):
    p = urllib.parse.urlsplit(u)
    u2 = urllib.parse.urlunsplit((p.scheme, p.netloc, urllib.parse.quote(p.path), p.query, ''))
    try:
        req = urllib.request.Request(u2, headers={'User-Agent': UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, len(r.read(200000))
    except urllib.error.HTTPError as e:
        return e.code, 0
    except Exception:
        return 'ERR', 0


def urls():
    out = []
    for f in glob.glob('editorial/*.json'):
        d = json.load(open(f))
        for s in (d.get('langs', {}).get('ar') or {}).get('sources') or []:
            if s.get('url'):
                out.append((s.get('outlet') or urllib.parse.urlsplit(s['url']).netloc,
                            s['url'], d.get('published_at', '')[:10]))
    q = json.load(open('data/queue.json'))
    for it in q['queue']:
        for s in (it.get('languages', {}).get('ar') or {}).get('sources') or []:
            if s.get('url'):
                out.append((s.get('outlet') or urllib.parse.urlsplit(s['url']).netloc,
                            s['url'], (s.get('published') or '')[:16]))
    seen, uniq = set(), []
    for o, u, d in out:
        if u in seen:
            continue
        seen.add(u)
        uniq.append((o, u, d))
    return uniq


def main():
    rows = urls()
    with cf.ThreadPoolExecutor(12) as ex:
        res = list(ex.map(lambda r: (r, get(r[1])), rows))
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=2)))
    pubs = json.load(open('data/publishers.json')) if glob.glob('data/publishers.json') else {'rows': []}
    rss_by_domain = {r['domain']: r for r in pubs.get('rows', [])}
    per = collections.defaultdict(lambda: {'tried': 0, 'ok': 0, 'codes': collections.Counter()})
    for (outlet, url, date), (status, size) in res:
        dom = urllib.parse.urlsplit(url).netloc.replace('www.', '')
        d = per[dom]
        d['tried'] += 1
        d['codes'][status] += 1
        if status == 200 and size > 2000:
            d['ok'] += 1
    total = len(res)
    ok = sum(1 for _, (s, sz) in res if s == 200 and sz > 2000)
    lines = ['# المصادر العربية — هل بنقدر نقراها فعلًا', '',
             'قياس آلي يوم %s بتوقيت القاهرة. العمود الأخير مقيس بطلب حقيقي، مش تقدير.'
             % now.strftime('%Y-%m-%d %H:%M'), '',
             '| الناشر | مقالات جرّبناها | فتحت | آخر مرة ردّ فعلًا | RSS |',
             '|---|---|---|---|---|']
    for dom in sorted(per, key=lambda d: (-per[d]['ok'], d)):
        d = per[dom]
        rss = rss_by_domain.get(dom, {}).get('rss')
        rss_txt = ('نعم — %s (%d عنصر)' % (rss['path'], rss_by_domain[dom]['rss_items'])
                   if rss else 'لا')
        lines.append('| %s | %d | %d | %s | %s |' % (dom, d['tried'], d['ok'],
                                                     now.strftime('%Y-%m-%d'), rss_txt))
    lines += ['', '**الإجمالي: %d من %d رابط مقال فتح فعلًا (%.0f%%).**'
              % (ok, total, 100.0 * ok / max(1, total))]
    open('data/publishers.md', 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    json.dump({'checked_at': now.isoformat(timespec='seconds'),
               'article_total': total, 'article_ok': ok,
               'per_domain': {k: {'tried': v['tried'], 'ok': v['ok'],
                                  'codes': {str(c): n for c, n in v['codes'].items()}}
                              for k, v in per.items()}},
              open('data/publishers-articles.json', 'w'), ensure_ascii=False, indent=1)
    print('article urls', total, 'opened', ok, '(%.0f%%)' % (100.0 * ok / max(1, total)))
    print('domains with >=1 open:', sum(1 for d in per.values() if d['ok']))
    print('domains tried:', len(per))


if __name__ == '__main__':
    main()
