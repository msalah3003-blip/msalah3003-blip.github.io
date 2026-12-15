#!/usr/bin/env python3
"""Put the search-engines reading inside the app, where the phone can show it.

The app carries its data. A screen that reads a file the app cannot fetch is a screen that shows
nothing, so the JSON that search_engines.py writes is embedded in the BUNDLED object in index.html.
This script is the only thing that writes that entry: it replaces the previous one, then refuses to
save unless the whole BUNDLED object still parses as JSON and carries the fresh generated_at.

Usage: bundle_search_engines.py [--data empire-app/data/search-engines.json]
                               [--index android/app/src/main/assets/index.html]
"""
import argparse, io, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KEY = 'search-engines'
START = 'const BUNDLED={'


def span_of_entry(s, key):
    """Byte span of the "key":{...} entry inside the BUNDLED object, or None."""
    i = s.find('"%s":' % key)
    if i < 0:
        return None
    j = i + len(key) + 3
    if j >= len(s) or s[j] != '{':
        sys.exit('refusing: %r is not followed by an object' % key)
    depth, k = 0, j
    in_str, esc = False, False
    while k < len(s):
        c = s[k]
        if in_str:
            if esc:
                esc = False
            elif c == '\\':
                esc = True
            elif c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c == '{':
                depth += 1
            elif c == '}':
                depth -= 1
                if depth == 0:
                    return i, k + 1
        k += 1
    sys.exit('refusing: unbalanced braces after %r' % key)


def bundled_text(s):
    i = s.find(START)
    if i < 0:
        sys.exit('refusing: %s not found' % START)
    j = s.find('\n', i)
    line = s[i + len('const BUNDLED='):j].rstrip().rstrip(';')
    return line


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default=str(ROOT / 'empire-app/data/search-engines.json'))
    ap.add_argument('--index', default=str(ROOT / 'android/app/src/main/assets/index.html'))
    a = ap.parse_args()

    d = json.loads(Path(a.data).read_text(encoding='utf-8'))
    if not d.get('generated_at') or not d.get('sites'):
        sys.exit('refusing: the reading has no generated_at or no sites')
    payload = json.dumps(d, ensure_ascii=False, separators=(',', ':'))

    p = Path(a.index)
    s = io.open(p, encoding='utf-8').read()
    before = len(s)
    entry = '"%s":%s' % (KEY, payload)

    sp = span_of_entry(s, KEY)
    if sp:
        old = s[sp[0]:sp[1]]
        s = s[:sp[0]] + entry + s[sp[1]:]
        note = 'replaced %d chars' % len(old)
    else:
        i = s.find(START)
        if i < 0:
            sys.exit('refusing: %s not found' % START)
        at = i + len(START)
        s = s[:at] + entry + ',' + s[at:]
        note = 'inserted %d chars' % len(entry)

    line = bundled_text(s)
    try:
        obj = json.loads(line)
    except Exception as e:
        sys.exit('refusing: BUNDLED no longer parses as JSON (%s)' % e)
    if KEY not in obj:
        sys.exit('refusing: key missing after the edit')
    if obj[KEY].get('generated_at') != d['generated_at']:
        sys.exit('refusing: bundled generated_at does not match the reading')
    if len(obj[KEY].get('sites') or []) != len(d['sites']):
        sys.exit('refusing: bundled site count does not match the reading')

    io.open(p, 'w', encoding='utf-8').write(s)
    print('bundled %s: %s · %d sites · %d -> %d chars · keys: %s'
          % (KEY, d['generated_at'], len(d['sites']), before, len(s), ','.join(sorted(obj))))


if __name__ == '__main__':
    main()
