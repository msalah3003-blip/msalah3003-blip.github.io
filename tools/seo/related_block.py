#!/usr/bin/env python3
"""Render the "read next" block for a blog post from data/seo/internal-links.json.

Internal links are what make Google crawl a whole blog by itself, so every post
should point at two or three others on the same blog for a real reason. The map
in data/seo/internal-links.json is computed from the posts' own text (shared
terms, weighted so words that appear on every post count for little), so the
links follow the subject, not the publication order.

Usage:
  python3 tools/seo/related_block.py <post-url>          # print the HTML block
  python3 tools/seo/related_block.py <post-url> --html   # same, for a post body
  python3 tools/seo/related_block.py --check <post-url> <post.html>
        exit 0 when the block is already in the HTML, 1 when it is not
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.join(os.path.dirname(os.path.dirname(HERE)), "data", "seo", "internal-links.json")


def load():
    with open(MAP, encoding="utf-8") as f:
        return json.load(f)


def find(url):
    data = load()
    for blog, posts in data.items():
        for p in posts:
            if p["url"] == url:
                return p
    return None


def block(post):
    items = [r for r in post["related"] if r["url"] != post["url"]][:3]
    if not items:
        return ""
    rows = "\n".join(
        '<li><a href="%s">%s</a></li>' % (r["url"], r["title"]) for r in items
    )
    return (
        '\n<div class="read-next" style="margin:28px 0 0;padding:16px 18px;'
        'border:1px solid #dfe3e8;border-radius:10px">\n'
        '<p style="margin:0 0 8px;font-weight:700">اقرأ كمان</p>\n'
        "<ul style=\"margin:0;padding-inline-start:18px;line-height:1.9\">\n%s\n</ul>\n"
        "</div>\n" % rows
    )


def main(argv):
    if len(argv) >= 2 and argv[1] == "--check":
        if len(argv) < 4:
            print("usage: related_block.py --check <post-url> <post.html>", file=sys.stderr)
            return 2
        html = open(argv[3], encoding="utf-8").read()
        post = find(argv[2])
        if post is None:
            print("post not in the map: %s" % argv[2], file=sys.stderr)
            return 2
        b = block(post)
        ok = bool(b) and b.strip().splitlines()[1] in html or 'class="read-next"' in html
        print("already has the block" if ok else "no block yet")
        return 0 if ok else 1
    if len(argv) < 2:
        print(__doc__)
        return 2
    post = find(argv[1])
    if post is None:
        print("post not in the map: %s" % argv[1], file=sys.stderr)
        return 2
    out = block(post)
    if not out:
        print("no related posts found", file=sys.stderr)
        return 1
    sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
