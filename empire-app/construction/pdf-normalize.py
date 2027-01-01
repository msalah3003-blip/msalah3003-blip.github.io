#!/usr/bin/env python3
"""يخلي ناتج الطباعة ثابت بالبايت: كروم بيكتب تاريخ الطباعة جوه الـPDF،
فنفس اللوحة بتطلع ببصمة مختلفة كل مرة. السكربت ده بيثبّت التاريخين على قيمة واحدة
بنفس الطول، فالملف الناتج بيطلع بايت-بايت زي اللي منشور."""
import re, sys
FIX = b"D:20261216000000+00'00'"
pats = [rb'/CreationDate\s*\([^)]*\)', rb'/ModDate\s*\([^)]*\)']
def fix_id(b):
    """pdfunite بيكتب /ID عشوائي كل مرة. بنستبدل كل اللي بين [/ID ... ] بحروف A
    بنفس الطول بالظبط — فالملف بيفضل بنفس الحجم وخريطة الـxref ما تتأثرش."""
    out = bytearray(b); i = 0
    while True:
        i = out.find(b'/ID', i)
        if i < 0:
            return bytes(out)
        j = out.find(b'[', i)
        k = out.find(b']', j + 1) if j >= 0 else -1
        if j < 0 or k < 0:
            return bytes(out)
        for t in range(j + 1, k):
            out[t] = 0x41
        i = k + 1

for p in sys.argv[1:]:
    b = open(p, 'rb').read(); orig = b
    for pat in pats:
        b = re.sub(pat, lambda m: m.group(0).split(b'(')[0] + b'(' + FIX + b')', b)
    b = fix_id(b)
    if b != orig:
        open(p, 'wb').write(b)
    print('normalized', p, len(b))
