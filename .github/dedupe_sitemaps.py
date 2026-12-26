#!/usr/bin/env python3
"""Keep every page URL in exactly one sitemap.

26 Dec (main): 1,006 duplicate <loc> lines across the served sitemaps. A URL in three maps is
three signals for one page, and it is how four agents ended up quoting four different totals for
the same site. The root sitemap is the aggregator, so a URL that a section map already lists is
dropped from the root; between two section maps the alphabetically first keeps it. Deterministic,
so the same input always gives the same output.

Usage: python3 .github/dedupe_sitemaps.py [--check]
  --check  report only, exit 1 when duplicates exist
"""
import os
import re
import sys

LOC = re.compile(r'<loc>\s*([^<\s]+)\s*</loc>')
URL_BLOCK = re.compile(r'[ \t]*<url>.*?</url>[ \t]*\r?\n?', re.S)


def sitemap_files(root='.'):
    """Every urlset in the repo, section maps first (sorted), the root sitemap last."""
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in ('.git', 'node_modules')]
        for name in filenames:
            if not (name.startswith('sitemap') and name.endswith('.xml')):
                continue
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, root).replace(os.sep, '/')
            try:
                head = open(path, encoding='utf-8', errors='ignore').read(400)
            except OSError:
                continue
            if '<sitemapindex' in head:
                continue  # an index lists maps, not pages
            out.append(rel)
    out.sort()
    # 26 Dec 09:05 (A-14): the root map is the flat complete map (main's decision), so it is not
    # deduped against the section maps any more. Deduping it is what cut it from 1,020 URLs to 224.
    # Section maps still yield to each other; the root is left as gen_sitemap.py wrote it.
    out = [r for r in out if r != 'sitemap.xml']
    return out


def main():
    check = '--check' in sys.argv
    seen = {}
    dropped = 0
    touched = []
    for rel in sitemap_files():
        text = open(rel, encoding='utf-8', errors='replace').read()
        blocks = URL_BLOCK.findall(text)
        if not blocks:
            continue
        keep = []
        removed = 0
        for block in blocks:
            m = LOC.search(block)
            if not m:
                keep.append(block)
                continue
            url = m.group(1)
            if url.endswith('.xml'):  # a map reference, not a page
                keep.append(block)
                continue
            if url in seen:
                removed += 1
                continue
            seen[url] = rel
            keep.append(block)
        if removed:
            dropped += removed
            touched.append((rel, removed))
            if not check:
                # '<urlset' starts with '<url', so splitting on '<url' cut the opening tag off
                # and served a sitemap with no urlset (26 Dec, 04:57). Rebuild the header explicitly.
                # 26 Dec 09:06 (A-14): reuse the file's own <urlset ...> tag. Rebuilding a fixed
                # header dropped the extra namespaces (image:/news:/xhtml:) that a section map
                # declares, and the parse check below then killed the whole regen step.
                import re as _re
                m_head = _re.search(r'<urlset\b[^>]*>', text)
                head = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                        + (m_head.group(0) if m_head else
                           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">') + '\n')
                tail = '</urlset>' if '</urlset>' in text else ''
                out = head + ''.join(keep) + tail + '\n'
                import xml.etree.ElementTree as _ET
                _ET.fromstring(out)  # never leave a sitemap on disk that does not parse
                open(rel, 'w', encoding='utf-8').write(out)
    print('page URLs kept: %d | duplicate lines removed: %d | maps touched: %d' % (len(seen), dropped, len(touched)))
    for rel, n in touched[:15]:
        print('  %-46s -%d' % (rel, n))
    if check and dropped:
        print('::error title=sitemap::%d duplicate page URLs across sitemaps' % dropped)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
