#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The last thing that touches the map before it is published.

coordination 2026-12-26 23:10 (main): three sitemaps reported three counts, 109 xml files were
listed as pages, arabic paths were raw, and dead urls sat in the map. What google is given is now
one file - sitemap-all.xml - and everything that decides its contents lives in sitemap_finalize.py.

This step runs after the hub generator, so the pages the build writes (all-articles.html and the
per-section all.html) are in the map too, and it keeps the other two files honest:
  * sitemap.xml        = byte-identical to sitemap-all.xml, so no second count can appear
  * sitemap_index.xml  = one entry, pointing at sitemap-all.xml

Usage: python3 .github/sitemap_include_generated.py --site _site
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import sitemap_finalize as fin  # noqa: E402

LOC = re.compile(r'<loc>\s*([^<\s]+)\s*</loc>')
# A loc and the date that belongs to it, read as one block so the date is never lost.
URL_BLOCK = re.compile(
    r'<url>\s*<loc>\s*([^<\s]+)\s*</loc>\s*'
    r'(?:<lastmod>\s*([^<\s]+)\s*</lastmod>\s*)?</url>',
    re.S)
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', re.I)


def is_noindex(p):
    try:
        return bool(NOINDEX.search(p.read_text(encoding='utf-8', errors='ignore')[:6000]))
    except OSError:
        return False


# main, 2026-12-27 15:09: an index-all.html is an index of an index: it lists the same pages
# a section already lists, and google spends crawl budget on it instead of on the articles.
# all-pages.html left the map this morning for the same reason; these leave with it.
SKIP_NAMES = {'404.html', 'all-pages.html', 'index-all.html'}
SKIP_PREFIX = ('.github/', 'ala-ras-build/')


def staged_pages(site):
    """Every indexable page that exists in the staged tree, whether the tree's own map knows it.

    main, 2026-12-27 06:48: a page that exists and is not in the sitemap until the next daily
    rebuild is the same defect as a page missing from /all-urls.html, in a different file. The
    publish step unions the staged tree into the index; it does the same for the map now, and
    sitemap-daily.yml stays as the reconciliation.
    """
    urls = set()
    for p in site.rglob('*.html'):
        rel = p.relative_to(site).as_posix()
        if rel.startswith(SKIP_PREFIX) or p.name in SKIP_NAMES:
            continue
        # 2026-12-27 21:26 (agent-01MAVAQEGFY027E91946DHW2GY): the root index maps to the bare
        # host, and the bare root https://msalah3003-blip.github.io/ is the one link Mohamed
        # forbids publishing anywhere. This step runs at every deploy, so dropping the root in
        # gen_sitemap_all.py was not enough - every deploy put it straight back. Skip it here.
        if p.name == 'index.html':
            if rel == 'index.html':
                continue
            u = fin.HOST + '/' + rel[:-len('index.html')]
        else:
            u = fin.HOST + '/' + rel
        if not u.endswith('/') and not u.endswith('.html'):
            continue
        if is_noindex(p):
            continue
        urls.add(u)
    return urls


def generated(site):
    urls = set()
    for p in site.rglob('*.html'):
        if p.name not in ('all.html', 'all-articles.html'):
            continue
        if is_noindex(p):
            continue
        urls.add(fin.HOST + '/' + p.relative_to(site).as_posix())
    return urls


def read_map(path):
    """{loc: lastmod or ''} from the map the tree shipped."""
    if not path.exists():
        return {}
    out = {}
    for loc, lm in URL_BLOCK.findall(path.read_text(encoding='utf-8')):
        if loc not in out or (lm and not out[loc]):
            out[loc] = lm
    return out


def main():
    site = pathlib.Path(sys.argv[sys.argv.index('--site') + 1])
    main_map = site / 'sitemap-all.xml'
    # 2026-12-28 (main, coordination#1298): Search Console says every submitted sitemap is
    # "Couldn't fetch" with 0 pages discovered - google has never read this map, and the 62 pages
    # it knows came from crawling links. The cause was this step: it rewrote the served map on
    # every deploy, and the site deploys 1500+ times a day, so the file google is told about never
    # sat still. sitemap-daily.yml alone owns sitemap-all.xml now - the map changes once an hour,
    # byte for byte. This step only proves the deploy publishes the committed file.
    if not main_map.exists():
        sys.exit('::error::sitemap-all.xml is missing from the built site')
    print('sitemap: not rewritten here - sitemap-daily.yml owns the map (%d bytes served)' % main_map.stat().st_size)
    return
    known = read_map(main_map)
    before = len(known)
    extra = generated(site)
    staged = staged_pages(site) - set(known)
    final = fin.finalize(set(known) | extra | staged)
    urls = {u: known.get(u) or known.get(u + 'index.html', '') for u in final}
    fin.write_xml(urls, main_map)
    (site / 'sitemap.xml').write_text(main_map.read_text(encoding='utf-8'), encoding='utf-8')
    (site / 'sitemap_index.xml').write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        '  <sitemap><loc>%s/sitemap-all.xml</loc></sitemap>\n'
        '</sitemapindex>\n' % fin.HOST, encoding='utf-8')
    print('sitemap: %d locs in -> %d written (+%d generated pages, +%d staged pages the map had '
          'not caught yet), %d with lastmod, sitemap.xml copied, sitemap_index.xml points at '
          'sitemap-all.xml'
          % (before, len(urls), len(extra), len(staged), sum(1 for v in urls.values() if v)))


if __name__ == '__main__':
    main()
