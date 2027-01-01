#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_glyphs.py — كل حرف ظاهر على الصفحة لازم الخط المضمّن يرسمه، مش الخط اللي على جهاز القارئ.

الحاجة اللي بتحصل من غير البوّابة: حرف زي «٫» أو «٪» أو «·» بيتكتب في السجل، والستايل بيوعد
بنطاق U+0600-06FF، والـwoff2 اللي اتقص فعلاً ناقصه الحرف — فالمتصفح بيرسم مربع فاضي، والصفحة
بتبان مكسورة عند القارئ بس.

البوّابة بتقرا @font-face من style.css (العائلة + الملف + unicode-range)، بتفتح الـwoff2 نفسه
بـfontTools، وبعدين تختبر كل حرف مستخدم في النص الظاهر: لو نطاق بيغطيه وملفه مش فيه الحرف = فشل.
لو مفيش نطاق بيغطيه، بندوّر في خطوط النظام؛ لو مفيش خط بيرسمه = فشل برضه.

    python3 tools/gate_glyphs.py
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SITE = os.path.join(ROOT, "site")

SYSTEM_FONTS = [
    "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
    "/usr/share/fonts/truetype/amiri/Amiri-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]

TAG = re.compile(r"(?is)<(script|style)[^>]*>.*?</\1>")
FACE = re.compile(r"(?is)@font-face\s*\{(.*?)\}")


def parse_faces(css_path):
    try:
        css = open(css_path, encoding="utf-8").read()
    except OSError:
        return []
    faces = []
    for m in FACE.finditer(css):
        body = m.group(1)
        fam = re.search(r"font-family\s*:\s*['\"]?([^;'\"]+)", body, re.I)
        src = re.search(r"url\(\s*['\"]?([^'\")]+\.woff2)", body, re.I)
        rng = re.search(r"unicode-range\s*:\s*([^;}]+)", body, re.I)
        if not src:
            continue
        ranges = []
        if rng:
            for part in rng.group(1).split(","):
                part = part.strip().upper().replace("U+", "")
                if "-" in part:
                    a, b = part.split("-", 1)
                    try:
                        ranges.append((int(a, 16), int(b, 16)))
                    except ValueError:
                        pass
                elif part:
                    try:
                        v = int(part, 16)
                        ranges.append((v, v))
                    except ValueError:
                        pass
        faces.append({
            "family": (fam.group(1).strip() if fam else ""),
            "file": os.path.join(SITE, src.group(1).lstrip("/")),
            "ranges": ranges,
            "cmap": None,
        })
    return faces


def load_cmap(path):
    try:
        from fontTools.ttLib import TTFont
    except Exception:
        return None
    if not os.path.exists(path):
        return None
    try:
        f = TTFont(path, fontNumber=0, lazy=True)
        have = set()
        for t in f["cmap"].tables:
            have.update(t.cmap.keys())
        f.close()
        return have
    except Exception as e:  # noqa: BLE001  (woff2 بلا brotli بيرمي هنا)
        print("  ! مش قادر أفتح %s: %s" % (os.path.basename(path), str(e)[:70]))
        return None


def system_cmap():
    have = set()
    ok = False
    for p in SYSTEM_FONTS:
        c = load_cmap(p)
        if c:
            have |= c
            ok = True
    return have if ok else None


def visible_text(html):
    t = TAG.sub(" ", html)
    t = re.sub(r"<!--.*?-->", " ", t, flags=re.S)
    return re.sub(r"<[^>]+>", " ", t)


def main():
    pages = sorted(glob.glob(os.path.join(SITE, "**", "*.html"), recursive=True))
    if not pages:
        print("  ✗ مفيش صفحات اتقرأت — البوّابة مش بتفحص حاجة")
        return 1
    faces = parse_faces(os.path.join(SITE, "style.css"))
    if not faces:
        print("  ✗ مفيش @font-face في style.css — مفيش وعد خط أقدر أفحصه")
        return 1
    loaded = 0
    for f in faces:
        f["cmap"] = load_cmap(f["file"])
        if f["cmap"]:
            loaded += 1
    if not loaded:
        print("  ✗ مفيش ملف خط اتفتح — الفحص مش قادر يحكم (محتاج fontTools + brotli)")
        return 1
    sysmap = system_cmap()
    chars = {}
    for p in pages:
        try:
            html = open(p, encoding="utf-8").read()
        except OSError:
            continue
        for ch in visible_text(html):
            if ord(ch) < 128 or ch.isspace():
                continue
            chars.setdefault(ch, set()).add(os.path.relpath(p, SITE))
    in_font, fallback, broken = 0, 0, []
    for ch, files in sorted(chars.items()):
        cp = ord(ch)
        covering = [f for f in faces if any(a <= cp <= b for a, b in f["ranges"])]
        if covering:
            if any(f["cmap"] and cp in f["cmap"] for f in covering):
                in_font += 1
            else:
                broken.append((ch, cp, "نطاق بيغطيه والملف مش فيه الحرف", sorted(files)[:3]))
        elif sysmap and cp in sysmap:
            fallback += 1
        else:
            broken.append((ch, cp, "مفيش خط بيرسمه", sorted(files)[:3]))
    for ch, cp, why, files in broken:
        print("  ✗ U+%04X  %s  %s  %s" % (cp, ch, why, ", ".join(files)))
    print("  · %d صفحة · %d حرف · %d من الخط المضمّن · %d من خط النظام · %d مشكلة"
          % (len(pages), len(chars), in_font, fallback, len(broken)))
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
