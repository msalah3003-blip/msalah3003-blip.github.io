#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""to_editorial.py — تحويل سجل المحتوى المستخرج لصيغة سجلات التحرير (editorial/*.json).

الصيغة دي هي اللي gen.py بيقراها (نفس عقد التسليم): slug, field, published_at, image{...},
langs.ar{title, dek, body, numbers, quote, angle, context, sources}.

    python3 tools/to_editorial.py --content src/content.json --out src/editorial
"""
import argparse
import json
import os
import sys

FIELD = {"تقنية": "tech", "اقتصاد": "money", "علوم": "science", "عالم": "world",
         "مصر": "egypt", "ثقافة": "culture", "رياضة": "sport"}
AR = {v: k for k, v in FIELD.items()}
MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو',
          'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']


def human(iso):
    try:
        d = __import__("datetime").datetime.fromisoformat(iso)
        return f"{d.day} {MONTHS[d.month-1]} {d.year}"
    except Exception:
        return iso


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--content", default="src/content.json")
    ap.add_argument("--out", default="src/editorial")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    stories = json.load(open(args.content, encoding="utf-8"))
    n = 0
    for a in stories:
        rec = {
            "slug": a["slug"],
            "title_hash": "",
            "field": FIELD.get(a["section"], "world"),
            "score": 0,
            "published_at": a["published"],
            "published_human": human(a["published"]),
            "image": {
                "src": f"img/{a['slug']}-1200.webp",
                "alt": a.get("alt", ""),
                "credit": a.get("caption", ""),
                "license": a.get("license", "wikimedia-commons"),
                "source_page": a.get("caption_url", ""),
            },
            "langs": {"ar": {
                "title": a["title"],
                "dek": a["dek"],
                "body": a.get("paras") or [],
                "numbers": [{"label": k, "value": v} for k, v in (a.get("numbers") or [])],
                "quote": ({"text": a["quote"].get("text", ""),
                           "speaker": a["quote"].get("cite_text", ""),
                           "outlet": a["quote"].get("cite_outlet", ""),
                           "url": a["quote"].get("cite_url", ""),
                           "lead": a["quote"].get("qlead", ""),
                           "meaning": a["quote"].get("qmean", "")} if a.get("quote") else {}),
                "angle": a.get("angle", ""),
                "context": a.get("context") or [],
                "sources": a.get("sources") or [],
            }},
            "sensitive": bool(a.get("sensitive")),
        }
        with open(os.path.join(args.out, a["slug"] + ".json"), "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
        n += 1
    print(f"كتبت {n} سجل تحريري في {args.out}")


if __name__ == "__main__":
    sys.exit(main())
