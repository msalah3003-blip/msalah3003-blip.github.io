#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Split any sitemap that has more than MAX_URLS entries into numbered parts,
and write an index that lists the parts.

Why: a site that is days old with thousands of URLs in one file gets crawled at
almost 0%. Small sitemaps (<= 200 URLs) are read far more reliably.

Usage, from the repository root:

    python3 .github/gen_sitemap_split.py                 # split ./sitemap.xml
    python3 .github/gen_sitemap_split.py molakhas/sitemap-lessons.xml
    python3 .github/gen_sitemap_split.py --dry-run

Behaviour:
- a file with <= MAX_URLS entries is left exactly as it is (no-op, exit 0)
- a bigger file is split into <name>-1.xml, <name>-2.xml, ... of MAX_URLS each
- <name>.xml itself is rewritten as a sitemapindex that points at the parts
- every URL block keeps its own <lastmod>; nothing is re-dated
- output is deterministic: same input, same bytes
"""
import os
import re
import sys

MAX_URLS = 200

# Parts that are not produced by the split itself (hand-added landing pages).
# The index is rewritten from scratch on every regen, so anything listed only in the
# generated index disappears; these are re-declared on every run while the file exists.
EXTRA_PARTS = ["sitemap-6.xml"]
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BLOCK = re.compile(r"<url>\s*(.*?)\s*</url>", re.S)
LOC = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>")
HEAD = '<?xml version="1.0" encoding="UTF-8"?>\n'


def read(path):
    with open(path, encoding="utf-8", errors="ignore") as fh:
        return fh.read()


def write(path, body):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(body)


def split_file(path, dry_run=False):
    body = read(path)
    blocks = BLOCK.findall(body)
    total = len(blocks)
    if total <= MAX_URLS:
        print("%s: %d urls, under the cap, left alone" % (path, total))
        return 0

    stem = path[:-4]  # strip .xml
    parts = [blocks[i:i + MAX_URLS] for i in range(0, total, MAX_URLS)]
    made = []
    for n, chunk in enumerate(parts, 1):
        out = "%s-%d.xml" % (stem, n)
        xml = [HEAD, '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for b in chunk:
            xml.append("  <url>%s</url>" % b.strip())
        xml.append("</urlset>")
        payload = "\n".join(xml) + "\n"
        made.append((out, len(chunk)))
        if not dry_run:
            write(out, payload)

    base = "https://msalah3003-blip.github.io/"
    rel_dir = os.path.relpath(os.path.dirname(path), ROOT).replace(os.sep, "/")
    prefix = "" if rel_dir == "." else rel_dir + "/"
    name = os.path.basename(stem)
    idx = [HEAD, '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    listed = set(os.path.basename(out) for out, _ in made)
    for out, _ in made:
        idx.append("  <sitemap><loc>%s%s%s</loc></sitemap>" % (base, prefix, os.path.basename(out)))
    for extra in EXTRA_PARTS:
        if extra in listed:
            continue
        if not os.path.exists(os.path.join(ROOT, prefix + extra)):
            continue
        idx.append("  <sitemap><loc>%s%s%s</loc></sitemap>" % (base, prefix, extra))
    idx.append("</sitemapindex>")
    if not dry_run:
        write(path, "\n".join(idx) + "\n")

    print("%s: %d urls -> %d parts of <=%d (%s)" % (
        path, total, len(made), MAX_URLS, ", ".join(os.path.basename(o) for o, _ in made)))
    return len(made)


def main(argv):
    dry = "--dry-run" in argv
    targets = [a for a in argv[1:] if not a.startswith("-")]
    if not targets:
        targets = ["sitemap.xml"]
    changed = 0
    for t in targets:
        p = t if os.path.isabs(t) else os.path.join(ROOT, t)
        if not os.path.exists(p):
            print("missing: %s" % p, file=sys.stderr)
            continue
        if "<sitemapindex" in read(p):
            print("%s: already an index, skipped" % p)
            continue
        changed += split_file(p, dry)
    return 0 if changed >= 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
