#!/usr/bin/env python3
"""Build sitemap-all.xml: this repo's pages from the tree, plus every section
sitemap served on the same host. Nothing here is a stored snapshot - the list
of sibling repos comes from the API and their maps are read live, so a new
section shows up on the next deploy with no edit.
"""
import datetime
import json
import os
import posixpath
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HOST = 'https://msalah3003-blip.github.io'
OWNER = 'msalah3003-blip'
UA = 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'
LOC = re.compile(r'<loc>\s*([^<\s]+)\s*</loc>')
SKIP_REPOS = {'msalah3003-blip.github.io'}

# 2026-12-29 06:20 (main, coordination#1298): a guard that starts deleting hundreds of pages is a
# broken run, not a cleanup. Above this many rejected locs the map is not written at all.
MAX_GUARD_DROPS = 200

# ٢/١ ٠٩:٣٠ (main): ٥٨٥ loc تحت green-encyclopedia/entries (٥٦٥) و/domains (١٠) هي صفحات كارت،
# وسيط المتن حوالي ٢٠ كلمة — مش محتوى. المقيس على الخريطة المخدومة قبل الاستبعاد: المقام ٣٦٩٠ →
# ٤٦١٤، واليتيمة ٣٥٧ → ٩٤٢. محتوى بالحجم ده في الخريطة بيضرّ الدومين أكتر ما بينفعه.
#
# الاستبعاد **من الخريطة بس**، مش حذف: الصفحات نفسها لسه بتترد ٢٠٠ (اتأكدت بـHEAD على ٦ منها)،
# ومصدرها مش في الشجرة دي — ريبو green-encyclopedia بيخدمها على نفس المضيف، والـguard بيقبلها من
# باب الـsibling من غير ما يلاقي ملف هنا. عشان كده الاستبعاد لازم يقع على المسار، مش على وجود ملف.
# لو المالك عايزها ترجع، السطرين دول بيتشالوا.
#
# 2027-01-02 (A-03, main 16:30): السطرين اتشالوا. الحجة اللي اتضافوا بيها - «card pages, ~20-word
# body» - مش صحيحة على الصفحات اللي تحتهم. قيسها على اللايف 14:30:04Z:
#   /green-encyclopedia/entries/f-01.html 200 · 682 كلمة
#   /green-encyclopedia/entries/f-02.html 200 · 593 كلمة
#   /green-encyclopedia/entries/f-03.html 200 · 618 كلمة
#   /green-encyclopedia/entries/f-04.html 200 · 737 كلمة
#   /green-encyclopedia/entries/f-05.html 200 · 707 كلمة
#   /green-encyclopedia/entries/f-06.html 200 · 729 كلمة
#   /green-encyclopedia/domains/d1.html · d11.html · d15.html 200
# دي صفحات الموسوعة نفسها، مش كروت. والاستبعاد كان بيسيب 575 صفحة لسه بتترد ٢٠٠ برة الخريطة.
# اللي يترجع للاستبعاد لازم يتسمّى بسببه زي السطر اللي فوق، ومش على البادئة وخلاص.
EXCLUDED_PREFIXES = {}
# الاستبعاد فوق بيتطبق على الـloc. اللي تحت بيتطبق على الصفحة اللي صاحبها: مجلدات بتبدأ بـ`_`
# (نسخة نموذج مش منشورة) و`.github/` (قوالب) مش صفحات موقع، وما تنضمش للخريطة أبدًا.
UNPUBLISHED_PREFIXES = ('_', '.')


def excluded(u):
    """True when this loc sits under a prefix the map excludes by a written reason."""
    path = u.split(HOST, 1)[-1] if HOST in u else u
    return any(path.startswith(p) for p in EXCLUDED_PREFIXES)


def fetch(url):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        return urllib.request.urlopen(req, timeout=12).read().decode('utf-8', 'ignore')
    except Exception:
        return ''


def probe(url):
    """HTTP status for a loc, or None when we cannot tell. HEAD first, GET as a fallback."""
    for method in ('HEAD', 'GET'):
        try:
            req = urllib.request.Request(url, method=method, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=12) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code
        except Exception:
            continue
    return None


def locs(text):
    return [u for u in LOC.findall(text) if u.startswith('http')]


# 2026-12-27 (A-14, coordination#1184): the section maps already carry <lastmod> and the merge
# threw it away - 519 urls had a date in their own section map and lost it here. Read the date
# with the url, keep the first non-empty one, and write it back out. A date that is malformed or
# in the future is dropped rather than guessed: a wrong lastmod is worse than none.
LASTMOD = re.compile(r'<lastmod>\s*([^<\s]+)\s*</lastmod>')
URLBLOCK = re.compile(r'<url>(.*?)</url>', re.S)


def pairs(text):
    out = {}
    for block in URLBLOCK.findall(text):
        m = LOC.search(block)
        if not m or not m.group(1).startswith('http'):
            continue
        lm = LASTMOD.search(block)
        out[m.group(1)] = lm.group(1).strip() if lm else ''
    return out


def good_date(v):
    if not v:
        return False
    if not re.match(r'^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2})?)?', v):
        return False
    try:
        d = datetime.datetime.fromisoformat(v.replace('Z', '+00:00'))
    except ValueError:
        return False
    if d.tzinfo is None:
        d = d.replace(tzinfo=datetime.timezone.utc)
    return d <= datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1)


