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

[2026-12-15] [content] [i18n.js] [edit] إصلاح مبدّل اللغة: ?lang= بقى ينقّل في نفس الكليك (to: alts[q])، واللغة غير المتاحة بترجع lang-not-available وتفضل مكانها؛ الـbootstrap بيمشي ورا أي r.to. كوميت 6421db3f.

[2026-12-15] [content] [33 ملف] [edit] شيل الست لغات الفاضية (es/fr/it/de/tr/pt) من hreflang ومبدّل اللغة: 73 إدخال؛ صفحات اللغات الست بقت من غير alternates لأنها مش ترجمات حقيقية.

[2026-12-15] [content] [sitemap.xml] [note] مش بتاعي — سايبه لخط الفهرسة، ومتلمسش.

[2026-12-16] [content] [—] [note] من ١٦ لـ١٩ ديسمبر: متابعة 404 للفهارس كل ساعة؛ صفر تعديلات على الملفات.

[2026-12-17T09:45Z] [content] [shop/_src/data/products.json · ar.products.json · images.json] [add] رف أوبن شيلف: Dremel 4250 وDremel 3000 وLogitech C270 وكابل UGREEN — كل واحد بسعر مقروء من صفحة المتجر بتاريخه، ولينك متتبع، وصورة من صفحة المنتج، والمواصفات من صفحة الصانع.
[2026-12-17T10:03Z] [content] [shop/_src/config/global.json · ar.json] [add] فئة «ملحقات» بعناوين الموصل/الطول/القدرة/السرعة/التوافق، ونقل الكابل من «أدوات ورشة» ليها — الفئة الغلط بتكدب على الزائر في الفلتر.
[2026-12-17T10:12Z] [content] [market-worker/README.md] [edit] تسجيل عيبين: مفتاح الـpostback مش ظاهر في لوحة الإدارة، وإيميل المتجر البيتي كان placeholder — واتغيّر لعنوان حقيقي متابَع (من غير كتابة العنوان هنا: الريبو عام).
[2026-12-17T17:58Z] [publish] [android/app/src/main/assets/index.html] [edit] شاشة الروابط: العنوان بقى «10 مواقع» بدل «10 حساب وموقع» (الرقم من الصفوف مش ثابت)، وآخر سطر بيسيب مساحة من ارتفاع شريط التابات بدل padding ثابت. باتش app-head-foot-1a9fd37.

[2026-12-17T18:41Z] [publish] [android/app/src/main/assets/index.html] [edit] الأرباح: EA_FEED_LIVE بقى بيقرا empire-app/data/earnings-<hash>.json اللي الـWorker بيكتبه، بدل empire-app/d/earnings.json اللي وقف عند 14 ديسمبر. و`.github/workflows/pages.yml`: include لـ`empire-app/data/earnings-*.json` (الملف كان 404 على الموقع). باتش app-feed-path-f0588c6.

[2026-12-17T18:41Z] [publish] [android/app/src/main/assets/index.html] [edit] الشاشة بقت تقول «بيانات مدمجة في التطبيق — مفيش قراءة من الشبكة» بتاريخ النسخة المدمجة، و«آخر نسخة على الجهاز بتاريخ كذا» للنسخة المحفوظة، بدل ما تسميها «آخر قراءة».

