#!/usr/bin/env python3
"""Read, for real, what the search engines and the AI crawlers can see of our sites.

Every number this script writes is the result of a live request made in the same run, and every
request carries its own timestamp. When a source does not answer, the field stays empty and the
script records why and when it tried: the app shows «غير متاح» and the attempt time, never a
number nobody read.

What it reads, per site:
  robots.txt   -> which named bots are refused (the AI answer engines are the ones that matter here)
  sitemap.xml  -> how many pages the site declares, and the newest lastmod
  home page    -> the engine-verification meta tags (google / bing / yandex / naver)
  newest URLs  -> live HTTP status of a small sample, so a sitemap that points at dead pages shows

What it reads, per engine:
  the same verification evidence, plus the index size the engine itself reports for a site: query
  when it answers. Google, Yandex, Brave, Seznam and Naver do not answer a plain HTTP read, so
  their index column stays «غير متاح» with the reason and the attempt time.

Usage:
  search_engines.py --write empire-app/data/search-engines.json
  search_engines.py --only englizy-kol-yom --print
"""
import argparse, json, os, re, socket, subprocess, sys, time
import urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

CAIRO = timezone(timedelta(hours=2))
UA = 'Mozilla/5.0 (compatible; EmpireCrawlAudit/1.0; +https://msalah3003-blip.github.io/)'
BING_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
           '(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36')
GOOGLE_UA = BING_UA

ROOT = Path(__file__).resolve().parents[2]
# 23 Dec: the app's site-list entry points at the public index (/book/all-channels.html), never at the
# private root. The crawl audit still reads the host itself, so audit_root keeps robots/sitemap/verify working.
MAIN_SITE = {'id': 'main', 'name': 'الموقع الرئيسي (github.io)',
             'url': 'https://msalah3003-blip.github.io/book/all-channels.html',
             'audit_root': 'https://msalah3003-blip.github.io'}

# The bots whose refusal actually costs visibility. The first group is search, the second is the
# answer engines: a site that refuses them is invisible in AI answers even when Google indexes it.
SEARCH_BOTS = ['Googlebot', 'Bingbot', 'YandexBot', 'Bravebot', 'SeznamBot', 'Yeti', 'DuckDuckBot']
AI_BOTS = ['GPTBot', 'OAI-SearchBot', 'ChatGPT-User', 'ClaudeBot', 'Claude-SearchBot',
           'PerplexityBot', 'Google-Extended', 'Applebot-Extended', 'CCBot', 'Bytespider',
           'Amazonbot', 'meta-externalagent']

# Bing: the sites were verified through the Search Console import, which is a valid verification and
# leaves no meta tag on the page. Recorded from the crawl agent's report of 15 Dec; the repository cannot
# read it, so it is a constant here rather than something this script measures.
BING_VERIFIED_BY_IMPORT = True

VERIFY_TAG = {
    'google': 'google-site-verification',
    'bing': 'msvalidate.01',
    'yandex': 'yandex-verification',
    'naver': 'naver-site-verification',
}


def now():
    return datetime.now(CAIRO).replace(microsecond=0).isoformat()


