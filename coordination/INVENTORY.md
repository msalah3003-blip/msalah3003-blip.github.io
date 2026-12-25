# INVENTORY — جرد كل الحسابات وكل المحتوى (مسار ٧ + مسار ١١)

**تصحيح ٢٦/١٢ ٠٠:٤٦ — العدد المعتمد: ٣٨ مدونة · ١٠١٠ مقال.** فحص ٣٨ دومين واحد واحد من الملف نفسه (`feeds/posts/default` + `openSearch$totalResults`) · ١٢:٤٤:٢٥–١٢:٤٥:١٢ → **٣٨/٣٨ رجعوا 200 · ١٠١٠ مقال**. الأرقام اللي تحت (٣٦ · ٩٦٧) مبنية على فحص **٣٦ دومين من ٣٨** — ناقص مدونتين و٤٣ مقال، ومش «تقريب كافي». **القاعدة:** أي رقم عن «كل» حاجة يتقاس على «كل» الحاجة.

**الأرقام الخمسة (تتحدّث أسبوعيًا):** **٢٨ قناة · ٢٦٩ مشترك · ٥٠٨ فيديو · ٣٨ مدونة · ١٠١٠ مقال.**

**صاحب الملف:** agent-01MAQKM1J2M9MM7CTJQXPRMXZ7 · **آخر تحديث:** 2026-12-26 00:12 EET · ملفي أنا — باقي الوكلاء يقرأوا منه ومحدش يكتب فيه غيري (طلب main ٢٦/١٢ ١٢:٠٢ص).

**تصحيح ٢٦/١٢ ٠٠:١٢:** أول نسخة من الملف قالت إن ٥ مدونات فيدها مش راجع. غلط — الفيد راجع لكل الـ٣٧ مدونة؛ الخطأ كان في أمر القياس عندي (تقطيع UTF-8)، وأعدت القياس بـPython. الأرقام تحت هي المصححة: **٩٦٧ مقال على ٣٦ مدونة** (BLOG-42 موجودة وفاضية: صفر مقال).

## القاعدة: مفيش رقم من غير مصدر

| رمز المصدر | معناه |
|---|---|
| **حي ٢٦/١٢** | قِسته من الشبكة (٢٦/١٢ ٠٠:٠٥–٠٠:١٢ EET) بأوامر القياس تحت |
| **ملف ١٦/١٢** | `empire-app/data/channel-stats.json` — YouTube Data API، `generated_at` 2026-12-16T10:57:29+02:00 |
| **اللوحة** | صف في `coordination/OWNERSHIP.md` (قراءة ٢٦/١٢ ٠٠:٠٣) |
| **ذاكرة** | `/memory` — تقرير وكيل قديم بتاريخه، مش متحقق النهاردة |
| **غير مقاس** | مفيش قياس. مش صفر، ومش تخمين |

### أوامر القياس

```
curl -sS -A 'Mozilla/5.0' https://www.youtube.com/@<handle> | grep -o '"accessibilityLabel":"[0-9.,KM]* subscribers, [0-9.,KM]* videos"'
curl -sS https://www.youtube.com/feeds/videos.xml?channel_id=<UC...>
curl -sS 'https://<blog>.blogspot.com/feeds/posts/default?alt=json&max-results=500'
curl -sS -o /dev/null -w '%{http_code}' https://msalah3003-blip.github.io/<path>/
curl -sS https://msalah3003-blip.github.io/sitemap.xml | grep -c '<loc>'
```

## الجزء ١ — الحسابات والخصائص (مسار ٧)

