#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rebuild the sitemap of a language section from the pages on disk.

26 Dec (main): tr/fr/de listed 1 page each while 2 exist, and es listed 3 of 31. A section map that
lists only the section page tells a crawler the other pages do not exist.

  python3 .github/gen_section_sitemap.py tr fr es de [--check]
"""
import datetime
import os
import re
import sys

BASE = 'https://msalah3003-blip.github.io/'


def pages(section):
    out = []
    for dirpath, dirnames, filenames in os.walk(section):
        dirnames[:] = [d for d in dirnames if d not in ('.git', 'assets', 'node_modules')]
        for fn in sorted(filenames):
            if not fn.endswith('.html') or fn == '404.html' or fn.startswith('_'):
                continue
            rel = os.path.relpath(os.path.join(dirpath, fn), '.').replace(os.sep, '/')
            url = BASE + (rel[:-len('index.html')] if rel.endswith('index.html') else rel)
            out.append(url)
    return sorted(set(out))


def render(urls, old):
    today = datetime.date.today().isoformat()
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        lines.append('<url><loc>%s</loc><lastmod>%s</lastmod></url>' % (u, old.get(u, today)))
    lines.append('</urlset>')
    return '\n'.join(lines) + '\n'


def main(argv):
    check = '--check' in argv
    sections = [a for a in argv if not a.startswith('--')]
    rc = 0
    for sec in sections:
        path = os.path.join(sec, 'sitemap.xml')
        old = {}
        if os.path.exists(path):
            old = dict(re.findall(r'<loc>\s*([^<\s]+)\s*</loc>\s*<lastmod>\s*([^<\s]+)\s*</lastmod>',
                                  open(path, encoding='utf-8').read()))
        urls = pages(sec)
        body = render(urls, old)
        current = open(path, encoding='utf-8').read() if os.path.exists(path) else ''
        added = [u for u in urls if u not in old]
        print('%s: %d صفحات · كان %d · +%d' % (sec, len(urls), len(old), len(added)))
        if body != current:
            if check:
                rc = 1
            else:
                open(path, 'w', encoding='utf-8').write(body)
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
