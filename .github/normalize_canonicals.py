#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A page's canonical should name the page, not its file.

/x/index.html and /x/ are the same page, so a canonical that ends in /index.html
is self-consistent and harmless — but it is a second spelling of the site's own
URL, and every other page in this estate writes the directory form. This
rewrites the self-referential ones to the directory form and leaves alone any
canonical that points at a different page.

  python3 .github/normalize_canonicals.py            # rewrite
  python3 .github/normalize_canonicals.py --check    # exit 1 if any remain
"""
import os, re, sys

BASE = "https://msalah3003-blip.github.io"
SKIP_DIRS = {".git", "node_modules", "_site"}
CANON = re.compile(r'(<link[^>]+rel=["\']canonical["\'][^>]*href=["\'])([^"\']+)(["\'])', re.I)


def url_for(rel):
    d = os.path.dirname(rel).replace(os.sep, "/")
    return f"{BASE}/{d}/" if d else f"{BASE}/"


def main():
    check = "--check" in sys.argv
    changed = []
    for dp, dn, fn in os.walk("."):
        dn[:] = [d for d in dn if d not in SKIP_DIRS and not d.startswith(".git")]
        for name in fn:
            if not name.endswith(".html"):
                continue
            p = os.path.join(dp, name)
            rel = os.path.relpath(p, ".").replace(os.sep, "/")
            try:
                s = open(p, encoding="utf-8", errors="ignore").read()
            except OSError:
                continue
            m = CANON.search(s)
            if not m:
                continue
            target = m.group(2).strip()
            if not target.endswith("/index.html"):
                continue
            tp = target.split("msalah3003-blip.github.io", 1)[-1].lstrip("/")
            if tp != rel:
                continue  # it names another page; not ours to rewrite
            new = url_for(rel)
            s2 = s[: m.start(2)] + new + s[m.end(2):]
            changed.append((rel, target, new))
            if not check:
                open(p, "w", encoding="utf-8").write(s2)
    for rel, old, new in changed:
        print(f"{rel}: {old} -> {new}")
    print(f"{len(changed)} self-canonical /index.html page(s) {'found' if check else 'rewritten'}")
    if check and changed:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
