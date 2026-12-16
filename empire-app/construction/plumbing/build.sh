#!/bin/sh
set -e
cd "$(dirname "$0")"
CH="google-chrome --headless --disable-gpu --no-sandbox --hide-scrollbars --no-pdf-header-footer"
mkdir -p out
python3 plumb_engine.py >/dev/null
if [ ! -f out/plumb_design.json ]; then echo "REFUSING: out/plumb_design.json مش موجود — المحرك ما اشتغلش" >&2; exit 1; fi
python3 gen_m.py >/dev/null
python3 gen_cover_m.py >/dev/null
for f in COVER-M M-101 M-102 M-103; do
  $CH --print-to-pdf=out/$f.pdf "file://$PWD/out/$f.html" 2>/dev/null
done
python3 ../pdf-normalize.py out/*.pdf >/dev/null
pdfunite out/COVER-M.pdf out/M-101.pdf out/M-102.pdf out/M-103.pdf out/M-PACKAGE_PLUMBING_2026-12-16_RevB.pdf
python3 ../pdf-normalize.py out/M-PACKAGE_PLUMBING_2026-12-16_RevB.pdf >/dev/null
python3 ../manifest.py .
python3 gen_page.py >/dev/null
python3 ../manifest.py .
pdfinfo out/M-PACKAGE_PLUMBING_2026-12-16_RevB.pdf | grep -i '^Pages'
