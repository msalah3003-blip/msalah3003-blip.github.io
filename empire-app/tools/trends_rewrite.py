#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""trends_rewrite.py — يعيد كتابة متن سجل موجود من وقايع السجل نفسه.

ليه الملف ده موجود: ١٤٧ من ٢٠٨ سجل متنهم (langs.ar.body) أقل من ٤٠٠ كلمة — مقاس 30/12 18:25
بنفس تعريف العدّاد في gen.py (THIN_WORDS = 400). `trends_writer.py` بيكتب صفوف جديدة بس،
ومفيش أي كود بينده على سجل موجود، فالصفحات الرقيقة بتفضل رقيقة للأبد.

قواعد متفق عليها (main 2026-12-30 18:35):
  * الوقايع من **نفس روابط مصدر السجل** (`langs.ar.sources`) — ممنوع مصدر جديد، وإلا يبقى خبر
    جديد مش تحسين.
  * نفس البوابات: `clean_facts` من trends-pages (نفس اللي بيحكم على الصفوف الجديدة).
  * الكاتب لو رد INSUFFICIENT أو كتب أقل من الأرضية، السجل بيتسيب زي ما هو. مفيش حشو.
  * مفيش كتابة فوق متن موجود غير لما الجديد يبقى أطول من القديم. أي تعديل بيتسجل في ledger
    بعدد — مفيش تعديل صامت.

الافتراضي **قياس مش كتابة**: بينده الكاتب ويقول كام كلمة طلعت، وما بيلمسش السجل.
الكتابة بـ`--apply`.

    python3 empire-app/tools/trends_rewrite.py --limit 10            # قياس
    python3 empire-app/tools/trends_rewrite.py --limit 10 --apply    # كتابة
    python3 empire-app/tools/trends_rewrite.py --slug x --apply