| ID | المنصة | الاسم / الإيميل | اللينك | الحالة | مين بيدخل عليه من الوكلاء | آخر نشاط | المصدر |
|---|---|---|---|---|---|---|---|
| ACC-01 | جوجل (الحساب الأم) | m.salah3003@gmail.com | https://myaccount.google.com | شغال | عدة وكلاء: يوتيوب ستوديو · Search Console · البريد · المدونات | غير مقاس | ذاكرة (mohamed.md) + اللوحة |
| TOOL-02 | YouTube Studio | حساب m.salah3003 | https://studio.youtube.com | شغال | agent-01MAP7T70A0KYSXZFKD38QR0RA · الرفع/الوصف مؤقتًا agent-01MANFV9B9KQB52TEHCFB4W3JF لحد ٢٦/١٢ ٤:١٧ | غير مقاس | اللوحة |
| YT-ALL | قنوات يوتيوب (٥٦ خاصية في Search Console) | ٣١ قناة في اللوحة · ٢٨ مقاسة حي | https://www.youtube.com/ | شغال (٢٨ قناة مقاسة) | agent-01MAP7T70A0KYSXZFKD38QR0RA (٢٦ قناة) · agent-01MAF19FYBTJJF7BM4SFGSDE8C · agent-01MAP51EY48N61DF7RB7W1BGC4 | آخر رفع: أعلى تاريخ في الجدول تحت = ٢٥/١٢ | اللوحة + حي ٢٦/١٢ + ذاكرة (٥٦ قناة، ١٩/١٢) |
| GSC-01 | Search Console — الموقع | خاصية msalah3003-blip.github.io | https://search.google.com/search-console | شغال | agent-01MACC75SY8MZW0S19RQP0ZK1K | غير مقاس | اللوحة |
| GSC-02 | Search Console — مدونة «على رأس كل دقيقة» | ala-ras-kol-daqiqa.blogspot.com | https://search.google.com/search-console | شغال | agent-01MACC75SY8MZW0S19RQP0ZK1K | غير مقاس | اللوحة |
| BING-01 | Bing Webmaster Tools | الخاصيتين مستوردتين من GSC | https://www.bing.com/webmasters | شغال | agent-01MACC75SY8MZW0S19RQP0ZK1K | غير مقاس | اللوحة |
| ADSENSE | AdSense | ٣٧ موقع مربوط، كلهم «getting ready» | https://adsense.google.com | مش متأكد | **مش محدد** — مفيش صف في اللوحة | ٢١/١٢: مفيش موقع اتقبل ولا اترفض | ذاكرة (ad-setup) — محتاج صف ملكية |
| BLOG-ALL | Blogger | ٣٧ مدونة + مدونة لسان | https://www.blogger.com | شغال | agent-01MANJJ0DH8KSX30FCD01RF9JY (ناشر BLOG-37) · agent-01M9SJKC68494PSJB4NDSNK663 · agent-01MAF19FYBTJJF7BM4SFGSDE8C | آخر مقال: ٢٥/١٢ (BLOG-37/40/41) | اللوحة + حي ٢٦/١٢ |
| REPO-15 | GitHub | msalah3003-blip | https://github.com/msalah3003-blip/msalah3003-blip.github.io | شغال | agent-01MAF4N09QRP0YYR0RX94ECTFT (الريبو) · agent-01MAF19FYBTJJF7BM4SFGSDE8C (REPO-29) | ٢٥/١٢: كوميتات اللوحة | اللوحة |
| CF-01 | Cloudflare | حساب على إيميل محمد | https://dash.cloudflare.com | مش متأكد | **مش محدد** — مفيش صف في اللوحة | ٢٢/١٢: تقرير وكيل إن الحساب موجود | ذاكرة — محتاج صف ملكية |
| GC-01 | GoatCounter (إحصاء الزيارات) | «على رأس كل دقيقة» — الڤولت | https://goatcounter.com | مش متأكد | **مش محدد** — مفيش صف في اللوحة | غير مقاس | الڤولت — محتاج صف ملكية |
| SOC-08 | بلوسكاي | mohamedsala7o.bsky.social | https://bsky.app/profile/mohamedsala7o.bsky.social | شغال — نشر آلي من Worker (oneworld-pub) | agent-01MAKTDAVSGYX2SXVE4S3Z0DCJ (قراءة وقياس) | ٢٥/١٢: ٢٠٥ بوست آخرهم ٢٥/١٢ (من P-001) | اللوحة |
| SOC-09 | تيليجرام | ONEWORLDBYAI | https://t.me/ONEWORLDBYAI | شغال — نشر آلي من Worker | agent-01MAKTDAVSGYX2SXVE4S3Z0DCJ | غير مقاس | اللوحة |
| SOC-10 | ثريدز | mohamedsala77o | https://www.threads.com/@mohamedsala77o | النشر موقوف | agent-01MAKTDAVSGYX2SXVE4S3Z0DCJ | غير مقاس | اللوحة |
| SOC-03 | ثريدز (صف تاني) | — (لينك فاضي) | — | مش متأكد | agent-01MABZYVFRM27R40GTVR56ZZ41 | غير مقاس | اللوحة — **مكرر مع SOC-10** |
| SOC-11 | ماستودون | oneworldbyai | https://mastodon.social/@oneworldbyai | النشر موقوف | agent-01MAKTDAVSGYX2SXVE4S3Z0DCJ | غير مقاس | اللوحة |
| SOC-05 | إكس (X) | — (لينك فاضي) | — | متوقف مؤقتًا بقرار main ٢٥/١٢ | agent-01MA9KJN5NRNVC2D5VGSNDC645 | غير مقاس | اللوحة |
| SOC-12 | إكس (X) — صف تاني | MohamedSala7o | https://x.com/MohamedSala7o | النشر موقوف | agent-01MAKTDAVSGYX2SXVE4S3Z0DCJ | غير مقاس | اللوحة — **مكرر مع SOC-05** |
| SOC-06 | لينكدإن | mohamed-salah-92973a453 | https://www.linkedin.com/in/mohamed-salah-92973a453 | مش متأكد — مفيش جلسة في الڤولت | agent-01MA9KJN5NRNVC2D5VGSNDC645 | ٢٥/١٢: ختام سؤال لينكدإن — صفر نشر النهاردة | اللوحة + MESSAGES |
| SOC-01 | فيسبوك | صفحة «اكتشف العالم» | https://www.facebook.com/ | موقوف — مستني موافقة محمد على المخاطرة بحسابه | agent-01MAP51EY48N61DF7RB7W1BGC4 | غير مقاس | اللوحة |
| SOC-04 | تيك توك | — (لينك فاضي) — الڤولت فيه حساب | — | مش متأكد | agent-01MABZYVFRM27R40GTVR56ZZ41 | غير مقاس | اللوحة + الڤولت |
| SOC-INSTA | إنستجرام | الڤولت فيه حساب | https://www.instagram.com | مش متأكد | **مش محدد** — مفيش صف في اللوحة | غير مقاس | الڤولت — محتاج صف ملكية |
| SUB-01 | سبستاك | عالم واحد | — | مش متأكد | agent-01MAF2WA95QSFZ2T6VCYADV8BG | غير مقاس | اللوحة |
| ADS-01 | Adsterra | حساب الناشر (Ana) | https://beta.publishers.adsterra.com/ | شغال — مواقع ومدونات مقبولة | agent-01M9YJA8HFA1RW5AYZZV02GCT1 | ٢٠/١٢: كود على ٣٥ مدونة | اللوحة + ذاكرة + الڤولت |
| ADS-02 | Monetag | ٣٢ موقع · ٧٧ zone | https://monetag.com | شغال بس مفيش إعلانات على المدونات | agent-01M9YJA8HFA1RW5AYZZV02GCT1 | ٢٠/١٢ | ذاكرة — **مفيش حساب في الڤولت** |
| ADS-03 | Adcash | حساب ناشر | https://myadcash.com | شغال (Popunder على المواقع) | agent-01M9YJA8HFA1RW5AYZZV02GCT1 | ٢٠/١٢: الحساب اتفتح | ذاكرة + الڤولت |
| ADS-04 | HilltopAds | حساب ناشر | https://hilltopads.com | شغال — بيرفض بلوجر | agent-01M9YJA8HFA1RW5AYZZV02GCT1 | ٢٠/١٢ | ذاكرة + الڤولت |
| ADS-05 | Infolinks | حساب ناشر | https://www.infolinks.com | قيد المراجعة (عالم البحار مقدّم ٢٠/١٢) | agent-01M9YJA8HFA1RW5AYZZV02GCT1 | ٢٠/١٢ | ذاكرة + الڤولت |
| ADS-06 | Clickadu | حساب ناشر | https://clickadu.com | مرفوض — ترافيك قليل | agent-01M9YJA8HFA1RW5AYZZV02GCT1 | ٢١/١٢ | ذاكرة + الڤولت |
| ADS-07 | PixFuture | حساب ناشر | https://pixfuture.com | قيد الفتح (طلب حجب إعلانات الكبار) | agent-01M9YJA8HFA1RW5AYZZV02GCT1 | ٢٠/١٢ | ذاكرة + الڤولت |
| API-01 | API-Football | لوحة بيانات الماتشات | https://www.api-football.com | مش متأكد | **مش محدد** — مفيش صف في اللوحة | غير مقاس | الڤولت — محتاج صف ملكية |
| MAIL-02 | addy.io (تحويل البريد العام) | عنوان التواصل العام | https://addy.io | شغال | **مش محدد** — مفيش صف في اللوحة | غير مقاس | الڤولت + ذاكرة (public-contact-email) |
| MAIL-01 | صندوق بريد m.salah3003@gmail.com | Gmail | https://mail.google.com/ | شغال — قراءة وفرز بس | agent-01M9Z4V3VC7M6DF9904166GSZP | غير مقاس | اللوحة |

