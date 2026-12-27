#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Point every molakhas page's canonical at itself, in the form the sitemap lists.

Measured 2026-12-27 on all 1,664 served pages of the section:
  225  canonicalised to their twin under science-sci (g2-sec/arts/arabic/exam.html ->
       g2-sec/science-sci/arabic/exam.html) - arts and science-math declaring themselves
       copies of another section
  479  used the /index.html form while sitemap-all.xml lists the directory form
  417  had no canonical at all
Only the canonical line is touched. Every other byte of every file is left as it is.
"""
import os
import re
import sys

BASE = "https://msalah3003-blip.github.io/"
ROOT = sys.argv[1] if len(sys.argv) > 1 else "molakhas"
DRY = "--dry-run" in sys.argv

CANON = re.compile(r'<link\s+rel="canonical"\s+href="([^"]*)"\s*/?>', re.I)


def self_url(path, root):
    rel = os.path.relpath(path, root).replace(os.sep, "/")
    if rel.endswith("index.html"):
        rel = rel[: -len("index.html")]
    return BASE + root + "/" + rel


def fix(html, want):
    m = CANON.search(html)
    tag = '<link rel="canonical" href="%s">' % want
    if m:
        if m.group(1).strip() == want:
            return html, "ok"
        return html[: m.start()] + tag + html[m.end():], "repointed"
    # no canonical: put it after the description meta, else after the title, else after <head>
    for anchor in (re.search(r'<meta\s+name="description"[^>]*>', html, re.I),
                   re.search(r"<title>.*?</title>", html, re.I | re.S),
                   re.search(r"<head[^>]*>", html, re.I)):
        if anchor:
            i = anchor.end()
            return html[:i] + "\n" + tag + html[i:], "added"
    return html, "no_head"


def main():
    counts = {}
    changed = 0
    for dirpath, _dirnames, filenames in os.walk(ROOT):
        for fn in filenames:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(dirpath, fn)
            with open(p, encoding="utf-8") as f:
                html = f.read()
            want = self_url(p, ROOT)
            new, how = fix(html, want)
            counts[how] = counts.get(how, 0) + 1
            if new != html:
                changed += 1
                if not DRY:
                    with open(p, "w", encoding="utf-8") as f:
                        f.write(new)
    print("files changed:", changed)
    for k in sorted(counts):
        print("  %-10s %d" % (k, counts[k]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
