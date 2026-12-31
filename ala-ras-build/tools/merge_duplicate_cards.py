#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2026-12-31 (main 12:25): a story published twice - once as an editorial page, once as a trends
card - gives search engines two canonicals for one story and they pick one and drop the other.

The rule, in the build: the editorial page is the original (longer, checked), and the trends card
points its canonical at it. This tool applies that rule to the pairs the site already measures
(ala-ras-build/tools/duplicate_pairs.py), so the count of open duplicates falls as the tool runs
and stops growing.

Usage:
  python3 ala-ras-build/tools/merge_duplicate_cards.py --dry     # say what would change
  python3 ala-ras-build/tools/merge_duplicate_cards.py           # rewrite the card canonicals
Exit code 0 always: a pair this tool cannot classify is printed, not guessed at.
"""
import importlib.util
import os
import re
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SITE_DIR = os.path.join(ROOT, "ala-ras-kol-daqiqa")
SITE = "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/"


def _not_duplicates():
    """The pairs gen.py has already ruled different events (_DP_NOT_DUPLICATES). Never merge one of
    those: the verdict is a human decision, and merging it would hide two real stories under one URL."""
    import ast
    src = open(os.path.join(ROOT, "ala-ras-build", "gen.py"), encoding="utf-8").read()
    out = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Assign) and any(
                getattr(t, "id", "") == "_DP_NOT_DUPLICATES" for t in node.targets):
            for item in node.value.elts:
                try:
                    pair = ast.literal_eval(item.elts[0])
                except Exception:
                    continue
                out.add(tuple(sorted(str(x) for x in pair)))
    return out


def _pairs():
    spec = importlib.util.spec_from_file_location("duplicate_pairs", os.path.join(HERE, "duplicate_pairs.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    n, pairs = mod.duplicate_pairs_live(SITE_DIR)
    return n, pairs or {}


def _path(slug):
    return os.path.join(SITE_DIR, slug, "index.html")


def _canonical(path):
    try:
        html = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return None
    m = re.search(r'<link[^>]*\brel=["\']canonical["\'][^>]*>', html, re.I)
    if not m:
        return None
    mm = re.search(r'href=["\']([^"\']+)["\']', m.group(0))
    if not mm:
        return None
    return urllib.parse.unquote(mm.group(1)).rstrip("/")


def _is_card(slug):
    """A trends card: the row lives under trends/ or its folder is trend-<slug>."""
    return slug.startswith("trends/") or os.path.basename(slug).startswith("trend-")


def _repoint(path, target_url):
    html = open(path, encoding="utf-8", errors="replace").read()
    new, n = re.subn(r'(<link[^>]*\brel=["\']canonical["\'][^>]*\bhref=["\'])([^"\']+)(["\'])',
                     lambda m: m.group(1) + target_url + m.group(3), html, count=1, flags=re.I)
    if n:
        open(path, "w", encoding="utf-8").write(new)
    return bool(n)


def main(argv):
    dry = "--dry" in argv
    total, pairs = _pairs()
    ruled = _not_duplicates()
    changed = skipped = 0
    for a, b in sorted(pairs):
        if tuple(sorted((a, b))) in ruled:
            print("skip: %s <-> %s (gen.py ruled these different events)" % (a, b))
            skipped += 1
            continue
        pa, pb = _path(a), _path(b)
        ca, cb = _is_card(a), _is_card(b)
        if ca == cb:
            print("skip: %s <-> %s (both %s)" % (a, b, "cards" if ca else "articles"))
            skipped += 1
            continue
        card, article = (a, b) if ca else (b, a)
        target = SITE + article.strip("/") + "/"
        cur = _canonical(_path(card))
        if cur == target.rstrip("/"):
            print("ok: %s already points at %s" % (card, article))
            continue
        print("%s: %s canonical %s -> %s" % ("DRY" if dry else "SET", card, cur, target))
        if not dry:
            _repoint(_path(card), target)
        changed += 1
    print("pairs live=%s · repointed=%d · skipped=%d%s" % (total, changed, skipped, " (dry run)" if dry else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
