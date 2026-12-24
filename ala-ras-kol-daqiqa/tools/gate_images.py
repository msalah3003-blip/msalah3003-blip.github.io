#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_images.py — a photo only goes live when the picture's own description names the story's entity.

The subject is read from the file's own Commons description and title, never from the search term
that found it: a search for «Cairo traffic» returned a traffic sign in Cairo, Georgia, and only the
file description could tell the difference. The story's entity is the curated img_subject_must list
on the record. A band (image.fallback) is always allowed; a photograph is not allowed without one.

    python3 tools/gate_images.py
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from caption_audit import commons_meta  # noqa: E402
import genimage  # noqa: E402  (قايمة الرفض للصور المولّدة)


def main():
    rows = []
    for p in sorted(glob.glob(os.path.join(ROOT, "src", "editorial", "*.json"))):
        rec = json.load(open(p, encoding="utf-8"))
        img = rec.get("image") or {}
        if img.get("fallback") or not img.get("src"):
            continue
        # الملف نفسه لازم يكون موجود: الفحص كان بيتأكد من الميتاداتا والترخيص، وسايب ملف ناقص
        # يعدّي لحد ما الفحص اليومي يلاقيه.
        for w in (400, 800, 1200):
            local = os.path.join(ROOT, "site", "img", "%s-%d.webp" % (rec["slug"], w))
            if not os.path.exists(local):
                rows.append((rec["slug"], "missing_file", os.path.basename(local)))
                break
        must = [m.lower() for m in (rec.get("img_subject_must") or [])]
        page = (img.get("source_page") or "").strip()
        if img.get("generated"):
            # الصورة المولّدة بتعدّي من بابين: السجل مسموح بيه، والنص اللي بيتعرض معاها بيقول
            # إنها مولّدة وليست صورة للحدث. لو أي واحد ناقص، الصورة مش بتعدّي.
            ok, why = genimage.allowed(rec["slug"], rec)
            if not ok:
                rows.append((rec["slug"], "generated_not_allowed", why))
                continue
            credit = (img.get("credit") or "")
            if genimage.MARK_GENERATED not in credit or genimage.MARK_NOT_EVENT not in credit:
                rows.append((rec["slug"], "generated_unlabelled", "generated image without the visible label"))
                continue
            blob = ((img.get("credit") or "") + " " + (img.get("alt") or "")).lower()
            if not [m for m in must if m in blob]:
                rows.append((rec["slug"], "subject_mismatch", "generated image whose text does not name the subject"))
            continue
        if not page:
            rows.append((rec["slug"], "no_source_page", "photo without a Commons page to verify"))
            continue
        if not must:
            rows.append((rec["slug"], "no_subject_terms", "photo with no curated subject terms"))
            continue
        if (img.get("license") or "").startswith(("Pexels", "Unsplash", "Pixabay")):
            # free-for-commercial stock: no Commons page, the subject check reads the record's own
            # metadata instead, which is the alt/tags the service returned with the photograph
            blob = ((img.get("credit") or "") + " " + (img.get("alt") or "")).lower()
            hit = [m for m in must if m in blob]
            if not hit:
                rows.append((rec["slug"], "subject_mismatch", "stock photo whose metadata does not name the subject"))
            continue
        meta = commons_meta(page)
        blob = (meta.get("title", "") + " " + meta.get("description", "") + " "
                + " ".join(meta.get("categories") or [])).lower()
        hit = [m for m in must if m in blob]
        if not hit:
            rows.append((rec["slug"], "subject_mismatch", (meta.get("title") or "")[:60]))
    for slug, why, extra in rows:
        print("  ✗ %-18s %-46s %s" % (why, slug[:46], extra))
    print("  · %d صورة مفحوصة · %d مشكلة" % (len(glob.glob(os.path.join(ROOT, "src", "editorial", "*.json"))) - len(rows), len(rows)))
    return 1 if rows else 0


if __name__ == "__main__":
    raise SystemExit(main())
