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


PLATE_WORDS = __import__("re").compile(
    r"(لوحة مصمم|لوحة تصميم|تصميم داخلي|لوحة مصمّمة|designed panel|house plate|editorial plate)")

PHOTO_WORDS = ("CC BY", "CC0", "Public domain", "Wikimedia", "Commons", "Pexels", "Unsplash",
               "Pixabay", "صورة توضيحية", "صورة لمبنى", "صورة لـ")


def credit_without_picture():
    """كريدت بيقول «صورة» والصورة اللي وراه لوحة مصممة: ده تسبيب كاذب لشخص باسمه، مش شكل.

    اللي حصل: كوميت خارجي كتب كريدت «صورة توضيحية — Harrison Keely / Wikimedia Commons» والـalt
    بيوصف مبنى، والملف على المسار كان اللوحة بتاعتي. الصفحة نسبت صورة لشخص ما أخدهاش.
    """
    site = os.path.join(ROOT, "site")
    cp = os.path.join(site, "img", "credits.json")
    credits = json.load(open(cp, encoding="utf-8")) if os.path.exists(cp) else {}
    bad = []
    for page in sorted(glob.glob(os.path.join(site, "*", "index.html"))):
        slug = os.path.basename(os.path.dirname(page))
        if slug in ("qism", "author"):
            continue
        try:
            html = open(page, encoding="utf-8").read()
        except OSError:
            continue
        cap = ""
        i = html.find("<figcaption")
        if i != -1:
            j = html.find("</figcaption>", i)
            cap = html[i:j] if j != -1 else html[i:i + 400]
        alt = ""
        m = __import__("re").search(r'<img[^>]+alt="([^"]*)"', html)
        if m:
            alt = m.group(1)
        claims_photo = any(w in cap for w in PHOTO_WORDS)
        lic = (credits.get(slug) or {}).get("license") or ""
        is_plate = ("لوحة" in lic) or ("بطاقة" in lic)
        if claims_photo and is_plate:
            bad.append((slug, "الكريدت بيقول صورة والملف لوحة", cap[:90]))
        elif claims_photo and any(w in alt for w in ("مبنى", "صورة", "المفوضية", "building")):
            # الدليل لازم يكون الملف المخدوم نفسه، مش وجود مفتاح «files» في credits.json.
            # المفتاح الناقص بيقول إن السجل مش مكتمل، مش إن الصفحة بتنسب صورة لصاحبها غلط.
            srcs = __import__("re").findall(r'<img[^>]+src="([^"]+)"', html)
            hero = ""
            for s0 in srcs:
                if "/img/" in s0 and "-b1-" not in s0 and "plate" not in s0:
                    hero = s0
                    break
            local = os.path.join(site, hero.replace("../", "").lstrip("/")) if hero else ""
            if not hero or not os.path.exists(local):
                bad.append((slug, "كريدت صورة بلا ملف صورة", cap[:90]))
    return bad


