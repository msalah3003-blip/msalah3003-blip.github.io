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

mapf=""
prev=""
for a in "$@"; do
  if [ "$prev" = "--map-file" ]; then mapf="$a"; fi
  prev="$a"
done
# ملف حكم الاقتباس بيتدفع مع كل دفعة: الحكم القديم على سجل اتصلّح هو اللي حبس خبر طول اليوم
if [ -n "$mapf" ] && [ -f data/quote-audit.json ] && ! grep -q "quote-audit.json" "$mapf"; then
  echo "data/quote-audit.json=ala-ras-kol-daqiqa/data/quote-audit.json" >> "$mapf"
fi
out="$(python3 tools/push_tree.py "$@")"
echo "$out"

if ! echo "$out" | grep -q 'ref=ok'; then
  echo "push failed — no dispatch, no verification scheduled"
  exit 1
fi

commit="$(echo "$out" | sed -n 's/.*commit=\([0-9a-f]*\).*/\1/p' | head -1)"
echo "pushed $commit"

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
Report to main what the pages say, and say plainly if the push did not reach the page.
EOF
echo "wake prompt: /downloads/push-verify.txt"
