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
# 2026-12-29 (main): /lang/ held 18 .html pages and not one carried a canonical. Every one of
# them already had the right URL in og:url, so the canonical is read from there, never built
# from a guess. A page that already carries a canonical is left alone.
LANG_CANON = re.compile(r'<link[^>]+rel=["\']canonical["\']', re.I)
OGURL = re.compile(r'(<meta\s+property=["\']og:url["\']\s+content=["\']([^"\']+)["\'][^>]*>)', re.I)


def url_for(rel):
    d = os.path.dirname(rel).replace(os.sep, "/")
    return f"{BASE}/{d}/" if d else f"{BASE}/"



def add_missing_lang_canonicals():
    """Give every /lang/ page without a canonical the URL it already declares in og:url.

    Scoped to lang/ and nothing else, idempotent (a page with a canonical is skipped), and it
    counts before it writes: if nothing is missing, nothing is opened for writing.
    """
    plan = []
    for dp, dn, fn in os.walk("lang"):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for name in sorted(fn):
            if not name.endswith(".html"):
                continue
            p = os.path.join(dp, name)
            try:
                s = open(p, encoding="utf-8", errors="ignore").read()
            except OSError:
                continue
            if LANG_CANON.search(s):
                continue
            m = OGURL.search(s)
            if not m:
                print(f"  REVIEW {p}: no canonical and no og:url")
                continue
            plan.append((p, s, m))
    print(f"lang: {len(plan)} page(s) without a canonical")
    for p, s, m in plan:
        new = s.replace(m.group(1), m.group(1) + '\n<link rel="canonical" href="%s">' % m.group(2).strip(), 1)
        open(p, "w", encoding="utf-8").write(new)
        print(f"  {p}: canonical {m.group(2).strip()}")
    return len(plan)


def main():
    if "--lang-only" in sys.argv:
        return 0 if add_missing_lang_canonicals() >= 0 else 1
    check = "--check" in sys.argv
    if not check:
        add_missing_lang_canonicals()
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
