#!/bin/sh
# خطوة واحدة: تبني كل حزم برنامج المنشآت من الملفات المصدرية.
# الترتيب إجباري: الكهرباء بتطلّع الهندسة اللي الحريق والداخلي بيقروا منها.
set -e
export SOURCE_DATE_EPOCH=1797427500
cd "$(dirname "$0")"
for d in electrical fire interior plumbing; do
  echo "=== $d ==="
  sh $d/build.sh
done
echo "=== البصمات ==="
python3 manifest.py .
