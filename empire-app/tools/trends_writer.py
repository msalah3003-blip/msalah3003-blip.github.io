# -*- coding: utf-8 -*-
"""The writer step: one article from one row's clean facts.

Why this file exists and is not part of trends-pages.py: the page builder decides WHAT is published,
this decides HOW it is written. One file, one job. The page builder imports it and falls back to the
fact card when the writer is unavailable, so a missing key never breaks a publish run.

What it will not do:
  * write anything the source facts do not say. The prompt forbids it and the facts are the only input.
  * pad. If the facts cannot carry MIN_WORDS the model must answer INSUFFICIENT and the row is skipped.
  * publish a row under its source gate. Every row is graded before writing (BUCKET_GATE below), and
    a row whose facts cannot meet its grade is refused with INSUFFICIENT, not written thin.
  * keep a number out. Measured on the live site: 5.9 numbers per 100 words against 1.3-1.8 for the
    competitors we benchmarked, so the numbers are the one thing this site does better and the prompt
    says so.

Key: secrets.GEMINI_API_KEY (Google AI Studio, free tier). Read at call time, never stored here.
"""
import json
import os
import re
import urllib.error
import urllib.request

ENDPOINT = ("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent")
DEFAULT_MODEL = os.environ.get("TREND_WRITER_MODEL") or "gemini-2.0-flash"
MIN_WORDS = int(os.environ.get("TREND_ARTICLE_MIN_WORDS") or 600)
MAX_WORDS = int(os.environ.get("TREND_ARTICLE_MAX_WORDS") or 900)

# بوابة المصادر المتدرّجة (قاعدة المطابقة، 2 يناير 2027). الدرجة تحدّد كم مصدر شغال مسمّى يحتاجه الخبر
# قبل ما يتكتب. التصنيف جاي من صفّ الفيد، والكاتب بيأكّده من المتن نفسه: لو المتن فيه اتهام أو وفاة أو
# حادثة، بيرتفع لدرجة 3 حتى لو الصف قال غير كده. الدرجة المجهولة بتقع على 3 (الأشد) — الغلط في
# الاتجاه الآمن بيرفض مقال، والغلط في الاتجاه التاني بينشر اتهام بمصدر واحد.
BUCKET_GATE = {
    "direct": "درجة 1 — خبر مباشر: مصدر شغال واحد مسمّى بالاسم في النص كفاية، ولازم يتسمّى (الوكالة باسمها أو الجهة اللي قالت).",
    "number": "درجة 2 — رقم أو إحصائية: مصدرين، إلا لو المتن نفسه هو مصدر الرقم (بيان أو تقرير منشور) فساعتها المصدر ده يكفي لو اتسمّى.",
    "accusation": "درجة 3 — اتهام أو وفاة أو حادثة: مصدرين إلزاميًا، ومصدر واحد مش كفاية مهما كان. لو الوقايع فيها مصدر واحد بس، اكتب INSUFFICIENT.",
    "opinion": "درجة 4 — رأي أو تحليل: مش خبر. اكتب INSUFFICIENT.",
}
BUCKET_ALIASES = {
    "direct": "direct", "news": "direct", "خبر": "direct", "مباشر": "direct",
    "number": "number", "numbers": "number", "stat": "number", "statistic": "number", "رقم": "number", "إحصائية": "number",
    "accusation": "accusation", "death": "accusation", "incident": "accusation", "اتهام": "accusation", "وفاة": "accusation", "حادثة": "accusation",
    "opinion": "opinion", "analysis": "opinion", "رأي": "opinion", "تحليل": "opinion",
}


def bucket_of(row):
    """The row's grade. Unknown grades fall to the strictest one on purpose (see BUCKET_GATE)."""
    raw = str((row or {}).get("source_bucket") or (row or {}).get("classification") or "").strip().lower()
    return BUCKET_ALIASES.get(raw, "accusation")


