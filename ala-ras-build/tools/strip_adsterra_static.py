#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يشيل بلوكات أدسترا من صفحات ثابتة متكومتة (مش بيولّدها gen.py).

الأمر المباشر من main 2026-12-26: أدسترا تتشال من كل صفحات ala-ras. معظمها اتصفّى
من المصدر (tools/pages_src + gen.py)، وفاضل ملفات ثابتة زي 404.html وen/index.html
مش من مخرجات البناء. الأداة دي بتشيل من الملفات المذكورة: `atOptions`، `bauval`،
وأي `<div class="ad-slot">` فاضي، وبتسيب مونيتاج (nap5k) زي ما هو.

الاستخدام: python3 tools/strip_adsterra_static.py ../ala-ras-kol-daqiqa/404.html ../ala-ras-kol-daqiqa/en/index.html
"""
import re
import sys

PATTERNS = [
    re.compile(r'<div class="ad-slot[^"]*"[^>]*>.*?</div>', re.S),
    re.compile(r'<script[^>]*>\s*atOptions\s*=\s*\{.*?\}\s*;?\s*</script>', re.S),
    re.compile(r'<script[^>]*src="https://bauval\.org/[^"]*"[^>]*>\s*</script>', re.S),
]


def strip(path):
    with open(path, encoding='utf-8') as fh:
        before = fh.read()
    after = before
    for pat in PATTERNS:
        after = pat.sub('', after)
    changed = after != before
    if changed:
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(after)
    left = after.count('atOptions') + after.count('bauval')
    print("%s: %s | removed %d bytes | atOptions+bauval left=%d | nap5k=%d"
          % (path, "stripped" if changed else "unchanged", len(before) - len(after), left, after.count('nap5k')))
    return left


def main(argv):
    paths = argv[1:]
    if not paths:
        print("strip_adsterra_static: no paths given — nothing done (an empty run is not a pass)")
        return 1
    bad = 0
    for p in paths:
        bad += strip(p)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
