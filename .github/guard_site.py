#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""R-58 — اللوحة مبتوقعش.

  python3 .github/guard_site.py --site _site     # قبل النشر: التلات شروط اللي بتمنع ٤٠٤
  python3 .github/guard_site.py --live           # بعد النشر: ٢٠٠ + الحجم (بيتنفّذ في pages.yml بـcurl)

القاعدة من محمد (٢٥/١٢ ١٠:٥٩ م): منشورة للوصول، مش للاكتشاف.
أي شرط بيفشل → ::error + exit 1.
"""
import argparse
import os
import sys

BOARD = os.path.join("coordination", "index.html")
SITEMAP_HINTS = ("sitemap",)
LINK_MARKS = ('href="/coordination', "href='/coordination", "msalah3003-blip.github.io/coordination")


def fail(msg):
    print("::error::R-58: " + msg)
    return 1


def check_workflow_excludes():
    """مفيش --exclude فيه coordination في pages.yml — الحارس بالاتجاه الصح."""
    p = os.path.join(".github", "workflows", "pages.yml")
    if not os.path.exists(p):
        print("::warning::pages.yml not found; skipping the exclude check")
        return 0
    bad = []
    for n, line in enumerate(open(p, encoding="utf-8").read().splitlines(), 1):
        s = line.strip()
        if s.startswith("#"):
            continue
        if s.startswith("--exclude") and "coordination" in s:
            bad.append("%d: %s" % (n, s))
    if bad:
        return fail("pages.yml excludes the board from the artifact: " + " | ".join(bad))
    print("ok  pages.yml has no --exclude for coordination")
    return 0


def check_site(site):
    rc = check_workflow_excludes()
    src = BOARD
    dst = os.path.join(site, BOARD)
    if not os.path.exists(dst):
        return fail("%s is missing from the artifact (%s)" % (BOARD, dst)) or rc
    if os.path.exists(src):
        a, b = os.path.getsize(src), os.path.getsize(dst)
        if a != b:
            return fail("%s size %d in the repo but %d in the artifact" % (BOARD, a, b)) or rc
        print("ok  %s in the artifact, %d bytes = repo" % (BOARD, b))
    html = open(dst, encoding="utf-8", errors="replace").read()
    if "noindex" not in html:
        return fail("%s lost its noindex meta — the board would become discoverable" % BOARD) or rc
    print("ok  board carries noindex")

    leaks = []
    for root, _dirs, files in os.walk(site):
        for f in files:
            full = os.path.join(root, f)
            rel = os.path.relpath(full, site)
            if rel.startswith("coordination" + os.sep) or rel == BOARD:
                continue
            low = f.lower()
            if low.endswith(".xml") and any(h in low for h in SITEMAP_HINTS):
                try:
                    if "coordination" in open(full, encoding="utf-8", errors="replace").read():
                        leaks.append(rel + " (sitemap)")
                except OSError:
                    pass
            elif low.endswith((".html", ".htm")):
                try:
                    t = open(full, encoding="utf-8", errors="replace").read()
                except OSError:
                    continue
                if any(m in t for m in LINK_MARKS):
                    leaks.append(rel + " (link)")
    if leaks:
        return fail("the board is linked or listed: " + ", ".join(sorted(leaks)[:6])) or rc
    print("ok  no sitemap and no link points at /coordination")
    return rc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", help="staged artifact directory")
    ap.add_argument("--live", action="store_true", help="post-deploy live check (curl lives in pages.yml)")
    a = ap.parse_args()
    if a.site:
        sys.exit(check_site(a.site))
    if a.live:
        print("::notice::live checks run in pages.yml with curl")
        sys.exit(0)
    ap.error("pass --site <dir>")


if __name__ == "__main__":
    main()
