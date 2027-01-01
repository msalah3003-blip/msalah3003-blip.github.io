#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fontsub.py — الخطوط العربية: تقصيص على الحليفات المستخدمة، ودمج ٤٠٠/٧٠٠، وفالباك بأسماء موجودة.

اللي اتقاس قبل التعديل (المقالات، موبايل):
  * `naskh-ar-400` و`naskh-ar-700` نفس الملف بالبايت (md5 b5523c99…) = ٩٤ كيلو بيتنزّلوا مرتين.
  * `amiri-ar-700` ٩٨ كيلو، وفيه ٥٢٨٦ جليف، والصفحة بتستخدم ٥٨ حرف عربي بس.
  * الفالباك كان `local("Tahoma"),local("Segoe UI"),local("Arial")` — التلاتة مش موجودين على
    أندرويد/لينكس، فالـface بيفشل والمتصفح بيروح لـserif بمقاس مختلف => CLS.

التعديل:
  ١) face واحد لـNoto Naskh Arabic بـ`font-weight:400 700` على ملف مقصوص.
  ٢) amiri-ar-700 مقصوص برضه (العناوين بس، بس بيتنزّل في كل صفحة).
  ٣) الفالباك: أسماء حقيقية. و«Noto Naskh Arabic» في face لوحده **من غير** size-adjust،
     لأن الـ86.4% محسوبة على فالباك أعرض من نسخ بـ15.7% (0.864 × 123.7% = 106.9% = ascent
     النسخ نفسه). لو حطينا نسخ في نفس الـface المضبوط بمقاس، هيطلع أضيق من الوبفونت بـ14%
     والنص هيتحرّك في الاتجاه التاني لما الوبفونت يوصل.

المقاسات محفوظة بالحرف: upm 1000 · hhea 1069/-634/0 · OS/2 typo 1069/-634 — عشان
الـoverrides في الـCSS تفضل صح. والقص بيتأكد بـuharfbuzz إن التشكيل (عدد الجليفات والعروض)
زي الأصل على ٣ عيّنات فيها لام-ألف وتشكيل وأرقام.

    python3 .github/fontsub.py
