# body_source_unreachable — الـ١٣ صفحة: تقسيم مقيس (١ يناير ٢٠٢٧)

**المصدر:** `ala-ras-build/data/gate-failures.json`، `at = 2027-01-01T11:27:36Z`، صفوف
`problem = body_source_unreachable:*` = ١٣ صف.
**القياس:** طلب GET واحد لكل مصدر معلن (UA كروم ١٣١، مهلة ١٥ ثانية)، 13:38–13:40 EET،
من جهاز الوكيل. **مش فيتشر البناء** — فـ«مردود ٢٠٠ دلوقتي» ≠ «البناء قدر يجيبه».

## الحالة ١ — مصدر بيرد 403 (حماية بوتس): ٧ صفحات
| الصفحة | المصدر اللي رد 403 |
|---|---|
| instapay-2027-fees-no-increase-20-egp-cap | marsad.app |
| java-earthquake-6-1-revised-6-0 | alkhaleej.ae |
| jwst-red-eyes-pair-lensed-early-galaxy | phys.org · iflscience.com |
| nsa-names-encryption-algorithms-ai-risk | nsa.gov · bleepingcomputer.com |
| nvidia-139-deals-2026-beyond-chips | mobtada.com |
| trend-education-ministry | moe.gov.eg ×٣ |
| saudi-health-flu-icu-unvaccinated-9-in-10 | al-madina.com |

بند مؤجل (main، ١/١): «قراءة بالمتصفح» — نفس قاعدة `riyadhair.com`. **مش إصلاح، تسجيل.**

## الحالة ٢ — كل مصادرها بترد ٢٠٠ دلوقتي: ٦ صفحات
adhd-two-brain-neurotypes-centile-study · al-hilal-al-nassr-derby-190-matches-history ·
baby-sitters-club-40-years-250-titles · eu-russian-lng-import-ban-12-percent-2026 ·
trend-كيف-يغير-الحمل-دماغ-المرأة · uae-new-year-2027-holiday-january-1

يعني إما فشل عابر في دورة، أو فشل استخراج (صفحة JS / قراءة جزئية). **الاسم في البوابة
بيخلط «الموقع بيحجب الفيتشر» بـ«الفيتش فشل الدورة دي»** — وده اللي بيخلي الرقم ١٣ مش
تشخيص.

## الحالة ٣ — سجل بلا مصادر معلنة: **صفر** (تصحيح)
أول قياس قالي إن `saudi-health-flu-icu-unvaccinated-9-in-10` بلا مصادر. **غلط:**
السجل عايش جوه `ala-ras-build/editorial/_legacy-2026-12-23.json` (قايمة، مش أوبجيكت
تحت `editorial/*.json`)، ومسحي كان بيقرا الأوبجيكتات بس. عنده ٣ مصادر معلنة
(`al-madina.com` = 403 · `spa.gov.sa` = 200 · `okaz.com.sa` = 200)، والـ403 بتاعه
`al-madina.com`. فبقى في الحالة ١، والحالة ٣ = صفر.

السجل ده قديم مسترجع: `_legacy: true` · `_recovered_from: 68964582^` · `_field_source: main 2026-12-25`
(68964582 = «drop the old-design pages…»، 24/12، مؤلفه `instinct`). الملف عدّله بعد كده
١٢٣ و«عالم واحد» في 30/12.

## سجل التصحيحات
- أول مسح رجّع `UnicodeEncodeError` لرابطين (kooora · youm7) — عيب في سكربتي (عربي مش
  percent-encoded)، مش عيب فيهم. بعد الترميز: 200 و200.