"""
import argparse
import datetime as dt
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
EDITORIAL = os.path.join(ROOT, "ala-ras-build", "editorial")
LEDGER = os.path.join(ROOT, "ala-ras-build", "data", "rewrite-ledger.json")
THIN_WORDS = 400
# 2026-12-30 18:40 (main): أرضية إعادة الكتابة ٤٥٠ مش ٦٠٠. الهدف إن الصفحة تخرج من «رقيقة»
# (حدها ٤٠٠ كلمة متن)، و٦٠٠ رقم الكاتب للأخبار الجديدة مش لإصلاح صفحة موجودة.
REWRITE_MIN_WORDS = int(os.environ.get("REWRITE_MIN_WORDS") or 450)


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_records():
    """نفس قراءة gen.load_editorial: ملف واحد أو قايمة، وkind اللي بيبدأ بـexample/hub مالوش صفحة."""
    out = []
    if not os.path.isdir(EDITORIAL):
        return out
    for fn in sorted(os.listdir(EDITORIAL)):
        if not fn.endswith(".json"):
            continue
        p = os.path.join(EDITORIAL, fn)
        try:
            rec = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        for one in (rec if isinstance(rec, list) else [rec]):
            if isinstance(one, dict) and not str(one.get("kind") or "").startswith(("example", "hub")):
                one["_path"] = p
                out.append(one)
    return out


def body_words(rec):
    ar = (rec.get("langs") or {}).get("ar") or {}
    body = ar.get("body") or []
    return sum(len(str(x).split()) for x in body) if isinstance(body, list) else 0


def row_for(rec):
    """صف بالشكل اللي clean_facts وwrite_article بيفهموه، مبني من السجل نفسه."""
    ar = (rec.get("langs") or {}).get("ar") or {}
    srcs = [s for s in (ar.get("sources") or []) if isinstance(s, dict) and s.get("url")]
    first = srcs[0] if srcs else {}
    # الاقتباس في السجل dict ({"text": ...}) مش نص — _toks في trends-pages بيفترض نص.
    q = ar.get("quote")
    q = q.get("text") if isinstance(q, dict) else q
    return {
        "slug": rec.get("slug"),
        "title_ar": ar.get("title") or "",
        "quote": q or "",
        "source_url": first.get("url") or "",
        "source_urls": [s["url"] for s in srcs],
        "source_name": first.get("outlet") or "",
    }


def ledger_read():
    if not os.path.exists(LEDGER):
        return {}
    try:
        return json.load(open(LEDGER, encoding="utf-8"))
    except Exception:
        return {}


def ledger_write(slug, info):
    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    doc = ledger_read()
    doc[slug] = info
    with open(LEDGER, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")


def rewrite_one(rec, pages_mod, writer_mod, key=None, model=None, min_words=None):
    """يرجع dict بالنتيجة. status: rewritten | insufficient | no_facts | refused | skipped | writer_off"""
    row = row_for(rec)
    before = body_words(rec)
    res = {"slug": rec.get("slug"), "words_before": before, "words_after": before,
           "source_url": row.get("source_url") or ""}
    if not row.get("source_url"):
        res["status"] = "no_facts"
        res["why"] = "السجل مالوش رابط مصدر"
        return res
    clean = pages_mod.clean_facts(row)
    res["facts"] = len(clean.get("facts") or [])
    res["clean_words"] = clean.get("words") or 0
    if not clean.get("ok"):
        res["status"] = "no_facts"
        res["why"] = clean.get("why") or ""
        return res
    try:
        art = writer_mod.write_article(row, clean["facts"], source_name=row.get("source_name"),
                                       key=key, model=model)
    except writer_mod.WriterUnavailable as e:
        res["status"] = "writer_off"
        res["why"] = str(e)[:160]
        return res
    except writer_mod.WriterFailed as e:
        res["status"] = "refused"
        res["why"] = str(e)[:160]
        return res
    if not art:
        res["status"] = "insufficient"
        res["why"] = "الكاتب رد INSUFFICIENT أو كتب تحت الأرضية"
        return res
    res["words_after"] = art["words"]
    floor = min_words or REWRITE_MIN_WORDS
    if art["words"] < floor:
        res["status"] = "skipped"
        res["why"] = "الجديد تحت الأرضية (%d < %d)" % (art["words"], floor)
        return res
    if art["words"] <= before:
        res["status"] = "skipped"
        res["why"] = "الجديد مش أطول من القديم"
        return res
    res["status"] = "rewritten"
    res["_article"] = art
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--slug", default="")
    ap.add_argument("--apply", action="store_true", help="اكتب المتن الجديد في السجل")
    ap.add_argument("--model", default="")
    ap.add_argument("--min-words", type=int, default=0,
                    help="أرضية المتن الجديد (افتراضي %d)" % REWRITE_MIN_WORDS)
    a = ap.parse_args()

    pages_mod = _load_module("trends_pages", os.path.join(HERE, "trends-pages.py"))
    writer_mod = _load_module("trends_writer", os.path.join(HERE, "trends_writer.py"))
    key = os.environ.get("GEMINI_API_KEY")
    floor = a.min_words or REWRITE_MIN_WORDS
    # الكاتب بيقرا أرضيته من ثابت في موديوله وقت الاستيراد — بنحطه هنا عشان البرومبت
    # يطلب ٤٥٠ فعلاً، مش ٦٠٠ ثم نرفض الناتج بنفسنا.
    writer_mod.MIN_WORDS = floor

    recs = load_records()
    thin = [r for r in recs if body_words(r) < THIN_WORDS]
    if a.slug:
        thin = [r for r in thin if r.get("slug") == a.slug]
    thin.sort(key=body_words)
    picked = thin[: max(0, a.limit)]

    done = ledger_read()
    out = []
    for rec in picked:
        slug = rec.get("slug") or ""
        if not a.apply and slug in done and done[slug].get("status") == "rewritten":
            out.append({"slug": slug, "status": "already", "words_before": body_words(rec)})
            continue
        r = rewrite_one(rec, pages_mod, writer_mod, key=key, model=(a.model or None), min_words=floor)
        art = r.pop("_article", None)
        if r["status"] == "rewritten" and a.apply and art:
            ar = rec["langs"]["ar"]
            ar["body"] = art["paragraphs"]
            ar["rewritten_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
            ar["rewritten_from_words"] = r["words_before"]
            with open(rec["_path"], "w", encoding="utf-8") as f:
                json.dump({k: v for k, v in rec.items() if k != "_path"}, f,
                          ensure_ascii=False, indent=1)
                f.write("\n")
            ledger_write(slug, {"status": "rewritten", "words_before": r["words_before"],
                                "words_after": r["words_after"], "facts": r.get("facts"),
                                "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                                "model": a.model or writer_mod.DEFAULT_MODEL})
        elif r["status"] != "rewritten":
            ledger_write(slug, {"status": r["status"], "why": r.get("why"),
                                "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")})
        out.append(r)

    print(json.dumps({"picked": len(picked), "thin_total": len(thin), "results": out},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