def main():
    rows = []
    # السجلات في مكانين حسب اللي بيشغّل. قبل كده البوّابة كانت بتقرا src/editorial بس، تلاقي
    # صفر، وتطبع «0 صورة مفحوصة · 0 مشكلة» — أخضر كذاب. لو مفيش سجلات خالص، البوّابة بتقف.
    paths = (sorted(glob.glob(os.path.join(ROOT, "src", "editorial", "*.json")))
             + sorted(glob.glob(os.path.join(ROOT, "editorial", "*.json"))))
    recs = []
    for p in paths:
        rec = json.load(open(p, encoding="utf-8"))
        if not isinstance(rec, dict):
            continue
        if str(rec.get("kind") or "").startswith("example"):
            continue
        recs.append(rec)
    if not recs:
        print("  ✗ مفيش سجلات اتقرأت — البوّابة مش بتفحص حاجة")
        return 1
    for rec in recs:
        img = rec.get("image") or {}
        if not img.get("src"):
            continue
        # لوحة التصميم بتتعرّف من إعلان السجل نفسه، مش من علم واحد بس: علم fallback، أو ترخيص/كريدت
        # بيقول إنها لوحة مصمّمة. البوّابة كانت بتقرا العلم بس، فسجل صحّيح (لوحة معلنة) كان بيسقط
        # بـno_source_page — وبوّابة بيسقطها سجل سليم بتعلّم الناس يتجاهلوها.
        declared = " ".join([str(img.get("license") or ""), str(img.get("credit") or "")]).lower()
        is_plate = bool(img.get("fallback")) or bool(PLATE_WORDS.search(declared))
        # الملف نفسه لازم يكون موجود: الفحص كان بيتأكد من الميتاداتا والترخيص، وسايب ملف ناقص
        # يعدّي لحد ما الفحص اليومي يلاقيه.
        for w in (400, 800, 1200):
            local = os.path.join(ROOT, "site", "img", "%s-%d.webp" % (rec["slug"], w))
            if not os.path.exists(local):
                rows.append((rec["slug"], "missing_file", os.path.basename(local)))
                break
        if is_plate:
            # اللوحة مسموحة دايمًا، بس بشرط إنها تقول إنها لوحة مش صورة: الكريدت لازم ينفي إنها لقطة،
            # وإلا تبقى صورة مجهولة المصدر بتتسمّى لوحة.
            credit_l = (img.get("credit") or "").lower()
            if not any(w in credit_l for w in ("ليست", "مش صورة", "لوحة", "تصميم", "not a photo", "plate")):
                rows.append((rec["slug"], "plate_unlabelled", "declared plate whose credit does not say it is not a photo"))
            continue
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
    # كريدت بيقول صورة والملف لوحة: تسبيب كاذب لشخص باسمه. الفحص ده على الصفحات المخدومة،
    # مش على السجل، عشان يلقط أي حد كتب فوق الصفحة بعدنا.
    # كان بيتحسب في الإجمالي ومش بيتطبع — يعني مشكلة بالسكوت. دلوقتي بيتجمع قبل الطباعة.
    rows.extend(credit_without_picture())
    # أمر main ٢٩/١٢ ١٨:١٣: «اللي في الدفعة = حاجز، والباقي = تقرير باسم صاحبه».
    # ٣٧ مشكلة في صفحات ترند قديمة كانت بتوقف دورة بتاعة حاجة تانية خالص.
    # الدفعة = السجلات اللي لسه ملهاش صفحة على الشجرة (اللي الدورة دي هتنشرها)،
    # أو الأسماء اللي في ALA_BATCH_SLUGS لو حد مرّرها.
    # ١/١ ٠٦:١٠ — الحاجز على دفعة الدورة دي بس. gates_push بيمرّر سلاجات الخريطة، ولو الخريطة
    # مالهاش سجلات بيمرّر سلسلة فاضية = «مفيش سجل في الدفعة»، بدل ما يرجع لقياس الشجرة كلها
    # فتحجز دفعة مالهاش علاقة (٣٥ مشكلة ترند كانت بتوقف كل دورة).
    batch_env = os.environ.get("ALA_BATCH_SLUGS")
    if batch_env is not None:
        batch = {x.strip() for x in batch_env.split(",") if x.strip()}
    else:
        site_dir = os.path.join(ROOT, "site")
        batch = {r.get("slug") for r in recs
                 if r.get("slug") and not os.path.isdir(os.path.join(site_dir, r["slug"]))}
    blockers = [r for r in rows if r[0] in batch]
    legacy = [r for r in rows if r[0] not in batch]
    for slug, why, extra in blockers:
        print("  ✗ %-18s %-46s %s" % (why, slug[:46], extra))
    if legacy:
        print("  · %d مشكلة في سجلات مش في الدفعة دي (تقرير، مش حاجز): %s%s"
              % (len(legacy), ", ".join(sorted({r[0] for r in legacy})[:8]),
                 " …" if len({r[0] for r in legacy}) > 8 else ""))
    print("  · %d سجل مفحوص · %d حاجز في الدفعة · %d تقرير على الشجرة"
          % (len(recs), len(blockers), len(legacy)))
    return 1 if blockers else 0


if __name__ == "__main__":
    raise SystemExit(main())
