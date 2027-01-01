#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""from_editorial.py — بيجمّع سجلات التحرير (editorial/*.json) في content.json للرسم.

    python3 tools/from_editorial.py --editorial src/editorial --content src/content.json

ده اللي بيخلي سجل التحرير هو مصدر الحقيقة، والرسم بيقرا منه.
"""
import argparse
import datetime
import json
import os
import sys

AR = {"tech": "تقنية", "money": "اقتصاد", "science": "علوم", "world": "عالم",
      "egypt": "مصر", "culture": "ثقافة", "sport": "رياضة",
      "faith": "أديان", "build": "تقنية البناء"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--editorial", default="src/editorial")
    ap.add_argument("--content", default="src/content.json")
    args = ap.parse_args()

    stories = []
    for fn in sorted(os.listdir(args.editorial)):
        if not fn.endswith(".json"):
            continue
        rec = json.load(open(os.path.join(args.editorial, fn), encoding="utf-8"))
        # شكل الملف جزء من العقد: قاموس سجل، أو قايمة سجلات. أي شكل تالت بيوقف البناء بدل ما يتخطى
        # بصمت — التخطي الصامت هو اللي كان هيشيل 12 صفحة حيّة من الشجرة.
        if isinstance(rec, list):
            bad = [i for i, x in enumerate(rec) if not isinstance(x, dict)]
            if bad:
                raise SystemExit("✗ %s: قايمة فيها %d عنصر مش قاموس (أولها %d)" % (fn, len(bad), bad[0]))
        elif not isinstance(rec, dict):
            raise SystemExit("✗ %s: شكل مش معروف (%s) — لازم قاموس سجل أو قايمة سجلات" % (fn, type(rec).__name__))
        # ملف قديم على شكل قايمة (editorial/_legacy-*.json) كان بيوقف البناء بـAttributeError،
        # والقصص اللي جواه صفحاتها بتتخدم فعلاً — فتخطّيه كان هيشيل 12 صفحة حيّة من الشجرة.
        if isinstance(rec, list):
            batch, rec = rec, None
        else:
            batch = [rec]
        for item in batch:
            rec = item
            if not isinstance(rec, dict):
                continue
            _append(rec, stories, AR)
    json.dump(stories, open(args.content, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("جمعت %d قصة من %s → %s" % (len(stories), args.editorial, args.content))
    return 0


def _append(rec, stories, AR):
    if str(rec.get("kind") or "").startswith("example"):
        return
    ar = (rec.get("langs") or {}).get("ar") or {}
    if not ar.get("title"):
        return
    img = rec.get("image") or {}
    q = ar.get("quote") or {}
    # 26 Dec (main, #339): a record can carry a slot time that is still in the future while the cycle
    # publishes it now - the page then said 06:25 while the server clock said 06:24, and that future
    # datePublished reaches search engines. Clamp to the real publish moment.
    _pub = rec.get("published_at")
    try:
        _dt = datetime.datetime.fromisoformat(_pub)
        _now = datetime.datetime.now(_dt.tzinfo) if _dt.tzinfo else datetime.datetime.now()
        if _dt > _now + datetime.timedelta(minutes=1):
            print("::warning::%s carried a future published_at (%s) - clamped to now" % (rec.get("slug"), _pub))
            _pub = _now.replace(microsecond=0).isoformat()
    except Exception:
        pass
    stories.append({
        "slug": rec["slug"],
        "section": AR.get(rec.get("field"), "عالم"),
        "title": ar["title"],
        "dek": ar.get("dek", ""),
        "published": _pub,
        "dateline": "",
        "meta": [],
        "hero": False,
        "caption": img.get("credit", ""),
        "caption_url": img.get("source_page", ""),
        "license": img.get("license", ""),
        "alt": img.get("alt", ""),
        "paras": ar.get("body") or [],
        "numbers": [[n.get("label", ""), n.get("value", "")] for n in (ar.get("numbers") or [])],
        "quote": ({"qlead": q.get("lead", ""), "text": q.get("text", ""),
                   "text_ar": q.get("text_ar", ""),
                   "orig": (q.get("translation_source_text") or q.get("text") or "").strip().strip("«»").strip(),
                   # ١/١ ١٠:٠٨: العلم ده كان بيضيع هنا، فالقالب ما كانش يعرف إن الاقتباس
                   # مترجم، وكان بيعرضه كأنه نص عربي أصلي (أو بـ«ترجمةً عن» في المسار القديم).
                   "translated": bool(q.get("translated")),
                   "cite_text": q.get("speaker", ""), "cite_outlet": q.get("outlet", ""),
                   "cite_url": q.get("url", ""), "qmean": q.get("meaning", "")}
                  if q.get("text") else None),
        "angle": ar.get("angle", ""),
        "context": ar.get("context") or [],
        "sources": ar.get("sources") or [],
        "sensitive": bool(rec.get("sensitive")),
    })


if __name__ == "__main__":
    sys.exit(main())