PROMPT = """أنت كاتب صحفي عربي في موقع إخباري. اكتب مقالًا واحدًا عن الخبر التالي.

## الوقايع (هي مصدرك الوحيد)
{facts}

## العنوان
{title}

## المصدر الأصلي
{source}

## القواعد — كل واحدة منها شرط، ومخالفتها تُلغي المقال
1. اكتب من الوقايع دي بس. أي معلومة مش موجودة فيها ممنوعة، حتى لو أنت عارفها.
2. الطول من {minw} إلى {maxw} كلمة. لو الوقايع مش كفاية تكتب {minw} كلمة بلا حشو، اكتب كلمة واحدة بس: INSUFFICIENT
3. **كل جملة فيها رقم أو ادعاء لازم يكون فيها مصدر مسمّى**: «وفقًا لرويترز» · «قالت وزارة الصحة» · «بحسب بيان الشركة». الهدف إن نص الجُمل على الأقل فيها مصدر مسمّى.
4. **كل الأرقام اللي في الوقايع تفضل زي ما هي بالحرف** — نفس الرقم ونفس الوحدة. متقرّبش ومتغيّرش.
5. **صفر جملة منقولة من المصدر.** أعد صياغة كل جملة بكلماتك. لو جملة طلعت شبه الأصل، أعد كتابتها.
6. عربي فصيح صحفي. مش عامية، ومش ترجمة حرفية، ومش كلام رسمي جاف.
7. ممنوع الحشو: «جدير بالذكر» · «في سياق متصل» · «لماذا يهم» · «تجدر الإشارة» · «وفي الختام».
8. ممنوع أي زاوية أو تعليق على الخبر نفسه («زاوية على رأس كل دقيقة» وأمثالها). الخبر يتكتب، مش يتسوّق.
9. البنية: **ليد من سطرين** (إيه اللي حصل · مين · امتى · فين) — بعدين المتن — بعدين سطر واحد في الآخر بالشكل: «المصدر: {source} — {url}».
10. الوكالات تتسمى باسمها: رويترز · فرانس برس · أسوشيتد برس. لو الخبر مش من وكالة، اسمي الجهة اللي قالته.
11. **بوابة المصادر للدرجة دي:** {bucket_rule}
    راجع الدرجة من الوقايع قبل ما تكتب: لو فيها اتهام أو وفاة أو حادثة، خلّيها درجة 3 حتى لو الدرجة اللي فوق دي أقل. ولو الوقايع مش كفاية لبوابة الدرجة، اكتب كلمة واحدة بس: INSUFFICIENT — متكتبش الخبر بمصدر ناقص.

## المخرجات
المقال بس، من غير أي مقدمة ولا تعليق ولا علامات كود."""


class WriterUnavailable(Exception):
    """No key, or the service refused the key. The caller skips the page and says why."""


class WriterFailed(Exception):
    """The call was made and did not come back usable (network, quota, bad body)."""


def build_prompt(row, facts, source_name=None, source_url=None):
    src = source_name or re.sub(r"^www\.", "", re.sub(r"^https?://", "", row.get("source_url") or "").split("/")[0])
    url = source_url or row.get("source_url") or ""
    fact_lines = "\n".join("- %s" % f for f in facts)
    return PROMPT.format(facts=fact_lines, title=row.get("title_ar") or "", source=src,
                         url=url, minw=MIN_WORDS, maxw=MAX_WORDS,
                         bucket_rule=BUCKET_GATE[bucket_of(row)])


def _post(prompt, key, model, timeout):
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.6, "maxOutputTokens": 4096},
    }).encode("utf-8")
    req = urllib.request.Request(ENDPOINT % model, data=body, method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "ignore")[:400]
        if e.code in (400, 401, 403):
            raise WriterUnavailable("HTTP %d: %s" % (e.code, detail))
        raise WriterFailed("HTTP %d: %s" % (e.code, detail))
    except Exception as e:
        raise WriterFailed("%s: %s" % (type(e).__name__, e))


def _text(doc):
    try:
        parts = doc["candidates"][0]["content"]["parts"]
        return "".join(p.get("text") or "" for p in parts).strip()
    except Exception:
        return ""


def write_article(row, facts, source_name=None, key=None, model=None, timeout=120):
    """Return {"paragraphs": [...], "words": n, "source_line": str} or None for INSUFFICIENT.

    Raises WriterUnavailable when there is no key or the key is refused, WriterFailed when the call
    was made and came back unusable. The caller treats all three as "no page", with a different
    printed reason for each, so a missing key never looks like a model that cannot write.
    """
    key = key or os.environ.get("GEMINI_API_KEY")
    if not key:
        raise WriterUnavailable("GEMINI_API_KEY is not set")
    if not facts:
        return None
    doc = _post(build_prompt(row, facts, source_name), key, model or DEFAULT_MODEL, timeout)
    text = _text(doc)
    if not text:
        raise WriterFailed("empty candidate text")
    if re.search(r"\bINSUFFICIENT\b", text):
        return None
    text = re.sub(r"^```[a-z]*\s*|\s*```$", "", text).strip()
    paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n|\n", text) if p.strip()]
    words = len(" ".join(paras).split())
    if words < MIN_WORDS * 0.8:
        # The model was told the floor and answered short anyway: that is a refusal, not a draft.
        return None
    return {"paragraphs": paras, "words": words,
            "source_line": "المصدر: %s — %s" % (source_name or "", row.get("source_url") or "")}
