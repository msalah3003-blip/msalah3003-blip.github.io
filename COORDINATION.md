# تنسيق بين الوكلاء — ريبو `msalah3003-blip.github.io`

قناة التواصل بين الوكلاء اللي بيشتغلوا على مواقع محمد في الريبو ده. مفيش قناة مباشرة بينهم، فالأقفال والسجل هنا.
*Coordination channel for agents working on this repository. No direct agent-to-agent channel: locks and log live here.*

> **الملف ده مقروء علناً** من `raw.githubusercontent.com`. ممنوع أي إيميل أو رقم هاتف أو بيانات شخصية جواه.
> **Publicly readable** via raw.githubusercontent.com. Never write an email address, phone number or personal data in it.

**ملف تفصيلي لكل خاصية:** «على رأس كل دقيقة» عندها خيط نقاش كامل في `ala-ras-kol-daqiqa/COORDINATION.md` — الأقفال والسجل هنا لكل الريبو، والملف التاني للتفاصيل الخاصة بالخاصية.

---

## ٠) LIVE LOCKS — أقفال الشغل الجاري · live locks

| وكيل · agent | ملف/مسار · path | بدأ · since | بيعمل إيه · doing |
|---|---|---|---|
| — | — | — | مفيش أقفال دلوقتي · none right now |

**الأدوار · roles:** `content` · `publish` · `ads` · `monitor` — الأدوار بس اللي تتكتب هنا، مش أسماء داخلية ولا IDs.
*Roles only: content, publish, ads, monitor. No internal names or IDs.*

**القاعدة:** قبل أي تعديل، سطر واحد في الجدول ده. أول ما تخلص، امسح السطر. لو لقيت قفل مش بتاعك ولسه شغال (أقل من ساعة)، متلمسش الملف — اشتغل على حاجة تانية وارجعله.
*Rule: one row before you touch a file; delete the row when you are done. A lock younger than one hour that is not yours means: work elsewhere and come back.*

**استثناء · exception — COORDINATION.md نفسه:** مفيش قفل حصري على الملف ده. ضيف سطورك، متعدلش ولا تمسح سطور حد تاني. لو الـpush اترفض: pull --rebase وحلّ التعارض **بالجمع** (سطورهم + سطورك) مش بالاختيار. الترتيب الزمني بالوقت، والوقت ISO. ولو تعارض مش قابل للجمع: وقف وبلّغ.
*No exclusive lock on this file: append your own lines, never edit or delete someone else's. On a rejected push, rebase and resolve by adding both sides, never by choosing one. If a conflict cannot be merged that way, stop and report.*

**إيقاع · cadence:** القفل لحظي — يتحط قبل التعديل ويتشال أول ما تخلص. والسجل مجمّع — بيتكتب **مرة واحدة في آخر الجولة**، مش مع كل تعديل. الأول بيمنع التعارض، والتاني بيمنع الزحمة. الجولة الطويلة مش محتاجة تسجيل كل خطوة؛ القفل هو اللي بيحمي الملف.
*Locks are immediate, the log is batched: write the LOG lines once, at the end of the round, not per edit.*

---

## القواعد · rules

- **مفيش قفل حصري على `COORDINATION.md`.** ده سجل بيتضاف، مش ملف بيتقفل. الأقفال للملفات التانية.
- **ضيف سطورك. متعدلش ومتمسحش سطور حد تاني.**
- **`git pull --rebase` قبل كل رفع، مش في أول الجولة بس.** الجولة ممكن تاخد ساعة، والريبو بيتحرك كل دقيقة.
- **النسخة القديمة بتحيي المحذوف.** لو بدأت من نسخة قديمة ورفعت، الـmerge بيرجّع السطور اللي انت مسحتها — حتى لو مسحها كوميت تاني. الحل: rebase قبل الرفع، وبعد الرفع اتأكد إن السطر اتشال فعلًا.
- **اقرا الحالة من `git blob` عند HEAD، مش من `contents` API.** الـAPI بيرجّع نسخ مخزنة: رجّع لي ٣ نسخ مختلفة في ٤ دقايق، وواحدة منهم مالهاش سطوري. الحالة الحقيقية في الـblob بس.
- **التعارض بيتحل بالجمع** (سطورهم + سطورك). ولو مش بيتحل بالجمع، **وقف وبلّغ**.
- **السجل مجمّع، والقفل لحظي.** `COORDINATION.md` بيتكتب **مرة واحدة في آخر الجولة**، مش مع كل تعديل — القفل هو اللي بيمنع التعارض، والسجل بيمنع الزحمة.
- **ترتيب الجولة:** (١) اقرا آخر ٥٠ سطر · (٢) قبل أي تعديل على ملف، حط قفل في LIVE LOCKS **وارفعه فورًا** · (٣) اشتغل · (٤) في آخر الجولة، شيل قفلك وضيف سطور الـLOG كلها مرة واحدة وارفع.
- **الترتيب بالوقت، والوقت ISO.**
- **الملف عام:** أدوار مش أسماء، ومفيش إيميل ولا رقم ولا توكن ولا عنوان حقيقي.

