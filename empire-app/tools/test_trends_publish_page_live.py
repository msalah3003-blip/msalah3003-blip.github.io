#!/usr/bin/env python3
"""A duplicate block must be measured against a page that answers, on both surfaces the builder writes.

Measured 30 Dec 2026 by the competitor agent (#1312) over 128 feed snapshots and 767 distinct rows:
35 rows were held as duplicates (22 by a published-page match, 13 by a TAKEN verdict), and 11 of the 35
repeated a page that exists.

1. The duplicate check reads ala-ras-build/editorial/*.json - a record, not a page. Twelve of the 22
   hard blocks point at a record whose page answers on neither surface: the site's 477 published titles
   do not contain the title, sitemap.xml (483 links) does not contain the slug, and the Blogger feed (71
   posts) does not either. Nine of them read "titles overlap 1.00" against a record carrying the row's
   own title and its own published_at - a row matched against itself.
2. The liveness check asked only /trends/<slug>/. The builder writes editorial pages at /<slug>/ too, so
   harry-potter-hbo-46-8m-premiere-record answered 200 at its root address while the check called it
   missing - the same false that made the block above look wrong in both directions.

A TAKEN verdict is deliberately left alone here: 10 of the 13 sat under 0.35, but a pure floor would
open one row that does repeat a published page, so the fix belongs in how a TAKEN row is measured, not
in a threshold. test_trends_publish_dupcheck.py line 142 records that decision and this patch keeps it.

Run: python3 empire-app/tools/test_trends_publish_page_live.py
"""
import ast
import os
import sys
import types
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PUBLISHER = os.path.join(HERE, "trends-publish.py")
WANTED = ("page_live", "dup_blocking", "dup_note", "dup_overlap")
CONSTANTS = ("DUP_BLOCK_OVERLAP", "DUP_WINDOW_DAYS", "DUP_NOTE_OVERLAP")


def load(path=PUBLISHER):
    """Read the liveness and duplicate-decision functions out of the publisher itself."""
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src)
    parts = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in WANTED:
            parts.append(ast.get_source_segment(src, node))
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id in CONSTANTS:
                    parts.append(ast.get_source_segment(src, node))
    body = "\n\n".join(parts)
    for name in WANTED:
        if ("def %s(" % name) not in body:
            raise SystemExit("publisher no longer defines %s()" % name)
    for name in CONSTANTS:
        if name not in body:
            raise SystemExit("publisher no longer defines %s" % name)
    ns = {"os": os, "re": __import__("re"), "json": __import__("json"),
          "urllib": types.SimpleNamespace(parse=urllib.parse, request=urllib.request)}
    exec(compile(body, path, "exec"), ns)
    return ns


NS = load()
page_live = NS["page_live"]
dup_blocking = NS["dup_blocking"]
dup_note = NS["dup_note"]

FAILS = []


def check(name, got, want):
    ok = got == want
    print("%-64s %s" % (name, "ok" if ok else "FAIL got %r want %r" % (got, want)))
    if not ok:
        FAILS.append(name)


def answers(*live_fragments):
    """A fetch that answers 200 only for urls containing one of these fragments."""
    asked = []

    def fetch(url):
        asked.append(url)
        return any(f in url for f in live_fragments)
    fetch.asked = asked
    return fetch


# --- the liveness check asks both surfaces the builder writes ------------------------------------
f = answers("/ala-ras-kol-daqiqa/harry-potter-hbo-46-8m-premiere-record/")
check("editorial page at root counts as live",
      page_live("harry-potter-hbo-46-8m-premiere-record", fetch=f), True)
check("both surfaces were asked", len(f.asked), 2)
check("trend address asked first",
      f.asked[0].endswith("/trends/harry-potter-hbo-46-8m-premiere-record/"), True)
check("root address asked second",
      f.asked[1].endswith("/ala-ras-kol-daqiqa/harry-potter-hbo-46-8m-premiere-record/"), True)

f = answers("/trends/some-trend-slug/")
check("trend page still counts as live", page_live("some-trend-slug", fetch=f), True)
check("trend answer needs no second ask", len(f.asked), 1)

f = answers()
check("a slug on neither surface is not live", page_live("0-7", fetch=f), False)
check("both surfaces asked before saying no", len(f.asked), 2)

f = answers("/")
check("empty slug is never live", page_live("", fetch=f), False)
check("empty slug asks nothing", len(f.asked), 0)

# --- the duplicate decision is untouched where a recorded decision holds it ----------------------
check("a TAKEN row still blocks whatever its overlap",
      dup_blocking({"dupcheck": {"verdict": "TAKEN", "title_overlap": 0.02}}), True)
check("duplicate_of_published always blocks",
      dup_blocking({"duplicate_of_published": {"slug": "x", "overlap": 0.4}}), True)
check("CHECK never blocks",
      dup_blocking({"dupcheck": {"verdict": "CHECK", "title_overlap": 0.9}}), False)
check("a real repeat reads as a duplicate",
      dup_note({"duplicate_of_published": {"overlap": 1.0, "title": "x", "published_at": "y"}})
      .startswith("duplicate of a published page"), True)

print()
if FAILS:
    print("FAILED: %d" % len(FAILS))
    sys.exit(1)
print("all checks passed")