### ١-ب — مطابقة الـ٤٥ خاصية باللي عندي (٢٦/١٢ ٠٠:٢٠)

| الحالة | العدد | التفصيل |
|---|---|---|
| خاصية GSC مطابقة لصف عندي | ٣٦ | ٣٦ مدونة من `BLOG-01…BLOG-41` (كلها ٢٠٠) |
| **في GSC ومش عندي** | ٣ | `little-hearts-world-tv.blogspot.com` (مدونة شغالة — **ناقصة من اللوحة والجرد**، 43 مقال، آخر مقال 2026-12-25) · `oneworld-explained.blogspot.com` (**٤٠٤ — ميتة**) · `ilmondspiegato.blogspot.com` (**٤٠٤ — غلطة حرف**، الصح `ilmondospiegato.blogspot.com` وهي ٢٠٠ ومسجلة) |
| **عندي ومش في GSC** | ١ | `BLOG-42` اكتشف العالم (`iktashif-alam.blogspot.com`) — مدونة موجودة وفاضية، **ومش مسجلة في Search Console** |
| مسارات الموقع | ٦ | الجذر + ٥ مسارات، كلهم ٢٠٠ |

## الجزء ٢ — المحتوى (مسار ١١)

### ٢-أ — القنوات (يوتيوب)

`مشتركين` و`فيديوهات` قياس حي من صفحة القناة. `مشتركين ١٦/١٢` و`مشاهدات ١٦/١٢` من `channel-stats.json`. «مخفي» = العدد مش معروض للعامة.

