#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tree_diff.py - measure the gap between this repository and the tree an APK is built from.

The app is built from a build tree (a copy of `android/` with `local.properties`, the SDK path and
the signing keystore wired in). This repository is a mirror of that tree, not the thing gradle runs
against. Until 13 December nothing measured the gap, so "the repo is the source" was a claim and the
first person to try a rebuild found out the hard way.

  python3 tools/tree_diff.py --tree /path/to/build-tree      # human readable
  python3 tools/tree_diff.py --tree /path/to/build-tree --json

Exit 0 = the two copies are identical, 1 = they differ (the difference is printed, never hidden),
2 = the tree could not be read.
"""
import argparse, hashlib, io, json, os, re, sys

REPO_ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           'app', 'src', 'main', 'assets', 'index.html')


def inventory(text):
    return set(re.findall(r"(?:function|const|let|var)\s+([A-Za-z_$][\w$]{2,})", text))


def read(path):
    with io.open(path, encoding='utf-8') as f:
        return f.read()


STAMP = re.compile(r"const BUILD_STAMP='[^']*';")


def stamp_of(text):
    m = STAMP.search(text)
    return m.group(0) if m else ''


def compare(repo_path, tree_path):
    repo = read(repo_path)
    tree = read(tree_path)
    # The build stamp is written from --version/--code at build time, so it is expected to differ
    # between a tree that has been built and the repo that has not. Compare content without it and
    # report the two stamps separately, so a real difference is never hidden behind that noise.
    rs, ts = stamp_of(repo), stamp_of(tree)
    repo_cmp = STAMP.sub("const BUILD_STAMP='';", repo)
    tree_cmp = STAMP.sub("const BUILD_STAMP='';", tree)
    ri, ti = inventory(repo_cmp), inventory(tree_cmp)
    out = {
        'repo_path': repo_path,
        'tree_path': tree_path,
        'repo_bytes': len(repo.encode('utf-8')),
        'tree_bytes': len(tree.encode('utf-8')),
        'repo_sha256': hashlib.sha256(repo_cmp.encode('utf-8')).hexdigest(),
        'tree_sha256': hashlib.sha256(tree_cmp.encode('utf-8')).hexdigest(),
        'repo_stamp': rs,
        'tree_stamp': ts,
        'identical': repo_cmp == tree_cmp,
        'only_in_tree': sorted(ti - ri),
        'only_in_repo': sorted(ri - ti),
    }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tree', required=True, help='path to the build tree (the directory holding app/)')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()

    tree_assets = os.path.join(a.tree, 'app', 'src', 'main', 'assets', 'index.html')
    if not os.path.exists(tree_assets):
        print('tree_diff: no assets/index.html under %s - that is not a build tree' % a.tree,
              file=sys.stderr)
        return 2
    if not os.path.exists(REPO_ASSETS):
        print('tree_diff: repo copy missing at %s' % REPO_ASSETS, file=sys.stderr)
        return 2

    d = compare(REPO_ASSETS, tree_assets)
    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=1))
    else:
        print('repo  %8d bytes  sha %s' % (d['repo_bytes'], d['repo_sha256'][:16]))
        print('tree  %8d bytes  sha %s' % (d['tree_bytes'], d['tree_sha256'][:16]))
        print('verdict: %s (build stamp compared separately)' % ('identical' if d['identical'] else 'DIFFERENT'))
        if d['repo_stamp'] != d['tree_stamp']:
            print('  stamp: repo %s | tree %s  (rewritten by build_apk.sh, not a difference)'
                  % (d['repo_stamp'] or '-', d['tree_stamp'] or '-'))
        if d['only_in_tree']:
            print('  identifiers only in the tree (a build from the repo would not have them): %s'
                  % ', '.join(d['only_in_tree']))
        if d['only_in_repo']:
            print('  identifiers only in the repo (the tree is behind the repo): %s'
                  % ', '.join(d['only_in_repo']))
    return 0 if d['identical'] else 1


if __name__ == '__main__':
    sys.exit(main())
