#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Give every published page an og:image, from its section's card.

main, 2026-12-27 02:19: twenty-five pages born after the og:image work carried no card at all -
they were written as standalone HTML by people with no access to the site, so nothing added one.
Fixing twenty-five files fixes today; this fixes the next batch too, at the layer that publishes.

Rules:
  * a page that already declares og:image is left alone, byte for byte
  * the card is /img/og/<section>.jpg when that file exists, else /img/og/default.jpg
  * og:title/description/url/alt come from the page's own <title> and description
  * og:url is the page's own url, never a shared one
"""
import html
import pathlib
import re
import sys

HOST = 'https://msalah3003-blip.github.io'
TITLE = re.compile(r'<title[^>]*>(.*?)</title>', re.S | re.I)
DESC = re.compile(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)', re.I)
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', re.I)


def main():
    site = pathlib.Path(sys.argv[sys.argv.index('--site') + 1])
    og_dir = site / 'img' / 'og'
    cards = {p.stem: p for p in og_dir.glob('*.jpg')} if og_dir.is_dir() else {}
    default = cards.get('default')
    added, already, skipped = 0, 0, 0
    for p in sorted(site.rglob('*.html')):
        rel = p.relative_to(site).as_posix()
        if rel.startswith(('_design/', 'print/')):
            skipped += 1
            continue
        s = p.read_text(encoding='utf-8', errors='surrogateescape')
        if 'property="og:image"' in s:
            already += 1
            continue
        if NOINDEX.search(s[:8000]):
            skipped += 1
            continue
        sec = rel.split('/')[0] if '/' in rel else ''
        card = cards.get(sec) or default
        if card is None:
            skipped += 1
            continue
        url = HOST + '/' + (rel[:-len('index.html')] if rel.endswith('index.html') else rel)
        title = html.escape((TITLE.search(s).group(1).strip() if TITLE.search(s) else sec), quote=True)
        desc = html.escape((DESC.search(s).group(1).strip() if DESC.search(s) else ''), quote=True)
        card_url = HOST + '/' + card.relative_to(site).as_posix()
        block = (
            '<meta property="og:type" content="article">\n'
            '<meta property="og:title" content="%s">\n'
            '<meta property="og:description" content="%s">\n'
            '<meta property="og:url" content="%s">\n'
            '<meta property="og:image" content="%s">\n'
            '<meta property="og:image:width" content="1200">\n'
            '<meta property="og:image:height" content="630">\n'
            '<meta property="og:image:alt" content="%s">\n'
            '<meta name="twitter:card" content="summary_large_image">\n'
            '<meta name="twitter:image" content="%s">\n' % (title, desc, url, card_url, title, card_url))
        if '</head>' not in s:
            skipped += 1
            continue
        p.write_text(s.replace('</head>', block + '</head>', 1), encoding='utf-8')
        added += 1
    print('og:image added to %d page(s); %d already had one; %d skipped' % (added, already, skipped))


if __name__ == '__main__':
    main()
