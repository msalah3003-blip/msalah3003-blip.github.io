#!/bin/bash
# adcheck.sh <lease> <url> — measures the lead block at 390/1024/1280/1440 and the
# unfilled-ad fallback. Prints a row per width; the lead's text column may be under
# 85% of the container only when the ad column beside it is actually filled.
L=$1; URL=$2
for W in 390 1024 1280 1440; do
  if [ "$W" -lt 700 ]; then
    tools cloud_browser set-viewport --lease-id=$L --width $W --height 1200 --mobile --json >/dev/null 2>&1
  else
    tools cloud_browser set-viewport --lease-id=$L --preset desktop --width $W --height 1200 --json >/dev/null 2>&1
  fi
  tools cloud_browser navigate --lease-id=$L --tab-id=1 --url "$URL?ad=$W&r=$RANDOM$RANDOM" --wait-until load --json >/dev/null 2>&1
  sleep 4
  JS='const lead=document.querySelector(".lead"); if(!lead) return {error:"no lead"};
const lw=lead.getBoundingClientRect().width;
const div=lead.querySelector(":scope > div");
const ad=lead.querySelector(".adslot");
const lab=lead.querySelector(".adlabel");
const r=el=>el?{w:Math.round(el.getBoundingClientRect().width),h:Math.round(el.getBoundingClientRect().height)}:null;
return {leadW:Math.round(lw), textPct:Math.round(100*div.getBoundingClientRect().width/lw),
        noadClass:lead.classList.contains("noad"), ad:r(ad), label:lab?lab.textContent.trim():null,
        cols:getComputedStyle(lead).gridTemplateColumns};'
  echo "--- ${W}px"
  tools cloud_browser execute-js --lease-id=$L --tab-id=1 --script "$JS" --json 2>&1 | jq -r '.content' | jq -c .
done
echo "--- 1280px with noad=1 (an unfilled unit)"
tools cloud_browser set-viewport --lease-id=$L --preset desktop --width 1280 --height 1200 --json >/dev/null 2>&1
tools cloud_browser navigate --lease-id=$L --tab-id=1 --url "$URL?noad=1&r=$RANDOM$RANDOM" --wait-until load --json >/dev/null 2>&1
sleep 5
JS2='const lead=document.querySelector(".lead");const lw=lead.getBoundingClientRect().width;
const div=lead.querySelector(":scope > div");const ad=lead.querySelector(".adslot");
return {leadW:Math.round(lw), textPct:Math.round(100*div.getBoundingClientRect().width/lw),
        adPresent:!!ad, noadClass:lead.classList.contains("noad"), cols:getComputedStyle(lead).gridTemplateColumns};'
tools cloud_browser execute-js --lease-id=$L --tab-id=1 --script "$JS2" --json 2>&1 | jq -r '.content' | jq -c .
