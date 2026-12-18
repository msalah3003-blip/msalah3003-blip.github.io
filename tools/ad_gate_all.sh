#!/bin/sh
# Run the ad-block gate over every site that has a baseline. Exits non-zero if any page
# lost a block. Meant to run after a build, before publishing. See tools/AD-GATE.md.
set -u
cd "$(dirname "$0")/.." || exit 2
fail=0
for baseline in data/ad-baseline/*.json; do
  [ -e "$baseline" ] || continue
  site=$(basename "$baseline" .json)
  [ -d "$site" ] || continue
  if out=$(python3 tools/ad_gate.py check "$site" "$baseline" 2>&1); then
    printf '%-10s %s\n' "$site" "$out"
  else
    printf '%-10s %s\n' "$site" "$out"
    fail=1
  fi
done
[ "$fail" -eq 0 ] || { echo "AD GATE FAILED: do not publish"; exit 1; }
exit 0
