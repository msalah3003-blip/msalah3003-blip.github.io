#!/usr/bin/env python3
"""يحدّث بصمة وحجم كل ملف في package.json، وبصمة الملفات على صفحة الحزمة (index.html).
بيتشغّل بعد البناء علشان اللي منشور واللي مكتوب عنه يبقوا نفس الحاجة."""
import json, hashlib, os, re, sys
d = sys.argv[1] if len(sys.argv) > 1 else '.'
pj = os.path.join(d, 'package.json')
if os.path.exists(pj):
    j = json.load(open(pj, encoding='utf-8')); ch = 0
    for f in j.get('files', []):
        p = os.path.join(d, f['path'])
        if not os.path.exists(p):
            print('  MISSING (skipped):', f['path']); continue
        b = open(p, 'rb').read(); h = hashlib.sha256(b).hexdigest()
        if f.get('bytes') != len(b) or f.get('sha256') != h:
            f['bytes'] = len(b); f['sha256'] = h; ch += 1
    open(pj, 'w', encoding='utf-8').write(json.dumps(j, ensure_ascii=False, indent=1) + '\n')
    print('package.json: %d entries updated' % ch)
ix = os.path.join(d, 'index.html')
if os.path.exists(ix):
    t = open(ix, encoding='utf-8').read()
    out = []
    n = 0
    for ln in t.split('\n'):
        if 'href="' in ln and '\u0643.\u0628 \u00b7 <bdi dir="ltr">' in ln:
            rel = ln.split('href="', 1)[1].split('"', 1)[0]
            p = os.path.join(d, rel)
            if os.path.exists(p):
                b = open(p, 'rb').read()
                h = hashlib.sha256(b).hexdigest()[:12]
                kb = round(len(b) / 1024)
                head, rest = ln.split('<bdi dir="ltr">', 1)
                old_hash = rest.split('</bdi>', 1)[0]
                if old_hash != h:
                    ln = head + '<bdi dir="ltr">' + rest.replace(old_hash, h, 1)
                    # fix the size that precedes it
                    i = ln.rfind('\u00b7 ', 0, ln.index('<bdi dir="ltr">'))
                    j = ln.rfind(' ', 0, i)
                    ln = ln[:j + 1] + str(kb) + ln[i - 1:]
                    n += 1
        out.append(ln)
    if n:
        open(ix, 'w', encoding='utf-8').write('\n'.join(out))
    print('index.html: %d file notes updated' % n)
