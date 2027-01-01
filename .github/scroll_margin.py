#!/usr/bin/env python3
"""Add a measured scroll offset to every heading that has an id.

Why: the site header is position:sticky. A link that jumps to a heading puts it at
y=0 and the header covers it, so the reader thinks the link went to the wrong place.

The offset is not a constant: the page sets --hdr-h from the real header height at
load and on resize, and the CSS falls back to 118px (the measured height today) when
there is no header at all.

Usage: python3 scroll_margin.py --site _site
"""
import argparse, os, re, sys

HEAD_ID = re.compile(r'<h[1-6][^>]*\sid\s*=\s*["\'][^"\']+["\']', re.I)
RULE = ('<style id="sm-hdr">h1[id],h2[id],h3[id],h4[id],h5[id],h6[id]'
        '{scroll-margin-top:var(--hdr-h,118px)}</style>')
MEASURE = ('<script id="sm-hdr-js">(function(){function s(){var h=document.querySelector'
           "('header.hdr,header,.hdr');var v=((h?h.getBoundingClientRect().height:0)+8);"
           "document.documentElement.style.setProperty('--hdr-h',v+'px');}s();"
           'addEventListener("load",s);addEventListener("resize",s);})();</script>')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', default='_site')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--limit', type=int, default=0)
    a = ap.parse_args()
    pages = heads = changed = skipped = failed = 0
    no_head = no_id = already = 0
    for root, _dirs, files in os.walk(a.site):
        for name in files:
            if not name.endswith(('.html', '.htm')):
                continue
            pages += 1
            if a.limit and pages > a.limit:
                break
            path = os.path.join(root, name)
            try:
                with open(path, encoding='utf-8', errors='surrogateescape') as f:
                    text = f.read()
            except OSError as exc:
                failed += 1
                print('read failed: %s (%s)' % (path, exc))
                continue
            if 'sm-hdr' in text or re.search(r'scroll-margin', text, re.I):
                already += 1
                continue
            n = len(HEAD_ID.findall(text))
            if not n:
                no_id += 1
                continue
            if '</head>' not in text:
                no_head += 1
                continue
            new = text.replace('</head>', RULE + MEASURE + '</head>', 1)
            if not a.dry_run:
                with open(path, 'w', encoding='utf-8', errors='surrogateescape') as f:
                    f.write(new)
            heads += n
            changed += 1
    print('pages scanned      : %d' % pages)
    print('pages changed      : %d' % changed)
    print('headings with id   : %d' % heads)
    print('skipped - already  : %d' % already)
    print('skipped - no id    : %d' % no_id)
    print('skipped - no </head>: %d' % no_head)
    print('read failures      : %d' % failed)

if __name__ == '__main__':
    main()
