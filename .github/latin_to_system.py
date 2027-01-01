#!/usr/bin/env python3
"""Font weight step 2: Latin and digits go to the system font.

The homepage loaded 18 woff2 files for 3 families x weights x (Arabic + Latin).
Every Latin face is a separate file that only ever renders digits, Latin words and
punctuation. Dropping those @font-face blocks leaves the Arabic faces in place and
lets Latin fall through the stack to the system font (`serif` / `system-ui`), which
is already listed as the last entry in every stack.

Arabic glyphs are untouched: the Arabic faces keep their U+0600-06FF ranges.

Idempotent. Run from the repository root:  python3 .github/latin_to_system.py
"""
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CSS_FILES = [os.path.join(ROOT, "ala-ras-kol-daqiqa", "style.css"),
             os.path.join(ROOT, "ala-ras-build", "style.css")]   # the second one only feeds the ?v= hash


def main():
    for css_path in CSS_FILES:
        with open(css_path, encoding="utf-8") as f:
            css = f.read()
        latin = [b for b in re.findall(r"@font-face\{[^}]*\}", css) if "-latin-" in b]
        if not latin:
            print("%s: no Latin faces left" % os.path.basename(os.path.dirname(css_path)))
            continue
        for b in latin:
            css = css.replace(b, "", 1)
        with open(css_path, "w", encoding="utf-8") as f:
            f.write(css)
        left = re.findall(r"@font-face\{[^}]*\}", css)
        files = sorted(set(re.findall(r"fonts/[a-z0-9-]+\.woff2", css)))
        print("%s: removed %d Latin faces; %d left (%d files)" %
              (os.path.basename(os.path.dirname(css_path)), len(latin), len(left), len(files)))


if __name__ == "__main__":
    main()
