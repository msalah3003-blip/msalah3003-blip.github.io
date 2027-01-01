#!/bin/sh
set -e
export SOURCE_DATE_EPOCH=1797427500
cd "$(dirname "$0")"
CH="google-chrome --headless --disable-gpu --no-sandbox --hide-scrollbars --no-pdf-header-footer"
python3 gen_fire.py >/dev/null
for f in F-101 F-102 F-103 F-104; do $CH --print-to-pdf=out/$f.pdf "file://$PWD/out/$f.html" 2>/dev/null; done
python3 ../pdf-normalize.py out/F-101.pdf out/F-102.pdf out/F-103.pdf out/F-104.pdf >/dev/null
python3 gen_cover_fire.py >/dev/null
$CH --print-to-pdf=out/F-001.pdf "file://$PWD/out/F-001.html" 2>/dev/null
python3 gen_page_fire.py >/dev/null
python3 build_package.py
python3 ../pdf-normalize.py out/*.pdf >/dev/null
python3 ../manifest.py .
for f in F-001 F-101 F-102 F-103 F-104; do google-chrome --headless --disable-gpu --no-sandbox --hide-scrollbars --window-size=1587,1123 --screenshot=out/$f.png "file://$PWD/out/$f.html" 2>/dev/null; done
for f in out/F-00*.pdf out/F-10*.pdf out/F-PACKAGE*.pdf; do echo -n "$f "; pdfinfo $f | grep -i "^Pages" | tr -s ' '; done
