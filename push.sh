#!/usr/bin/env bash
# push.sh — الطريقة الوحيدة اللي وكيل يدفع بيها على الريبو ده (main، ٢٨/١٢ ٧:٠٠ م).
#
# ليه: أي push بـ`GITHUB_TOKEN` مش بيشغّل workflows، فبوابة الملكية عمرها ما شافته. قِسناها
# ٢٨/١٢ ٦:٥٩ م: ٥٠ كوميت من آخر ١٠٠ على main مفيهمش تريلر وكيل خالص، والبوابة ما حكمتش على
# واحد منهم. يعني التوقيع مش إجباري عمليًا — السكربت ده هو اللي بيخليه تلقائي.
#
# الاستخدام:
#   AGENT_ID=agent-01... ./push.sh                 # يدفع الفرع الحالي
#   ./push.sh --agent agent-01... --dry-run        # يقول هيعمل إيه ومش بيدفع
#   ./push.sh --agent A-14 --message "..."         # يضيف تريلر لرسالة كوميت جديدة
#
# ممنوع: force-push وrewrite للتاريخ. السكربت بيرفضهم.
set -euo pipefail

AGENT="${AGENT_ID:-}"
DRY=0
MSG=""
while [ $# -gt 0 ]; do
  case "$1" in
    --agent) AGENT="${2:-}"; shift 2 ;;
    --message|-m) MSG="${2:-}"; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    --force|-f) echo "مرفوض: مفيش force-push على الريبو ده." >&2; exit 2 ;;
    *) echo "وسيط مش معروف: $1" >&2; exit 2 ;;
  esac
done

if ! printf '%s' "$AGENT" | grep -Eq '^(A-[0-9]{2}|agent-[A-Z0-9]{20,})$'; then
  echo "لازم AGENT_ID أو --agent بصيغة A-XX أو agent-<id>. المستلم: '${AGENT:-فاضي}'" >&2
  exit 2
fi

git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "مش جوه ريبو git." >&2; exit 2; }
BRANCH="$(git rev-parse --abbrev-ref HEAD)"
[ "$BRANCH" = "HEAD" ] && { echo "مش هيدفع من detached HEAD — اعمل checkout لفرع." >&2; exit 2; }

TRAILER="Agent: $AGENT"
LAST="$(git log -1 --format=%B)"
if printf '%s' "$LAST" | grep -Eq '^Agent:[[:space:]]*(A-[0-9]{2}|agent-[A-Z0-9]{20,})'; then
  echo "آخر كوميت متوقّع بالفعل: $(printf '%s' "$LAST" | grep -E '^Agent:' | head -1)"
elif [ -n "$(git status --porcelain)" ]; then
  echo "فيه تعديلات مش متكومتة — كومتها الأول (أو استخدم --message)." >&2
  exit 3
else
  echo "آخر كوميت مفيهوش تريلر — هضيف: $TRAILER"
  [ "$DRY" = 1 ] && { echo "(dry-run: مش هعدّل ومش هدفع)"; exit 0; }
  if [ -n "$MSG" ]; then
    git commit --allow-empty -q -m "$MSG" -m "$TRAILER"
  else
    git commit -q --amend -m "$LAST" -m "$TRAILER"
  fi
fi

[ "$DRY" = 1 ] && { echo "(dry-run: مش هدفع)"; exit 0; }
git pull --rebase --autostash -q origin "$BRANCH" 2>/dev/null || echo "تنبيه: مفيش upstream، هدفع زي ما هو."
git push origin "$BRANCH"
echo "اتدفع: $BRANCH · $AGENT"
