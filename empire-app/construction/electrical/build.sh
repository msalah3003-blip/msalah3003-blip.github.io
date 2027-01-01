#!/bin/sh
# يبني حزمة الكهرباء من الصفر: مسار المواسير ← المحرك ← اللوحات ← PDF ← الحزمة ← البصمات.
set -e
cd "$(dirname "$0")"
CH="google-chrome --headless --disable-gpu --no-sandbox --hide-scrollbars --no-pdf-header-footer"
mkdir -p out
python3 route.py >/dev/null
python3 elec_engine.py >/dev/null
if [ ! -f out/design.json ]; then echo "REFUSING: out/design.json مش موجود — المحرك ما اشتغلش، والصفحة كانت هتنشر أرقام قديمة" >&2; exit 1; fi
python3 gen_sheet.py >/dev/null
python3 gen_layout.py >/dev/null
python3 gen_route_sheet.py >/dev/null
python3 gen_e004_e005.py >/dev/null
python3 gen_cover.py >/dev/null
python3 gen_e005_revB.py >/dev/null
for f in COVER E-101 E-001 E-002 E-003 E-004 E-005_RevB; do
  $CH --print-to-pdf=out/$f.pdf "file://$PWD/out/$f.html" 2>/dev/null
done
python3 ../pdf-normalize.py out/*.pdf >/dev/null
pdfunite out/COVER.pdf out/E-101.pdf out/E-001.pdf out/E-002.pdf out/E-003.pdf out/E-004.pdf out/E-005_RevB.pdf out/E-PACKAGE_ELECTRICAL_2026-12-16_RevB.pdf
python3 ../pdf-normalize.py out/E-PACKAGE_ELECTRICAL_2026-12-16_RevB.pdf >/dev/null
python3 ../manifest.py .
python3 gen_page.py >/dev/null
python3 ../manifest.py .
pdfinfo out/E-PACKAGE_ELECTRICAL_2026-12-16_RevB.pdf | grep -i '^Pages'