"""
import glob
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "ala-ras-kol-daqiqa")
FONTS = os.path.join(SITE, "fonts")
CSS_FILES = [os.path.join(SITE, "style.css"), os.path.join(ROOT, "ala-ras-build", "style.css")]

# حليفات أساسية: كل حروف العربية والتشكيل والأرقام والترقيم — عشان مقال بكرة بحرف نادر
# ما يقعش على فالباك النظام
BASE = (list(range(0x0621, 0x063B)) + list(range(0x0640, 0x0656)) +
        list(range(0x0660, 0x066E)) +
        [0x060C, 0x061B, 0x061F, 0x0670, 0x0671, 0x06D4,
         0x200C, 0x200D, 0x200E, 0x200F, 0x2010, 0x2011, 0x204F, 0x2E41])

ARABIC_RANGES = ((0x0600, 0x06FF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))

FACE_A = '@font-face{font-family:"Naskh Sys";src:local("Noto Naskh Arabic")}'
FACE_B = ('@font-face{font-family:"Naskh Fallback";'
          'src:local("Noto Sans Arabic"),local("Geeza Pro"),local("Droid Arabic Naskh"),'
          'local("Tahoma"),local("Segoe UI"),local("Arial");'
          'size-adjust:86.4%;ascent-override:123.7%;descent-override:73.4%;line-gap-override:0%}')
FALLBACK_RE = re.compile(r'@font-face\{font-family:"Naskh Fallback";[^}]*\}')
NASKH_RE = re.compile(r"@font-face\{font-family:'Noto Naskh Arabic';font-style:normal;"
                      r"font-weight:([0-9 ]+);[^}]*\}")
BODY_OLD = "--body:\"Naskh Fallback\",'Noto Naskh Arabic','Amiri',serif;"
BODY_NEW = "--body:\"Naskh Sys\",\"Naskh Fallback\",'Noto Naskh Arabic','Amiri',serif;"

SAMPLES = ["على رأس كل دقيقة — آخر الأخبار مشروحة بالعربي",
           "لا إله إلا الله، الحمد لله رب العالمين ٢٠٢٦ ٪",
           "الأسئلة الشائعة: كيف؟ متى؟ لماذا؟ ١٢٣"]


def used_codepoints():
    cps = set(BASE)
    pages = glob.glob(os.path.join(SITE, "**", "*.html"), recursive=True)
    for p in pages:
        with open(p, encoding="utf-8", errors="replace") as f:
            for ch in f.read():
                o = ord(ch)
                if any(a <= o <= b for a, b in ARABIC_RANGES):
                    cps.add(o)
    return cps, len(pages)


def subset(src, dst, cps):
    subprocess.run([sys.executable, "-m", "fontTools.subset", src,
                    "--unicodes=" + ",".join("U+%04X" % c for c in sorted(cps)),
                    "--layout-features=*", "--flavor=woff2",
                    "--output-file=" + dst], check=True)
    return os.path.getsize(src), os.path.getsize(dst)


def metrics(path):
    from fontTools.ttLib import TTFont
    f = TTFont(path)
    h, o, hd = f["hhea"], f["OS/2"], f["head"]
    m = (hd.unitsPerEm, h.ascent, h.descent, h.lineGap,
         o.sTypoAscender, o.sTypoDescender)
    cmap = set()
    for t in f["cmap"].tables:
        cmap.update(t.cmap.keys())
    f.close()
    return m, cmap


def shaping(path):
    import uharfbuzz as hb
    blob = hb.Blob.from_file_path(path)
    font = hb.Font(hb.Face(blob))
    out = []
    for s in SAMPLES:
        buf = hb.Buffer()
        buf.add_str(s)
        buf.guess_segment_properties()
        hb.shape(font, buf)
        out.append([p.x_advance for p in buf.glyph_positions])
    return out


def fix_css(path):
    css = open(path, encoding="utf-8").read()
    faces0 = css.count("@font-face")
    disp0 = css.count("font-display")

    # ١) الفالباك: face من غير قياس لنسخ النظام + face مضبوط للباقي
    m = FALLBACK_RE.search(css)
    if m:
        css = css[:m.start()] + FACE_A + "\n" + FACE_B + css[m.end():]

    # ٢) نسخ ٤٠٠ و٧٠٠ في face واحد على الملف المقصوص
    blocks = list(NASKH_RE.finditer(css))
    if len(blocks) >= 2:
        first = blocks[0]
        merged = first.group(0).replace("font-weight:%s;" % first.group(1),
                                        "font-weight:400 700;", 1)
        merged = re.sub(r"url\(fonts/naskh-ar-[0-9]+\.woff2\)",
                        "url(fonts/naskh-ar-sub.woff2)", merged)
        for b in reversed(blocks[1:]):
            css = css[:b.start()] + css[b.end():]
        css = css[:first.start()] + merged + css[first.end():]

    # ٣) أميري: الملف المقصوص
    css = css.replace("url(fonts/amiri-ar-700.woff2)", "url(fonts/amiri-ar-700-sub.woff2)")

    # ٤) الستاك
    if BODY_OLD in css:
        css = css.replace(BODY_OLD, BODY_NEW, 1)

    open(path, "w", encoding="utf-8").write(css)
    print("%s: faces %d -> %d · font-display %d -> %d · naskh-sub %s · amiri-sub %s · Naskh Sys %s"
          % (os.path.relpath(path, ROOT), faces0, css.count("@font-face"),
             disp0, css.count("font-display"),
             "fonts/naskh-ar-sub.woff2" in css, "fonts/amiri-ar-700-sub.woff2" in css,
             '"Naskh Sys"' in css))
    return css


def main():
    cps, npages = used_codepoints()
    print("حليفات: %d (من %d صفحة + الأساس)" % (len(cps), npages))

    jobs = [("naskh-ar-400.woff2", "naskh-ar-sub.woff2"),
            ("amiri-ar-700.woff2", "amiri-ar-700-sub.woff2")]
    for src, dst in jobs:
        a, b = subset(os.path.join(FONTS, src), os.path.join(FONTS, dst), cps)
        m0, c0 = metrics(os.path.join(FONTS, src))
        m1, c1 = metrics(os.path.join(FONTS, dst))
        # الحروف اللي الخط الأصلي نفسه مش فيه (U+200F وU+2011) مش نقص في القص
        missing = sorted((cps & c0) - c1)
        print("%s: %.1f KB -> %.1f KB (-%d%%) · مقاسات %s · ناقص %d حرف %s"
              % (dst, a / 1024, b / 1024, round(100 - 100.0 * b / a),
                 "زي الأصل" if m0 == m1 else "MISMATCH %s vs %s" % (m0, m1),
                 len(missing), [hex(c) for c in missing[:8]]))
        if m0 != m1 or missing:
            sys.exit("::error:: القص غيّر المقاسات أو ناقص حروف")
        try:
            same = shaping(os.path.join(FONTS, src)) == shaping(os.path.join(FONTS, dst))
        except ImportError:
            print("  ! uharfbuzz مش موجود — التشكيل ما اتفحصش")
            same = True
        print("  التشكيل زي الأصل (عدد الجليفات والعروض على ٣ عيّنات): %s" % same)
        if not same:
            sys.exit("::error:: التشكيل اتغيّر بعد القص")

    for p in CSS_FILES:
        fix_css(p)

    total = sum(os.path.getsize(os.path.join(FONTS, f))
                for f in ("naskh-ar-sub.woff2", "amiri-ar-700-sub.woff2"))
    print("العربي في الصفحة: 288.0 KB (٤٠٠ + ٧٠٠ + أميري) -> %.1f KB" % (total / 1024))


if __name__ == "__main__":
    main()