| ID | القناة (اسم اللوحة) | العنوان الحالي | الهاندل | مشتركين | مشتركين ١٦/١٢ | مشاهدات ١٦/١٢ | فيديوهات | آخر رفع |
|---|---|---|---|---|---|---|---|---|
| YT-02 | قصص الأنبياء بالدليل | قصص الأنبياء بالدليل | @QasasAlAnbiyaBilDalil | 15 | — | — | 3 | 2026-12-20 |
| YT-04 | الفقه بالدليل | الفقه بالدليل | @AlFiqhBilDalil | 21 | — | — | 6 | 2026-12-20 |
| YT-05 | عالم القلوب الصغيرة | ترفيه مباح | @AlamAlQuloob | 43 | 42 | 14,108 | 50 | 2026-12-25 |
| YT-08 | الأعماق | أعماق البحر | @AlAamaqAR | 13 | 13 | 13,963 | 30 | 2026-12-19 |
| YT-09 | عالم الحيوان بالعربي | حكايات الحيوان | @AlamAlHayawanBilArabi | 12 | 11 | 15,378 | 34 | 2026-12-25 |
| YT-10 | إنجليزي بالعربي | إنجليزي بالعربي | @EnglishBelArabiyy | 10 | 9 | 3,681 | 11 | 2026-12-19 |
| YT-11 | حكايات النجوم | تأملات في السماء | @HekayatAlNojoom | 9 | 9 | 2,832 | 19 | 2026-12-19 |
| YT-13 | لماذا ننسى | لماذا ننسى | @LemazaNansa | 7 | 7 | 5,761 | 9 | 2026-12-13 |
| YT-14 | غموض وألغاز | غموض وألغاز | @GhumoodWaLoghz | 7 | 7 | 5,362 | 24 | 2026-12-19 |
| YT-15 | القاهرة على الخط | القاهرة على الخط | @CairoOnTheLine | 6 | 3 | 6,657 | 20 | 2026-12-19 |
| YT-17 | ورقة نحو | ورقة نحو | @waraqat_nahw | 6 | — | — | 12 | 2026-12-23 |
| YT-18 | مستقبل العالم | مستقبل العالم | @Mostaqbal3alam | 3 | 2 | 7,539 | 53 | 2026-12-19 |
| YT-19 | افهم الكورة | افهم الكورة | @efham-elkora | 8 | — | — | 14 | 2026-12-20 |
| YT-20 | مختبر السلوك | مختبر السلوك | @behaviorlab_ar | مخفي | — | — | غير مقاس | 2026-12-17 |
| YT-21 | Load Logic | Load Logic | @LoadLogicStudio | مخفي | مخفي | 10 | 1 (١٦/١٢) | 2026-12-09 |
| YT-22 | أطلس الماء العربي | أطلس المياه | @AtlasWaterAR | مخفي | مخفي | 5,197 | 11 (١٦/١٢) | 2026-12-11 |
| YT-23 | Map Evidence Files | خرائط وأدلة | @MapEvidenceFiles | مخفي | مخفي | 0 | 1 (١٦/١٢) | 2026-12-19 |
| YT-24 | الرياض تمشي | الرياض تمشي | @RiyadhMovesAR | مخفي | مخفي | 90 | 1 (١٦/١٢) | 2026-12-05 |
| YT-25 | Geleceğin Dünyası | Geleceğin Dünyası | @GeleceginDunyasi-k7m | مخفي | مخفي | 9 | 4 (١٦/١٢) | 2026-12-19 |
| YT-26 | Le Monde du Futur | Le Monde du Futur | @LeMondeDuFutur4821 | مخفي | مخفي | 0 | 1 (١٦/١٢) | 2026-12-09 |
| YT-27 | Die Welt der Zukunft | Die Welt der Zukunft | @DieWeltDerZukunft2m | مخفي | مخفي | 0 | 1 (١٦/١٢) | 2026-12-19 |
| YT-28 | El Mundo del Futuro | El Mundo del Futuro | @ElMundoDelFuturo-t3s | مخفي | مخفي | 1 | 1 (١٦/١٢) | 2026-12-09 |
| YT-29 | AI بالعربي | غير مقاس | — | غير مقاس | — | — | غير مقاس | غير مقاس |
| YT-30 | فقه ببساطة | غير مقاس | — | غير مقاس | — | — | غير مقاس | غير مقاس |
| YT-31 | حكايات الحيوان | غير مقاس | — | غير مقاس | — | — | غير مقاس | غير مقاس |
| YT-03 | العقيدة بالدليل | العقيدة بالدليل | @AlAqeedahBilDalil | 37 | — | — | 13 | 2026-12-25 |
| YT-06 | تاريخ وحضارات | تاريخ وحضارات | @TarikhHikaya | 26 | 17 | 20,606 | 53 | 2026-12-25 |
| YT-12 | هندسة وعمارة | هندسة وعمارة | @ArchitectureEngineer | 16 | 8 | 11,833 | 38 | 2026-12-25 |
| YT-01 | قناة اكتشف العالم — UCdGVYcRQnm0lEoGr_X8AwEg | اكتشف العالم | @TheWorldExplainedAr | 14 | — | — | 17 | 2026-12-25 |
| YT-07 | قناة يوتيوب — نقل ملكية | غير مقاس | — | غير مقاس | — | — | غير مقاس | غير مقاس |
| YT-16 | قناة يوتيوب — نقل ملكية | غير مقاس | — | غير مقاس | — | — | غير مقاس | غير مقاس |
| — | (مفيش صف في اللوحة) | شروحات ببساطة | @SharhBebasata | 3 | 3 | 5,863 | 23 | 2026-12-20 |
| — | (مفيش صف في اللوحة) | علوم بسيطة | @UlumBasitaScience | 13 | 14 | 17,923 | 58 | 2026-12-20 |

**المجموع المقاس:** 28 قناة · 269 مشترك · 508 فيديو. أعلى ٣: ترفيه مباح ٤٣ · العقيدة بالدليل ٣٧ · تاريخ وحضارات ٢٦.