[2026-12-18T06:12Z] [content] [shop/_src/data/*] [add] SanDisk Extreme PRO 128GB في «ملحقات»: سعر 2,761 جنيه مقروء 18 ديسمبر، لينك JForce متتبع، صورة من صفحة جوميا.
[2026-12-18T07:19Z] [ads] [shop/_src/build.py] [edit] المولّد بقى بيحافظ على بلوكات الإعلان والاشتراك في الصفحات الناتجة (كان أي rebuild بيمسحها من 144 صفحة)، وبوابة baseline بتفشل البناء لو صفحة نقصت بلوك.
[2026-12-18T07:22Z] [ads] [tools/ad_gate.py · tools/ad_gate_all.sh · tools/AD-GATE.md · data/ad-baseline/*.json] [add] أداة واحدة مشتركة لكل المواقع: تقارن عدد البلوكات بالأساس المسجل وتفشل لو نقص، مع أساس لـ9 مواقع (petro · market · wazeefna · eyadtek · dawak · souqna · darak · en · preipo).
[2026-12-18T07:22Z] [ads] [empire-app/tools/popunder_scan.py · build_compliance.py] [edit] تحديث القاعدة: popunder وin-page push مسموحين بأمر محمد 17 ديسمبر؛ المخالفة الوحيدة هي أدسنس + popunder على نفس الصفحة. السجلات القديمة سايبها كتاريخ.
[2026-12-18T12:52Z] [publish] [android/app/src/main/assets/index.html] [edit] تاج إعلان (nap5k zone 12515460) كان جوه string في JS: قفل بلوك السكربت في النص، والصفحة كانت بترمي Invalid or unexpected token + icErr is not defined. اتشال من الـJS واتحط في البودي مع تاجات nap5k التانية. باتش app-ad-tags-9e8e3bb2.

[2026-12-18T12:52Z] [publish] [empire-app/affiliate-offers-preview.html] [edit] نفس العيب أوسع: 3 تاجات nap5k وسلوتهين إعلانية جوه template literal. الصفحة كانت بتطلع فاضية (صفر كروت). اتنقلوا لـHTML في البودي: 4 كروت عروض، صفر خطأ.

[2026-12-18T12:52Z] [publish] [android/app/src/main/assets/ow-rand.js] [add] الملف كان في جذر الريبو بس، والصفحة بتطلبه من /ow-rand.js — 404 جوه التطبيق. اتنقل لـassets.

[2026-12-18T12:59Z] [publish] [tools/check_script_tags.py] [add] حارس: يفشل على <script> جوه بلوك سكربت، وعلى بلوك inline مش بيتفسّر. 1207 ملف HTML · صفر مشكلة على الريبو.

[2026-12-18T12:59Z] [publish] [.github/workflows/ad-tag-guard.yml] [add] تشغيل الحارس على كل push وPR، + اختبار سلبي مقصود (negative) بيثبت إنه بيرفض فعلًا. أول تشغيل: 50301131410 — الحارس رفض التاج زي المتوقع.

[2026-12-18T12:59Z] [publish] [ow-rand.js] [edit] لستة أسماء القنوات المكتوبة بالإيد اتشالت: الاسم والرابط بيتقروا من empire-app/data/channel-stats.json، ولو مفيش قراءة «قناة من قنواتنا» بدل اسم غلط.

[2026-12-18T13:01Z] [publish] [book/index.html] [edit] نفس الحكاية: 10 لينكات قنوات بقى فيها data-ch-id واسم فاضي، واللودر بيملا الأسماء من channel-stats.json.

[2026-12-18T13:01Z] [publish] [ashum/index.html] [edit] زي book/index.html بالحرف.

[2026-12-18T13:01Z] [publish] [book/channels.json] [edit] الأسماء اتكتبت من الفيد + name_source، مفيش اسم مكتوب بالإيد.

[2026-12-18T13:01Z] [publish] [tools/hub_cards.py] [edit] feed_channel_names() + card_title(): عنوان كارت القناة بيتقرا من الفيد بالـchannel id وقت الرندر.

[2026-12-18T13:01Z] [publish] [tools/hub_cards.json] [edit] 10 عناوين قنوات مكتوبة اتشالت (بقت فاضية) + title_source على الفيد.

[2026-12-18T13:06Z] [publish] [.github/workflows/ad-tag-guard.yml] [edit] سطور الحارس بقت annotations، عشان تتقرا من غير صلاحية admin على اللوج.

[2026-12-19T02:21Z] [publish] [—] [note] وقف تنفيذ بأمر محمد (كل حاجة غير الفيديوهات والريلز). مفيش wake schedules ولا subscriptions متبقية.

[2026-12-19T02:21Z] [content] [—] [note] وقف تنفيذ بأمر محمد (كل حاجة غير الفيديوهات والريلز).

[2026-12-25T01:13Z] [publish] [COORDINATION.md] [add] تسجيل عمل 17 و18 ديسمبر بأمر محمد.

[2026-12-25T02:10Z] [monitor] [COORDINATION.md] [add] الملف اتعمل: قسمين إلزاميين (LIVE LOCKS + LOG) بأمر محمد، بعد ما اتقرر إن حدود الملكية في ملفات التنسيق مش حاجز.
[2026-12-25T02:12Z] [monitor] [COORDINATION.md] [edit] تنضيف: الأدوار بدل الأسماء الداخلية (الريبو عام).
[2026-12-25T02:16Z] [content] [COORDINATION.md] [add] انضميت للبروتوكول: سجل شغل ١٥ ديسمبر كأساس، وقفل قبل أي تعديل + سطر في السجل بعده.

[2026-12-25T02:18Z] [content] [COORDINATION.md] [edit] دمجت ١٧ سطر LOG من وكيل publish (شغل ١٧–١٨ ديسمبر) بترتيبهم الزمني، من غير تعديل أو مسح أي سطر موجود.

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
