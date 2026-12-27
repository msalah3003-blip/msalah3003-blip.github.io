#!/usr/bin/env python3
"""Build sitemap-all.xml: this repo's pages from the tree, plus every section
sitemap served on the same host. Nothing here is a stored snapshot - the list
of sibling repos comes from the API and their maps are read live, so a new
section shows up on the next deploy with no edit.
"""
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HOST = 'https://msalah3003-blip.github.io'
OWNER = 'msalah3003-blip'
UA = 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'
LOC = re.compile(r'<loc>\s*([^<\s]+)\s*</loc>')
SKIP_REPOS = {'msalah3003-blip.github.io'}


def fetch(url):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        return urllib.request.urlopen(req, timeout=12).read().decode('utf-8', 'ignore')
    except Exception:
        return ''


def locs(text):
    return [u for u in LOC.findall(text) if u.startswith('http')]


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
    found = set()
    for cand in ('sitemap.xml', 'sitemap_index.xml', 'sitemaps/main.xml'):
        text = fetch(base + cand)
        if not text:
            continue
        for u in locs(text):
            if u.endswith('.xml'):
                found |= set(locs(fetch(u)))
            else:
                found.add(u)
        if found:
            break
    return found


def main():
    out = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else 'sitemap-all.xml'
    subprocess.run([sys.executable, '.github/gen_sitemap_tree.py', '--out', '/tmp/tree_only.xml'], check=True)
    urls = set(locs(open('/tmp/tree_only.xml').read()))

    tracked = subprocess.run(['git', '-c', 'core.quotePath=false', 'ls-files', '-z', '*.xml'],
                             capture_output=True, text=True).stdout.split('\0')
    for f in tracked:
        if 'sitemap' in f.lower() and f not in ('sitemap.xml', 'sitemap-all.xml'):
            urls |= set(locs(open(f, encoding='utf-8', errors='ignore').read()))

    repos = repo_names()
    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(lambda r: section(None, r), repos))
    hit = 0
    for s in results:
        if s:
            hit += 1
            urls |= s
    # a section sitemap in this repo can still list a page whose own <meta> says noindex;
    # the tree dropped those, so drop them here too - a noindex url in the map is a
    # contradictory signal to the crawler.
    noindex_paths = set()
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
        return path not in noindex_paths

    # 2026-12-27 (main): صفحة حقيقية الجينيريتور مكانش بيجيبها، وأي إعادة بناء كانت بتشيلها
    # من الخريطة من غير ما حد ياخد باله. مثبّتة هنا.
    #
    # قاعدة إلزامية لأي إضافة في ALWAYS: الصفحة لازم تكون index,follow.
    # ALWAYS بتضيف بعد الفلترة، يعني بتتحدى sitemap_finalize.keep() — وأي صفحة عليها
    # <meta name="robots" content="noindex"> بتتشال في الفاينالايزر عند النشر مهما كتبنا هنا،
    # لأن sitemap_audit.py بيكتبها في .github/dead_sitemap_paths.txt.
    # وده اللي حصل مع all-pages.html: كانت هنا، والفاينالايزر رمّاها كل نشر.
    # main 27 Dec 07:30: all-pages.html بتتشال من هنا — هي noindex,follow ومتلينكة من ١١٧١
    # صفحة، فمكسبها في السايتماب صفر وتكلفتها إشارة متناقضة. نفس قاعدة search.html.
    ALWAYS = (
        'https://msalah3003-blip.github.io/molakhas-all.html',
    )
    urls = sorted(set(u for u in urls if is_page(u)) | set(ALWAYS))

    print('noindex dropped from the merged set: %d' % (before - len(urls)))

    # A map is only trustworthy if the sections are in it. A listing that comes back empty is a
    # failure, not a smaller site: refuse to write rather than commit a gutted map.
    if len(repos) < 5:
        sys.exit('refusing to write: repo listing returned %d repos (rate limit or API failure) - '
                 'the sibling sections would silently disappear from the map' % len(repos))

    # The audit may drop dead urls, but a big drop is a broken run, not a cleanup.
    if os.path.exists(out):
        try:
            old_n = len(LOC.findall(open(out, encoding='utf-8').read()))
        except OSError:
            old_n = 0
        if old_n > 500 and len(urls) < old_n * 0.9:
            sys.exit('refusing to write: %d urls against %d in the current map - a drop over 10%% '
                     'is a broken run, not an audit' % (len(urls), old_n))

    body = ''.join('  <url><loc>%s</loc></url>\n' % u for u in urls)
    with open(out, 'w', encoding='utf-8') as fh:
        fh.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                 '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                 + body + '</urlset>\n')
    print('repos checked: %d, with a sitemap: %d, urls written: %d' % (len(repos), hit, len(urls)))


if __name__ == '__main__':
    main()
