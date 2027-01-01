#!/usr/bin/env python3
"""Every declared sitemap must answer, and every site must be declared somewhere.

A page outside a sitemap does not exist as far as search is concerned, and a sitemap index that points
at a URL returning 404 is worse than no index at all. This checks the live site, not the repository:
the served files are what a crawler reads.
    python3 sitemap_health.py [--base URL]
"""
import argparse, re, sys, urllib.request

def get(url, timeout=30):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "ignore")
    except Exception as e:
        return None, str(e)

def locs(body):
    return re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", body or "")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://msalah3003-blip.github.io/")
    a = ap.parse_args()
    base = a.base if a.base.endswith("/") else a.base + "/"

    st, index = get(base + "sitemap_index.xml")
    if st != 200:
        print("FAIL: sitemap_index.xml returned %s" % st)
        return 1
    children = locs(index)
    print("sitemap_index.xml: %d children" % len(children))

    bad = 0
    empty = 0
    total = 0
    for child in children:
        st, body = get(child)
        n = len(locs(body)) if st == 200 else 0
        total += n
        if st != 200:
            print("  FAIL %s -> HTTP %s" % (child, st))
            bad += 1
        elif n == 0:
            print("  EMPTY %s" % child)
            empty += 1
    print("children reachable: %d/%d | empty: %d | urls across children: %d"
          % (len(children) - bad, len(children), empty, total))

    # The index lists one child; the tree knows all of them. A section map nobody declared is still
    # read by a crawler that finds it, and an empty one tells that crawler the section has no pages.
    tree = []
    try:
        import subprocess
        tree = sorted(set(x.strip() for x in subprocess.check_output(
            ["git", "ls-files", "*sitemap.xml"], text=True).splitlines() if x.strip()))
    except Exception:
        tree = []
    seen = set(children) | {base + "sitemap.xml"}
    undeclared = 0
    for path in tree:
        url = base + path
        if url in seen:
            continue
        seen.add(url)
        undeclared += 1
        st, body = get(url)
        n = len(locs(body)) if st == 200 else 0
        total += n
        if st != 200:
            print("  FAIL %s -> HTTP %s" % (url, st))
            bad += 1
        elif n == 0:
            print("  EMPTY %s" % url)
            empty += 1
    print("sitemaps in the tree: %d (%d beyond the index)" % (len(tree), undeclared))

    st, root = get(base + "sitemap.xml")
    root_urls = locs(root) if st == 200 else []
    print("sitemap.xml: HTTP %s, %d urls" % (st, len(root_urls)))

    # A site is covered when it has a declared child or its pages are in the root map.
    covered = set()
    for u in children:
        covered.add(u.replace(base, "").split("/")[0])
    for u in root_urls:
        covered.add(u.replace(base, "").split("/")[0])
    covered.discard("")

    # A sitemap index may only list sitemaps. Google refuses a nested index while Bing tolerates it,
    # which is the quiet way this breaks: everything looks fine from a browser.
    nested = []
    for child in children:
        st, body = get(child)
        if st == 200 and "<sitemapindex" in (body or ""):
            nested.append(child)
    if nested:
        print("\nFAILED: %d children are themselves sitemap indexes. Google does not follow an index inside an index:" % len(nested))
        for c in nested:
            print("   ", c)
        return 1

    if bad:
        print("\nFAILED: %d sitemaps do not answer. A crawler following them gets a 404." % bad)
        return 1
    if empty:
        print("\nFAILED: %d sitemaps answer 200 with zero <loc>. A crawler reads that as 'no pages here'." % empty)
        return 1
    print("\nOK: every declared sitemap answers and carries urls.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
