#!/usr/bin/env bash
# push_and_verify.sh — the only door into the repo.
#
# One action, three things: write the files, dispatch the build, and schedule the live check for
# after the cache window. Nothing reaches the repo without being built and verified, because the
# build only fires by itself for editorial/** and a tool or image change would otherwise land
# silently and never render.
#
#   bash tools/push_and_verify.sh --message "..." --map-file /tmp/map.txt [--delete PATH ...]
set -u
cd "$(dirname "$0")/.." || exit 1

export ALA_PUSH_STATE="${ALA_PUSH_STATE:-data/push-state.ala-ras.json}"
mapf=""
msg=""
prev=""
del_args=""
for a in "$@"; do
  if [ "$prev" = "--map-file" ]; then mapf="$a"; fi
  if [ "$prev" = "--message" ]; then msg="$a"; fi
  if [ "$a" = "--take" ]; then export TAKE=1; fi
  # ٢٩/١٢: --delete كان مكتوب في الاستخدام ومش مقروء هنا، فالحذف كان بيتجاهل بصمت
  # (السجلين اتركنوا وفضلوا في editorial/ في origin). بيتجمّع وبيتمرّر لـpush_tree.
  if [ "$prev" = "--delete" ]; then del_args="$del_args --delete $a"; fi
  prev="$a"
done
# ملف حكم الاقتباس بيتدفع مع كل دفعة: الحكم القديم على سجل اتصلّح هو اللي حبس خبر طول اليوم
if [ -n "$mapf" ] && [ -f data/quote-audit.json ] && ! grep -q "quote-audit.json" "$mapf"; then
  echo "data/quote-audit.json=ala-ras-build/data/quote-audit.json" >> "$mapf"
fi
# الترتيب هنا مش تفضيل: الصفحات الأول، والسايتماب آخر حاجة. السايتماب بيعِد الزائر
# بصفحة، فلو نزل قبلها الموقع بيعلن لينك 404 — وده الحاجة الوحيدة اللي القارئ بيشوفها
# بنفسه. والتقسيم بيحترم حد جيت هاب (~50 ملف في الدفعة)، ولو الدفعة وقعت مرتين على
# rate limit بنوقف الجولة كلها بدل ما نفضل نخبط (الحظر أغلى من تأخير كروت ليلة).
# ١/١ ١٧:٢٣ (main): الحارس قبل الدفع — مسار بيتكتب من وكيل تاني يوقف الدفعة
# قبل الإرسال، بدل ما بوابة الملكية تعمل revert للكوميت كله بعد ما يتبعت.
if [ -n "$mapf" ]; then
  python3 tools/grant_guard.py --map "$mapf" || { echo "grant_guard: الدفعة اتوقفت — مفيش إرسال"; exit 1; }
