#!/usr/bin/env bash
# coordination/append.sh — أضف سطر واحد لملف تنسيق، من غير ما تلمس سطر حد تاني.
#
# الاستخدام:
#   AGENT_ID=agent-01XXXX bash coordination/append.sh <file> "<line>" "<tag>" "<commit subject>"
#
# <file>  : WORK.md · LOCKS.md · OWNERSHIP.md · MESSAGES.md · DECISIONS.md · RULES.md
# <tag>   : news-property · channels · trend-engine · sites · coordination · mail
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
ERR="$(mktemp)"
trap 'rm -f "$ERR"' EXIT

die() { printf 'append: %s\n' "$1" >&2; exit "${2:-1}"; }
say() { printf 'append: %s\n' "$1"; }

[ -n "$FILE" ] && [ -n "$LINE" ] && [ -n "$TAG" ] && [ -n "$SUBJ" ] || \
  die "الاستخدام: AGENT_ID=agent-... bash coordination/append.sh <file> \"<line>\" \"<tag>\" \"<subject>\" (ناقص وسيط)" 2
[ -n "$AGENT_ID" ] || die "AGENT_ID مش متظبط — مطلوب: AGENT_ID=agent-..." 2

case "$FILE" in
  WORK.md|LOCKS.md|OWNERSHIP.md|MESSAGES.md|DECISIONS.md|RULES.md|PROPOSALS.md|VAULT.md) ;;
  *) die "ملف غير مسموح: $FILE — المسموح: WORK.md LOCKS.md OWNERSHIP.md MESSAGES.md DECISIONS.md RULES.md PROPOSALS.md VAULT.md" 2 ;;
esac
case "$TAG" in
  news-property|channels|trend-engine|sites|coordination|mail) ;;
  *) die "tag غير مسموح: $TAG — المسموح: news-property · channels · trend-engine · sites · coordination · mail" 2 ;;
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

  if ! git -C "$REPO" cat-file -e "origin/main:$PATH_IN_REPO" 2>/dev/null; then
    case "$FILE" in
      VAULT.md) DEFAULT_HEADER="| التاريخ | الوكيل | الحاجة | المسار/الصندوق | الحالة |" ;;
      PROPOSALS.md) DEFAULT_HEADER="| التاريخ | الوكيل | الاقتراح | الحالة |" ;;
      *) DEFAULT_HEADER="" ;;
    esac
    [ -n "$DEFAULT_HEADER" ] || die "الملف مش موجود في origin/main: $PATH_IN_REPO" 3
    git -C "$REPO" checkout -q -B "$BRANCH" origin/main || die "checkout فشل" 3
    mkdir -p "$(dirname "$REPO/$PATH_IN_REPO")"
    printf '# %s\n\n%s\n' "${FILE%.md}" "$DEFAULT_HEADER" > "$REPO/$PATH_IN_REPO"
    git -C "$REPO" add -- "$PATH_IN_REPO" || die "git add فشل" 3
    git -C "$REPO" commit -q -m "[$AGENT_ID][$TAG] إنشاء $FILE بهيدره" || die "git commit فشل" 3
    git -C "$REPO" push -q origin "$BRANCH:main" || die "دفع إنشاء $FILE فشل" 3
    say "أنشأت $FILE بهيدره — أعد المحاولة بالسطر"
    rm -f "$ERR"; exit 0
  fi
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

  if git -C "$REPO" push -q origin "$BRANCH:main" 2>"$ERR"; then
    git -C "$REPO" fetch -q origin main
    if git -C "$REPO" show "origin/main:$PATH_IN_REPO" | grep -Fqx -- "$LINE"; then
      say "اتضاف في $PATH_IN_REPO (محاولة $try) — ومتحقق من origin/main"
      rm -f "$ERR"; exit 0
    fi
    LAST_ERR="الدفع نجح بس السطر مش ظاهر في origin/main"
    say "$LAST_ERR — بحاول تاني"
  else
    LAST_ERR="$(head -1 "$ERR" 2>/dev/null)"
    [ -n "$LAST_ERR" ] || LAST_ERR="git push خرج بفشل من غير رسالة"
    say "الدفع فشل (محاولة $try من $MAX_TRIES) · السبب: $LAST_ERR"
    case "$LAST_ERR" in
      *"could not read Username"*|*"Authentication failed"*|*"Permission denied"*|*"403"*|*"not found"*|*"does not appear to be a git repository"*)
        rm -f "$ERR"
        die "فشل الدفع بسبب صلاحية/مسار، مش تعارض: $LAST_ERR — السطر مش اتكتب، ومحاولة تانية مش هتفرق" 7 ;;
    esac
  fi
  sleep $(( try * 2 ))
done

rm -f "$ERR"
die "فشل الدفع $MAX_TRIES مرات — آخر سبب: ${LAST_ERR:-غير معروف}. السطر مش اتكتب" 6
