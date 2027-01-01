# من بيكتب أي ملف

سطر واحد لكل ملف، عشان مايبقاش فيه ملف بكاتبين. الكاتب الواحد بيمنع إن رقمين يكتبوا فوق بعض ويتراجع.

| الملف | الكاتب | القرّاء |
|---|---|---|
| `channel-stats.json` | **خط التطبيق** (قراءة يوتيوب كل ساعة) | محرك الفجوات، التطبيق |
| `channel-stats-history.json` | **محرك التطوير** (بيضيف قراءة كل ما `channel-stats.json` يتجدد) | محرك الفجوات |
| `gaps.json` · `gap-runs.json` | **محرك الفجوات** (gapscan) | أي قارئ، التطبيق |
| `stages.json` | خط التطبيق | التطبيق |
| `evolution.json` | محرك التطوير (evolution_writer) | محرك الفجوات |
| `plan2.json` | **خط التطبيق** (بناء كل ساعة) | التطبيق |
| `q-96d876d3…/queue-blogs.json` | **خط التطبيق** (بناء كل ساعة، الباني بيكتبه في مجلد الخطة مباشرة) | التطبيق |
| `q-96d876d3…/queue-social.json` | **خط الإنتاج** (مولّد من `/status` بتاع الـWorker؛ الحسابات السوشيال اللي بتنشر فعلًا) | خط القوانين (عدّ الحسابات)، التطبيق |
| `q-96d876d3…/queue-manual.json` | **خط التطبيق** (`build_queue_manual.py`، بيتبني كل ساعة مع باقي الخط) — صف لكل منصة بنصها من منشور منشور فعلًا | التطبيق (شاشة الطابور ← «النشر اليدوي») |
| `property-publications.json` | **خط التطبيق** (قراءة فيدات بلوجر العامة كل ساعة) | التطبيق |
| `channels-registry.json` | **خط التطبيق** (فحص حياة القنوات كل ساعة) | التطبيق |
| `numbers-history.json` | **خط التطبيق** (لقطة واحدة كل يوم بتوقيت القاهرة، من `channel-stats.json`) | التطبيق |
| `data/published.json` | **خط الإنتاج** (بيكتب صف وقت الرفع) + **`empire-app/tools/build_published_ledger.py`** كـbackfill من YouTube RSS، idempotent بالـ`video_id` | التطبيق (قسم الفيديو) |
| `empire-app/data/trends/production.json` | **خط المحتوى** (`empire-app/tools/trend-app.py`) — ملف الإنتاج الكامل للتريندات | التطبيق |
| `data/published.json` · `data/trends/latest.json` · `data/trends/demand_list.json` · `data/trends/audience_map.json` · `empire-app/data/trends.json` · `empire-app/f/5ff76c8a…/p.json` | **خط المحتوى** (`empire-app/tools/trend-app.py` و`trends-build.sh`) | التطبيق |
| `empire-app/data/compliance.json` · `empire-app/status/register.json` | **خط الالتزام** (`empire-app/tools/build_compliance.py`) | التطبيق، بوابة الالتزام |
| `empire-app/data/earnings-415645e6…json` | **خط الأرباح** (`.github/workflows/earnings.yml` بيشغّل `.github/earnings/refresh_earnings.py` يوميًا) — متاح/غير متاح بس، **مفيش مبلغ ولا عملة في الملف ده**، والسكربت بيرفض يكتب لو مبلغ عدّى | التطبيق (شاشة الأرباح) | — **كاتب مؤقت من 28/12/2026: خط الأرصدة (agent-01M9WA5S2SKFH8622PZ1ED7GJ7)** بعد ما كرون الـWorker وقف؛ يرجع لصاحب الـWorker أول ما الكرون يشتغل.
| `empire-app/status/plan4.json` | **خط التطبيق** (`empire-app/tools/build_plan4.py`) — ممنوع يتلمس من غير أمر | التطبيق |
| `empire-app/data/products.json` | **خط المتجر** (`shop/_src/build.py`) | التطبيق، المتجر |
| `empire-app/data/plan.json` | **خط التطبيق** (مراجعة أرقام الخطة كل 12 ساعة) | التطبيق |
| `empire-app/data/affiliate-offers-6cc1e86d….json` · `empire-app/data/audience.json` · `empire-app/data/display-shape.json` · `empire-app/data/plan-83498b2b.json` · `empire-app/data/requests-8b1f2c6d….json` · `empire-app/latest.json` · `empire-app/status/dev-plan.json` · `empire-app/villa/outputs.json` · `empire-app/villa/refs.json` | **مكتوب بإيد** — مرجع أو بيان مُدخل بإيد، ومفيش نافذة تجديد عليه | التطبيق |
| `quality-gate.json` | **خط النشر** (`empire-app/tools/build_quality_gate.py`) — فحوص حقيقية بس: الفحوص الذاتية للبوابة، سينتاكس الشاشات، علامات التسريب، القيم القديمة، والريبو مقابل شجرة البناء. الفحص اللي مش بيشتغل بيتكتب `not_running` وليه، مش `pass` | شاشة النظام في التطبيق |
| `articles.json` | **خط النشر** (`tools/build_articles_ledger.py`، من خرائط الموقع) | `feed.js`، خط التطبيق |
| `data/posts/feed.json` · `data/posts/today.json` · `data/production-line.json` | **خط النشر** (وركفلو `publishing.yml` على كل push، من فيدات بلوجر العامة) | التطبيق، خط التطبيق |
| `stages.json` (المرحلة 5) | **خط التطبيق** — السوشيال من `/status` بتاع الناشر، والمقالات من `data/posts/feed.json` | التطبيق |