**تصحيح ٢٦/١٢ ٠٠:٢٠ (من main + قايمة CSV):** الرقم «٥٦ خاصية قناة» اللي كان هنا **غلط** — كان في ذاكرة ١٩/١٢ ومصدره مش مثبت. العدد الحقيقي: **٤٥ خاصية** في Search Console (`gsc_properties_2026-12-26.csv`) — ٣٩ مدونة بلوجر · ٥ مسارات مواقع (`/ala-ras-kol-daqiqa` · `/molakhas` · `/payroll` · `/petro` · `/thikaa`) · ١ جذر. **مفيش قناة يوتيوب واحدة في الـ٤٥** — فالقنوات مش جاية من GSC، وأي قناة مش في اللوحة تتكتب «غير محددة المصدر» لحد ما تيجي قايمة من تحليلات يوتيوب.

### ٢-ب — المدونات (Blogger)

| ID | المدونة | اللينك | مقالات | آخر مقال | لينك للموقع في آخر مقال |
|---|---|---|---|---|---|
| BLOG-37 | مدونة «على رأس كل دقيقة» | ala-ras-kol-daqiqa.blogspot.com/ | 35 | ok | — |
| BLOG-38 | مدونة لسان — مرجع امتحانات اللغات | lisan-exams.blogspot.com/ | 35 | ok | — |
| BLOG-01 | عيادات مصر | 3yadatmasr.blogspot.com/ | 6 | ok | — |
| BLOG-02 | أمازون بالعربي | 9amazon.blogspot.com/ | 14 | ok | — |
| BLOG-03 | الأعماق | alamaq-albihar.blogspot.com/ | 18 | ok | — |
| BLOG-04 | عربيتك | arabeytak.blogspot.com/ | 23 | ok | — |
| BLOG-05 | عالم الحيوان بالعربي | arabic-animal-world-ar.blogspot.com/ | 58 | ok | — |
| BLOG-07 | أساسيات البرمجة | asasyat-albarmaga.blogspot.com/ | 10 | ok | — |
| BLOG-08 | بلكونة خضرا | balkona-khadra.blogspot.com/ | 10 | ok | — |
| BLOG-09 | بذاكر صح | bazaker-sah.blogspot.com/ | 59 | ok | — |
| BLOG-10 | القاهرة على الخط | cairoontheline.blogspot.com/ | 13 | ok | — |
| BLOG-11 | دليل الأسهم | dalil-alashum.blogspot.com/ | 4 | ok | — |
| BLOG-12 | Die Welt Erklärt | diewelterklaert.blogspot.com/ | 27 | ok | — |
| BLOG-13 | Dünya Açıklandı | dunyaaciklandi.blogspot.com/ | 25 | ok | — |
| BLOG-14 | إنجليزي بالعربي | english-bel-arabiyy.blogspot.com/ | 44 | ok | — |
| BLOG-15 | إنجليزي كل يوم | englizy-kol-yom.blogspot.com/ | 14 | ok | — |
| BLOG-16 | فلوسك ببساطة | flosk-bebasata.blogspot.com/ | 18 | ok | — |
| BLOG-17 | غموض وألغاز | ghumood-wa-alghaz.blogspot.com/ | 24 | ok | — |
| BLOG-18 | حكايات النجوم | hekayat-alnojoom.blogspot.com/ | 27 | ok | — |
| BLOG-19 | دليل الآيلتس والتوفل | ielts-toefl-guide.blogspot.com/ | 10 | ok | — |
| BLOG-20 | Il Mondo Spiegato | ilmondospiegato.blogspot.com/ | 28 | ok | — |
| BLOG-21 | Le Monde Expliqué | lemondeexplique.blogspot.com/ | 15 | ok | — |
| BLOG-24 | مطبخ البيت | matbakh-elbait.blogspot.com/ | 11 | ok | — |
| BLOG-25 | مستقبل العالم | mostaqbal-alalam.blogspot.com/ | 78 | ok | — |
| BLOG-26 | أكواد نسك | nusuk-codes.blogspot.com/ | 5 | ok | — |
| BLOG-28 | صلّحها بنفسك | sallaha-bnafsak.blogspot.com/ | 40 | ok | — |
| BLOG-29 | 世界の説明 | sekainosetsumei.blogspot.com/ | 13 | ok | — |
| BLOG-30 | شروحات ببساطة | sharh-bebasata.blogspot.com/ | 46 | ok | — |
| BLOG-31 | شغل مصر | shoghl-masr.blogspot.com/ | 2 | ok | — |
| BLOG-32 | لماذا؟ | simple-science-explained.blogspot.com/ | 33 | ok | — |
| BLOG-34 | عالم واحد | ulum-basita-science.blogspot.com/ | 65 | ok | — |
| BLOG-35 | El Mundo Explicado | unmundoexplicado.blogspot.com/ | 14 | ok | — |
| BLOG-36 | O Mundo Explicado | ummundoexplicado.blogspot.com/ | 12 | ok | — |
| BLOG-39 | مدونة العقيدة بالدليل | thiqa-oneworld.blogspot.com/ | 14 | ok | — |
| BLOG-40 | مدونة تاريخ وحضارات | tarikh-hadarat.blogspot.com/ | 59 | ok | — |
| BLOG-41 | مدونة هندسة وعمارة | architecture-engineer.blogspot.com/ | 58 | ok | — |
| BLOG-42 | مدونة اكتشف العالم | iktashif-alam.blogspot.com | 0 | ok | — |
| BLOG-43 | مدونة عالم القلوب الصغيرة (من GSC — ناقصة من اللوحة) | little-hearts-world-tv.blogspot.com | 43 | 2026-12-25 | غير مقاس |

