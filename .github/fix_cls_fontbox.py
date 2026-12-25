#!/usr/bin/env python3
"""CLS: reserve the line box the fallback font uses, so the webfont cannot pull the page up.

Measured by the performance agent with a control test (every .woff2 blocked):
  .stand  renders 119px with the fallback, 89px with the webfont  (-30px, one line)
  .meta   renders  82px with the fallback, 51px with the webfont  (-31px, one line)
  header  408px -> 347px                                          (-61px)
With the fonts blocked CLS is 0.0000, so the webfont's tighter line box is the shift.

The fix reserves the taller of the two at the width where it was measured. It is
scoped to the mobile breakpoint so the desktop layout keeps its own spacing.

Idempotent. Run from the repository root:  python3 .github/fix_cls_fontbox.py
"""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FILES = [
    os.path.join(ROOT, "ala-ras-kol-daqiqa", "style.css"),
    os.path.join(ROOT, "ala-ras-build", "style.css"),
]

BLOCK = """
/* CLS 2026-12-25: the webfont lays out a tighter line box than the fallback, so the
   standfirst and the meta line each lose a line and pull the page up. Reserve the
   fallback's height at the width it was measured (390px, control test with the fonts
   blocked: .stand 119->89, .meta 82->51). Scoped to mobile so desktop keeps its spacing. */
@media (max-width:620px){
  .stand{min-height:119px}
  .meta{min-height:82px}
}
"""

MARK = "min-height:119px"


def main():
    touched = 0
    for path in FILES:
        if not os.path.exists(path):
            print("skip (missing): %s" % os.path.basename(os.path.dirname(path)))
            continue
        with open(path, encoding="utf-8") as f:
            css = f.read()
        if MARK in css:
            print("%s: already reserved" % path.split("ala-ras")[-1])
            continue
        with open(path, "a", encoding="utf-8") as f:
            f.write(BLOCK)
        touched += 1
        print("%s: block appended (%d bytes)" % (path.split("ala-ras")[-1], len(BLOCK.encode())))
    print("touched %d file(s)" % touched)
    return 0


if __name__ == "__main__":
    sys.exit(main())
