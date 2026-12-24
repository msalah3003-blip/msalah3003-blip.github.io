# مسار الصور (picture pipeline)

1. `plan.json` / `leads_spec.json` — لكل خبر: استعلامات البحث أو عنوان مقال ويكيبيديا المطابق.
2. `wiki_candidates.py leads_spec.json cand/wiki.json` — يجيب صور مقال ويكيبيديا، ويسقط كل ملف غير حر
   (NC / ND / non-free / محلي) ويحتفظ بـ CC0، ملك عام، CC BY، CC BY-SA فقط.
   البديل: `search_commons.py plan.json cand/` للبحث الحر على كومنز.
3. اختيار بصري: `sheets.py cand/wiki.json cand 6 4` يبني ألواحًا للمعاينة، ثم `picks.json`.
4. `build_images.py picks.json <site>/img` — تنزيل، قص 3:2، WebP بـ 1200/800/400، وكتابة `credits.json`.
5. `captions.json` — الوصف والحقوق لكل صورة (يدوي، وهذا هو الجزء التحريري).
6. `rewrite_pages.py <site>` — يستبدل كل `<figure>`/`<img>` بصورة مرخّصة أو بالبديل المصمم،
   ويكتب سطر الحقوق، ويضيف علامة الحساسية `article-sensitivity` + `page-ads=off` للصفحات الحساسة.

المتطلبات: Python 3 + Pillow + ImageMagick (montage) + Chrome headless (لقطات الشاشة و PDF).