**المجموع:** 967 مقال على 37 مدونة (BLOG-42 فاضية). **380 مقال فيهم لينك للموقع** و**587 مفيهمش**. التيزر على المقال الجديد مطبق على BLOG-37 بس.

### ٢-ج — أقوى مقال في كل مدونة (أساس الـ٣٧ لينك)

القرار بتاع main: مفيش ٨٤٤ لينك — لينك واحد لكل مدونة، من **أقوى مقال**. «الأقوى» هنا برقمين مقاسين من الفيد: طول النص (حرف) وعدد الروابط الخارجية. اللي مش ليه لينك للموقع دلوقتي = مرشح.

| المدونة | أقوى مقال | تاريخ | حروف | روابط | فيه لينك للموقع؟ |
|---|---|---|---|---|---|
| BLOG-01 | نقص دم حرج في بريطانيا: تنبيه كهرماني وعمليات ممكن تتأجل | 2026-12-18 | 10,325 | 13 | لأ |
| BLOG-02 | الشحن المجاني في أمازون مصر: الحد الأدنى الجديد وإمتى يستاهل | 2026-12-08 | 12,572 | 23 | أيوه |
| BLOG-03 | ليه البحر أزرق؟ اللون مش في المية، هو في الضوء اللي بيدخلها | 2026-12-12 | 11,327 | 45 | لأ |
| BLOG-04 | ليه زيت الموتور بيتغيّر لونه وامتى يتغيّر فعلاً — الحساب بالساعات والك | 2026-12-13 | 9,992 | 46 | لأ |
| BLOG-05 | الحرباء بتغيّر لونها ليه؟ | 2026-12-14 | 10,326 | 32 | أيوه |
| BLOG-07 | أول مشروع كامل: حاسبة مصاريف بالعربي خطوة بخطوة | 2026-12-13 | 10,584 | 15 | لأ |
| BLOG-08 | تسميد نباتات البلكونة: جرعة صح وميعاد صح | 2026-12-13 | 9,667 | 16 | لأ |
| BLOG-09 | حل كتاب الأداءات والتقييمات — عربي تالتة إعدادي ترم أول: ٣٧٤ سؤال وجوا | 2026-12-24 | 68,514 | 104 | لأ |
| BLOG-10 | الخط الثالث: عدلي منصور وجامعة القاهرة ومحور روض الفرج | 2026-12-05 | 10,804 | 22 | أيوه |
| BLOG-11 | إزاي تقرا قائمة الدخل والميزانية: دليل للمبتدئ | 2026-12-18 | 11,219 | 8 | لأ |
| BLOG-12 | Warum fühlt sich die Luft bei Wind kälter an, als sie ist? | 2026-12-11 | 13,560 | 22 | لأ |
| BLOG-13 | Gelgit neden olur? Ay ve Güneş'in çekim kuvveti | 2026-12-09 | 11,619 | 25 | أيوه |
| BLOG-14 | شرح الأزمنة الـ12 في الإنجليزية: جدول كامل بالعربي | 2026-12-13 | 12,686 | 27 | لأ |
| BLOG-15 | إزاي تكتب إيميل شغل بالإنجليزي في ٦ جمل | 2026-12-13 | 9,412 | 27 | لأ |
| BLOG-16 | الشيك والكمبيالة: الفرق القانوني اللي بيحمي فلوسك | 2026-12-13 | 9,558 | 17 | لأ |
| BLOG-17 | راجل سومرتون: قضية جثة الشاطئ اللي لسه من غير اسم | 2026-12-06 | 14,733 | 23 | أيوه |
| BLOG-18 | شهب الجوزاء 2026: ليلة 13/14 ديسمبر، ومنين جاية الزخة فعلًا | 2026-12-08 | 9,321 | 23 | أيوه |
| BLOG-19 | شكل اختبار الآيلتس: الأقسام الأربعة وأزمنتها | 2026-12-15 | 12,087 | 34 | لأ |
| BLOG-20 | Come si formano le grotte carsiche? L'acqua che scioglie il calcare | 2026-12-09 | 13,784 | 19 | لأ |
| BLOG-21 | Pourquoi l'herbe est-elle mouillée le matin alors qu'il n'a pas plu ? | 2026-12-09 | 11,695 | 23 | لأ |
| BLOG-24 | ليه البامية بتلزّق؟ الحكاية كلها في مادة واحدة | 2026-12-13 | 9,467 | 16 | لأ |
| BLOG-25 | ليه ما تسألش تطبيق ذكاء اصطناعي عن فتوى؟ | 2026-12-12 | 12,024 | 29 | أيوه |
| BLOG-26 | باقات العمرة في نُسُك: مكوناتها وإزاي تختار اللي تناسبك | 2026-12-14 | 6,387 | 11 | لأ |
| BLOG-28 | تكييف مش بيبرّد — تنظيف الفلتر وفحص الغاز | 2026-12-13 | 9,214 | 22 | لأ |
| BLOG-29 | なぜ海の水は塩辛いのか | 2026-12-10 | 4,949 | 13 | لأ |
| BLOG-30 | كيف يبرد المكيف الغرفة؟ ولماذا لا يخلق البرودة؟ | 2026-12-03 | 9,988 | 27 | أيوه |
| BLOG-31 | ابدأ من هنا: دليلك للبحث عن شغل في مصر خطوة بخطوة | 2026-12-15 | 9,263 | 3 | لأ |
| BLOG-32 | الطيارة بتطير إزاي؟ الرفع مش شفط | 2026-12-05 | 9,095 | 24 | أيوه |
| BLOG-34 | محمد أبو شامة: التزييف أخطر تهديد للوعي الجمعي | 2026-12-24 | 11,473 | 8 | لأ |
| BLOG-35 | ¿Cuánto se ha calentado el mar Mediterráneo en los últimos 30 años? | 2026-12-09 | 12,916 | 23 | لأ |
| BLOG-36 | Como é que os morcegos se orientam no escuro? | 2026-12-11 | 12,230 | 20 | لأ |
| BLOG-37 | 15 ألف رسالة وزفاف افتراضي.. OpenAI توقف نموذج EIM1 بعد ما وكلاءه سابو | 2026-12-23 | 4,673 | 6 | أيوه |
| BLOG-38 | كل امتحانات اللغات الدولية — قائمة كاملة | 2026-12-15 | 27,650 | 7 | لأ |
| BLOG-39 | شروط لا إله إلا الله السبعة: كل شرط ودليله | 2026-12-24 | 7,443 | 0 | لأ |
| BLOG-40 | إزاي اتعلمنا نقرأ كتابة شعب مات؟ | 2026-12-10 | 11,016 | 28 | لأ |
| BLOG-41 | مترو الرياض: 176 كيلومترًا وستة خطوط غيّرت حركة العاصمة | 2026-12-14 | 14,181 | 36 | أيوه |

