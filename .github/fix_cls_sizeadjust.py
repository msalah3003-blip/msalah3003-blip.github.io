#!/usr/bin/env python3
"""CLS: make the fallback font lay out the same width as the webfont.

Measured by the performance agent in a browser, same text at 100px on three samples:
  Noto Naskh Arabic renders 0.8704 / 0.8631 / 0.8590 of what the serif fallback
  renders — average 0.8642. The webfont is ~14% narrower, so the fallback wraps
  into more lines; when the webfont lands the text re-wraps and the prose shrinks
  (1778 -> 1566px, -212px). That is the shift min-height could not fix.

`size-adjust` on a local() fallback family scales the fallback to the webfont's
width, so the line count does not change when the webfont arrives. The family goes
first in the body stack: it is used until the webfont is ready, and it is the same
width, so nothing moves.

Idempotent. Run from the repository root:  python3 .github/fix_cls_sizeadjust.py
"""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FILES = [
    os.path.join(ROOT, "ala-ras-kol-daqiqa", "style.css"),
    os.path.join(ROOT, "ala-ras-build", "style.css"),
]

FACE = ('@font-face{font-family:"Naskh Fallback";'
        'src:local("Tahoma"),local("Segoe UI"),local("Arial");'
        'size-adjust:86.4%}\n')

OLD_BODY = "--body:'Noto Naskh Arabic','Amiri',serif;"
NEW_BODY = '--body:"Naskh Fallback",\'Noto Naskh Arabic\',\'Amiri\',serif;'

MARK = "Naskh Fallback"


def main():
    touched = 0
    for path in FILES:
        if not os.path.exists(path):
            print("skip (missing): %s" % path)
            continue
        with open(path, encoding="utf-8") as f:
            css = f.read()
        changed = False
        if MARK not in css:
            css = FACE + css
            changed = True
            print("%s: fallback face added" % path.split("ala-ras")[-1])
        if OLD_BODY in css:
            css = css.replace(OLD_BODY, NEW_BODY, 1)
            changed = True
            print("%s: --body now starts with the fallback" % path.split("ala-ras")[-1])
        elif NEW_BODY not in css:
            print("::error::--body anchor not found in %s" % path)
            return 1
        if changed:
            with open(path, "w", encoding="utf-8") as f:
                f.write(css)
            touched += 1
    print("touched %d file(s)" % touched)
    return 0


if __name__ == "__main__":
    sys.exit(main())