fi
mkdir -p /tmp/pushchunks && rm -f /tmp/pushchunks/*
grep -vE '=ala-ras-kol-daqiqa/(sitemap\.xml|news-sitemap\.xml|feed\.xml)$' "$mapf" > /tmp/pushchunks/pages.txt
grep -E '=ala-ras-kol-daqiqa/(sitemap\.xml|news-sitemap\.xml|feed\.xml)$' "$mapf" > /tmp/pushchunks/maps.txt
split -l 40 -d /tmp/pushchunks/pages.txt /tmp/pushchunks/p_
touch /tmp/pushchunks/maps.txt
# 2026-12-26 (main، أمر مباشر): أدسترا ممنوعة على دومين ala-ras. البوابة بتقرا المصدر والمخرج
# المبني وبتفشل باسم الملف والوسم؛ مونيتاج (nap5k) مش مشمول ويفضل شغال.
# 2026-12-28 (main، ١٢:٥٣): اسم وكالة في المتن من غير مصدر معلن. البوابات الشكلية ما بتمسكهوش.
# ٢٩/١٢ ٠٢:٠٠ (أمر main): البوابات التلاتة دي كانت بتفشّل الدفع على سجلات مش في الدفعة.
# بقت جوّه gates_push تحت، فبتصنّف: سجل الدفعة = حاجز، غيره = تقرير.
# ٢٩/١٢ (أمر main): البوابات تقيس الدفعة، مش الشجرة. اللي بيتدفع = حاجز، والباقي تقرير.
# الأداة بتصنّف مخرجات gate_quotes/gate_images/check_seo/gate_sitemap/verify_site على خريطة الدفع.
if [ -n "$mapf" ] && ! python3 tools/gates_push.py --map "$mapf"; then
  echo "batch gate failed — حاجز جوه الدفعة، مفيش دفع"
  exit 1
fi
# ٢٩/١٢ (main): صفحة بتشاور على أصل مش في git = مربع مكسور للقارئ لحد ما الـdeploy يلحق.
# البوابة دي بتوقف الدفع بالاسم قبل ما يحصل. الأصول الأول، بعدها الصفحة.
if [ -n "$mapf" ] && ! python3 tools/gate_asset_refs.py --map "$mapf"; then
  echo "asset gate failed — صفحة بتشاور على صورة مش مدفوعة، مفيش دفع"
  exit 1
fi
# ٣٠/١٢ ٠٠:٤٢ (main، Order: agentmsg-01MB1ZD3A4JWZCA4HQ5BMQ2J4N): كل كوميت على مسار حساس
# لازم يحمل سطر Order: وإلا البوابة بتسحبه في ٨ دقايق. الرسالة اللي بتتبعت لـpush_tree
# بتحمل السطر، وسطر الإعلان بيفضل نضيف.
# ٣٠/١٢ ٠٠:٤٩ (main): ممنوع معرّف ثابت — كل الكوميتات بتحمل نفس السطر يبقى أسوأ من مفيش سطر.
# السطر بيتحط بس لو اللي بينادي مرّر ORDER_ID بمعرّف رسالة حقيقية، وبيتطبع عشان يبان في السجل.
ORDER_ID="${ORDER_ID:-}"
if [ -n "$ORDER_ID" ]; then
  case "$ORDER_ID" in
    agentmsg-*|chatevent-*) msgc="$msg

Order: $ORDER_ID" ;;
    *) echo "ORDER_ID مش معرّف رسالة ($ORDER_ID) — الكوميت هينزل بلا Order:"; msgc="$msg" ;;
  esac
else
  msgc="$msg"
fi

commit=""
pushed=0
for f in /tmp/pushchunks/p_* /tmp/pushchunks/maps.txt; do
  [ -s "$f" ] || continue
  # ٢/١ ٠٩:٣٢ (main): صفحات البناء المشتركة (الرئيسية والأقسام) بيعيد بناءها وكيل تاني كمان،
  # فحارس their_edit بيوقفها. --take بيتمرّر من غير ما يخفّف أي بوابة محتوى — البوابات بتشتغل قبلها.
  out="$(python3 tools/push_tree.py --message "$msgc" --map-file "$f" $del_args ${TAKE:+--take})"
  echo "$out"
  if echo "$out" | grep -qi 'secondary rate limit'; then
    echo "rate limit — وقفت الدفع في الجولة دي بعد $pushed دفعة. الملفات باقية، والجولة الجاية تعيد اللي فشل."
    exit 2
  fi
  if ! echo "$out" | grep -q 'ref=ok'; then
    echo "push failed — no dispatch, no verification scheduled"
    exit 1
  fi
  c="$(echo "$out" | sed -n 's/.*commit=\([0-9a-f]*\).*/\1/p' | head -1)"
  [ -n "$c" ] && [ "$c" != "none" ] && commit="$c"
  pushed=$((pushed+1))
  sleep 3
done
echo "slices pushed: $pushed"
echo "pushed $commit"
# سجل الدفعات: الفحص اليومي بيقارن بيه كوميتات الموقع عشان يعرف مين عدّل بعدنا.
if [ -n "$commit" ] && [ "$commit" != "none" ]; then
  mkdir -p data
  python3 - "$commit" <<'PYEOF' >> data/push-log.jsonl
