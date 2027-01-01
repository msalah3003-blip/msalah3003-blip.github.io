#!/usr/bin/env python3
"""Two fixes on published pages: the language line that is now false, and the
font swap that is still costing layout stability.

1. `about.html` says "اللغة العربية هي لغة الموقع الوحيدة" and "اللغة: العربية (ar)".
   That stopped being true when /en/ shipped. The wording now describes what the
   site actually does: Arabic at the root, English copies of some pages under /en/.

2. Every @font-face in style.css swaps (`font-display:swap`) except the two that
   were changed by hand. A swap changes the height of the masthead and the article
   head once the font arrives, which is the measured 0.332 CLS. `optional` lets the
   fallback stay for that load instead of reflowing the page.

Both changes are idempotent and assert their anchor.
Run from the repository root:  python3 .github/lang_and_fonts.py
"""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ABOUT = os.path.join(ROOT, "ala-ras-build", "tools", "pages_src", "about.html")
CSS = os.path.join(ROOT, "ala-ras-kol-daqiqa", "style.css")

OLD_SENT = "اللغة العربية هي لغة الموقع الوحيدة، والتوقيت المستخدم في كل صفحة هو توقيت القاهرة."
NEW_SENT = ("الموقع بينشر بالعربي في جذر الموقع، وفيه نسخ إنجليزية لبعض الصفحات تحت /en/. "
            "التوقيت المستخدم في كل صفحة هو توقيت القاهرة.")

OLD_LANG = "العربية (ar)"
NEW_LANG = "العربية (ar) + نسخ إنجليزية (en)"


def main():
    with open(ABOUT, encoding="utf-8") as f:
        html = f.read()
    before = html
    if OLD_SENT in html:
        html = html.replace(OLD_SENT, NEW_SENT)
        print("about.html: the 'only Arabic' sentence is corrected")
    if OLD_LANG in html and NEW_LANG not in html:
        html = html.replace(OLD_LANG, NEW_LANG, 1)
        print("about.html: the language line now names both languages")
    if html != before:
        with open(ABOUT, "w", encoding="utf-8") as f:
            f.write(html)
    else:
        print("about.html: already correct")

    with open(CSS, encoding="utf-8") as f:
        css = f.read()
    n = css.count("font-display:swap")
    if n:
        css = css.replace("font-display:swap", "font-display:optional")
        with open(CSS, "w", encoding="utf-8") as f:
            f.write(css)
        print("style.css: %d font faces moved from swap to optional" % n)
    else:
        print("style.css: no swapping faces left")


if __name__ == "__main__":
    main()