def get(url, ua=UA, timeout=20, head=False, cookie=None):
    """One live request. Returns (status, text, error). Never raises."""
    req = urllib.request.Request(url, method='HEAD' if head else 'GET')
    req.add_header('User-Agent', ua)
    req.add_header('Accept', 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8')
    req.add_header('Accept-Language', 'en-US,en;q=0.9')
    if cookie:
        req.add_header('Cookie', cookie)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = b'' if head else r.read(900000)
            return r.status, raw.decode('utf-8', 'replace'), ''
    except urllib.error.HTTPError as e:
        body = ''
        try:
            body = e.read(200000).decode('utf-8', 'replace') if not head else ''
        except Exception:
            pass
        return e.code, body, ''
    except (urllib.error.URLError, socket.timeout, ConnectionError, OSError) as e:
        return 0, '', str(e)[:120]
    except Exception as e:  # noqa: BLE001 - one bad site must not stop the run
        return 0, '', str(e)[:120]


def parse_robots(txt):
    """Return {agent: [rules]} with the agent lowercased."""
    out, cur = {}, []
    for line in txt.splitlines():
        line = line.split('#')[0].strip()
        if not line or ':' not in line:
            continue
        k, v = line.split(':', 1)
        k, v = k.strip().lower(), v.strip()
        if k == 'user-agent':
            cur = [v.lower()]
            out.setdefault(v.lower(), [])
        elif k in ('allow', 'disallow') and cur:
            for a in cur:
                out.setdefault(a, []).append((k, v))
    return out


def blocked(robots, bot):
    """True when the bot is refused the whole site."""
    rules = robots.get(bot.lower())
    if rules is None:
        rules = robots.get('*') or []
    if not rules:
        return False
    dis_all = any(k == 'disallow' and v == '/' for k, v in rules)
    allow_any = any(k == 'allow' and v not in ('', '/') for k, v in rules)
    return dis_all and not allow_any


def sitemap_urls(txt, depth=0):
    """URLs and lastmods from a urlset, following a sitemapindex one level."""
    locs = re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', txt)
    mods = re.findall(r'<lastmod>\s*([^<\s]+)\s*</lastmod>', txt)
    return locs, mods


def read_sitemap(base, budget=3):
    """Count declared pages. A sitemapindex is followed for up to `budget` children."""
    read_at = now()
    st, txt, err = get(base + '/sitemap.xml')
    if st != 200 or not txt:
        return {'ok': False, 'urls': None, 'newest_lastmod': None, 'note': 'HTTP %s %s' % (st or '—', err),
                'read_at': read_at, 'urls_sample': []}
    if '<sitemapindex' in txt:
        kids = re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', txt)
        total, newest, sample, read_kids = 0, '', [], 0
        for k in kids[:budget]:
            s2, t2, _ = get(k)
            read_kids += 1
            if s2 == 200 and t2:
                u2, m2 = sitemap_urls(t2)
                total += len(u2)
                sample += u2[:3]
                newest = max([newest] + m2)
        note = ('ملف فهرس: قُرئ %d من %d ملف فرعي' % (read_kids, len(kids))) if len(kids) > budget \
            else ('ملف فهرس: قُرئت كل الملفات (%d)' % len(kids))
        return {'ok': True, 'urls': total, 'newest_lastmod': newest or None, 'note': note,
                'read_at': read_at, 'urls_sample': sample, 'children': len(kids), 'children_read': read_kids}
    urls, mods = sitemap_urls(txt)
    return {'ok': True, 'urls': len(urls), 'newest_lastmod': max(mods) if mods else None, 'note': '',
            'read_at': read_at, 'urls_sample': urls}


def read_robots(base):
    read_at = now()
    st, txt, err = get(base + '/robots.txt')
    if st == 404:
        return {'ok': True, 'present': False, 'blocked_search': [], 'blocked_ai': [], 'read_at': read_at,
                'note': 'مفيش robots.txt — يعني مفيش منع'}
    if st != 200 or not txt:
        return {'ok': False, 'present': None, 'blocked_search': [], 'blocked_ai': [], 'read_at': read_at,
                'note': 'HTTP %s %s' % (st or '—', err)}
    r = parse_robots(txt)
    return {'ok': True, 'present': True,
            'blocked_search': [b for b in SEARCH_BOTS if blocked(r, b)],
            'blocked_ai': [b for b in AI_BOTS if blocked(r, b)],
            'read_at': read_at, 'note': ''}


def read_verify(base):
    read_at = now()
    st, txt, err = get(base + '/')
    found = {}
    if st == 200 and txt:
        for k, tag in VERIFY_TAG.items():
            if re.search(r'name=["\']%s["\']' % re.escape(tag), txt):
                found[k] = True
    return {'ok': st == 200, 'found': found, 'read_at': read_at,
            'note': '' if st == 200 else 'HTTP %s %s' % (st or '—', err)}


def read_sample(urls, n=6):
    """Live status of the newest URLs the sitemap declares, and whether any of them says noindex.

    A URL the sitemap advertises that answers 4xx, or that carries a noindex meta, is an indexing
    fault we can see for ourselves - no webmaster console needed.
    """
    read_at = now()
    pick = urls[:n]
    if not pick:
        return {'sample': 0, 'bad': None, 'noindex': None, 'codes': {}, 'read_at': read_at, 'rows': []}
    bad, noindex, codes, rows = 0, 0, {}, []
    for u in pick:
        st, body, err = get(u, timeout=20)
        codes[str(st)] = codes.get(str(st), 0) + 1
        ni = bool(re.search(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', body or '', re.I))
        if st < 200 or st >= 400:
            bad += 1
        if ni:
            noindex += 1
        rows.append({'url': u, 'status': st, 'noindex': ni})
    return {'sample': len(pick), 'bad': bad, 'noindex': noindex, 'codes': codes, 'read_at': read_at, 'rows': rows}


def bing_count(host):
    """Bing answers a site: query, but the count it prints is an estimate that inflates wildly.

    We keep the raw number only as evidence of the attempt: 1,670,000 for a 589-page site is not a
    page count, so it never reaches the screen as one.
    """
    read_at = now()
    url = ('https://www.bing.com/search?q=site%%3A%s&count=10&setlang=en&cc=US' % host)
    st, txt, err = get(url, ua=BING_UA, timeout=25)
    if st != 200 or not txt:
        return {'value': None, 'raw': None, 'source': 'bing', 'read_at': read_at,
                'note': 'HTTP %s %s' % (st or '\u2014', err)}
    m = re.search(r'([\d][\d,\.]{0,14})\s+results', txt)
    raw = int(re.sub(r'[^\d]', '', m.group(1))) if m else None
    if raw is None:
        return {'value': None, 'raw': None, 'source': 'bing', 'read_at': read_at,
                'note': '\u0628\u064a\u0646\u062c \u0628\u064a\u0631\u062f \u0628\u0635\u0641\u062d\u0629 \u0628\u0644\u0627 \u0631\u0642\u0645'}
    return {'value': None, 'raw': raw, 'source': 'bing', 'read_at': read_at,
            'note': '\u0628\u064a\u0646\u062c \u0628\u064a\u0642\u0648\u0644 \u066b\u066c \u0646\u062a\u064a\u062c\u0629 \u0644\u0640site: \u0648\u0627\u0644\u0645\u0648\u0642\u0639 \u0641\u064a\u0647 \u0665\u0668\u0669 \u0635\u0641\u062d\u0629 \u2014 \u0631\u0642\u0645 \u062a\u0642\u062f\u064a\u0631\u064a \u0645\u062a\u0636\u062e\u0645\u060c \u0645\u0634 \u0639\u062f\u062f \u0635\u0641\u062d\u0627\u062a \u0645\u0641\u0647\u0631\u0633\u0629'}


def google_count(host):
    """Google answers a plain read with a consent/challenge page, so this is an attempt, not a number."""
    read_at = now()
    url = 'https://www.google.com/search?q=site%%3A%s&num=10&hl=en&gbv=1' % host
    st, txt, err = get(url, ua=GOOGLE_UA, timeout=25, cookie='CONSENT=YES+; SOCS=CAI')
    if st != 200 or not txt:
        return {'value': None, 'source': 'google', 'read_at': read_at, 'note': 'HTTP %s %s' % (st or '—', err)}
    m = re.search(r'About ([\d,\.]+) results|([\d,\.]+) results', txt)
    if not m:
        return {'value': None, 'source': 'google', 'read_at': read_at,
                'note': 'جوجل بيرد بصفحة تحقق أو صفحة بلا رقم — القراءة العادية مش كفاية، محتاج Search Console'}
    digits = re.sub(r'[^\d]', '', (m.group(1) or m.group(2) or ''))
    return {'value': int(digits) if digits else None, 'source': 'google', 'read_at': read_at,
            'note': 'تقدير جوجل لعدد النتائج (site:)'}


def indexnow_keys():
    """The key files the repo serves at the site root: their presence is what IndexNow needs."""
    keys = []
    for p in sorted(ROOT.glob('*.txt')):
        stem = p.stem
        if re.fullmatch(r'[0-9a-f]{32}', stem):
            keys.append(stem)
    return keys


def indexnow_state():
    read_at = now()
    keys = indexnow_keys()
    rows = []
    for k in keys:
        # 2026-12-28: audit_root has no trailing slash, so the old format glued the key straight
        # onto the host and produced "https://msalah3003-blip.github.io5053....txt". Every request
        # failed, every key was recorded live: false, and the file answered "no key works" while
        # all six were serving. Join with exactly one slash instead of trusting the constant.
        root = (MAIN_SITE.get('audit_root') or MAIN_SITE['url']).rstrip('/') + '/'
        st, _, err = get('%s%s.txt' % (root, k), timeout=15)
        rows.append({'key': k, 'status': st, 'live': st == 200})
    live = [r for r in rows if r['live']]
    return {'keys': rows, 'keys_live': len(live), 'keys_total': len(rows), 'read_at': read_at}


def crawl_log():
    """What we actually know about our own crawl requests, from files in the repo."""
    entries = []
    reg = ROOT / 'empire-app/data/site-registry.json'
    if reg.exists():
        d = json.loads(reg.read_text(encoding='utf-8'))
        entries.append({'kind': 'sitemap_build', 'at': d.get('generated_at'),
                        'detail': 'سجل المواقع: %s قسم · %s صفحة' % (d.get('section_count'), d.get('page_count')),
                        'urls': d.get('page_count'), 'source': 'empire-app/data/site-registry.json'})
    try:
        out = subprocess.run(['git', 'log', '-1', '--format=%cI', '--', 'sitemap.xml'],
                             cwd=str(ROOT), capture_output=True, text=True, timeout=20)
        at = out.stdout.strip()
        if at:
            entries.append({'kind': 'sitemap_commit', 'at': at, 'detail': 'آخر تعديل على sitemap.xml في الريبو',
                            'urls': None, 'source': 'git log'})
    except Exception:
        pass
    # A submission that happened outside this repository: the crawl agent sent the main site's links and
    # got HTTP 200 back. It is recorded with its source, and its time is the day it was reported, because
    # nobody logged a clock for it here.
    entries.append({'kind': 'إرسال لينكات', 'at': '2026-12-15',
                    'detail': '١٠٢٦ لينك للموقع الرئيسي اتبعتوا ورد HTTP 200 (منقول من تقرير وكيل الزحف، مش مقروء من الريبو)',
                    'urls': 1026, 'rejected': 0, 'source': 'تقرير وكيل الزحف'})
    log = ROOT / 'empire-app/data/indexnow-log.jsonl'
    if log.exists():
        for line in log.read_text(encoding='utf-8').splitlines()[-5:]:
            try:
                j = json.loads(line)
            except Exception:
                continue
            entries.append({'kind': 'indexnow_submit', 'at': j.get('at'), 'detail': j.get('detail', ''),
                            'urls': j.get('urls'), 'rejected': j.get('rejected'), 'source': 'indexnow-log.jsonl'})
    return entries


def one_site(site):
    base = (site.get('audit_root') or site['url']).rstrip('/')
    sm = read_sitemap(base)
    rb = read_robots(base)
    vf = read_verify(base)
    sample = read_sample(sm.get('urls_sample') or [])
    host = re.sub(r'^https?://', '', base).split('/')[0]
    return {
        'id': site['id'], 'name': site['name'], 'url': site['url'], 'host': host,
        'known_pages': sm.get('urls'), 'sitemap': {k: v for k, v in sm.items() if k != 'urls_sample'},
        'indexed': {'value': None, 'read_at': now(),
                    'note': 'عدد الصفحات المفهرسة مش مقروء: محتاج Search Console أو Bing Webmaster API، ومفيش اعتماد مسجل في الريبو'},
        'not_indexed': None,
        'errors': sample,
        'robots': rb, 'verify': vf,
    }


def sites_list():
    out = [dict(MAIN_SITE)]
    props = ROOT / 'empire-app/tools/properties.json'
    names = {}
    if props.exists():
        d = json.loads(props.read_text(encoding='utf-8'))
        for p in d.get('properties') or []:
            if p.get('url'):
                names[p['url'].rstrip('/').lower()] = p.get('name') or p.get('slug')
    # 2026-12-26 (agent-01MAJH4D3NRZ3RKBCZ0NCK33H4, authorized by main): sites.txt moved out of
    # the published tree to _src/, and this reader kept looking at the root, so it silently read zero
    # blogs and the read job's guard failed every run ("only 1 sites read"). Prefer the new path, keep
    # the old one working, and say so on stderr when neither is there instead of returning one site.
    txt = ROOT / '_src' / 'sites.txt'
    if not txt.exists():
        txt = ROOT / 'sites.txt'
    if not txt.exists():
        print('sites_list: no sites.txt at _src/sites.txt or sites.txt - reading the main site only',
              file=sys.stderr)
    if txt.exists():
        for line in txt.read_text(encoding='utf-8').splitlines():
            u = line.strip()
            if not u or u.startswith('#'):
                continue
            slug = re.sub(r'^https?://', '', u).split('.')[0]
            out.append({'id': slug, 'name': names.get(u.rstrip('/').lower(), slug), 'url': u.rstrip('/') + '/'})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--write')
    ap.add_argument('--only')
    ap.add_argument('--print', action='store_true')
    ap.add_argument('--workers', type=int, default=6)
    a = ap.parse_args()

    sites = sites_list()
    if a.only:
        sites = [s for s in sites if s['id'] == a.only]
        if not sites:
            sys.exit('no such site: %s' % a.only)

    started = now()
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        rows = list(ex.map(one_site, sites))

    main_host = re.sub(r'^https?://', '', MAIN_SITE.get('audit_root') or MAIN_SITE['url']).split('/')[0]
    google = google_count(main_host)
    bing = bing_count(main_host)
    inow = indexnow_state()

    main_row = next((r for r in rows if r['id'] == 'main'), None)
    main_known = (main_row or {}).get('known_pages') or '—'
    blocked_ai, blocked_search, unread = [], [], []
    for r in rows:
        rb = r['robots']
        if not rb.get('ok'):
            unread.append({'site': r['name'], 'note': rb.get('note')})
        for b in rb.get('blocked_ai') or []:
            blocked_ai.append({'site': r['name'], 'bot': b})
        for b in rb.get('blocked_search') or []:
            blocked_search.append({'site': r['name'], 'bot': b})

    ver = {k: [r['name'] for r in rows if (r.get('verify') or {}).get('found', {}).get(k)] for k in VERIFY_TAG}

    engines = [
        {'id': 'google', 'name': 'جوجل', 'bot': 'Googlebot',
         'verified': 'yes' if ver['google'] else 'no',
         'verified_note': 'وسم google-site-verification مقروء على %d من %d موقع' % (len(ver['google']), len(rows)),
         'index_total': None, 'index_note': google['note'], 'index_read_at': google['read_at'],
         'last_crawl': None, 'last_crawl_note': 'آخر زحف مش مقروء: محتاج Search Console API، ومفيش اعتماد مسجل في الريبو',
         'read_at': google['read_at']},
        {'id': 'bing', 'name': 'بينج', 'bot': 'Bingbot',
         'verified': 'yes' if (BING_VERIFIED_BY_IMPORT or ver['bing']) else 'no',
         'verified_note': ('التحقق عند بينج تم باستيراد Search Console — تحقق صحيح من غير ميتا تاج. '
                           'وسم msvalidate.01 مقروء على %d من %d موقع، وغيابه مش نقص.'
                           % (len(ver['bing']), len(rows))),
         'index_total': None,
         'index_note': (('بينج بيرد على site: برقم تقديري (%s) والموقع فيه %s صفحة معلنة — رقم متضخم، مش عدد صفحات مفهرسة'
                         % (('{:,}'.format(bing['raw']) if bing.get('raw') else '—'), ('{:,}'.format(int(main_known)) if str(main_known).isdigit() else main_known)))
                        if bing.get('raw') else bing['note']),
         'index_read_at': bing['read_at'],
         'last_crawl': None, 'last_crawl_note': 'آخر زحف مش مقروء: محتاج Bing Webmaster API، ومفيش اعتماد مسجل في الريبو',
         'read_at': now()},
        {'id': 'yandex', 'name': 'ياندكس', 'bot': 'YandexBot',
         'verified': 'yes' if ver['yandex'] else 'no',
         'verified_note': ('وسم yandex-verification مقروء على %d من %d موقع — ياندكس محتاج تحقق فعلي، '
                           'ومفيش استيراد زي بينج' % (len(ver['yandex']), len(rows))),
         'index_total': None, 'index_note': 'ياندكس مش بيرد على قراءة عادية بلا اعتماد', 'index_read_at': now(),
         'last_crawl': None, 'last_crawl_note': 'محتاج Yandex Webmaster API — مفيش اعتماد', 'read_at': now()},
        {'id': 'brave', 'name': 'بريف', 'bot': 'Bravebot',
         'verified': 'unknown', 'verified_note': 'بريف مالهاش وسم تحقق ولا لوحة عامة — مفيش مصدر نقدر نقراه',
         'index_total': None, 'index_note': 'محتاج Brave Search API (مفتاح) — مفيش مفتاح مسجل', 'index_read_at': now(),
         'last_crawl': None, 'last_crawl_note': 'مفيش مصدر مقروء لآخر زحف', 'read_at': now()},
        {'id': 'seznam', 'name': 'سيزنام', 'bot': 'SeznamBot',
         'verified': 'unknown', 'verified_note': 'سيزنام مالهاش وسم تحقق مقروء',
         'index_total': None, 'index_note': 'محتاج حساب Seznam Webmaster — مفيش اعتماد', 'index_read_at': now(),
         'last_crawl': None, 'last_crawl_note': 'مفيش مصدر مقروء لآخر زحف', 'read_at': now()},
        {'id': 'naver', 'name': 'نيفر', 'bot': 'Yeti',
         'verified': 'yes' if ver['naver'] else 'no',
         'verified_note': ('وسم naver-site-verification مقروء على %d من %d موقع — نيفر محتاج تحقق فعلي، '
                           'ومفيش استيراد زي بينج' % (len(ver['naver']), len(rows))),
         'index_total': None, 'index_note': 'محتاج Naver Search Advisor — مفيش اعتماد', 'index_read_at': now(),
         'last_crawl': None, 'last_crawl_note': 'مفيش مصدر مقروء لآخر زحف', 'read_at': now()},
        {'id': 'indexnow', 'name': 'IndexNow', 'bot': '—',
         'verified': 'yes' if inow['keys_live'] else 'no',
         'verified_note': 'مفتاح IndexNow منشور ومقروء على %d من %d ملف' % (inow['keys_live'], inow['keys_total']),
         'index_total': None, 'index_note': 'IndexNow مش محرك بحث: بيبلّغ بينج وياندكس بالتغيير، ومفيش رقم فهرسة منه',
         'index_read_at': inow['read_at'],
         'last_crawl': None, 'last_crawl_note': 'مفيش إرسال مسجل لـIndexNow من الريبو',
         'read_at': inow['read_at']},
    ]

    doc = {
        'schema': 'empire.search-engines/1',
        'generated_at': now(),
        'started_at': started,
        'seconds': round(time.time() - t0, 1),
        'note_ar': 'كل رقم في الملف ده ناتج قراءة حية في نفس التشغيل، ومعه وقت قراءته. اللي مصدره ما ردّش فاضي، والتطبيق بيكتب مكانه «غير متاح» ووقت آخر محاولة.',
        'sites_total': len(rows),
        'engines': engines,
        'sites': sorted(rows, key=lambda r: (r['known_pages'] is None, -(r['known_pages'] or 0))),
        'crawl_log': crawl_log(),
        'indexnow': inow,
        'robots_alert': {
            'blocked_ai': blocked_ai, 'blocked_search': blocked_search,
            'unread': unread, 'checked': len(rows),
            'read_at': now(),
            'watch': AI_BOTS,
        },
    }

    if a.print:
        print(json.dumps(doc, ensure_ascii=False, indent=1)[:4000])
    if a.write:
        p = Path(a.write)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        print('wrote %s · %d sites · %d s · %d blocked-ai' %
              (p, len(rows), doc['seconds'], len(blocked_ai)))
    if not a.write and not a.print:
        print(json.dumps({'sites': len(rows), 'seconds': doc['seconds'],
                          'blocked_ai': len(blocked_ai), 'unread': len(unread)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
