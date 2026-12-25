#!/usr/bin/env bash
# coordination/append.sh — أضف سطر واحد لملف تنسيق، من غير ما تلمس سطر حد تاني.
#
# الاستخدام:
#   AGENT_ID=agent-01XXXX bash coordination/append.sh <file> "<line>" "<tag>" "<commit subject>"
#
# <file>  : WORK.md · LOCKS.md · OWNERSHIP.md · MESSAGES.md · DECISIONS.md · RULES.md
# <tag>   : news-property · channels · trend-engine · sites · coordination
#
# المبدأ: السطر بيتضاف على نسخة origin/main لحظة التنفيذ، مش على نسخة قديمة.
# لو حد دفع في نفس اللحظة، بنقرا من جديد ونعيد الإضافة — مش بنكتب نسختنا القديمة.
# السطر الموجود حرفيًا = «موجود» و exit 0، مفيش تكرار.
set -uo pipefail

FILE="${1:-}"; LINE="${2:-}"; TAG="${3:-}"; SUBJ="${4:-}"
AGENT_ID="${AGENT_ID:-}"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BRANCH="coordination-append"
MAX_TRIES=5

die() { printf 'append: %s\n' "$1" >&2; exit "${2:-1}"; }
say() { printf 'append: %s\n' "$1"; }

[ -n "$FILE" ] && [ -n "$LINE" ] && [ -n "$TAG" ] && [ -n "$SUBJ" ] || \
  die "الاستخدام: AGENT_ID=agent-... bash coordination/append.sh <file> \"<line>\" \"<tag>\" \"<subject>\" (ناقص وسيط)" 2
[ -n "$AGENT_ID" ] || die "AGENT_ID مش متظبط — مطلوب: AGENT_ID=agent-..." 2

case "$FILE" in
  WORK.md|LOCKS.md|OWNERSHIP.md|MESSAGES.md|DECISIONS.md|RULES.md) ;;
  *) die "ملف غير مسموح: $FILE — المسموح: WORK.md LOCKS.md OWNERSHIP.md MESSAGES.md DECISIONS.md RULES.md" 2 ;;
esac
case "$TAG" in
  news-property|channels|trend-engine|sites|coordination) ;;
  *) die "tag غير مسموح: $TAG — المسموح: news-property · channels · trend-engine · sites · coordination" 2 ;;
esac
case "$LINE" in
  '|'*) ;;
  *) die "السطر لازم يبدأ بـ| لأنه صف جدول" 2 ;;
esac
case "$LINE" in
  *$'\n'*) die "السطر لازم يكون سطر واحد، مفيش نيو لاين جوّاه" 2 ;;
esac

cells() { local s="$1" n=0 i; for ((i=0; i<${#s}; i++)); do [ "${s:i:1}" = "|" ] && n=$((n+1)); done; echo $((n-1)); }

LINE_CELLS="$(cells "$LINE")"
PATH_IN_REPO="coordination/$FILE"

for try in $(seq 1 "$MAX_TRIES"); do
  git -C "$REPO" fetch -q origin main || die "git fetch فشل" 3

  BASE="$(git -C "$REPO" show "origin/main:$PATH_IN_REPO" 2>/dev/null)" || die "الملف مش موجود في origin/main: $PATH_IN_REPO" 3
  [ -n "$BASE" ] || die "الملف فاضي في origin/main: $PATH_IN_REPO" 3

  HEADER="$(printf '%s\n' "$BASE" | grep -m1 '^|')"
  [ -n "$HEADER" ] || die "مفيش هيدر جدول في $PATH_IN_REPO — مش هخمّن شكل السطر" 4
  HEADER_CELLS="$(cells "$HEADER")"
  [ "$HEADER_CELLS" -gt 0 ] || die "هيدر غير مفهوم في $PATH_IN_REPO: $HEADER" 4
  if [ "$LINE_CELLS" -ne "$HEADER_CELLS" ]; then
    die "خلايا السطر $LINE_CELLS مش مطابقة لهيدر $PATH_IN_REPO ($HEADER_CELLS خلية) — مفيش كتابة" 4
  fi

  if printf '%s\n' "$BASE" | grep -Fqx -- "$LINE"; then
    say "موجود — السطر ده متسجل بالفعل في $PATH_IN_REPO، مفيش تكرار"
    exit 0
  fi

  git -C "$REPO" checkout -q -B "$BRANCH" origin/main || die "checkout فشل" 3
  printf '%s\n' "$BASE" > "$REPO/$PATH_IN_REPO"
  printf '%s\n' "$LINE" >> "$REPO/$PATH_IN_REPO"

  OLD_LINES="$(printf '%s\n' "$BASE" | wc -l)"
  NEW_LINES="$(wc -l < "$REPO/$PATH_IN_REPO")"
  [ "$NEW_LINES" -eq $((OLD_LINES+1)) ] || die "عدد السطور مش متسق ($OLD_LINES → $NEW_LINES) — وقفت" 5

  git -C "$REPO" add -- "$PATH_IN_REPO" || die "git add فشل" 3
  git -C "$REPO" commit -q -m "[$AGENT_ID][$TAG] $SUBJ" || die "git commit فشل" 3

  if git -C "$REPO" push -q origin "$BRANCH:main" 2>/dev/null; then
    git -C "$REPO" fetch -q origin main
    if git -C "$REPO" show "origin/main:$PATH_IN_REPO" | grep -Fqx -- "$LINE"; then
      say "اتضاف في $PATH_IN_REPO (محاولة $try) — ومتحقق من origin/main"
      exit 0
    fi
    say "الدفع نجح بس السطر مش ظاهر في origin/main — بحاول تاني"
  else
    say "الدفع اترفض (حد دفع قبلي) — محاولة $try من $MAX_TRIES: بقرا من origin/main من جديد"
  fi
  sleep $(( try * 2 ))
done

die "تعارض بعد $MAX_TRIES محاولات — السطر مش اتكتب. اقرا الملف الحي وحاول تاني بعد شوية" 6
