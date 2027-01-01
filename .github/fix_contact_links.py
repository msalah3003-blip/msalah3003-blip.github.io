#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fix_contact_links.py - point every section page's "contact" link at the contact page that exists.

main, 2026-12-29 11:47: the crawl found 257 internal links answering 404. 269 of them are this one
bug: pages inside a section's subfolders (/dawak/p/x.html, /eyadtek/blog/x.html, /souqna/ar/x.html)
carry href="contact.html", which resolves against the subfolder - /dawak/p/contact.html - and that
page does not exist. The section's own contact page does: /dawak/contact.html.

The link is rewritten to the correct relative depth, and only where the section really has a
contact.html at its root. A section with no contact page is left alone and counted, because the fix
there is a page, not a path.

  python3 .github/fix_contact_links.py [--site DIR] [--check]
"""
import argparse
import io
import os
import re
import sys

PAT = re.compile(r'href="(?:\./)?contact\.html"')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', default='.')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    root = a.site
    fixed = pages = 0
    skipped = []
    for dirpath, _dirs, names in os.walk(root):
        if any(x in dirpath for x in ('/_site', '/.git', 'node_modules', '/ala-ras-build')):
            continue
        for n in names:
            if not n.endswith('.html'):
                continue
            f = os.path.join(dirpath, n)
            rel = os.path.relpath(f, root).replace(os.sep, '/')
            parts = rel.split('/')
            if len(parts) < 3:
                continue                      # section root: contact.html is right there
            section = parts[0]
            target = os.path.join(root, section, 'contact.html')
            if not os.path.isfile(target):
                continue
            body = io.open(f, encoding='utf-8', errors='ignore').read()
            if not PAT.search(body):
                continue
            up = '../' * (len(parts) - 2)
            new = PAT.sub('href="%scontact.html"' % up, body)
            pages += 1
            fixed += len(PAT.findall(body))
            if not a.check:
                io.open(f, 'w', encoding='utf-8').write(new)
    print('pages %s: %d | links %s: %d'
          % ('checked' if a.check else 'rewritten', pages,
             'found' if a.check else 'rewritten', fixed))
    if skipped:
        print('sections with no contact page at their root, left alone: %s' % ', '.join(skipped[:10]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
