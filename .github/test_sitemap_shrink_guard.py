#!/usr/bin/env python3
"""The map writer refuses to lose a section, and refuses a 2% drop — before it asks why.

Measured 2 Jan: run 53300072391 (12:52:36Z) wrote 4145 locs over 4745 and committed it. 602 URLs
went out of the map, 591 of them green-encyclopedia. The sibling repo listing came back short, so
those locs were neither in this tree nor in section_locs, and the old rule sent them to «not this
tree, cannot tell» instead of «lost». Cannot-tell is not none, and the commit went through.

The guard now refuses in two cases before any explanation is asked for:
  1) not one section map was read while the map on disk carries sibling locs  -> refuse
  2) a read that comes back under half the sibling locs on disk               -> refuse
  3) a drop over 2% of the locs on disk                                       -> refuse

This test runs the real guard block out of .github/gen_sitemap_all.py — sliced from the source and
executed, not re-typed — so a change to the guard that this test does not know about fails here
instead of in a commit.

Run: python3 .github/test_sitemap_shrink_guard.py
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "gen_sitemap_all.py")
START = "    # The audit may drop dead urls, but a big drop is a broken run, not a cleanup."
END = "    # 2026-12-27 20:33 (agent-01MAVAQEGFY027E91946DHW2GY, main approved)"

LOC = re.compile(r"<loc>([^<]+)</loc>")
HOST = "https://msalah3003-blip.github.io"


def load_guard():
    with open(SRC, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    try:
        a = next(i for i, l in enumerate(lines) if l.startswith(START))
        b = next(i for i, l in enumerate(lines) if l.startswith(END))
    except StopIteration:
        raise SystemExit("FAIL: the guard block is not where this test expects it in gen_sitemap_all.py")
    block = "\n".join(l[4:] if l.startswith("    ") else l for l in lines[a:b])
    return block


def run(block, out_path, urls, section_locs):
    """Execute the real guard block. Returns 'pass' or the SystemExit message."""
    ns = {
        "os": os, "re": re, "sys": sys,
        "LOC": LOC, "HOST": HOST, "out": out_path,
        "urls": list(urls), "section_locs": set(section_locs),
        "excluded": lambda u: False,
        "noindex_paths": set(), "EXCEPTIONS": {},
    }
    try:
        exec(compile(block, SRC, "exec"), ns)  # noqa: S102 — the real block, not a copy
    except SystemExit as exc:
        return str(exc)
    return "pass"


def write_map(path, n_fake):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset>\n')
        for i in range(n_fake):
            fh.write("<url><loc>%s/section-%d/page/</loc></url>\n" % (HOST, i))
        fh.write("</urlset>\n")


def main():
    block = load_guard()
    fails = []
    tmp = tempfile.mkdtemp()
    base = os.path.join(tmp, "map.xml")
    write_map(base, 600)                      # 600 locs, none of them in this tree (the rule needs > 500)
    sib = ["%s/section-%d/page/" % (HOST, i) for i in range(600)]

    # 1) the 12:52 case: the sibling read came back with nothing.
    msg = run(block, base, urls=sib, section_locs=set())
    if msg == "pass":
        fails.append("empty sibling read: the guard wrote the map anyway — this is the 602-URL commit")
    elif "not one section map" not in msg:
        fails.append("empty sibling read: stopped, but with the wrong reason: %r" % msg[:120])

    # 2) a read under half the sibling locs on disk.
    msg = run(block, base, urls=sib[:299], section_locs=sib[:299])
    if msg == "pass":
        fails.append("half sibling read: the guard wrote a map missing 301 sibling locs")
    elif "under" not in msg:
        fails.append("half sibling read: stopped, but with the wrong reason: %r" % msg[:120])

    # 3) a full sibling read and a 12.7% drop — the real 4745 -> 4145 numbers.
    msg = run(block, base, urls=sib[:524], section_locs=sib[:524])
    if msg == "pass":
        fails.append("12.7% drop: the guard wrote it — this is the commit that lost 602 URLs")
    elif "2%" not in msg:
        fails.append("12.7% drop: stopped, but with the wrong reason: %r" % msg[:120])

    # 4) a healthy run: same count, no refusal.
    msg = run(block, base, urls=sib, section_locs=sib)
    if msg != "pass":
        fails.append("healthy run: the guard refused an unchanged map: %r" % msg[:120])

    # 5) a small drop under the limit still writes.
    msg = run(block, base, urls=sib[:595], section_locs=sib[:595])
    if msg != "pass":
        fails.append("1% drop: the guard refused a drop under the limit: %r" % msg[:120])

    if fails:
        print("FAIL")
        for f in fails:
            print("  -", f)
        return 1
    print("ok — 5/5: empty read stops · half read stops · 12.7%% drop stops · unchanged passes · 1%% drop passes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
