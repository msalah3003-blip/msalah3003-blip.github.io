#!/usr/bin/env python3
"""Perf step 1: stop loading a font nobody uses.

  * tools/render.py emits a <link rel=preload> for fonts/plex-ar-700.woff2,
    but no @font-face in the built style.css references IBM Plex any more.
    The browser downloads ~100 KB on every visit for nothing.
  * src/design/style.css still carries the dead IBM Plex @font-face, so a
    rebuild would put the file back into the page's font list.

No font family the design uses is touched: Amiri and Noto Naskh stay as they are.
Idempotent: a file that no longer has the line is left alone.
Run from the repository root:  python3 .github/perf_step1.py
"""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RENDER = os.path.join(ROOT, "ala-ras-build", "tools", "render.py")
CSS = os.path.join(ROOT, "ala-ras-build", "src", "design", "style.css")

PRELOAD = ('<link as="font" crossorigin="" href="{prefix}fonts/plex-ar-700.woff2" '
           'rel="preload" type="font/woff2"/>')


def main():
    changed = 0

    with open(RENDER, encoding="utf-8") as f:
        lines = f.read().splitlines()
    out = [l for l in lines if PRELOAD not in l]
    if len(out) != len(lines):
        with open(RENDER, "w", encoding="utf-8") as f:
            f.write("\n".join(out) + "\n")
        print("render.py: removed %d preload line(s)" % (len(lines) - len(out)))
        changed += 1
    else:
        print("render.py: no plex preload (already clean)")

    with open(CSS, encoding="utf-8") as f:
        css = f.read()
    before = css.count("@font-face")
    kept = []
    removed = 0
    for line in css.splitlines():
        if "@font-face" in line and "plex-ar" in line:
            removed += 1
            continue
        kept.append(line)
    if removed:
        css = "\n".join(kept) + "\n"
        with open(CSS, "w", encoding="utf-8") as f:
            f.write(css)
        print("style.css: removed %d dead @font-face (was %d, now %d)"
              % (removed, before, css.count("@font-face")))
        changed += 1
    else:
        print("style.css: no plex @font-face (already clean), faces=%d" % before)

    import py_compile
    py_compile.compile(RENDER, doraise=True)
    print("render.py: compiles")
    print("changed: %d file(s)" % changed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
