#!/usr/bin/env bash
# make_brand.sh — بيولّد اللوجو وكارت المشاركة الافتراضي لو مش موجودين.
# الاستخدام: bash tools/make_brand.sh ala-ras
set -u
SITE="${1:-ala-ras}"
HERE="$(cd "$(dirname "$0")" && pwd)"
CHROME="$(command -v google-chrome || command -v chromium || command -v chromium-browser || true)"
SITE_ABS="$(cd "$SITE" 2>/dev/null && pwd || true)"

if [ -z "$SITE_ABS" ]; then
  echo "  ! فولدر الموقع مش موجود: $SITE" >&2
  exit 1
fi

need_logo=0
[ -f "$SITE_ABS/img/logo.png" ] || need_logo=1
need_card=0
[ -f "$SITE_ABS/img/og/default.jpg" ] || need_card=1

if [ "$need_logo" = 0 ] && [ "$need_card" = 0 ]; then
  echo "  · اللوجو وكارت المشاركة موجودين — مفيش حاجة تتولّد"
  exit 0
fi

if [ -z "$CHROME" ]; then
  echo "  ! مفيش Chrome — اللوجو مش هيتولّد. حط ملف img/logo.png (512×512) يدويًا." >&2
  exit 1
fi

mkdir -p "$SITE_ABS/img/og"
TMP="$(mktemp -d)"
sed "s#__FONTS__#$SITE_ABS/fonts#g" "$HERE/brand/logo.html" > "$TMP/logo.html"
sed "s#__FONTS__#$SITE_ABS/fonts#g" "$HERE/brand/card.html" > "$TMP/card.html"

if [ "$need_logo" = 1 ]; then
  "$CHROME" --headless=new --disable-gpu --no-sandbox --hide-scrollbars \
    --force-device-scale-factor=1 --window-size=512,512 \
    --screenshot="$SITE_ABS/img/logo.png" "file://$TMP/logo.html" >/dev/null 2>&1
  echo "  · اتولّد img/logo.png"
fi
if [ "$need_card" = 1 ]; then
  "$CHROME" --headless=new --disable-gpu --no-sandbox --hide-scrollbars \
    --force-device-scale-factor=1 --window-size=1200,630 \
    --screenshot="$SITE_ABS/img/og/default.jpg" "file://$TMP/card.html" >/dev/null 2>&1
  echo "  · اتولّد img/og/default.jpg"
fi
rm -rf "$TMP"
