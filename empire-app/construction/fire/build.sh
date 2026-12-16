set -e
CH="google-chrome --headless --disable-gpu --no-sandbox --hide-scrollbars --no-pdf-header-footer"
python3 gen_fire.py >/dev/null
for f in F-101 F-102 F-103 F-104; do $CH --print-to-pdf=out/$f.pdf "file:///downloads/fire/out/$f.html" 2>/dev/null; done
python3 gen_cover_fire.py >/dev/null
$CH --print-to-pdf=out/F-001.pdf "file:///downloads/fire/out/F-001.html" 2>/dev/null
python3 gen_page_fire.py >/dev/null
python3 build_package.py
for f in F-001 F-101 F-102 F-103 F-104; do google-chrome --headless --disable-gpu --no-sandbox --hide-scrollbars --window-size=1587,1123 --screenshot=out/$f.png "file:///downloads/fire/out/$f.html" 2>/dev/null; done
for f in out/F-00*.pdf out/F-10*.pdf out/F-PACKAGE*.pdf; do echo -n "$f "; pdfinfo $f | grep -i "^Pages" | tr -s ' '; done