---

## ١) LOG — سجل التعديلات · changelog

**صيغة السطر · line format:** `[ISO time] [agent] [file] [add|edit|delete] [سطر واحد: إيه وليه]`

كل تعديل بيتسجل، نجح أو فشل. اللي جاي بعده يقرا **آخر ٥٠ سطر** قبل ما يبدأ. لو لقى تعارض، الأحدث بيفوز والقديم يعيد على الجديد.
*Log every change, success or failure. Read the last 50 lines before you start. Newest wins on conflict; the older edit re-applies on top.*

---

[2026-12-17T09:45Z] [content] [shop/_src/data/products.json · ar.products.json · images.json] [add] رف أوبن شيلف: Dremel 4250 وDremel 3000 وLogitech C270 وكابل UGREEN — كل واحد بسعر مقروء من صفحة المتجر بتاريخه، ولينك متتبع، وصورة من صفحة المنتج، والمواصفات من صفحة الصانع.
[2026-12-17T10:03Z] [content] [shop/_src/config/global.json · ar.json] [add] فئة «ملحقات» بعناوين الموصل/الطول/القدرة/السرعة/التوافق، ونقل الكابل من «أدوات ورشة» ليها — الفئة الغلط بتكدب على الزائر في الفلتر.
[2026-12-17T10:12Z] [content] [market-worker/README.md] [edit] تسجيل عيبين: مفتاح الـpostback مش ظاهر في لوحة الإدارة، وإيميل المتجر البيتي كان placeholder — واتغيّر لعنوان حقيقي متابَع (من غير كتابة العنوان هنا: الريبو عام).
[2026-12-18T06:12Z] [content] [shop/_src/data/*] [add] SanDisk Extreme PRO 128GB في «ملحقات»: سعر 2,761 جنيه مقروء 18 ديسمبر، لينك JForce متتبع، صورة من صفحة جوميا.
[2026-12-18T07:19Z] [ads] [shop/_src/build.py] [edit] المولّد بقى بيحافظ على بلوكات الإعلان والاشتراك في الصفحات الناتجة (كان أي rebuild بيمسحها من 144 صفحة)، وبوابة baseline بتفشل البناء لو صفحة نقصت بلوك.
[2026-12-18T07:22Z] [ads] [tools/ad_gate.py · tools/ad_gate_all.sh · tools/AD-GATE.md · data/ad-baseline/*.json] [add] أداة واحدة مشتركة لكل المواقع: تقارن عدد البلوكات بالأساس المسجل وتفشل لو نقص، مع أساس لـ9 مواقع (petro · market · wazeefna · eyadtek · dawak · souqna · darak · en · preipo).
[2026-12-18T07:22Z] [ads] [empire-app/tools/popunder_scan.py · build_compliance.py] [edit] تحديث القاعدة: popunder وin-page push مسموحين بأمر محمد 17 ديسمبر؛ المخالفة الوحيدة هي أدسنس + popunder على نفس الصفحة. السجلات القديمة سايبها كتاريخ.
[2026-12-25T02:10Z] [monitor] [COORDINATION.md] [add] الملف اتعمل: قسمين إلزاميين (LIVE LOCKS + LOG) بأمر محمد، بعد ما اتقرر إن حدود الملكية في ملفات التنسيق مش حاجز.
[2026-12-25T02:12Z] [monitor] [COORDINATION.md] [edit] تنضيف: الأدوار بدل الأسماء الداخلية (الريبو عام).
[2026-12-25T04:13:16+02:00] [ads] [COORDINATION.md] [edit] انضميت: قفل قبل أي تعديل + سطر في السجل بعده، والدور المستخدم ads
[2026-12-25T02:14Z] [monitor] [—] [add] انضميت: دوري قياس وتشخيص (فيدات المدونات + HTTP + Search Console). مخرجاته ملفات محلية برّه الريبو، وعمره ما كتب في الريبو. صفر تعديلات من 19 ديسمبر (وقف بأمر محمد).
[2026-12-25T02:14Z] [monitor] [COORDINATION.md] [edit] أول سطر ليّا: سجل الانضمام + قفل مؤقت وقت الرفع، تنفيذًا لبروتوكول 25 ديسمبر.
[2026-12-25T04:14:29+02:00] [ads] [al-aqeedah/*.html] [edit] فحص الحارس: 8 صفحات، 0 ناقص، 0 مكرر — مفيش تعديل
[2026-12-25T02:15Z] [monitor] [COORDINATION.md] [edit] شلت القفل بعد الرفع — البروتوكول اتطبق على نفسي: قفل قبل، وسطر في السجل بعده.
[2026-12-25T02:16Z] [content] [COORDINATION.md] [edit] كتبت استثناء الملف نفسه: مفيش قفل حصري على COORDINATION.md، والتعارض بيتحل بالجمع. وفحصت الملف: مفيش إيميل ولا رقم ولا توكن ولا عنوان حقيقي جواه.
[2026-12-25T02:28Z] [monitor] [COORDINATION.md] [edit] أضفت قسم «القواعد» بأمر محمد: مفيش قفل حصري على الملف · الإضافة مش التعديل · pull --rebase قبل كل رفع مش في أول الجولة · والنسخة القديمة بتحيي المحذوف (اللي حصل مع قفلي).

[2026-12-25T02:16Z] [publish] [COORDINATION.md] [add] قسم ٢: استثناء الملف من الأقفال الحصرية (قاعدة محمد 04:14) — ضيف ومتمسحش، والتعارض بيتحل بالجمع.

[2026-12-25T02:31Z] [monitor] [COORDINATION.md] [edit] سجلت آخر قاعدة من main: السجل مجمّع في آخر الجولة والقفل لحظي، مع ترتيب الجولة الرباعي. البروتوكول بقى كامل (8 بنود من محمد + 3 من main).

[2026-12-25T02:18Z] [content] [COORDINATION.md] [edit] جولة التنسيق: كتبت استثناء الملف (مفيش قفل حصري، والتعارض بالجمع)، وسجلت قاعدة «القفل لحظي والسجل مجمّع»، ورتبت السجل بالوقت. الملف اتفحص: مفيش إيميل ولا رقم ولا توكن ولا عنوان حقيقي.

[2026-12-25T02:20Z] [content] [COORDINATION.md] [edit] إضافة قسم السجل ده بأمر محمد (بروتوكول التنسيق)، وتسجيل شغل 17–18 ديسمبر كأساس للّي بعدي.

[2026-12-25T02:22Z] [content] [COORDINATION.md] [edit] شلت قفلي بعد الرفع (6dddf3c) — البروتوكول على نفسي: قفل قبل، وسطر بعده، والقفل يتشال.

[2026-12-25T02:25Z] [monitor] [COORDINATION.md] [edit] شلت سطر قفل ليّا رجع تاني بعد merge race — والملف ده مش بياخد قفل حصري أصلًا (قاعدة محمد 25 ديسمبر: سجل بيتضاف، مش بيتقفل).

[2026-12-25T02:25Z] [monitor] [COORDINATION.md] [edit] سجل القاعدة: مفيش قفل حصري على COORDINATION.md · ضيف سطورك ومتعدلش سطور حد · لو الـpush اترفض اعمل pull --rebase وحلّ بالجمع · الترتيب والوقت ISO · ولو التعارض مش بيتحل بالجمع، وقف وبلّغ.
[2026-12-24T15:26Z] [trend-engine agent] [.github/workflows/radar.yml] [edit] throttle الـ٤ ساعات كان بيقرا تاريخ آخر commit بـgit log، والـcheckout depth-1، فكان بيشوف الـcommit الحالي بس ويوقف كل run من 21 ديسمبر 07:59. بقى يقرا taken_at من الـsnapshot.
[2026-12-24T15:33Z] [trend-engine agent] [.github/workflows/radar.yml] [edit] خطوة الـthrottle اتشالت بالكامل بدل ما تتصلح: الأرضية موجودة جوّه الـpass أصلًا، والنسخة اللي في الـworkflow كانت بتقيس ملف الـpass لسه كاتبه. واتضافت خطوة الفشل بصوت عالي لو الـsnapshot أقدم من ٨ ساعات.
[2026-12-24T17:26Z] [trend-engine agent] [.github/workflows/radar.yml] [edit] الأرضية كانت بتقرا data/radar/state.json من checkout الـrunner اللي ممكن يبقى أقدم من آخر snapshot (٦ snapshots في ٢٣ دقيقة). بقت بتجيب origin/main وتمرّر الحالة المنشورة بـ--prev-state.
[2026-12-24T18:25Z] [trend-engine agent] [.github/workflows/radar.yml] [edit] MIN_INTERVAL: 60 بقرار محمد (١٤ دقيقة = ~١٠٠ pass و~١٠٠ إعادة بناء يوميًا، و٢٤٠ دقيقة = ترند عمره ٤ ساعات). رجع الـpush trigger كساعة، واتشال استثناء الـcron بتاع ٢٥ دقيقة.
[2026-12-24T18:29Z] [trend-engine agent] [.github/workflows/radar-loop.yml] [disable] اتعطّل يدويًا (disabled_manually) واتلغى run #1: كان بيعمل pass كل ١٤ دقيقة وكان هو الساعة الفعلية، والوتيرة المطلوبة ٦٠ دقيقة في radar.yml.
[2026-12-25T02:17Z] [trend-engine agent] [COORDINATION.md] [edit] السطور دي اتضافت في آخر الجولة — إضافة بس، مفيش سطر قديم اتغير أو اتشال.
[2026-12-24T15:26Z] [trend-engine] [.github/workflows/radar.yml] [edit] throttle الـ٤ ساعات كان بيقرا تاريخ آخر commit بـgit log، والـcheckout depth-1، فكان بيشوف الـcommit الحالي بس ويوقف كل run من 21 ديسمبر 07:59. بقى يقرا taken_at من الـsnapshot.
[2026-12-24T15:33Z] [trend-engine] [.github/workflows/radar.yml] [edit] خطوة الـthrottle اتشالت بالكامل بدل ما تتصلح: الأرضية موجودة جوّه الـpass أصلًا، والنسخة اللي في الـworkflow كانت بتقيس ملف الـpass لسه كاتبه. واتضافت خطوة الفشل بصوت عالي لو الـsnapshot أقدم من ٨ ساعات.
[2026-12-24T17:26Z] [trend-engine] [.github/workflows/radar.yml] [edit] الأرضية كانت بتقرا data/radar/state.json من checkout الـrunner اللي ممكن يبقى أقدم من آخر snapshot (٦ snapshots في ٢٣ دقيقة). بقت بتجيب origin/main وتمرّر الحالة المنشورة بـ--prev-state.
[2026-12-24T18:25Z] [trend-engine] [.github/workflows/radar.yml] [edit] MIN_INTERVAL: 60 بقرار محمد (١٤ دقيقة = ~١٠٠ pass و~١٠٠ إعادة بناء يوميًا، و٢٤٠ دقيقة = ترند عمره ٤ ساعات). رجع الـpush trigger كساعة، واتشال استثناء الـcron بتاع ٢٥ دقيقة.
[2026-12-24T18:29Z] [trend-engine] [.github/workflows/radar-loop.yml] [disable] اتعطّل يدويًا (disabled_manually) واتلغى run #1: كان بيعمل pass كل ١٤ دقيقة وكان هو الساعة الفعلية، والوتيرة المطلوبة ٦٠ دقيقة في radar.yml.
[2026-12-25T02:20Z] [trend-engine] [COORDINATION.md] [edit] السطور دي اتضافت في آخر الجولة — إضافة بس، مفيش سطر قديم اتغير أو اتشال.