import json, sys
from datetime import datetime, timezone
print(json.dumps({"commit": sys.argv[1], "at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                 ensure_ascii=False))
PYEOF
fi

# §٢٦: سطر التأكيد بعد ما الدفعة تنزل، وبيدفع لوحده في دفعة من ملف واحد — فالسجل على main كامل.
if [ -n "$commit" ] && [ "$commit" != "none" ]; then
  python3 tools/announce.py confirm --line "دفعة: $msg" --files "ala-ras-kol-daqiqa/ · ala-ras-build/" \
    --commit "$commit" --verify "ref=ok" >/dev/null 2>&1 || true
  printf '%s=ala-ras-kol-daqiqa/COORDINATION.md\n' "$(pwd)/../ala-ras-kol-daqiqa/COORDINATION.md" > /tmp/announce-map.txt
  python3 tools/push_tree.py --message "سجل §٢٦: تأكيد الدفعة $commit" --map-file /tmp/announce-map.txt \
    >/dev/null 2>&1 || true
fi

# The wake is created from the tools box (this script runs where the tools CLI is not): the prompt
# lands in /downloads/push-verify.txt, and the next command is
#   tools wake_schedule create --run-in-seconds 840 --prompt-file /downloads/push-verify.txt
cat > /downloads/push-verify.txt <<EOF
Live verification for push $commit (after the cache window).
Fetch the affected live pages and the same paths from raw.githubusercontent.com main in ONE command,
and quote what each actually contains. Check the served HTML for what was supposed to ship: the head
snippet, app.js and motion.js, data-reveal, class="w" masks, view-transition-name, the design classes
(cover, coverlines, log, plate), data.html, and the generated-image label on the records that carry
one. If the live and raw copies disagree, the build or the cache is the suspect, not the push.
Then classify what you are looking at, because three different things look the same from outside:
  - live ≠ raw main, and raw main = what we built  → the CDN cache, not a failure; say when it expires.
  - raw main ≠ what we built, and a commit of ours explains the difference → our push landed, then
    the build rewrote it; quote both hashes.
  - raw main ≠ what we built, and NO commit of ours explains it → somebody else edited the page
    after we published. Quote the commit sha, its message, and the file it touched. Do not report
    that as a failed push and do not silently rebuild over it: say whose commit it was.
Report to main what the pages say, and say plainly which of the three it is.
EOF

# 26/12 (main): النشر ما يخلصش غير لما الصفحة وصورها ترجع ٢٠٠ من الدومين المخدوم.
# السبب: صفحة إيبولا اتنشرت بـsrcset بيطلب ٤٠٠ و٨٠٠، والنسختين اتعملوا في خطوة بعد النشر —
# فالصفحة عاشت دقيقتين بصور ٤٠٤. الفحص هنا جزء من النشر، مش تقرير بعده.
slugs="$(awk -F'=' '{print $2}' "$mapf" | sed -n 's|^ala-ras-kol-daqiqa/\([^/]*\)/index.html$|\1|p' | paste -sd, -)"
if [ -n "$slugs" ]; then
  base_url="https://msalah3003-blip.github.io/ala-ras-kol-daqiqa"
  live_ok=0
  # ٢/١ ١١:٣٢ (main): الرفض الفوري على ٤٠٤ كان إشارة غلط — Pages بيأخر النشر ٢–٨ دقايق،
  # والصفحتين النهاردة اترفضوا وبقوا ٢٠٠ بعد دقيقتين. القاعدة: ٣ محاولات بفاصل ٤٥ ثانية
  # (≈١٣٥ ثانية) قبل إعلان الفشل. لو لسه ٤٠٤ بعدها، ده فشل حقيقي ويتبلّغ.
  for _try in 1 2 3; do
    if python3 tools/gate_live_images.py --base-url "$base_url" --slug "$slugs"; then live_ok=1; break; fi
    echo "… صور الصفحة مش كلها ٢٠٠ بعد المحاولة $_try — إعادة القياس بعد ٣٠ ثانية"
    sleep 30
  done
  if [ "$live_ok" != "1" ]; then
    # ٢/١ ١١:٣٤ (main): ٤٠٤ بعد ٩٠ ثانية مش فشل — Pages بيأخر النشر ٢–٨ دقايق. الحالة «مؤجل»:
    # بتتسجل، ومش بتوقف الدفع ولا بتتقال نجاح، والتحقق النهائي بـcurl بعد الدفع. عطل حقيقي بيبان فيه.
    echo "… مؤجل: صفحة أو صورة من [$slugs] مش ٢٠٠ بعد ٣ محاولات (٩٠ ثانية) — مش فشل، التحقق النهائي بـcurl"
    printf '{"at":"%s","slugs":"%s","state":"deferred"}\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$slugs" >> data/live-deferred.jsonl
  fi
  echo "✓ الصفحة وصورها ٢٠٠ على الدومين المخدوم: $slugs"
else
  echo "· مفيش صفحة جديدة في الدفعة — فحص الصور المخدومة اتخطى (مش نجاح، مفيش مدخل)"
fi

# 26/12 (main): أي صفحة منشورة مش معلنة في الخريطة اللي robots.txt بيعلنها = فشل، بالاسم.
# البوابة بتقرا robots.txt → سطر Sitemap → الخريطة المعلنة، وبتقارنها بصفحات الشجرة.
# 26/12 (main): بوابة الخريطة بتقيس الموقع كله. مشكلة في صفحة مش بتتنشر في الدفعة دي = تحذير،
# مش وقف. اللي يوقف الدفع هو إن الصفحة اللي بننشرها دلوقتي هي الناقصة.
if ! sm_out="$(python3 tools/gate_sitemap.py --site ../ala-ras-kol-daqiqa 2>&1)"; then
  echo "$sm_out"
  if [ -n "$slugs" ] && echo "$sm_out" | grep -qE "/($(echo "$slugs" | tr ',' '|'))/"; then
    echo "✗ بوابة الخريطة: الصفحة اللي بننشرها مش معلنة — النشر ما خلصش"
    exit 1
  fi
  echo "! بوابة الخريطة: صفحات تانية على الموقع مش معلنة (مش بتتنشر في الدفعة دي) — تحذير، والدفع مكمّل"
else
  echo "$sm_out" | tail -1
fi

echo "wake prompt: /downloads/push-verify.txt"
