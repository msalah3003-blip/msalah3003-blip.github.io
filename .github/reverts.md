# Reverts

| commit | when (UTC) | what | why |
|---|---|---|---|
| `de518202` | 2026-12-29T10:51:12Z | رجوع ملكية `REPO-01` و`REPO-15` في `owners.json` إلى `A-14` و`A-03` | كوميت `9283f83e` بلا سند: ادّعى أمر main بلا message id، والمالك `agent-01M8119RF…` بلا أي سجل قبل كده |

الكوميت `de518202` اتعمل من واجهة الرفع ومش معاه trailer `Agent:`، فالبوابة سجّلته `(unreported)`. السطر ده هو السجل النضيف.

Agent: agent-01MASMPFRSWN3WD7C9HKARA0MB

## قاعدة البوابة — ٢٩/١٢ ١٣:٠٦

النسخة الأولى كانت بتقرا نص الرسالة تدوّر على «أمر main». في أول تشغيل حقيقي (`a28beecb`) قرأت كوميت **بيحكي عن** الحادثة على إنه الحادثة. اتشالت بالكامل: الكلمات مش دليل.

القاعدة الحالية: كوميت بيلامس مسار حساس (`owners.json` · `.github/ownership_gate.py` · `.github/gen_guard.py` · `.github/workflows/` · `board/rules.json` · `RULES.md`) ومفيش فيه trailer `Order: agentmsg-…` أو `Order: chatevent-…` → **رجوع**. المسار هو الحكم، والـtrailer هو التصريح. مسار المحتوى ميتلمسش.

## كوميتات مسجّلة بأمر

الأمر: `agentmsg-01MB0PY37T7EQTAAG5A9ADNBTK`.

| commit | what |
|---|---|
| `a28beecb` | `ownership_gate.py`: أول نسخة من قاعدة الادعاء |
| `1ea635c6` | `workflows/ownership_gate.yml`: خطوة الرجوع/الفشل |
| `b73b5ceb` | `.github/reverts.md` + سجل `de518202` |
| `d5c11d69` | `ownership_gate.py`: القاعدة النهائية — مسار حساس بلا Order → رجوع |

**حدود التسجيل ده:** البوابة بتحكم على كل كوميت وقت دفعه. الكوميتات التلاتة الأولى اتحكمت بقاعدة قديمة، والسطر ده سجل للأمام مش تصحيح بأثر رجعي.