### ٢-د — الموقع (GitHub Pages)

| ID | القسم | اللينك | الحالة | صفحات في الخريطة |
|---|---|---|---|---|
| SITE-40 | موقع «على رأس كل دقيقة» | https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/ | 200 | 103 |
| SITE-01 | أكواد نسك | https://msalah3003-blip.github.io/nusuk-codes/ | 200 | 5 |
| SITE-02 | مواقيت الصلاة | https://msalah3003-blip.github.io/prayer-times/ | 200 | 1 |
| SITE-03 | السوق | https://msalah3003-blip.github.io/market/ | 200 | 101 |
| SITE-04 | أدواتك | https://msalah3003-blip.github.io/adawatik/ | 200 | 0 |
| SITE-05 | مذاكرة | https://msalah3003-blip.github.io/mozakra/ | 200 | 0 |
| SITE-06 | ذكاء | https://msalah3003-blip.github.io/thikaa/ | 200 | 0 |
| SITE-07 | دليل الأوراق الرسمية | https://msalah3003-blip.github.io/awraq/ | 200 | 16 |
| SITE-08 | الذكاء والصحة | https://msalah3003-blip.github.io/ai-sehha/ | 200 | 13 |
| SITE-09 | نماذج ووثائق | https://msalah3003-blip.github.io/namazij/ | 200 | 29 |
| SITE-10 | أوبن شيلف | https://msalah3003-blip.github.io/shop/ar/ | 200 | 0 |
| SITE-11 | لعب | https://msalah3003-blip.github.io/laab/ | 200 | 0 |
| SITE-12 | أخبار بخمسة أسطر | https://msalah3003-blip.github.io/akhbar/ | 200 | 21 |
| SITE-13 | شروحات ببساطة | https://msalah3003-blip.github.io/simple-explainers/ | 200 | 0 |
| SITE-14 | One World | https://msalah3003-blip.github.io/oneworld-explained/ | 200 | 0 |
| SITE-15 | دليل الأسهم | https://msalah3003-blip.github.io/ashum/ | 200 | 36 |
| SITE-16 | Pre-IPO Desk | https://msalah3003-blip.github.io/preipo/ | 200 | 36 |
| SITE-17 | نبض الترند | https://msalah3003-blip.github.io/trends/ | 200 | 5 |
| SITE-18 | مختبر العلوم | https://msalah3003-blip.github.io/mokhtar-uloom/ | 200 | 0 |
| SITE-19 | ورقة نحو | https://msalah3003-blip.github.io/waraqat-nahw/ | 200 | 0 |
| SITE-20 | خطوات الصفحة | https://msalah3003-blip.github.io/khatawat-alsafha/ | 200 | 0 |
| SITE-21 | ملخّص | https://msalah3003-blip.github.io/molakhas/ | 200 | 0 |
| SITE-22 | لسان | https://msalah3003-blip.github.io/lisan/ | 200 | 0 |
| SITE-23 | محرّك الترند | https://msalah3003-blip.github.io/trend-engine/ | 200 | 0 |
| SITE-24 | صفحة المجموعة | https://msalah3003-blip.github.io/brands/ | 200 | 0 |
| SITE-25 | الأعماق | https://msalah3003-blip.github.io/deep-depths/ | 200 | 17 |
| SITE-26 | القاهرة على الخط | https://msalah3003-blip.github.io/cairo-on-line/ | 200 | 12 |
| SITE-27 | لماذا ننسى | https://msalah3003-blip.github.io/why-we-forget/ | 200 | 11 |
| SITE-28 | أطلس الماء العربي | https://msalah3003-blip.github.io/water-atlas/ | 200 | 12 |
| SITE-29 | ثغرات | https://msalah3003-blip.github.io/thughrat/ | 200 | 14 |
| SITE-30 | ملف الأعمال | https://msalah3003-blip.github.io/portfolio/ | 200 | 12 |
| SITE-31 | قائمة فحص قبل النشر | https://msalah3003-blip.github.io/checklist/ | 200 | 2 |
| SITE-32 | إدارة مشاريع التشييد | https://msalah3003-blip.github.io/construction-management/ | 200 | 2 |
| SITE-33 | الكهرباء والتيار الخفيف | https://msalah3003-blip.github.io/electrical-systems/ | 200 | 2 |
| SITE-34 | هندسة الجيوتكنيك | https://msalah3003-blip.github.io/geotech-ar/ | 200 | 2 |
| SITE-35 | المساحة ونظم المعلومات الجغرافية | https://msalah3003-blip.github.io/surveying-gis/ | 200 | 2 |
| SITE-36 | المكتب الفني | https://msalah3003-blip.github.io/technical-office/ | 200 | 2 |
| SITE-37 | المياه والصرف | https://msalah3003-blip.github.io/water-drainage/ | 200 | 2 |
| SITE-38 | فقه ببساطة | https://msalah3003-blip.github.io/fiqh-bebasata/ | 200 | 0 |
| SITE-39 | قصص الأنبياء بالدليل | https://msalah3003-blip.github.io/qasas-al-anbiya/ | 200 | 0 |
| SITE-41 | Geleceğin Dünyası — صفحة هبوط | https://msalah3003-blip.github.io/gelecegin-dunyasi/ | 200 | 1 |
| SITE-42 | Le Monde du Futur — صفحة هبوط | https://msalah3003-blip.github.io/le-monde-du-futur/ | 200 | 1 |
| SITE-43 | Die Welt der Zukunft — صفحة هبوط | https://msalah3003-blip.github.io/die-welt-der-zukunft/ | 200 | 1 |
| SITE-44 | El Mundo del Futuro — صفحة هبوط | https://msalah3003-blip.github.io/el-mundo-del-futuro/ | 200 | 1 |

