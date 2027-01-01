"""Probe Arabic publishers: can we read them at all, and do they expose RSS?
Writes data/publishers.json. Measured, never assumed."""
import json, glob, urllib.request, urllib.parse, urllib.error
import concurrent.futures as cf
import datetime as dt
import re
import sys

UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120 Safari/537.36')
RSS_PATHS = ['/feed', '/rss', '/rss.xml', '/feed/rss2',
             '/feeds/posts/default?alt=rss', '/ar/feed', '/feed/', '/rss/',
             '/feeds/rss']


def get(u, timeout=20):
    try:
        req = urllib.request.Request(u, headers={
            'User-Agent': UA,
            'Accept': 'application/rss+xml,application/xml,text/html;q=0.9,*/*;q=0.8'})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers.get('content-type', ''), r.read(400000)
    except urllib.error.HTTPError as e:
        return e.code, '', b''
    except Exception as e:
        return 'ERR', '', str(e)[:60].encode()


def probe(domain):
    out = {'domain': domain, 'home': None, 'rss': None, 'rss_items': 0, 'rss_kind': ''}
    s, ct, b = get('https://' + domain + '/')
    out['home'] = {'status': s, 'ct': ct[:40], 'bytes': len(b)}
    for p in RSS_PATHS:
        s, ct, b = get('https://' + domain + p)
        if s != 200 or not b:
            continue
        head = b[:3000]
        if b'<rss' in head or b'<feed' in head or b'<?xml' in b[:200]:
            items = len(re.findall(rb'<item[ >]', b)) or len(re.findall(rb'<entry[ >]', b))
            if items > 0:
                out['rss'] = {'path': p, 'status': s, 'ct': ct[:40], 'bytes': len(b)}
                out['rss_items'] = items
                out['rss_kind'] = 'rss' if b'<rss' in head else 'atom'
                break
    return out


def collect_domains():
    domains = set()
    q = json.load(open('data/queue.json'))
    for it in q['queue']:
        for s in (it.get('languages', {}).get('ar') or {}).get('sources') or []:
            u = s.get('url') or ''
            if u:
                domains.add(urllib.parse.urlsplit(u).netloc.replace('www.', ''))
    for f in glob.glob('editorial/*.json'):
        d = json.load(open(f))
        for s in (d.get('langs', {}).get('ar') or {}).get('sources') or []:
            u = s.get('url') or ''
            if u:
                domains.add(urllib.parse.urlsplit(u).netloc.replace('www.', ''))
    return domains


CANDIDATES = [
    'daraj.com', 'raseef22.net', 'almanassa.com', 'madamasr.com', 'weghatnazar.com',
    'al-fanar.org', 'manshoor.com', 'arabyoum.com', 'al-ain.com', 'attaqa.net',
    'ultrasawt.com', 'noonpost.com', 'hafryat.com', 'idfaa.net', 'almodon.com',
    'alaraby.co.uk', 'newarab.com', 'aawsat.com', 'alquds.co.uk', 'annahar.com',
    'alkhaleej.ae', 'alittihad.ae', 'alroya.om', 'okaz.com.sa', 'alriyadh.com',
    'aleqt.com', 'argaam.com', 'almalnews.com', 'masrawy.com', 'youm7.com',
    'elwatannews.com', 'elbalad.news', 'almasryalyoum.com', 'dostor.org',
    'maspero.eg', 'ahram.org.eg', 'akhbarelyom.com', 'tahiamasr.com',
    'vetogate.com', 'cairolive24.com', 'youlyou.com', 'npa-ar.com',
    'euronews.com', 'dw.com', 'bbc.com', 'aljazeera.net', 'cnbcarabia.com',
    'eremnews.com', 'skynewsarabia.com', 'alarabiya.net',
]


def main():
    domains = collect_domains()
    domains.update(CANDIDATES)
    domains = {d for d in domains if d and '.' in d}
    print('probing', len(domains), 'domains', file=sys.stderr)
    with cf.ThreadPoolExecutor(12) as ex:
        res = list(ex.map(probe, sorted(domains)))
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=2))).isoformat(timespec='seconds')
    json.dump({'checked_at': now, 'rows': res},
              open('data/publishers.json', 'w'), ensure_ascii=False, indent=1)
    home_ok = [r for r in res if isinstance(r['home'], dict) and r['home']['status'] == 200]
    print('checked_at', now)
    print('home 200:', len(home_ok), 'of', len(res))
    print('rss found:', sum(1 for r in res if r['rss']))


if __name__ == '__main__':
    main()
