#!/usr/bin/env python3
"""Two changes: drop the third font family, and give the hero a scrim.

1. IBM Plex Sans Arabic was the UI family (nav, labels, meta) — 4 files, 178 KB.
   The masthead's character comes from Amiri, so Plex goes and the UI stack falls
   to Noto Naskh Arabic, which is already loaded for the body. 9 faces -> 5.

2. The hero headline is white text over a photograph with no scrim: `.cover-shade`
   is `opacity:0` (motion.js raises it later), so over a bright part of the image
   the measured contrast drops to 1.96:1 — well under the 4.5:1 that normal text
   needs. A static gradient on `.cover-media` fixes it without touching the motion
   layer.

Idempotent. Run from the repository root:  python3 .github/ui_font_and_scrim.py
"""
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CSS_FILES = [os.path.join(ROOT, "ala-ras-kol-daqiqa", "style.css"),
             os.path.join(ROOT, "ala-ras-build", "style.css")]

SCRIM = (".cover-media{position:relative}\n"
         ".cover-media::after{content:\"\";position:absolute;inset:0;z-index:1;pointer-events:none;"
         "background:linear-gradient(to top,rgba(7,6,5,.82) 0%,rgba(7,6,5,.55) 38%,"
         "rgba(7,6,5,.18) 70%,rgba(7,6,5,0) 100%)}\n")


def main():
    for path in CSS_FILES:
        with open(path, encoding="utf-8") as f:
            css = f.read()
        before = css

        plex = [b for b in re.findall(r"@font-face\{[^}]*\}", css) if "IBM Plex Sans Arabic" in b]
        for b in plex:
            css = css.replace(b, "", 1)

        css = css.replace("--ui:'IBM Plex Sans Arabic',system-ui,-apple-system,'Segoe UI',sans-serif;",
                          "--ui:'Noto Naskh Arabic',system-ui,-apple-system,'Segoe UI',sans-serif;")

        if ".cover-media::after" not in css:
            anchor = ".cover-shade{"
            i = css.find(anchor)
            assert i > 0, "cover-shade anchor missing in %s" % path
            css = css[:i] + SCRIM + css[i:]

        if css != before:
            with open(path, "w", encoding="utf-8") as f:
                f.write(css)
        faces = re.findall(r"@font-face\{[^}]*\}", css)
        files = sorted(set(re.findall(r"fonts/[a-z0-9-]+\.woff2", css)))
        print("%s: %d faces removed, %d left (%d files), scrim %s" %
              (os.path.basename(os.path.dirname(path)), len(plex), len(faces), len(files),
               "present" if ".cover-media::after" in css else "MISSING"))


if __name__ == "__main__":
    main()