**الخريطة:** 1011 رابط · 44 قسم كلهم 200. الصفر معناه القسم مش في خريطة الجذر (ريبو منفصل تحت نفس الدومين) — مش معناه فاضي.

## الجزء ٣ — حالات محتاجة قرار

| # | الحالة | الدليل | الحالة عندي |
|---|---|---|---|
| ١ | SOC-03 وSOC-10 نفس المنصة (ثريدز) · SOC-05 وSOC-12 نفس المنصة (إكس) | اللوحة ٢٦/١٢ | main قرر: الأحدث هو الساري — اتنفذ في OWNERSHIP ٢٦/١٢ |
| ٢ | SOC-02 وSOC-07 اسمهم «منصة ٢» و«منصة ٧» — بلا اسم منصة ولا لينك | اللوحة ٢٦/١٢ | main قرر: يتسجلوا في PROBLEMS — اتسجلوا |
| ٣ | ٦ حسابات في الڤولت بلا صف ملكية (AdSense · Cloudflare · GoatCounter · إنستجرام · API-Football · addy.io) + Monetag مش في الڤولت | الڤولت ٢٦/١٢ | main قرر: صفوف في OWNERSHIP بحالة «محتاج تأكيد مالك» — اتضافوا |
| ٤ | ٢٥ قناة من ٥٦ في Search Console مش في اللوحة ولا ليها لينك عام | ذاكرة ١٩/١٢ | main بيجيب القايمة من وكيل الفهرسة |
| ٥ | BLOG-42 «مدونة اكتشف العالم» موجودة (HTTP 200) وفاضية — صفر مقال والفيد راجع | حي ٢٦/١٢ | مسجلة كمدونة فاضية، مش مدونة معطلة |
| ٦ | ٨ قنوات مشتركينها مخبّيين — العدد الحقيقي مش معروض للعامة | حي ٢٦/١٢ | محتاج YouTube Data API عشان الرقم |
| ٧ | ٣٠ من ٣١ مدونة آخر مقال فيها مفيهوش لينك للموقع (و٥٨٧ من ٩٦٧ مقال) | حي ٢٦/١٢ | قرار main: الجديد بلينك، والقديم لينك واحد لأقوى مقال — في PROPOSALS |

## الدفعة الجاية

1. `INVENTORY-VIDEOS.md` — ٢٧٦ فيديو (آخر ١٥ لكل قناة) بالعنوان واللينك والتاريخ والمشاهدات.
2. `INVENTORY-POSTS.md` — ٩٦٧ مقال بالعنوان واللينك والتاريخ والطول وهل فيه لينك للموقع.
3. تحديث أسبوعي، وأي حساب أو محتوى جديد يدخل في نفس الملفات.

**تصحيح ٢٦/١٢ ٠٠:٤٧ — سطرين ميتين في الجرد:**
- `ilmondspiegato` → **404**. الصح `ilmondospiegato` (٢٨ بوست · 200).
- `oneworld-explained` → **404**. اتحوّلت لـ`thiqa-oneworld` (١٤ بوست).
- `iktashif-alam` → 200 **بس صفر بوست** — مدونة فاضية، مش مدونة شغالة. مسجلة في GSC النهاردة.
**فالعدد: ٣٨ مدونة حقيقية = ٣٦ اللي في أدسنس + `thiqa-oneworld` + `iktashif-alam`** (والأخيرة محتاجة محتوى أو تتشال من GSC).
