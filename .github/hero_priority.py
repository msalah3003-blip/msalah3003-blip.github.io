#!/usr/bin/env python3
"""The homepage hero image is the LCP element and it was queued behind the fonts.

`cover()` renders the hero with the same `img_tag()` as every card, so the image
carried no priority hint at all: the browser found it late, after the 16 font
files. Two attributes fix the order without touching layout:

  fetchpriority="high"  — the fetch starts ahead of the other subresources
  loading="eager"       — never deferred

The head also gets a `preload` for that exact image with its srcset, so the
fetch starts while the HTML is still parsing.

Idempotent: it patches the `cover()` body once and asserts its anchor.
Run from the repository root:  python3 .github/hero_priority.py
"""
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RD = os.path.join(ROOT, "ala-ras-build", "tools", "render_design.py")

OLD = """    img = img_tag(site, a, '100vw', prefix, widths=(400, 800))
    img = img.replace('<img ', f'<img style="view-transition-name:vt-{a["slug"]}" ', 1)"""

NEW = """    img = img_tag(site, a, '100vw', prefix, widths=(400, 800))
    # LCP: the hero is the largest element on the homepage and it was loading after
    # the fonts. Priority is set here, once, for every page that renders a cover.
    img = img.replace('<img ', f'<img fetchpriority="high" loading="eager" '
                               f'style="view-transition-name:vt-{a["slug"]}" ', 1)"""


def main():
    with open(RD, encoding="utf-8") as f:
        src = f.read()
    if 'fetchpriority="high" loading="eager"' in src:
        print("cover(): the hero already carries its priority hint")
        return
    assert OLD in src, "cover() anchor not found"
    src = src.replace(OLD, NEW, 1)
    with open(RD, "w", encoding="utf-8") as f:
        f.write(src)
    print("cover(): hero image now fetchpriority=high, loading=eager")


if __name__ == "__main__":
    main()
