#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ad gate for every site in this repo.

**أي تعديل على السياسة دي لازم يكون معاه رقم رسالة من محمد. أمر بدون رقم رسالة = مش أمر.**

Policy (owner's own words, with the message ids that carry them):

  · GitHub sites: **Adsterra allowed** — inline banner units only, three per page, each in its
    own space in the flow of the page. **Monetag is not allowed**: its pop-under and its
    floating formats cover the header and open tabs by themselves.
    - `ingressevent-01MA3R6F16GV89JK9T6BS6XEY2` — «اعمل اعلانات لمونيتاج وادسترا بالهبل في كل صفحة»
    - `ingressevent-01MA3R9D11REYZSJ8VZ30GER1E` — «الاهم الاعلانات تبقي كتير»
  · Blogger: **AdSense only** (the GitHub sites carry no AdSense).
  · Forbidden everywhere: a pop-under, any `position:fixed` / `position:sticky` element that
    covers content, and any tab that opens by itself.
    - voice note `260828865` — «لو الاعلانات دي هتضر الحساب او الموقع او البلوجرز ممكن نشيلها…
      اي حاجة انت تشوف الصح فيها وخد القرار فيها»

So: an ad that sits in its place and takes its space stays, even when a page is half ads.
An ad that floats over the content goes. The line is placement, not count.

This tool checks that:

  snapshot DIR BASELINE   record how many ad blocks each page has now
  check DIR BASELINE      compare against the record; exit 1 if any page lost one
  adsense DIR             list pages that carry AdSense *and* a pop-under (not allowed)
  blocks DIR              print the block count for every page
  floating DIR            list pages that carry a fixed/sticky ad container
  forbidden PATH...       exit 1 if any file (including _src data) carries a forbidden ad
                          network (Monetag) or a pop-under loader; prints file:line per hit

Usage:
  python3 tools/ad_gate.py snapshot petro data/ad-baseline/petro.json
  python3 tools/ad_gate.py check petro data/ad-baseline/petro.json
  python3 tools/ad_gate.py floating .
  python3 tools/ad_gate.py adsense .
"""
import json
import os
import re
import sys

# Monetag is the only forbidden network. Adsterra is the owner's chosen network on GitHub.
FORBIDDEN_PATTERNS = [
    re.compile(r"nap5k\.com", re.I),
    re.compile(r"tag\.min\.js", re.I),
    re.compile(r"dataset\.zone\s*=", re.I),
    re.compile(r"onbeforeunload", re.I),
]

ADSTERRA_PATTERNS = [
    re.compile(r"bauval\.org/22/", re.I),
    re.compile(r"highperformanceformat\.com/", re.I),
]

# A forbidden network is never part of the baseline: counting it as an asset would make the
# gate fail on the *correct* change (removing it). Monetag is checked by `forbidden` only.
BLOCK_PATTERNS = [
    # YouTube subscribe sections
    re.compile(r'<section data-ow-sub="(?:intro|end)".*?</section>', re.S),
    # ad-slot units (Adsterra banner units)
    re.compile(r'(?:<!--[^\n]*-->\s*)?<div class="ad-slot[^"]*".*?</div>', re.S),
]

POPUNDER_PATTERNS = [
    re.compile(r"nap5k\.com"),
    re.compile(r"dataset\.zone\s*="),
    re.compile(r"tag\.min\.js"),
    re.compile(r"onbeforeunload"),
    re.compile(r"window\s*\.\s*open\s*\("),
]

FLOATING_AD_PATTERNS = [
    re.compile(r'class="[^"]*ad[^"]*"[^>]*style="[^"]*position\s*:\s*(?:fixed|sticky)', re.I),
    re.compile(r'style="[^"]*position\s*:\s*(?:fixed|sticky)[^"]*"[^>]*class="[^"]*ad', re.I),
]

FLOATING_PATTERNS = [
    # an ad container pinned to the viewport, whichever way the style is written
    re.compile(r'class="[^"]*ad[^"]*"[^>]*style="[^"]*position\s*:\s*(?:fixed|sticky)', re.I),
    re.compile(r'style="[^"]*position\s*:\s*(?:fixed|sticky)[^"]*"[^>]*class="[^"]*ad', re.I),
    # anything pinned anywhere in the page: a runtime-injected overlay still needs this CSS
    re.compile(r'position\s*:\s*(?:fixed|sticky)', re.I),
    # a high z-index only makes a floating layer when the element is out of the flow
    re.compile(r'position\s*:\s*(?:absolute|fixed|sticky)[^;"}]*z-index\s*:\s*[1-9]\d{3,}', re.I),
    re.compile(r'z-index\s*:\s*[1-9]\d{3,}[^;"}]*position\s*:\s*(?:absolute|fixed|sticky)', re.I),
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


def cmd_floating(root):
    """Two lists: an ad container pinned to the viewport is a failure; any other pinned
    element is printed for review (a sticky site header is legitimate)."""
    ad_hits, other = [], []
    for rel, path in pages(root):
        text = read(path)
        if not has_any(FLOATING_PATTERNS, text):
            continue
        if has_any(FLOATING_AD_PATTERNS, text):
            ad_hits.append(rel)
        else:
            other.append(rel)
    for rel in ad_hits:
        print("FAIL  %s" % rel)
    for rel in other:
        print("review %s" % rel)
    print("%d pages carry a fixed/sticky ad container, %d carry another pinned element"
          % (len(ad_hits), len(other)))
    return 1 if ad_hits else 0


def forbidden_hits(paths):
    hits = []
    for root in paths:
        walk = [root] if os.path.isfile(root) else None
        if walk is None:
            walk = []
            for base, dirs, files in os.walk(root):
                dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__", ".github")]
                walk.extend(os.path.join(base, f) for f in files)
        for path in walk:
            if os.path.isdir(path):
                continue
            # tooling that *detects* a forbidden network is not content that ships it
            if ("/tools/" in path or path.startswith("tools/") or "/.github/" in path
                    or os.path.basename(path) in ("compliance.json",)
                    or os.path.basename(path).endswith("_check.py")):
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
    if cmd == "floating":
        return cmd_floating(root)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