def git_dates():
    """path -> last commit date, from one git call. Empty when the checkout is shallow."""
    try:
        out = subprocess.run(['git', 'log', '--format=%x00%cI', '--name-only', '--no-renames'],
                             capture_output=True, text=True).stdout
    except OSError:
        return {}
    dates, cur = {}, ''
    for line in out.splitlines():
        if line.startswith('\x00'):
            cur = line[1:].strip()
            continue
        path = line.strip()
        if path and cur and path not in dates:
            dates[path] = cur
    return dates


def repo_names():
    # 2026-12-26 23:46: the unauthenticated listing hit 403 rate limit on a runner and returned
    # zero repos. The map was written from this repo's tree alone and 2,410 sibling urls vanished
    # with a green run. Use the token when the workflow provides one.
    token = os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN')
    headers = {'User-Agent': UA, 'Accept': 'application/vnd.github+json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    names, page = [], 1
    while page <= 4:
        req = urllib.request.Request(
            'https://api.github.com/users/%s/repos?per_page=100&page=%d' % (OWNER, page),
            headers=headers)
        try:
            data = json.load(urllib.request.urlopen(req, timeout=25))
        except Exception as e:
            print('repo list stopped at page %d: %s' % (page, e))
            break
        if not data:
            break
        names += [r['name'] for r in data if not r.get('archived')]
        page += 1
    return [n for n in names if n not in SKIP_REPOS]


def section(urls_out, repo):
    base = '%s/%s/' % (HOST, repo)
    found = {}
    for cand in ('sitemap.xml', 'sitemap_index.xml', 'sitemaps/main.xml'):
        text = fetch(base + cand)
        if not text:
            continue
        # 2026-12-29 01:16: a sibling's own sitemap already says when each of its pages last
        # changed, and this loop threw that away - it kept the URL and stored an empty lastmod.
        # Measured on the served map: 123 adawatik URLs with no date while adawatik's own map
        # carried 87. Read the url blocks whole, so the date travels with the URL.
        if any(u.endswith('.xml') for u in locs(text)):
            for u in locs(text):
                if u.endswith('.xml'):
                    found.update(pairs(fetch(u)))
        else:
            found.update(pairs(text))
        if found:
            break
    return found


def tree_page_paths():
    """Every page this tree can serve: '/path/index.html' and its '/path/' form."""
    out = set()
    for f in subprocess.run(['git', '-c', 'core.quotePath=false', 'ls-files', '-z', '*.html'],
                            capture_output=True, text=True).stdout.split('\0'):
        if not f:
            continue
        # 2026-12-29 (A-03): data/home/*.html are fragments the home page pastes in, not pages.
        # They were listed in the map (3 locs) while data/home/ answers 404. Only the top-level
        # data/ is a fragment store: molakhas/.../math/data/ is a real lesson and stays.
        if f.startswith('data/'):
            continue
        out.add('/' + f)
        if f.endswith('/index.html'):
            out.add('/' + f[:-len('index.html')])
    return out


def guard_locs(urls, repos, generated, tree):
    """A loc is a promise that a page exists. There are exactly three ways that is true.

    2026-12-29 06:20 (main, coordination#1298): «الخريطة وعد للمحركات بصفحات موجودة. كل loc مش
    موجود = إشارة سلبية للموقع كله، مش للصفحة بس.» The three ways:
      1. a file in this tree - the tree is this site's own source;
      2. a page a sibling repo serves under its own name - its own map is the reference, this tree
         cannot see it (2,086 of the 3,310 locs measured on 2026-12-29 04:01Z);
      3. a page the build writes and nothing commits - the /SECTION/all.html hubs and
         all-articles.html, added above from gen_articles_hub.pages() (39 locs on that map).
    A loc outside the three names a page nobody serves: it is rejected and printed by name.

    Read this before widening the rule: "the file must exist in this tree" applied literally on that
    map would have removed 2,125 locs - 64% of it - because adawatik, preipo, future-world and 17
    more sections keep their pages in their own repos and are merged live from their own maps.
    """
    sibling = tuple('/' + r + '/' for r in repos)
    kept, rejected = [], []
    src = {'tree': 0, 'build': 0, 'sibling': 0}
    for u in urls:
        # Mohamed's rule removes the bare root later on. It is not a dead loc, and it is not this
        # guard's business.
        if u.rstrip('/') == HOST:
            continue
        path = urllib.parse.unquote('/' + u.split(HOST, 1)[-1].lstrip('/'))
        if path in tree:
            src['tree'] += 1
        elif path in generated:
            src['build'] += 1
        elif sibling and path.startswith(sibling):
            src['sibling'] += 1
        else:
            rejected.append(u)
            continue
        kept.append(u)
    return kept, rejected, src


def main():
    out = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else 'sitemap-all.xml'
    subprocess.run([sys.executable, '.github/gen_sitemap_tree.py', '--out', '/tmp/tree_only.xml'], check=True)
    urls = set(locs(open('/tmp/tree_only.xml').read()))
    # main 2026-12-29 06:20: the tracked-sitemap merge below is the one source that adds a loc
    # without checking that a page exists behind it. Count what it adds, so the size of that door
    # is a number in .github/status.json instead of a guess.
    tracked_only = set()

    lastmods = {}
    tracked = subprocess.run(['git', '-c', 'core.quotePath=false', 'ls-files', '-z', '*.xml'],
                             capture_output=True, text=True).stdout.split('\0')
    for f in tracked:
        if 'sitemap' in f.lower() and f not in ('sitemap.xml', 'sitemap-all.xml'):
            text = open(f, encoding='utf-8', errors='ignore').read()
            tracked_only |= set(locs(text))
            urls |= set(locs(text))
            for u, lm in pairs(text).items():
                if lm and u not in lastmods:
                    lastmods[u] = lm

    repos = repo_names()
    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(lambda r: section(None, r), repos))
    hit = 0
    section_locs = set()
    for d in results:
        if d:
            hit += 1
            section_locs |= set(d)
            urls |= set(d)
            for u, lm in d.items():
                if lm and u not in lastmods:
                    lastmods[u] = lm
    # a section sitemap in this repo can still list a page whose own <meta> says noindex;
    # the tree dropped those, so drop them here too - a noindex url in the map is a
    # contradictory signal to the crawler.
    noindex_paths = set()
    dup_canonical = set()
    # 2027-01-02 (A-03, main 16:28): the target of each duplicate, kept so the page can be put back
    # when the page its canonical names is not in the map at all. The set alone says "this page is a
    # duplicate" without saying "of what", and without the target the check below cannot be made.
    dup_target = {}
    for f in subprocess.run(['git', '-c', 'core.quotePath=false', 'ls-files', '-z', '*.html'],
                            capture_output=True, text=True).stdout.split('\0'):
        try:
            head = open(f, encoding='utf-8', errors='ignore').read(4000)
        except OSError:
            continue
        if re.search(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', head, re.I):
            noindex_paths.add('/' + f)
            # 2026-12-27 04:26: the urls in the map are directory style
            # (/section/slug/) but this set held /section/slug/index.html, so the two never
            # matched and a noindex page stayed in the sitemap. Add both spellings.
            if f.endswith('/index.html'):
                noindex_paths.add('/' + f[:-len('index.html')])
        # 2026-12-28 21:03 (main): the canonical filter lived only in gen_sitemap.py, which
        # writes a file that gen_sitemap_all.py then overwrites - so the served map had no
        # canonical filter at all. A page whose canonical points at a different URL is a
        # duplicate of that page: listing both spends crawl budget on a URL the site itself
        # says is not the one. Same rule as gen_sitemap.py, same normalisation.
        _cm = re.search(r'<link[^>]+rel=["\']canonical["\'][^>]*href=["\']([^"\']+)', head, re.I)
        if _cm:
            _own = '/' + (f[:-len('index.html')] if f.endswith('/index.html') else f)
            _t = _cm.group(1).strip()
            if _t.startswith('http'):
                _target = _t
            elif _t.startswith('/'):
                _target = 'https://msalah3003-blip.github.io' + _t
            else:
                _target = 'https://msalah3003-blip.github.io' + posixpath.normpath(
                    posixpath.join(posixpath.dirname(_own) or '/', _t))
            def _cn(u):
                u = u.split('#')[0].split('?')[0].rstrip('/')
                if u.endswith('/index.html'):
                    u = u[: -len('/index.html')]
                return u
            if (_target.startswith('https://msalah3003-blip.github.io')
                    and _cn(_target) != _cn('https://msalah3003-blip.github.io' + _own)):
                dup_canonical.add(_own)
                dup_target[_own.rstrip('/')] = _target
                if f.endswith('/index.html'):
                    dup_canonical.add('/' + f)

    # 2026-12-27 04:41: some section sitemaps in other repos carry raw Arabic locs (the trends
    # pages). A raw loc is not a valid sitemap entry; the served page is the percent-encoded
    # form. Normalise every merged url before the filters run, and leave ASCII urls untouched.
    def norm(u):
        try:
            scheme, rest = u.split('://', 1)
            host, _, path = rest.partition('/')
            # only touch a path that still has non-ASCII in it: another repo's sitemap may
            # already be percent-encoded, and quoting that again produced %25D8%25B7 (404).
            if any(ord(ch) > 127 for ch in path):
                path = urllib.parse.quote(path)
            return scheme + '://' + host + '/' + path
        except ValueError:
            return u
    urls = {norm(u) for u in urls}
    before = len(urls)
    # main, 28 Dec 18:39: robots.txt names sitemap-all.xml as the only map, and it carried 194
    # /ala-ras-kol-daqiqa/trends/ links and 30 /trend- links: the trend product announced as news
    # pages on the one map Google is told to read. The news map was cleaned first; this is the map
    # that counts. The root /trends/ property is a separate site and keeps its entries.
    # 2026-12-29 09:32 (main, coordination#1549): the /ala-ras-kol-daqiqa/trends/ pages were
    # excluded on the assumption that they were thin noindex cards. Measured on 28-29 Dec:
    # 145-258 words of body text, HTTP 200, no robots meta at all. Excluding a page from this map
    # does not keep it out of Google, it only stops it being discovered - so the filter cost
    # discovery and bought nothing. They are back in the map.
    # The index page /ala-ras-kol-daqiqa/trends/ itself is a listing, not an article, and it is
    # the one entry that still comes out.
    # No filter is applied here any more: every /ala-ras-kol-daqiqa/trends/ url that reached
    # this point stays in the map, the listing index included. If the listing should ever be
    # excluded on its own, it has to be named with a reason - not swept by a prefix rule.
    print('trend filter: 0 urls removed (%d urls kept)' % len(urls))

    # 2026-12-27 21:40 (A-03, coordination#1396, main's decision): the local-file read above only
    # sees pages whose file is in THIS tree. Four /future-world/ video pages are generated in their
    # own repo, carry <meta name="robots" content="noindex">, and still reached the map because a
    # section sitemap lists them and this script merges section sitemaps. Reading them live was
    # rejected: a full 3481-url crawl per deploy got this IP 429-limited by Pages for over five
    # minutes (measured 27 Dec 21:25). So the exception is written out by name, and a named list is
    # meant to shrink - delete an entry the day its page stops saying noindex.
    NOINDEX_EXTRA = (
        'https://msalah3003-blip.github.io/future-world/2jqX94D7hfQ.html',
        'https://msalah3003-blip.github.io/future-world/MEGJLq3mmRg.html',
        'https://msalah3003-blip.github.io/future-world/UWb0ZFGPzoo.html',
        'https://msalah3003-blip.github.io/future-world/fw_6q3hWb6QC0o.html',
    )
    # 2026-12-28 20:22 (coordination#1549, main 20:21): a page leaves this map for two reasons
    # and two only: its own <meta name="robots"> says noindex, or it is named here with a written
    # reason. "Thin" is a judgement, not evidence, and it is never a reason on its own.
    # Every line is (path, reason) and every line prints in the run log.
    EXCEPTIONS = {
        '/future-world/2jqX94D7hfQ.html': 'noindex page built in its own repo; this tree cannot read its meta',
        '/future-world/MEGJLq3mmRg.html': 'noindex page built in its own repo; this tree cannot read its meta',
        '/future-world/UWb0ZFGPzoo.html': 'noindex page built in its own repo; this tree cannot read its meta',
        '/future-world/fw_6q3hWb6QC0o.html': 'noindex page built in its own repo; this tree cannot read its meta',
    }

    def is_page(u):
        if not u.startswith('https://msalah3003-blip.github.io'):
            return False
        path = u.split('msalah3003-blip.github.io', 1)[1].split('?', 1)[0].split('#', 1)[0]
        if path.lower().endswith('.xml'):
            return False
        # 2026-12-27 00:27: /market/static/app.css?v=89e8ffdc was in the map - a stylesheet with a
        # cache-buster. A sitemap lists pages: no query string, no extension other than .html.
        if '?' in u or '#' in u:
            return False
        last = path.rstrip('/').rsplit('/', 1)[-1]
        if '.' in last and not last.lower().endswith(('.html', '.htm')):
            return False
        if excluded(u):
            return False
        return (path not in noindex_paths and path not in dup_canonical
                and u not in NOINDEX_EXTRA and path not in EXCEPTIONS)

    # 2026-12-27 (main): ØµÙØ­Ø© Ø­ÙÙÙÙØ© Ø§ÙØ¬ÙÙÙØ±ÙØªÙØ± ÙÙØ§ÙØ´ Ø¨ÙØ¬ÙØ¨ÙØ§Ø ÙØ£Ù Ø¥Ø¹Ø§Ø¯Ø© Ø¨ÙØ§Ø¡ ÙØ§ÙØª Ø¨ØªØ´ÙÙÙØ§
    # ÙÙ Ø§ÙØ®Ø±ÙØ·Ø© ÙÙ ØºÙØ± ÙØ§ Ø­Ø¯ ÙØ§Ø®Ø¯ Ø¨Ø§ÙÙ. ÙØ«Ø¨ÙØªØ© ÙÙØ§.
    #
    # ÙØ§Ø¹Ø¯Ø© Ø¥ÙØ²Ø§ÙÙØ© ÙØ£Ù Ø¥Ø¶Ø§ÙØ© ÙÙ ALWAYS: Ø§ÙØµÙØ­Ø© ÙØ§Ø²Ù ØªÙÙÙ index,follow.
    # ALWAYS Ø¨ØªØ¶ÙÙ Ø¨Ø¹Ø¯ Ø§ÙÙÙØªØ±Ø©Ø ÙØ¹ÙÙ Ø¨ØªØªØ­Ø¯Ù sitemap_finalize.keep() â ÙØ£Ù ØµÙØ­Ø© Ø¹ÙÙÙØ§
    # <meta name="robots" content="noindex"> Ø¨ØªØªØ´Ø§Ù ÙÙ Ø§ÙÙØ§ÙÙØ§ÙØ§ÙØ²Ø± Ø¹ÙØ¯ Ø§ÙÙØ´Ø± ÙÙÙØ§ ÙØªØ¨ÙØ§ ÙÙØ§Ø
    # ÙØ£Ù sitemap_audit.py Ø¨ÙÙØªØ¨ÙØ§ ÙÙ .github/dead_sitemap_paths.txt.
    # ÙØ¯Ù Ø§ÙÙÙ Ø­ØµÙ ÙØ¹ all-pages.html: ÙØ§ÙØª ÙÙØ§Ø ÙØ§ÙÙØ§ÙÙØ§ÙØ§ÙØ²Ø± Ø±ÙÙØ§ÙØ§ ÙÙ ÙØ´Ø±.
    # main 27 Dec 07:30: all-pages.html Ø¨ØªØªØ´Ø§Ù ÙÙ ÙÙØ§ â ÙÙ noindex,follow ÙÙØªÙÙÙÙØ© ÙÙ Ù¡Ù¡Ù§Ù¡
    # ØµÙØ­Ø©Ø ÙÙÙØ³Ø¨ÙØ§ ÙÙ Ø§ÙØ³Ø§ÙØªÙØ§Ø¨ ØµÙØ± ÙØªÙÙÙØªÙØ§ Ø¥Ø´Ø§Ø±Ø© ÙØªÙØ§ÙØ¶Ø©. ÙÙØ³ ÙØ§Ø¹Ø¯Ø© search.html.
    ALWAYS = (
        'https://msalah3003-blip.github.io/molakhas-all.html',
    )
    _excl_n = sum(1 for u in urls if excluded(u))
    urls = sorted(set(u for u in urls if is_page(u)) | set(ALWAYS))
    print('excluded by written rule: %d loc(s) under %s'
          % (_excl_n, ', '.join(sorted(EXCLUDED_PREFIXES))))

    # 2026-12-27 15:15 (A-14), main's instruction: the served map is the reference, and this map
    # must match it - in that direction only. Two things the publish step does that this one did
    # not: it adds the pages the build writes (/all-articles.html plus one /SECTION/all.html per
    # section of three or more pages), and it applies sitemap_finalize (dead_sitemap_paths,
    # index.html -> directory). The section rule is imported from gen_articles_hub - the script
    # that actually writes those pages - not copied: two rules for one page is how today's
    # counts drifted apart in the first place.
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    made = set()
    try:
        import gen_articles_hub as hub
        per = {}
        for f, _title in hub.pages():
            if '/' in f:
                sec = f.split('/')[0]
                per[sec] = per.get(sec, 0) + 1
        made = {HOST + '/' + s + '/all.html' for s, n in per.items() if n >= 3}
        # 2026-12-29 00:02 (A-03): the hub rule runs after the canonical filter, so a page the
        # filter had just dropped came back through this set - /shop/all.html is the case, its own
        # canonical is /shop/all/. The two sets the filter built are applied again to the pages
        # added here; 29 of the 30 duplicate pages were dropped, this one was the survivor.
        made = {u for u in made
                if u.split('msalah3003-blip.github.io', 1)[-1] not in dup_canonical
                and u.split('msalah3003-blip.github.io', 1)[-1] not in noindex_paths}
        urls = sorted(set(urls) | made | {HOST + '/all-articles.html'})
        print('build pages added: %d section hubs + all-articles' % len(made))
    except Exception as exc:  # a hub that cannot be read must not empty the map
        print('generated pages not added: %s' % exc)
    try:
        import sitemap_finalize as fin
        urls = fin.finalize(urls)
    except Exception as exc:
        print('sitemap_finalize not applied: %s' % exc)

    # 2026-12-29 06:20 (main, coordination#1298): the one gate that closes this whole class. Every
    # loc must be a page this tree has, a page the build writes, or a page a sibling repo serves.
    generated_paths = ({u.split(HOST, 1)[-1] for u in made}
                       | {'/all-articles.html'}
                       | {u.split(HOST, 1)[-1] for u in ALWAYS})
    # 2027-01-02 (A-03, main 16:28): dup_canonical drops a page the moment its canonical names a
    # different URL - it never asks whether that URL is in the map at all. Measured on the restored
    # handasa/reference/ pages (main 16:26Z): 603 real pages (assess.html answers 200 with 654 words
    # of body) were dropped in favour of /green-encyclopedia/entries/... targets that answer 404 and
    # sit under EXCLUDED_PREFIXES, so neither URL reached the map and 565 pages went missing from it.
    # This is the rule the seo.json filter further down already carries - "a page leaves the map only
    # when the page its canonical names is itself in this map" - applied to the set that did not have
    # it. It is not a second rule, and it does not widen the map: a page is kept only when dropping it
    # would leave no URL for it anywhere.
    def _path_of(u):
        return norm(u).split(HOST, 1)[-1].rstrip('/')
    _present0 = {_path_of(u) for u in urls}
    _rescued = []
    _extra = []
    for _own, _tgt in sorted(dup_target.items()):
        if _own in _present0 or _path_of(_tgt) in _present0:
            continue
        # Only when the page its canonical names is not in the map at all, and never for a page under
        # an unpublished prefix. The map carries one URL per page, so a duplicate is dropped only when
        # the URL it duplicates is there to take its place; otherwise the page itself is the only URL
        # left that can carry the content, and dropping it leaves the content unlisted under any path.
        # A template ({{URL}}) or an unpublished model copy (/_model-handasa/...) is not content: those
        # live under a `_`/`.` prefix and stay out.
        if _own.lstrip('/').split('/')[0].startswith(UNPUBLISHED_PREFIXES):
            continue
        _extra.append(norm(HOST + _own))
        _present0.add(_own)
        _rescued.append('%s -> %s' % (_own, _tgt))
    if _extra:
        urls = list(urls) + _extra
        print('[map] %d page(s) kept because the page their canonical names is not in the map '
              '(first: %s)' % (len(_extra), _rescued[0]))
    urls, rejected, src = guard_locs(urls, repos, generated_paths, tree_page_paths())
    # 2026-12-29 (A-03): a page whose canonical names another page is a duplicate; the map carries
    # the page it points at, not both. The list comes from seo.json, the same file build_seo reads,
    # so the map and the tag cannot disagree.
    _dup = {}
    try:
        _seo = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                           '..', 'ala-ras-build', 'tools', 'seo.json'),
                              encoding='utf-8'))
        for _rel, _cfg in (_seo.get('pages') or {}).items():
            if isinstance(_cfg, dict) and _cfg.get('canonical'):
                # seo.json paths are relative to the ala-ras site root
                _dup['/ala-ras-kol-daqiqa/' + _rel.replace('index.html', '').strip('/')] = _cfg['canonical']
    except Exception as _e:
        print('canonical filter skipped: %s' % type(_e).__name__)
    if _dup:
        _before = len(urls)
        def _path(u):
            u = norm(u)
            return (u.split(HOST, 1)[-1] if HOST in u else u).rstrip('/')
        # 2026-12-30 04:12 (main): a page leaves the map only when the page its canonical names is
        # itself in this map. A dead or noindex target is a defect on the page, not a reason to hide
        # it: keep the page, and record the defect by name so it is fixed instead of disappearing.
        _present = {_path(u) for u in urls}
        _drop = set()
        _defects = []
        for _p, _t in _dup.items():
            if _path(_t) in _present:
                _drop.add(_p.rstrip('/'))
            else:
                _defects.append('%s -> %s' % (_p, _t))
        urls = [u for u in urls if _path(u) not in _drop]
        _defects = list(_rescued) + _defects
        if _defects:
            _dp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'canonical_defects.txt')
            try:
                with open(_dp, 'w', encoding='utf-8') as _f:
                    _f.write('\n'.join(sorted(_defects)) + '\n')
            except Exception as _e2:
                print('canonical defects not written: %s' % type(_e2).__name__)
        print('canonical filter: %d duplicate page(s) left out of the map (%d -> %d); %d defect(s) kept'
              % (len(_drop), _before, len(urls), len(_defects)))
    for u in rejected:
        print('guard drop (no page behind it): %s' % u)
    if len(rejected) > MAX_GUARD_DROPS:
        sys.exit('refusing to write: %d locs name a page this tree does not have and no sibling '
                 'repo serves - first: %s' % (len(rejected), rejected[0]))
    print('guard: %d kept (tree %d, build %d, sibling %d), %d rejected'
          % (len(urls), src['tree'], src['build'], src['sibling'], len(rejected)))
    tracked_norm = {norm(u) for u in tracked_only}

    # 2026-12-27 (A-14): a page in this repo gets the date of its last commit. Shallow checkouts
    # answer nothing, so the git dates only fill the gaps the section maps left.
    # 2026-12-27: a shared clock reading is the build, not the page. 238 urls carried
    # 2026-12-27T19:26:37Z while their own last commits were hours earlier, so those
    # values are dropped here and the git date below fills them instead.
    lastmods = {u: v for u, v in lastmods.items()
                if re.match(r'^\d{4}-\d{2}-\d{2}$', v or '')}
    dates = git_dates()
    filled = 0
    if dates:
        for u in urls:
            if u in lastmods:
                continue
            path = u.split('msalah3003-blip.github.io', 1)[-1].lstrip('/')
            if not path or path.endswith('/'):
                path += 'index.html'
            d = dates.get(path) or dates.get(urllib.parse.unquote(path))
            if d:
                lastmods[u] = d
                filled += 1
    print('lastmod: %d from section maps, %d from git' % (len(lastmods) - filled, filled))
    # one granularity for every entry: the day the file last changed.
    lastmods = {u: (v[:10] if good_date(v) else '') for u, v in lastmods.items()}
    lastmods = {u: v for u, v in lastmods.items() if v}

    print('noindex dropped from the merged set: %d' % (before - len(urls)))

    # A map is only trustworthy if the sections are in it. A listing that comes back empty is a
    # failure, not a smaller site: refuse to write rather than commit a gutted map.
    if len(repos) < 5:
        sys.exit('refusing to write: repo listing returned %d repos (rate limit or API failure) - '
                 'the sibling sections would silently disappear from the map' % len(repos))

    # 2026-12-30 (main, coordination#1599): «المولّد مش بيشيل رابط إلا لو الرابط رجع ٤٠٤ أو ٥٠٠
    # في نفس اللحظة. أي رابط بيرجع ٢٠٠ يفضل في الخريطة، حتى لو مش لاقيه في الملفات.» التعداد
    # بالملفات بيسقط صفحات بتتكتب في نفس اللحظة، فالخريطة كانت بترعش. بنسأل الرابط نفسه،
    # وبنسأل بس اللي هنشيله — مش ٣٣٠٠ رابط في كل بناء. «مش قادر أقول» ≠ «ميت»: أي حالة غير
    # 404/500 (200 · 403 · 429 · timeout · خطأ اتصال) بترجّع الرابط للخريطة.
    if os.path.exists(out):
        try:
            old_locs = LOC.findall(open(out, encoding='utf-8').read())
        except OSError:
            old_locs = []
        kept = set(urls)
        # ٢/١ (main): المسبار تحت بيعيد أي loc بيرجع ٢٠٠ — يعني الاستبعاد بيتلغى بعد سطر.
        # المستبعدين بيتشالوا من قايمة المسبار قبل ما تتشغّل، وعددهم بيتطبع.
        _held = [u for u in old_locs if u not in kept and excluded(u)]
        dropped = [u for u in old_locs if u not in kept and not excluded(u)]
        if _held:
            print('[map] %d loc(s) held out of the map by a written exclusion (not probed back)' % len(_held))
        if dropped:
            with ThreadPoolExecutor(max_workers=8) as pool:
                statuses = list(pool.map(probe, dropped))
            revived = 0
            for loc, st in zip(dropped, statuses):
                if st in (404, 500):
                    print('drop  %s  %s' % (st, loc))
                    continue
                urls.append(loc)
                revived += 1
                print('keep  %s  %s' % (st if st is not None else 'no-answer', loc))
            print('[map] probed %d dropped loc(s): %d dead, %d kept alive' % (len(dropped), len(dropped) - revived, revived))

    # The audit may drop dead urls, but a big drop is a broken run, not a cleanup.
    if os.path.exists(out):
        try:
            old_n = len(LOC.findall(open(out, encoding='utf-8').read()))
        except OSError:
            old_n = 0
        # 2026-12-28 (main 15:36): a drop is not a failure by itself. Removing thin pages and noindex
        # pages is the point of this script now, and it took the map from 3471 to 3080 - a real cleanup
        # that the old "over 10% is broken" rule refused to write. The rule is now about evidence: a
        # large drop is allowed when every dropped page is thin, noindex, or already gone from its own
        # section's map; one page that is none of those means the run lost something and is refused.
        if old_n > 500 and len(urls) < old_n * 0.9:
            kept = set(urls)
            unexplained = []
            _excl_dropped = 0
            for loc in LOC.findall(open(out, encoding='utf-8').read()):
                if loc in kept:
                    continue
                # ٢/١ (main): الفحص لازم ييجي **قبل** فرع «مش في الشجرة» تحت، لأن المستبعدين
                # مصدرهم ريبو تاني فبيقعوا في الفرع ده وبيتحسبوا غير مفسّرين — الرن 53266822942
                # وقف بـ«575 dropped page(s) are neither noindex nor in EXCEPTIONS».
                if excluded(loc):
                    _excl_dropped += 1
                    continue
                path = loc.split(HOST, 1)[-1].split('?', 1)[0].split('#', 1)[0]
                f = path.lstrip('/')
                if not f or not os.path.exists(f if os.path.isfile(f) else os.path.join(f, 'index.html')):
                    # not this tree: a sibling section. It is only justified if the section's own
                    # current map no longer lists it either - otherwise this merge lost a live page.
                    if loc in section_locs:
                        unexplained.append(loc)
                    continue
                if path in noindex_paths:
                    print('drop  noindex  %s' % loc)
                    continue
                if path in EXCEPTIONS:
                    print('drop  named    %s  (%s)' % (loc, EXCEPTIONS[path]))
                    continue
                unexplained.append(loc)
            if unexplained:
                sys.exit('refusing to write: %d urls against %d, and %d dropped page(s) are neither '
                         'noindex nor in EXCEPTIONS - first: %s' % (len(urls), old_n, len(unexplained), unexplained[0]))
            print('[map] large drop accepted: %d -> %d, no dropped page was still indexable '
                  '(%d of them under a written exclusion)' % (old_n, len(urls), _excl_dropped))

    # 2026-12-27 20:33 (agent-01MAVAQEGFY027E91946DHW2GY, main approved): Mohamed's rule - the bare
    # root https://msalah3003-blip.github.io/ must never be published anywhere, and a sitemap loc is
    # a publication: robots.txt points Google at this map, and the root was its first entry. Every
    # subpath is fine; only the root page is excluded, and the public directory of sections is
    # /sections/ (93 section links, index,follow). Count: 3462 -> 3461 locs.
    #
    # 2026-12-30 03:15 (main): ده قرار محمد من ٢٧/١٢ — **مش عيب**. الجذر المجرد مش في أي
    # خريطة بالقصد، و`loc` في خريطة = نشر. أي وكيل بيلاقي `/` برة الخريطة **ما يبلّغش عنها
    # كفجوة وما يطلبش إضافتها**. اتطلب عكس القاعدة مرتين في ليلة واحدة، والسبب إن السطر
    # ده مش مقروء من بره. القاعدة تتغير بأمر محمد بس.
    # 2027-01-02 (A-03, main 16:29): the whole-map guard above only fires under 90%, and a section
    # can vanish while the total still grows - /handasa/reference/ went 591 -> 52 today and the total
    # went up, so nothing fired. A map is only trustworthy if its sections are in it, so the same rule
    # is applied per section: a section that carried 20 locs and loses more than 10% refuses to write.
    if os.path.exists(out):
        try:
            _old_locs = LOC.findall(open(out, encoding='utf-8').read())
        except OSError:
            _old_locs = []

        def _sec(u):
            _p = u.split(HOST, 1)[-1].strip('/')
            return _p.split('/')[0] if _p else ''

        _old_sec, _new_sec = {}, {}
        for _u in _old_locs:
            _old_sec[_sec(_u)] = _old_sec.get(_sec(_u), 0) + 1
        for _u in urls:
            _new_sec[_sec(_u)] = _new_sec.get(_sec(_u), 0) + 1
        _broken = []
        _checked = 0
        for _s, _n in sorted(_old_sec.items()):
            if _n < 20:
                continue
            _checked += 1
            _m = _new_sec.get(_s, 0)
            if _m < _n * 0.9:
                _broken.append('%s/ %d -> %d' % (_s, _n, _m))
        if _broken:
            sys.exit('refusing to write: %d section(s) lost more than 10%% of their locs - %s'
                     % (len(_broken), '; '.join(_broken[:6])))
        if _checked:
            print('[map] per-section guard: %d section(s) with 20+ locs checked, none lost over 10%%'
                  % _checked)

    urls = [u for u in urls if u.rstrip('/') != HOST]

    def entry(u):
        lm = lastmods.get(u) or lastmods.get(u + 'index.html')
        return ('  <url><loc>%s</loc><lastmod>%s</lastmod></url>\n' % (u, lm)) if lm \
            else ('  <url><loc>%s</loc></url>\n' % u)
    # 2027-01-02 (coordination#2130, main): the noindex filter above runs on one set at one
    # moment. ALWAYS, the build hubs and sitemap_finalize all add urls after it, so a noindex
    # page can re-enter the map and nothing measures it: the served map carried 4,747 locs and a
    # 40-url systematic sample (every 118th loc, 8s apart) found 2 noindex pages in it, both
    # under ala-ras-kol-daqiqa/. This is the measurement of the final set, and it refuses the
    # write instead of filtering quietly - a silent drop hides the rule that put the page back.
    try:
        import sitemap_noindex_guard as _noindex_guard
        _noindex_bad = _noindex_guard.offending(urls, noindex_paths)
    except Exception as _exc:  # a guard that cannot load must not pass silently either
        sys.exit('refusing to write: noindex guard not applied (%s)' % _exc)
    # 2027-01-02 (coordination#2130): a page whose own meta says noindex must not be in the map,
    # and the page is not lost by dropping it - it stays served, it just stops being promised.
    # Dropping beats refusing to write: a refusal here stops the whole map over 3 legal stubs
    # (shop/eg/about.html, shop/eg/disclosure.html, shop/eg/privacy.html - measured 2027-01-02
    # 18:25Z, all 200 + noindex,follow, their canonical targets noindex too). A drop that big
    # means the build wrote noindex into everything, so it refuses instead of shipping a gutted map.
    if _noindex_bad:
        # 2027-01-02 18:36 (owner, coordination#2130): ONE BUILD ONLY. The news section carries
        # 315 noindex locs that sit in this map; the rule is that the map never announces a
        # noindex page, so those locs leave the build set instead of the map staying blocked.
        # The limit returns to max(50, 0.5%) after this build - a standing raise would let a
        # gutted map ship without anyone noticing.
        _noindex_limit = 400
        if len(_noindex_bad) > _noindex_limit:
            sys.exit('refusing to write: %d loc(s) name a noindex page, over the %d allowed - %s'
                     % (len(_noindex_bad), _noindex_limit, ', '.join(_noindex_bad[:10])))
        _noindex_dropped = set(_noindex_bad)
        urls = [u for u in urls if u not in _noindex_dropped]
        print('noindex dropped from the final set: %d (%s)'
              % (len(_noindex_bad), ', '.join(_noindex_bad[:10])))

    body = ''.join(entry(u) for u in urls)
    # 2026-12-30 (A-119, main 13:12): same rule as gen.py's write() - unchanged bytes are not
    # rewritten. The map used to be replaced on every cycle even when nothing moved, and the one
    # moment Google can read it half-written is the moment it is being replaced.
    _doc = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + body + '</urlset>\n')
    _prev_locs = []
    try:
        with open(out, encoding='utf-8') as _f:
            _old = _f.read()
            _prev_locs = LOC.findall(_old)
            if _old == _doc:
                print('sitemap-all: unchanged, left as it is (%d locs)' % len(urls))
                _doc = None
    except OSError:
        pass
    if _doc is not None:
        with open(out, 'w', encoding='utf-8') as fh:
            fh.write(_doc)
    print('repos checked: %d, with a sitemap: %d, urls written: %d, with lastmod: %d'
          % (len(repos), hit, len(urls), sum(1 for u in urls if u in lastmods)))
    # main 2026-12-29 06:20: two numbers readable from outside the run log, so the size of the
    # tracked-sitemap door is measured and not assumed. No timestamp on purpose: the file only
    # changes when a number changes, so it does not add a commit every hour.
    # 2027-01-02 18:52 (owner, coordination#2130): this script runs twice per workflow - once
    # before the audit and once after it - so len(_noindex_bad) of the LAST pass is not the map's
    # loss. Measured that day: the map lost 315 locs and the field read 3, because the second pass
    # no longer saw the news section sitemap that had carried them. The number a reader wants is
    # what actually left the file: locs in the previous map, gone from this one, naming a noindex
    # page. This run's own count stays next to it under its own name.
    _final_locs = set(urls)
    _gone_noindex = [u for u in _prev_locs if u not in _final_locs
                     and _noindex_guard.offending([u], noindex_paths)]
    status = {
        'schema': 'site.sitemap-status/1',
        'what_ar': 'حالة الخريطة الأم: كام loc، ومن أنهي مصدر، وكام اترفض لأن مفيش صفحة وراه.',
        'map': out,
        'locs': len(urls),
        'locs_from_tree': src['tree'],
        'locs_from_build': src['build'],
        'locs_from_sections': src['sibling'],
        'locs_from_tracked_sitemaps': len(tracked_norm),
        'locs_rejected': len(rejected),
        'locs_rejected_from_tracked_sitemaps': len(set(rejected) & tracked_norm),
        # the same lookup entry() uses: a loc can take its date from the 'loc + index.html' key,
        # so counting `u in lastmods` alone printed 1813 against a map carrying 1816.
        'with_lastmod': sum(1 for u in urls if lastmods.get(u) or lastmods.get(u + 'index.html')),
        'locs_dropped_noindex': len(_gone_noindex),
        'locs_dropped_noindex_this_run': len(_noindex_bad),
        'rejected_sample': rejected[:50],
    }
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'status.json'), 'w',
              encoding='utf-8') as fh:
        json.dump(status, fh, ensure_ascii=False, indent=1)
        fh.write('\n')


if __name__ == '__main__':
    main()
