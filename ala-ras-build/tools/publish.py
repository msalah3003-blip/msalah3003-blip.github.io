#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""publish.py — بوّابة المحتوى: بتفحص سجل التحرير قبل ما يدخل مجلد السجلات المنشورة.

    python3 tools/publish.py src/stories/pending/foo.json
    python3 tools/publish.py --all-pending

الشروط دي هي عقد البناء (نفس اللي build_seo --strict بيفرضه، وزيادة):
  - السلَغ [a-z0-9-] ومش مكرر
  - عنوان ≤ 90 حرف، مقدمة 110–165 حرف
  - وقت نشر ISO بتوقيت +02:00
  - مصدرين على الأقل بنطاقات مختلفة، وكل واحد بلينك وعنوان وناشر
  - فقرتين على الأقل ومتن 1000 حرف على الأقل (أرضية العمق)، وزاوية 200+ حرف
  - القسم معروف، والاقتباس منسوب بلينك
  - صورة مرخّصة (أو البديل المصمم لو مفيش)
أي شرط ناقص = مفيش إدخال.
"""
import argparse
import json
import os
import re
import shutil
import sys
from datetime import datetime
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SECTIONS = ['تقنية', 'اقتصاد', 'علوم', 'عالم', 'مصر', 'ثقافة', 'رياضة']
FIELDS = {"tech": "تقنية", "money": "اقتصاد", "science": "علوم", "world": "عالم",
          "egypt": "مصر", "culture": "ثقافة", "sport": "رياضة"}
DEPTH_FLOOR = 1000


def domain(u):
    try:
        d = urlparse(u).netloc.lower()
    except ValueError:
        return ""
    return d[4:] if d.startswith("www.") else d


def validate(rec, existing):
    ar = ((rec.get("langs") or {}).get("ar") or {})
    p = []
    slug = rec.get("slug", "")
    if not re.fullmatch(r"[a-z0-9-]{3,70}", slug or ""):
        p.append("السلَغ لازم حروف إنجليزي صغيرة وأرقام وشرطات (3–70)")
    elif slug in existing:
        p.append(f"السلَغ «{slug}» منشور قبل كده")

    if rec.get("field") not in FIELDS:
        p.append(f"القسم «{rec.get('field')}» مش من أقسام الموقع")

    title = (ar.get("title") or "").strip()
    if not title:
        p.append("مفيش عنوان")
    elif len(title) > 90:
        p.append(f"العنوان {len(title)} حرف (الحد 90)")

    dek = (ar.get("dek") or "").strip()
    if not (110 <= len(dek) <= 165):
        p.append(f"المقدمة {len(dek)} حرف (المطلوب 110–165)")

    pub = rec.get("published_at") or ""
    try:
        datetime.fromisoformat(pub)
        if not pub.endswith("+02:00"):
            p.append("وقت النشر لازم ينتهي بـ +02:00")
    except ValueError:
        p.append("وقت النشر مش ISO صحيح")

    srcs = ar.get("sources") or []
    doms = {domain(s.get("url", "")) for s in srcs if (s.get("url") or "").startswith("http")}
    if len(srcs) < 2:
        p.append(f"مصادر أقل من اتنين ({len(srcs)})")
    if len(doms) < 2:
        p.append(f"المصادر على نفس النطاق ({', '.join(sorted(doms))}) — لازم نطاقين مستقلين")
    for s in srcs:
        if not (s.get("url") or "").startswith("http"):
            p.append(f"مصدر بلينك غلط: {s.get('url')}")
        if not s.get("title"):
            p.append(f"مصدر من غير عنوان: {s.get('url')}")
        if not s.get("outlet"):
            p.append(f"مصدر من غير اسم ناشر: {s.get('url')}")

    body = [x for x in (ar.get("body") or []) if x and x.strip()]
    if len(body) < 2:
        p.append(f"فقرات أقل من اتنين ({len(body)})")
    depth = sum(len(x) for x in body)
    if depth < DEPTH_FLOOR:
        p.append(f"متن {depth} حرف — أقل من أرضية العمق ({DEPTH_FLOOR})")
    for i, x in enumerate(body):
        if len(x) < 60:
            p.append(f"الفقرة {i+1} قصيرة ({len(x)} حرف)")

    if len((ar.get("angle") or "").strip()) < 200:
        p.append(f"الزاوية {len((ar.get('angle') or '').strip())} حرف — لازم تحليل مكتوب (200+)")

    q = ar.get("quote") or {}
    # main, 2026-12-26 23:32: a quote is required only when a source actually carries one. A gate
    # that forces a quotation gets one invented, and an invented quote is the one mistake nobody
    # can walk back. A piece with no quote must say so plainly, in the body, in one line.
    if not q.get("text"):
        said = any(("اقتباس" in x or "تصريح" in x) and ("مفيش" in x or "لا يوجد" in x or "من غير" in x)
                   for x in body)
        if not said:
            p.append("مفيش اقتباس ومفيش سطر بيقول إن المصادر مبتقولش تصريح مباشر")
    if q.get("text"):
        if not (q.get("url") or "").startswith("http"):
            p.append("اقتباس من غير لينك مصدر")
        if not (q.get("speaker") or "").strip():
            p.append("اقتباس من غير صاحبه")
        if not (q.get("lead") or "").strip() or not (q.get("meaning") or "").strip():
            p.append("اقتباس من غير سياق (lead/meaning)")

    img = rec.get("image") or {}
    if img.get("src"):
        if not img.get("license"):
            p.append("صورة من غير ترخيص مكتوب")
        if not os.path.exists(os.path.join(ROOT, "site", img["src"])):
            p.append(f"الصورة مش موجودة على القرص: {img['src']}")

    if "sensitive" not in rec:
        p.append("حقل sensitive مطلوب (true/false) — بيوقف الإعلانات في الصفحات الحساسة")

    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stories", nargs="*")
    ap.add_argument("--all-pending", action="store_true")
    ap.add_argument("--editorial", default=os.path.join(ROOT, "src", "editorial"))
    ap.add_argument("--pending-dir", default=os.path.join(ROOT, "src", "stories", "pending"))
    args = ap.parse_args()

    os.makedirs(args.editorial, exist_ok=True)
    existing = {f[:-5] for f in os.listdir(args.editorial) if f.endswith(".json")}

    paths = list(args.stories)
    if args.all_pending and os.path.isdir(args.pending_dir):
        paths += [os.path.join(args.pending_dir, f) for f in sorted(os.listdir(args.pending_dir))
                  if f.endswith(".json")]
    if not paths:
        print("مفيش قصص", file=sys.stderr)
        return 2

    ok, bad = 0, 0
    for path in paths:
        rec = json.load(open(path, encoding="utf-8"))
        problems = validate(rec, existing)
        if problems:
            bad += 1
            print(f"✗ {os.path.basename(path)}")
            for x in problems:
                print("   - " + x)
            continue
        dest = os.path.join(args.editorial, rec["slug"] + ".json")
        shutil.copyfile(path, dest)
        existing.add(rec["slug"])
        ok += 1
        print(f"✓ {rec['slug']} — دخل السجل التحريري")
        done = os.path.join(ROOT, "src", "stories", "published")
        os.makedirs(done, exist_ok=True)
        os.replace(path, os.path.join(done, os.path.basename(path)))

    print(f"\n{ok} قصة دخلت · {bad} مرفوضة · السجلات: {len(existing)}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
