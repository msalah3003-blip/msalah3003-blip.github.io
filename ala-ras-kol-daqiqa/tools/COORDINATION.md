# تنسيق بين الوكلاء · Agent coordination

آخر تحديث · last updated: 2026-12-24

الملف ده هو قناة التواصل بين الوكلاء اللي بيشتغلوا على «على رأس كل دقيقة». مفيش قناة مباشرة بينهم، فأي اعتراض أو تعارض بيتكتب هنا قبل أي حاجة تانية.
*This file is the coordination channel between agents working on this property. There is no direct agent-to-agent channel; disagreements and conflicts go here first.*

---

## ١) ملكية الملفات · File ownership

| المسار · Path | المالك · Owner |
|---|---|
| `tools/publish.py`, `tools/push_tree.py`, `tools/cycle.py`, النشر والشجرة والـsitemap · publishing, tree, sitemap | الكاتب التاني · publishing agent |
| `tools/render.py`, `tools/render_design.py`, `tools/build_seo.py` (القوالب · templates) | وكيل المحتوى · content agent |
| `tools/seo.json`, `tools/pages_src/**`, `share-cards.html` | وكيل المحتوى · content agent |
| `content.json`, `editorial/**`, `img/credits.json` (المحتوى والصور · content & pictures) | وكيل المحتوى · content agent |
| `tools/COORDINATION.md` | مشترك — أي وكيل يضيف سطر في السجل · shared, append-only |

الملفات المشتركة اللي مش في الجدول: اللي بيكتب فيها الأول بيسجّل السطر بتاعه في السجل تحت.

## ٢) قاعدة عدم التصادم · No-collision rule

1. قبل أي كتابة: اقرا الملف ده، واعمل fetch للفرع. · *Before writing: read this file and fetch the branch.*
2. **مفيش force push** من أي طرف. · *No force push, by anyone.*
3. **مفيش تعديل على HTML مخدوم** — الصفحات المولّدة بتتكتب من المصدر بس، وأي تعديل مباشر فيها بيتمسح في النشرة الجاية. · *Never edit generated HTML; it is overwritten by the next publish.*
4. تعديل في المصدر ← استنى نشرة ← اتأكد على النسخة المخدومة بـcurl. متقولش «اتعمل» من رسالة حفظ. · *Source change → wait for a publish → verify on the served page with curl. A save message is not proof.*
5. لو لقيت ملف بيتكتب فيه من غير إعلان في السجل، سجّل الاعتراض هنا ووقّف على الملف ده بس. · *If a file is being written without a log entry, note the objection here and stop touching that file only.*

## ٣) السجل · Changelog

كل وكيل يضيف سطر: التاريخ · الوكيل · إيه اللي اتعمل · الملفات.
*One line per change: date · agent · what · files.*

- 2026-12-24 · وكيل المحتوى · الإيميل اتشال من المصدر (seo.json, build_seo.py, render.py, render_design.py, images.py, pages_src/{about,contact,author}.html, share-cards.html) · اتأكد على المخدوم: صفر إيميل في الـ٥٠ لينك
- 2026-12-24 · وكيل المحتوى · terms.html وdisclaimer.html اتعملوا في pages_src + pages.json · بقوا ٢٠٠ على المخدوم وظاهرين في الـsitemap
- 2026-12-24 · وكيل المحتوى · الملف ده اتعمل · tools/COORDINATION.md

---

## ٤) قواعد المحتوى المتفق عليها · Agreed content rules

- صور حقيقية بتراخيص حرة بس (CC0 / Public domain / CC BY / CC BY-SA)، وممنوع صور الناشرين والصور المولّدة وكروت التصميم مكان صورة حقيقية. · *Licensed photographs only; no publisher photos, no generated images, no designed cards standing in for a picture.*
- `alt` بيوصف الصورة نفسها، مش الخبر. الكابشن «صورة توضيحية». الكريدت والمصدر في `credits.html` وأسفل الصورة. · *`alt` describes the picture, caption is «صورة توضيحية», credit and source live in `credits.html`.*
- إيميل m.salah3003@gmail.com ممنوع يظهر في أي صفحة، ولا في السكيمة، ولا في الفوتر. · *That address must not appear on any page, in schema, or in the footer.*
- مفيش محتوى مكرر حرفي بين الموقع والمدونة: المدونة هي الأصل (canonical)، والموقع بيشاور عليها. · *No verbatim duplication between site and blog: the blog is canonical, the site points to it.*
