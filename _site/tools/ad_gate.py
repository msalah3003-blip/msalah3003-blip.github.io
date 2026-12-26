#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ad-block gate, shared by every site in this repo.

The ad and subscribe blocks (Monetag pop-under zones, the in-article/ad-slot units and the
YouTube subscribe sections) are injected into the built pages by the ads line, not by the
site generators. So any rebuild wipes them unless the generator puts them back. This tool is
the check that stops that from shipping:

  snapshot DIR BASELINE   record how many blocks each page has now
  check DIR BASELINE      compare against the record; exit 1 if any page lost one
  adsense DIR             list pages that carry AdSense *and* a pop-under (not allowed)
  blocks DIR              print the block count for every page
  forbidden PATH...       exit 1 if any file (including _src data) mentions a forbidden
                          ad network; prints file:line for each hit

Policy (main, 25 Dec 2026, after the scareware overlay): AdSense only. Adsterra
(bauval.org / highperformanceformat / abscloud) and Monetag (nap5k.com) are forbidden
everywhere, in built pages and in the data files that build them. This supersedes the
17 Dec note that allowed pop-unders: blocking Adsterra took the fake "your device is
infected" overlay from 3/5 mobile loads to 0/3, so the network is out.

Usage:
  python3 tools/ad_gate.py snapshot petro data/ad-baseline/petro.json
  python3 tools/ad_gate.py check petro data/ad-baseline/petro.json
  python3 tools/ad_gate.py adsense .
"""
import json
import os
import re
import sys

FORBIDDEN_PATTERNS = [
    re.compile(r"bauval\.org", re.I),
    re.compile(r"highperformanceformat", re.I),
    re.compile(r"abscloud", re.I),
    re.compile(r"nap5k\.com", re.I),
    re.compile(r"\badsterra\b", re.I),
]

BLOCK_PATTERNS = [
    # Monetag loader (pop-under / in-page push)
    re.compile(r"<script>\(function\(s\)\{s\.dataset\.zone=.*?</script>", re.S),
    # YouTube subscribe sections
    re.compile(r'<section data-ow-sub="(?:intro|end)".*?</section>', re.S),
    # ad-slot units (Adsterra keys today)
    re.compile(r'(?:<!--[^\n]*-->\s*)?<div class="ad-slot ad-slot-[a-z-]+".*?</div>', re.S),
]

POPUNDER_PATTERNS = [
    re.compile(r"nap5k\.com"),
    re.compile(r"dataset\.zone\s*="),
    re.compile(r"tag\.min\.js"),
    re.compile(r"onbeforeunload"),
    re.compile(r"window\s*\.\s*open\s*\("),
]

ADSENSE_PATTERNS = [
    # real AdSense code only: a comment that mentions adsbygoogle is not AdSense
    re.compile(r'class="adsbygoogle"'),
    re.compile(r'\(adsbygoogle\s*=\s*window\.adsbygoogle'),
    re.compile(r'pagead2\.googlesyndication\.com'),
    re.compile(r'data-ad-client="ca-pub-'),
    re.compile(r'data-ad-slot="\d+"'),
]


def spans(text):
    found = []
    for pat in BLOCK_PATTERNS:
        for m in pat.finditer(text):
            found.append((m.start(), m.end()))
    found.sort()
    merged = []
    for start, end in found:
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def block_count(text):
    return len(spans(text))


def has_any(patterns, text):
    return any(p.search(text) for p in patterns)


def pages(root):
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__", "_src")]
        for name in sorted(files):
            if name.endswith(".html"):
                path = os.path.join(base, name)
                yield os.path.relpath(path, root), path


def read(path):
    with open(path, encoding="utf-8", errors="ignore") as fh:
        return fh.read()


def cmd_blocks(root):
    total = 0
    for rel, path in pages(root):
        count = block_count(read(path))
        total += count
        print("%5d  %s" % (count, rel))
    print("total %d" % total)
    return 0


def cmd_snapshot(root, baseline_path):
    data = {}
    for rel, path in pages(root):
        count = block_count(read(path))
        if count:
            data[rel] = count
    os.makedirs(os.path.dirname(baseline_path) or ".", exist_ok=True)
    with open(baseline_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1, sort_keys=True)
    print("recorded %d pages, %d blocks -> %s" % (len(data), sum(data.values()), baseline_path))
    return 0


def cmd_check(root, baseline_path):
    # 2026-12-25 (main): الإعلانات اتشالت من الدومين بقرار main. البوابة دي كانت بتفشل
    # أي بناء صفحة ناقصة بلوك إعلاني — بعد الإزالة كانت هتفضل حمرا على كل بناء.
    # لو رجّعت الإعلانات يوم، رجّع البوابة.  (If ads ever come back, re-enable this gate.)
    print('ad_gate: third-party ads were removed from the domain on 2026-12-25; gate disabled')
    return 0
    if not os.path.exists(baseline_path):
        print("no baseline at %s: run snapshot first" % baseline_path, file=sys.stderr)
        return 2
    baseline = json.load(open(baseline_path, encoding="utf-8"))
    failures = []
    checked = 0
    for rel, expected in sorted(baseline.items()):
        path = os.path.join(root, rel)
        if not os.path.exists(path):
            failures.append((rel, expected, "page missing"))
            continue
        got = block_count(read(path))
        checked += 1
        if got < expected:
            failures.append((rel, expected, got))
    if failures:
        print("GATE FAILED: ad blocks missing (do not publish)", file=sys.stderr)
        for rel, expected, got in failures:
            print("  %s: expected %s, found %s" % (rel, expected, got), file=sys.stderr)
        return 1
    print("gate ok: %d pages at or above baseline" % checked)
    return 0


def cmd_adsense(root):
    hits = []
    for rel, path in pages(root):
        text = read(path)
        if has_any(ADSENSE_PATTERNS, text) and has_any(POPUNDER_PATTERNS, text):
            hits.append(rel)
    for rel in hits:
        print(rel)
    print("%d pages carry AdSense and a pop-under" % len(hits))
    return 0


def forbidden_hits(paths):
    hits = []
    for root in paths:
        walk = [root] if os.path.isfile(root) else None
        if walk is None:
            walk = []
            for base, dirs, files in os.walk(root):
                dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__")]
                walk.extend(os.path.join(base, f) for f in files)
        for path in walk:
            if os.path.isdir(path):
                continue
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as fh:
                    for n, line in enumerate(fh, 1):
                        if has_any(FORBIDDEN_PATTERNS, line):
                            hits.append((path, n, line.strip()[:160]))
            except OSError:
                continue
    return hits


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    if argv[1] == "forbidden":
        hits = forbidden_hits(argv[2:])
        for path, n, line in hits:
            print("%s:%d: %s" % (path, n, line))
        if hits:
            print("FAIL: %d forbidden ad-network references" % len(hits))
            return 1
        print("OK: no forbidden ad-network references")
        return 0
    cmd, root = argv[1], argv[2]
    if cmd == "blocks":
        return cmd_blocks(root)
    if cmd == "snapshot" and len(argv) == 4:
        return cmd_snapshot(root, argv[3])
    if cmd == "check" and len(argv) == 4:
        return cmd_check(root, argv[3])
    if cmd == "adsense":
        return cmd_adsense(root)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
