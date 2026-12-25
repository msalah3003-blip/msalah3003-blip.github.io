#!/usr/bin/env python3
"""CLS: the <img> reserved a height that is not the image's height.

`img_tag` wrote `height="500"` for every story image while the width is the
largest srcset step. The real images are 1200x800 (ratio .667), so an 800-wide
image is 533 tall: the page reserved 500 and the image took 533, and everything
below it moved when it loaded. Images at other ratios move further.

This reads the real size of the largest file and writes width/height that match
it, which is the whole fix: the browser then reserves the right box before the
bytes arrive. Fallback stays 500 for a file it cannot read.

Idempotent. Run from the repository root:  python3 .github/fix_cls_img.py
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RENDER = os.path.join(ROOT, "ala-ras-build", "tools", "render.py")

HELPER = '''

def _img_dims(site, slug, w):
    """(width, height) of img/<slug>-<w>.webp, so the page reserves the real box."""
    base = site or _SITE or '.'
    path = os.path.join(base, 'img', "%s-%d.webp" % (slug, w))
    try:
        from PIL import Image
        with Image.open(path) as im:
            iw, ih = im.size
        if iw <= 0 or ih <= 0:
            return w, 500
        return w, int(round(ih * w / float(iw)))
    except Exception:
        return w, 500

'''

OLD = '''    ld = f' loading="{loading}"' if loading else ''
    _w = max(widths)
    return (f'<img alt="{attr(a.get("alt") or a["title"])}" class="{cls}" height="500"{ld} '
            f'sizes="{sizes}" src="{root}img/{a["slug"]}-{_w}.webp" '
            f'srcset="{srcset(a["slug"], root, widths)}" width="{_w}"/>')'''

NEW = '''    ld = f' loading="{loading}"' if loading else ''
    _w = max(widths)
    _w, _h = _img_dims(site, a['slug'], _w)
    return (f'<img alt="{attr(a.get("alt") or a["title"])}" class="{cls}" height="{_h}"{ld} '
            f'sizes="{sizes}" src="{root}img/{a["slug"]}-{_w}.webp" '
            f'srcset="{srcset(a["slug"], root, widths)}" width="{_w}"/>')'''


def main():
    with open(RENDER, encoding="utf-8") as f:
        src = f.read()

    if "_img_dims" in src:
        print("render.py: already reserves the real box")
        return 0

    if OLD not in src:
        print("::error::anchor not found in render.py")
        return 1

    anchor = "\n\ndef has_image(site, a):"
    if anchor not in src:
        print("::error::helper anchor not found")
        return 1
    src = src.replace(anchor, HELPER + "\ndef has_image(site, a):", 1)
    src = src.replace(OLD, NEW, 1)

    import py_compile
    with open(RENDER, "w", encoding="utf-8") as f:
        f.write(src)
    py_compile.compile(RENDER, doraise=True)
    print("render.py: img now carries the image's real width and height")
    return 0


if __name__ == "__main__":
    sys.exit(main())
