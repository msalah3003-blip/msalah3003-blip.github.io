#!/bin/sh
set -e
export SOURCE_DATE_EPOCH=1797427500
cd "$(dirname "$0")"
CH="google-chrome --headless --disable-gpu --no-sandbox --hide-scrollbars --no-pdf-header-footer"
python3 interior_engine.py >/dev/null
python3 gen_interior.py >/dev/null
for f in I-001 I-101 I-102 I-103; do $CH --print-to-pdf=out/$f.pdf "file://$PWD/out/$f.html" 2>/dev/null; done
python3 ../pdf-normalize.py out/I-001.pdf out/I-101.pdf out/I-102.pdf out/I-103.pdf >/dev/null
pdfunite out/I-001.pdf out/I-101.pdf out/I-102.pdf out/I-103.pdf out/I-PACKAGE_INTERIOR_2026-12-16.pdf
python3 build_package.py
python3 ../pdf-normalize.py out/I-PACKAGE_INTERIOR_2026-12-16.pdf >/dev/null
python3 ../manifest.py .
for f in I-001 I-101 I-102 I-103; do echo -n "$f "; pdfinfo out/$f.pdf | grep -i "^Pages" | tr -s ' '; done
pdfinfo out/I-PACKAGE_INTERIOR_2026-12-16.pdf | grep -i "^Pages"
