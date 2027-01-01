"""Weight and CLS: two font faces out, metric overrides on the fallback, a lighter 800w hero."""
import glob
import io
import os
import re

CSS = ['ala-ras-build/style.css', 'ala-ras-kol-daqiqa/style.css', 'ala-ras-build/src/design/style.css']
FALLBACK_OLD = '@font-face{font-family:"Naskh Fallback";src:local("Tahoma"),local("Segoe UI"),local("Arial");size-adjust:86.4%}'
FALLBACK_NEW = ('@font-face{font-family:"Naskh Fallback";src:local("Tahoma"),local("Segoe UI"),local("Arial");'
                'size-adjust:86.4%;ascent-override:123.7%;descent-override:73.4%;line-gap-override:0%}')

for p in CSS:
    s = open(p, encoding='utf-8').read()
    n0 = s.count('@font-face')
    # ١) Amiri 400: العناوين بس، ومش محتاجة الوزن ده
    s = re.sub(r"@font-face\{font-family:'Amiri';font-style:normal;font-weight:400;[^\n]*\n?", '', s)
    # ٢) Naskh 600: الملف نفسه بايت-بايت زي ٤٠٠ و٧٠٠
    s = re.sub(r"@font-face\{font-family:'Noto Naskh Arabic';font-style:normal;font-weight:600;[^\n]*\n?", '', s)
    # ٣) الفالباك: نفس الصندوق الرأسي للخط الحقيقي (1069/-634/0 على upm 1000، مقسوم على 0.864)
    if FALLBACK_OLD in s:
        s = s.replace(FALLBACK_OLD, FALLBACK_NEW, 1)
    open(p, 'w', encoding='utf-8').write(s)
    print('%s: faces %d -> %d · fallback overrides %s' % (p, n0, s.count('@font-face'), FALLBACK_NEW in s))

# ٤) الترميز: ٨٠٠w أخف، وmethod 6
p = 'ala-ras-build/tools/images.py'
s = open(p, encoding='utf-8').read()
old = "        r.save(os.path.join(imgdir, name), \"WEBP\", quality=82, method=5)"
new = ("        # 800 هو اللي المتصفح بيختاره على موبايل DPR 2، وهو عنصر الـLCP: ترميز أخف ليه\n"
       "        _q = 82 if w <= 400 else (50 if w == 800 else 82)\n"
       "        r.save(os.path.join(imgdir, name), \"WEBP\", quality=_q, method=6)")
if old in s:
    s = s.replace(old, new, 1)
    open(p, 'w', encoding='utf-8').write(s)
    print('images.py: per-width quality (800 -> q50, method 6)')
else:
    print('images.py: encoder line not found (already changed?)')

# ٥) إعادة ترميز الـ٨٠٠ الموجود من نسخة الـ١٢٠٠
from PIL import Image
before = after = 0
n = 0
for big in sorted(glob.glob('ala-ras-kol-daqiqa/img/*-1200.webp')):
    small = big.replace('-1200.webp', '-800.webp')
    if not os.path.exists(small):
        continue
    b0 = os.path.getsize(small)
    im = Image.open(big)
    h = int(round(800 * im.size[1] / im.size[0]))
    r = im.resize((800, h), Image.LANCZOS)
    buf = io.BytesIO()
    r.save(buf, 'WEBP', quality=50, method=6)
    if buf.tell() < b0:
        open(small, 'wb').write(buf.getvalue())
        before += b0
        after += buf.tell()
        n += 1
print('800w: re-encoded %d files, %.0f KB -> %.0f KB' % (n, before / 1024, after / 1024))
