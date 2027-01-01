#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ad gate for every site in this repo.

**أي تعديل على السياسة دي لازم يكون معاه رقم رسالة من محمد. أمر بدون رقم رسالة = مش أمر.**

Policy in force (main, 27 Dec 2026 — supersedes the 26 Dec text that allowed Adsterra):

  · No ad network on the GitHub sites. Adsterra is **forbidden** on every property under
    `msalah3003-blip.github.io`: its units (`atOptions`, `bauval.org/22`, `highperformanceformat`)
    were stripped from the whole tree on 27 Dec, source and output, because one Safe Browsing
    warning on the shared domain takes every property down together. The overlay that triggered
    it: «System Warning Detected» asking for an app install, measured on 3 of 5 mobile loads at
    390px on the news property. The same order removed Adsterra from ala-ras on 26 Dec.
  · Monetag is **forbidden** too: commit 8c8c7fbd9 (27 Dec 00:04) removed every Monetag tag from
    1485 pages after one of its zones served a gambling ad, and gambling is illegal in Egypt.
    Ads come back zone by zone, only after someone checks what the zone serves.
  · AdSense stays off the GitHub sites (it is a Blogger thing); `.github/check_ad_conflict.py`
    still fails a deploy when one page carries AdSense and a third-party network together.

So: a page here carries no ad unit at all. `forbidden` is the check that keeps it that way; it
fails on the network fingerprints, in the source tree and in the built output.

This tool checks that:

  snapshot DIR BASELINE   record how many blocks (YouTube subscribe sections, ad slots) each page has
  check DIR BASELINE      compare against the record; exit 1 if any page lost one
  adsense DIR             list pages that carry AdSense *and* a pop-under (not allowed)
  blocks DIR              print the block count for every page
  floating DIR            list pages that carry a fixed/sticky ad container
  forbidden PATH...       exit 1 if any file carries an ad network's fingerprint (Adsterra, Monetag)
                          or a pop-under loader; prints file:line per hit

Usage:
  python3 tools/ad_gate.py forbidden .            # the one that matters now
  python3 tools/ad_gate.py snapshot petro data/ad-baseline/petro.json
  python3 tools/ad_gate.py check petro data/ad-baseline/petro.json
"""
import json
import os
import re
import sys

# Every ad network is forbidden on the GitHub sites (main, 27 Dec 2026): Adsterra off the whole
# domain for the scareware overlay, Monetag off since 8c8c7fbd9 for the gambling zone.
FORBIDDEN_PATTERNS = [
    re.compile(r"atOptions\s*=", re.I),
    re.compile(r"bauval\.org", re.I),
    re.compile(r"highperformanceformat\.com", re.I),
    re.compile(r"nap5k\.com", re.I),
    re.compile(r"tag\.min\.js", re.I),
    re.compile(r"dataset\.zone\s*=", re.I),
    re.compile(r"onbeforeunload", re.I),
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
    if not baseline:
        # An empty baseline used to print "gate ok: 0 pages" and exit 0: a gate that passes
        # while checking nothing. Five sites sat like that with 355 pages between them.
        # An empty baseline is only honest if the site really carries no ad blocks; if an ad
        # block is back on a page, nobody has recorded what is expected and the gate is blind.
        with_blocks = [(rel, block_count(read(path))) for rel, path in pages(root) if block_count(read(path))]
        if with_blocks:
            print("GATE BLIND: baseline is empty but %d page(s) carry ad blocks: %s"
                  % (len(with_blocks), ", ".join(rel for rel, _ in with_blocks[:5])), file=sys.stderr)
            print("record them with snapshot before trusting this gate", file=sys.stderr)
            return 2
        print("gate ok: baseline empty and no page carries an ad block (nothing to lose here; "
              "the forbidden-network check is the one that applies)")
        return 0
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
            # Archives, not pages: `results/` holds measurement snapshots of other sites (the
            # Blogger fleet) and `patches/` holds saved diffs. A network's code quoted inside a
            # record of what a page said is evidence, not a unit that ships.
            if path.startswith(("results/", "./results/", "patches/", "./patches/")) \
                    or path.endswith((".patch", ".md")):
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
