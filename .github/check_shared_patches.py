#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_shared_patches.py — هل الباتشات اللي اتدفعت لسه في الملفات المشتركة؟

2026-12-28 19:32 (A-03): النهاردة، تلات مرات، ملف مشترك اتنكتب من نسخة أقدم فمسح باتش كان
شغال على اللايف. كل مرة محدش عرف غير لما رقم على اللايف رجع لورا:
  · `ala-ras-build/gen.py` — بلوك `page-sections` (اتمسح ١٨:٥٥، اتعاد ١٨:٥٥)
  · `ala-ras-build/gen.py` — استثناء الترند من الخلاصة (اتمسح مرتين: ١٩:٢٩ و١٩:٣٢)
  · `ala-ras-build/tools/render_design.py` — جدول الأقسام ٢٥-ج (اتمسح ١٩:٢٩)
الملفات دي بتتكتب بكاملها من نسخة محلية، فأي نسخة قديمة عند أي وكيل بتمسح شغل حد تاني بصمت.
الفحص ده بيخلّي المسح يبان في ثانية: كل باتش ليه علامة، والعلامة الغايبة = فشل التشغيل.

  python3 .github/check_shared_patches.py            # فحص
  python3 .github/check_shared_patches.py --list     # العلامات وأماكنها
"""
import sys

# (الملف، العلامة، إيه اللي بيتكسر لو غابت)
MARKERS = [
    ('ala-ras-build/gen.py', 'page-sections: %d صفحة مصنّفة',
     'خريطة الأقسام مش بتتكتب — الجدول والتصنيف بيقعوا'),
    ('ala-ras-build/gen.py', 'elif feed_age is not None and feed_age > 2 * EXPECTED_INTERVAL',
     'حالة status.json بترجع ok والفيد قديم — البوابة اللي المفروض تنبّه بتطمّن'),
    ('ala-ras-build/gen.py', '_feed_recs',
     'مقالات الترند بترجع لخلاصة الأخبار'),
    ('ala-ras-build/tools/render_design.py', "counts['تصحيح']",
     'صفحة التصحيح بتختفي من جدول الأقسام'),
    ('ala-ras-build/tools/render_design.py', 'صفحات خدمة',
     'صفحات الخدمة بتختفي من مجموع الجدول'),
    ('ala-ras-build/tools/render_design.py', "'all', 'en'",
     'فهرس النسخ الإنجليزية بيتحسب مقال — الرقم يزيد واحد'),
    ('ala-ras-build/tools/render_design.py', 'مجموع السطور هنا = عدد الصفحات المخدومة',
     'نص الجدول بيرجع يقول «سبعة أقسام» والجدول بقى تسعة سطور'),
]


def main(argv):
    if '--list' in argv:
        for path, mark, why in MARKERS:
            print('%-42s %-32s %s' % (path, mark, why))
        return 0
    missing = []
    for path, mark, why in MARKERS:
        try:
            text = open(path, encoding='utf-8', errors='ignore').read()
        except OSError:
            missing.append((path, mark, why, 'الملف مش موجود'))
            continue
        if mark not in text:
            missing.append((path, mark, why, 'العلامة مش موجودة'))
    if not missing:
        print('كل الباتشات المشتركة موجودة (%d علامة).' % len(MARKERS))
        return 0
    print('::error::%d باتش مشترك اتمسح — الملف اتكتب من نسخة أقدم' % len(missing))
    for path, mark, why, state in missing:
        print('  %s · %s · %s · %s' % (path, mark, state, why))
    print('الإصلاح: رجّع الباتش من كوميته (شوف رسالة الكوميت اللي دفعه)، وبعدين ادفع بـpush.sh.')
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