**قاعدة:** الأساس واحد للرقمين — مجموع مشاهدات الفيديوهات المنشورة، مش رقم القناة الإجمالي. أي كاتب جديد لازم يكتب نفس الأساس أو يسمّي أساسه في الملف.

**ملفات اتشالت من الـserved (13 ديسمبر):** `q-…/queue-facebook.json` و`queue-social.json` — الفعل بيحصل في Worker الناشر و`/status` بتاعه هو السجل؛ `queue-youtube.json` — الرفع مقروء من YouTube RSS مباشرة؛ `queue-manual.json` — 3 صفوف بإيد من 9 ديسمبر. **رجع 13 ديسمبر بأمر من المالك:** التصميم الجديد إن البوست بيتجهّز في صف جوه التطبيق ومحمد بينشره بإيده، فبقى ليه كاتب (`build_queue_manual.py`) وبيتنشر مع خط التطبيق. القاعدة القديمة («ملف بلا كاتب بيتشال») لسه سارية على غيره. `data/pageviews/blogs.json` اتشال (13 ديسمبر): مفيش شاشة بتقراه، وأرقام الزيارات نفسها محتاجة توكن مش متاح. القاعدة: الملف اللي الفعل اللي بيوصفه بيحصل في مكان تاني بيتشال، ومش بياخد كاتب.


**قاعدة البوابات (13 ديسمبر، من حادثة run 49066364563):** أي بوابة جديدة تتحط في مسار النشر بتشتغل الأول في وضع «بلّغ بس» لدورة كاملة، وبعدها بس تتقفل. بوابة بتقفل من أول يوم بتقفل الشغل اللي المفروض تحميه. والفحص بيتحط بعد النشر والكوميت، مش قبله، وبيتخطى لو النشر نفسه اتخطى.

**فحص آلي:** خط التطبيق بيراجع كل ساعة إن الملفات اللي كتبها فعلاً هي نفسها الملفات المخصّصة له في الجدول، وأي ملف كتبه ومش في الجدول، أو ملف في الجدول ومش هو اللي كتبه، بيتبلّغ.

**درس مسجّل:** أي جرد بيصنّف الملفات بالبحث عن اسمها بيدي نتيجة غلط، لأن الكود أحيانًا بيبني المسار من متغيّر. اقرأ الكود اللي بيكتب، مش اسم الملف.

**قاعدة الدمج (13 ديسمبر):** أي ملف **بيتولّد من كود** ما بيتدمجش — بيتولّد من جديد بعد الرفض (`rebase --abort` أو reset، ثم أعِد التوليد، ثم commit جديد، ثم push). وأي ملف **مكتوب بإيد** بيتدمج بـ`git pull --rebase`. السبب: حلقة إعادة محاولة على ملف مولّد بتلفّ على conflict مش بتتحل — run 49094586119 عمل ٥ محاولات كلها فشلت بـ`Pulling is not possible because you have unmerged files`، يعني كانت محاولة واحدة مكرّرة خمس مرات.
