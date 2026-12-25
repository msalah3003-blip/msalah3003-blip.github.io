# INVENTORY — جرد كل الحسابات وكل المحتوى (مسار ٧ + مسار ١١)

**صاحب الملف:** agent-01MAQKM1J2M9MM7CTJQXPRMXZ7 · **آخر تحديث:** 2026-12-26 00:07 EET · **الملف ده ملفي أنا** — باقي الوكلاء يقرأوا منه ومحدش بيكتب فيه غيري (طلب main ٢٦/١٢ ١٢:٠٢ص).

## القاعدة: مفيش رقم من غير مصدر

| رمز المصدر | معناه |
|---|---|
| **حي ٢٦/١٢** | قِسته من الشبكة دلوقتي (الوقت: ٢٦/١٢ ٠٠:٠٥–٠٠:٠٧ EET) بأمر القياس المكتوب تحت |
| **ملف ١٦/١٢** | قراءة من `empire-app/data/channel-stats.json` (YouTube Data API، `generated_at` = 2026-12-16T10:57:29+02:00) |
| **ملف ١٨/١٢** | قراءة من `data/channel-baseline/2026-12-18.json` |
| **اللوحة** | صف في `coordination/OWNERSHIP.md` (قراءة ٢٦/١٢ ٠٠:٠٣) |
| **ذاكرة** | `/memory` — تقرير وكيل قديم بتاريخه، **مش متحقق النهاردة** |
| **غير مقاس** | مفيش قياس. مش صفر، ومش تخمين |

### أوامر القياس (تتكرر حرفيًا عشان أي وكيل يتحقق)

```
# القنوات: المشتركين والفيديوهات وآخر رفع
curl -sS -A 'Mozilla/5.0' https://www.youtube.com/@<handle> | grep -o '"accessibilityLabel":"[0-9.,KM]* subscribers, [0-9.,KM]* videos"'
curl -sS https://www.youtube.com/feeds/videos.xml?channel_id=<UC...>   # آخر رفع + عدد الفيديوهات في الفيد
# المدونات: عدد المقالات وآخر مقال ولينك الموقع
curl -sS 'https://<blog>.blogspot.com/feeds/posts/default?alt=json&max-results=1'
# الموقع: حالة كل قسم + عدد صفحاته في الخريطة
curl -sS -o /dev/null -w '%{http_code}' https://msalah3003-blip.github.io/<path>/
curl -sS https://msalah3003-blip.github.io/sitemap.xml | grep -c '<loc>'
```

## الجزء ١ — الحسابات والخصائص (مسار ٧)

`الحالة` من صف اللوحة أو من الذاكرة بتاريخها. عمود «آخر نشاط» فيه رقم بس لو مقاس؛ غير كده «غير مقاس».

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

## الجزء ٢ — المحتوى (مسار ١١)

### ٢-أ — القنوات (يوتيوب)

`المشتركين` و`الفيديوهات` قياس حي ٢٦/١٢ من صفحة القناة (`accessibilityLabel`). `مشتركين ١٦/١٢` من `channel-stats.json` للمقارنة. «مخفي» = صاحب القناة مخبّي عدد المشتركين.

| ID | القناة (اسم اللوحة) | العنوان الحالي على يوتيوب | الهاندل | مشتركين | مشتركين ١٦/١٢ | فيديوهات | آخر رفع | فيد RSS |
|---|---|---|---|---|---|---|---|---|
| YT-02 | قصص الأنبياء بالدليل | قصص الأنبياء بالدليل | @QasasAlAnbiyaBilDalil | 15 | — | — | 3 | 2026-12-20 | 3 فيديو |
| YT-04 | الفقه بالدليل | الفقه بالدليل | @AlFiqhBilDalil | 21 | — | — | 6 | 2026-12-20 | 6 فيديو |
| YT-05 | عالم القلوب الصغيرة | ترفيه مباح | @AlamAlQuloob | 43 | 42 | 14,108 | 50 | 2026-12-25 | 15 فيديو |
| YT-08 | الأعماق | أعماق البحر | @AlAamaqAR | 13 | 13 | 13,963 | 30 | 2026-12-19 | 15 فيديو |
| YT-09 | عالم الحيوان بالعربي | حكايات الحيوان | @AlamAlHayawanBilArabi | 12 | 11 | 15,378 | 34 | 2026-12-25 | 15 فيديو |
| YT-10 | إنجليزي بالعربي | إنجليزي بالعربي | @EnglishBelArabiyy | 10 | 9 | 3,681 | 11 | 2026-12-19 | 11 فيديو |
| YT-11 | حكايات النجوم | تأملات في السماء | @HekayatAlNojoom | 9 | 9 | 2,832 | 19 | 2026-12-19 | 15 فيديو |
| YT-13 | لماذا ننسى | لماذا ننسى | @LemazaNansa | 7 | 7 | 5,761 | 9 | 2026-12-13 | 9 فيديو |
| YT-14 | غموض وألغاز | غموض وألغاز | @GhumoodWaLoghz | 7 | 7 | 5,362 | 24 | 2026-12-19 | 15 فيديو |
| YT-15 | القاهرة على الخط | القاهرة على الخط | @CairoOnTheLine | 6 | 3 | 6,657 | 20 | 2026-12-19 | 15 فيديو |
| YT-17 | ورقة نحو | ورقة نحو | @waraqat_nahw | 6 | — | — | 12 | 2026-12-23 | 12 فيديو |
| YT-18 | مستقبل العالم | مستقبل العالم | @Mostaqbal3alam | 3 | 2 | 7,539 | 53 | 2026-12-19 | 15 فيديو |
| YT-19 | افهم الكورة | افهم الكورة | @efham-elkora | 8 | — | — | 14 | 2026-12-20 | 14 فيديو |
| YT-20 | مختبر السلوك | مختبر السلوك | @behaviorlab_ar | مخفي | — | — | غير مقاس | 2026-12-17 | 1 فيديو |
| YT-21 | Load Logic | Load Logic | @LoadLogicStudio | مخفي | مخفي | 10 | 1 (١٦/١٢) | 2026-12-09 | 1 فيديو |
| YT-22 | أطلس الماء العربي | أطلس المياه | @AtlasWaterAR | مخفي | مخفي | 5,197 | 11 (١٦/١٢) | 2026-12-11 | 12 فيديو |
| YT-23 | Map Evidence Files | خرائط وأدلة | @MapEvidenceFiles | مخفي | مخفي | 0 | 1 (١٦/١٢) | 2026-12-19 | 1 فيديو |
| YT-24 | الرياض تمشي | الرياض تمشي | @RiyadhMovesAR | مخفي | مخفي | 90 | 1 (١٦/١٢) | 2026-12-05 | 1 فيديو |
| YT-25 | Geleceğin Dünyası | Geleceğin Dünyası | @GeleceginDunyasi-k7m | مخفي | مخفي | 9 | 4 (١٦/١٢) | 2026-12-19 | 6 فيديو |
| YT-26 | Le Monde du Futur | Le Monde du Futur | @LeMondeDuFutur4821 | مخفي | مخفي | 0 | 1 (١٦/١٢) | 2026-12-09 | 1 فيديو |
| YT-27 | Die Welt der Zukunft | Die Welt der Zukunft | @DieWeltDerZukunft2m | مخفي | مخفي | 0 | 1 (١٦/١٢) | 2026-12-19 | 4 فيديو |
| YT-28 | El Mundo del Futuro | El Mundo del Futuro | @ElMundoDelFuturo-t3s | مخفي | مخفي | 1 | 1 (١٦/١٢) | 2026-12-09 | 1 فيديو |
| YT-29 | AI بالعربي | غير مقاس | — | غير مقاس | — | — | غير مقاس | غير مقاس | — |
| YT-30 | فقه ببساطة | غير مقاس | — | غير مقاس | — | — | غير مقاس | غير مقاس | — |
| YT-31 | حكايات الحيوان | غير مقاس | — | غير مقاس | — | — | غير مقاس | غير مقاس | — |
| YT-03 | العقيدة بالدليل | العقيدة بالدليل | @AlAqeedahBilDalil | 37 | — | — | 13 | 2026-12-25 | 13 فيديو |
| YT-06 | تاريخ وحضارات | تاريخ وحضارات | @TarikhHikaya | 26 | 17 | 20,606 | 53 | 2026-12-25 | 15 فيديو |
| YT-12 | هندسة وعمارة | هندسة وعمارة | @ArchitectureEngineer | 16 | 8 | 11,833 | 38 | 2026-12-25 | 15 فيديو |
| YT-01 | قناة اكتشف العالم — UCdGVYcRQnm0lEoGr_X8AwEg | اكتشف العالم | @TheWorldExplainedAr | 14 | — | — | 17 | 2026-12-25 | 15 فيديو |
| YT-07 | قناة يوتيوب — نقل ملكية | غير مقاس | — | غير مقاس | — | — | غير مقاس | غير مقاس | — |
| YT-16 | قناة يوتيوب — نقل ملكية | غير مقاس | — | غير مقاس | — | — | غير مقاس | غير مقاس | — |
| — | (مفيش صف في اللوحة) | شروحات ببساطة | @SharhBebasata | 3 | 3 | 5,863 | 23 | 2026-12-20 | 15 فيديو |
| — | (مفيش صف في اللوحة) | علوم بسيطة | @UlumBasitaScience | 13 | 14 | 17,923 | 58 | 2026-12-20 | 15 فيديو |

**المجموع المقاس:** 28 قناة · 269 مشترك (مجموع المقاس فقط) · 487 فيديو (مجموع عدد الفيديوهات على صفحات الـ28 قناة).

**فجوة مقاسة:** Search Console فيه **٥٦ خاصية قناة** (ذاكرة، ١٩/١٢). اللي في اللوحة **٣١ صف**، واللي ليه لينك عام **٢٨**. يعني **٢٥ قناة على الأقل** مش في أي مصدر أقدر أوصله من غير تسجيل دخول — مش هخمّن أسماءها.

### ٢-ب — المدونات (Blogger)

عدد المقالات = `openSearch:totalResults` من فيد المدونة (قياس حي ٢٦/١٢ ٠٠:٠٥). «لينك للموقع» = هل آخر مقال فيه رابط لـ`msalah3003-blip.github.io` (قرار التيزر ٢٥/١٢).

| ID | المدونة | اللينك | مقالات | آخر مقال | لينك للموقع في آخر مقال |
|---|---|---|---|---|---|
| BLOG-37 | مدونة «على رأس كل دقيقة» | ala-ras-kol-daqiqa.blogspot.com/ | 35 | 2026-12-25 | لينك للموقع |
| BLOG-38 | مدونة لسان — مرجع امتحانات اللغات | lisan-exams.blogspot.com/ | 35 | 2026-12-19 | مفيش لينك |
| BLOG-01 | عيادات مصر | 3yadatmasr.blogspot.com/ | 6 | 2026-12-18 | مفيش لينك |
| BLOG-02 | أمازون بالعربي | 9amazon.blogspot.com/ | 14 | 2026-12-12 | مفيش لينك |
| BLOG-03 | الأعماق | alamaq-albihar.blogspot.com/ | 18 | 2026-12-17 | مفيش لينك |
| BLOG-04 | عربيتك | arabeytak.blogspot.com/ | غير مقاس | — | — |
| BLOG-05 | عالم الحيوان بالعربي | arabic-animal-world-ar.blogspot.com/ | 58 | 2026-12-24 | مفيش لينك |
| BLOG-07 | أساسيات البرمجة | asasyat-albarmaga.blogspot.com/ | 10 | 2026-12-13 | مفيش لينك |
| BLOG-08 | بلكونة خضرا | balkona-khadra.blogspot.com/ | 10 | 2026-12-13 | مفيش لينك |
| BLOG-09 | بذاكر صح | bazaker-sah.blogspot.com/ | غير مقاس | — | — |
| BLOG-10 | القاهرة على الخط | cairoontheline.blogspot.com/ | 13 | 2026-12-18 | مفيش لينك |
| BLOG-11 | دليل الأسهم | dalil-alashum.blogspot.com/ | غير مقاس | — | — |
| BLOG-12 | Die Welt Erklärt | diewelterklaert.blogspot.com/ | 27 | 2026-12-15 | مفيش لينك |
| BLOG-13 | Dünya Açıklandı | dunyaaciklandi.blogspot.com/ | 25 | 2026-12-11 | مفيش لينك |
| BLOG-14 | إنجليزي بالعربي | english-bel-arabiyy.blogspot.com/ | 44 | 2026-12-19 | مفيش لينك |
| BLOG-15 | إنجليزي كل يوم | englizy-kol-yom.blogspot.com/ | 14 | 2026-12-19 | مفيش لينك |
| BLOG-16 | فلوسك ببساطة | flosk-bebasata.blogspot.com/ | 18 | 2026-12-13 | مفيش لينك |
| BLOG-17 | غموض وألغاز | ghumood-wa-alghaz.blogspot.com/ | 24 | 2026-12-10 | مفيش لينك |
| BLOG-18 | حكايات النجوم | hekayat-alnojoom.blogspot.com/ | غير مقاس | — | — |
| BLOG-19 | دليل الآيلتس والتوفل | ielts-toefl-guide.blogspot.com/ | غير مقاس | — | — |
| BLOG-20 | Il Mondo Spiegato | ilmondospiegato.blogspot.com/ | 28 | 2026-12-20 | مفيش لينك |
| BLOG-21 | Le Monde Expliqué | lemondeexplique.blogspot.com/ | 15 | 2026-12-18 | مفيش لينك |
| BLOG-24 | مطبخ البيت | matbakh-elbait.blogspot.com/ | 11 | 2026-12-17 | مفيش لينك |
| BLOG-25 | مستقبل العالم | mostaqbal-alalam.blogspot.com/ | 78 | 2026-12-24 | مفيش لينك |
| BLOG-26 | أكواد نسك | nusuk-codes.blogspot.com/ | 5 | 2026-12-14 | مفيش لينك |
| BLOG-28 | صلّحها بنفسك | sallaha-bnafsak.blogspot.com/ | 40 | 2026-12-22 | مفيش لينك |
| BLOG-29 | 世界の説明 | sekainosetsumei.blogspot.com/ | 13 | 2026-12-19 | مفيش لينك |
| BLOG-30 | شروحات ببساطة | sharh-bebasata.blogspot.com/ | 46 | 2026-12-15 | مفيش لينك |
| BLOG-31 | شغل مصر | shoghl-masr.blogspot.com/ | 2 | 2026-12-18 | مفيش لينك |
| BLOG-32 | لماذا؟ | simple-science-explained.blogspot.com/ | 33 | 2026-12-18 | مفيش لينك |
| BLOG-34 | عالم واحد | ulum-basita-science.blogspot.com/ | 65 | 2026-12-24 | مفيش لينك |
| BLOG-35 | El Mundo Explicado | unmundoexplicado.blogspot.com/ | 14 | 2026-12-18 | مفيش لينك |
| BLOG-36 | O Mundo Explicado | ummundoexplicado.blogspot.com/ | 12 | 2026-12-11 | مفيش لينك |
| BLOG-39 | مدونة العقيدة بالدليل | thiqa-oneworld.blogspot.com/ | 14 | 2026-12-24 | مفيش لينك |
| BLOG-40 | مدونة تاريخ وحضارات | tarikh-hadarat.blogspot.com/ | 59 | 2026-12-25 | مفيش لينك |
| BLOG-41 | مدونة هندسة وعمارة | architecture-engineer.blogspot.com/ | 58 | 2026-12-25 | مفيش لينك |
| BLOG-42 | مدونة اكتشف العالم | iktashif-alam.blogspot.com | لينك مش متحقق | - | - |

**المجموع المقاس:** 844 مقال على 31 مدونة (6 مدونة لينكها مش متحقق أو الفيد مش راجع).

**ملاحظة مقاسة:** 30 مدونة من 31 مقاسة، آخر مقال فيها **مفيهوش لينك للموقع** — التيزر مطبق على BLOG-37 بس.

### ٢-ج — الموقع (GitHub Pages)

الحالة = كود HTTP في ٢٦/١٢ ٠٠:٠٦. `صفحات في الخريطة` = عدد روابط `sitemap.xml` اللي تبدأ بالمسار ده.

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

**الخريطة:** 1011 رابط في `sitemap.xml` (قياس ٢٦/١٢ ٠٠:٠٦). 44 قسم في اللوحة كلهم 200.

**الصفر في «صفحات في الخريطة» معناه القسم مش في خريطة الجذر** — أقسام كتير في ريبوهات منفصلة تحت نفس الدومين (ذاكرة ١٩/١٢)، فمش معناها إن القسم فاضي.

## الجزء ٣ — حسابات ومحتوى محتاج قرار (مشكلة P لكل واحد)

| # | الحالة | الدليل | محتاج |
|---|---|---|---|
| ١ | SOC-03 وSOC-10 نفس المنصة (ثريدز) — صفين، واحد لينكه فاضي | اللوحة ٢٦/١٢ | P جديد: صف واحد يفضل |
| ٢ | SOC-05 وSOC-12 نفس المنصة (إكس) — صفين، واحد لينكه فاضي، والتاني عليه نشر موقوف | اللوحة ٢٦/١٢ | P جديد: توحيد |
| ٣ | SOC-02 وSOC-07 اسمهم «منصة ٢» و«منصة ٧» — مفيش اسم منصة ولا لينك | اللوحة ٢٦/١٢ | P جديد: تحديد المنصتين أو مسح الصفين |
| ٤ | ٦ حسابات في الڤولت مالهاش صف ملكية: AdSense · Cloudflare · GoatCounter · إنستجرام · API-Football · addy.io | الڤولت ٢٦/١٢ + اللوحة | P جديد: صف ملكية لكل واحد |
| ٥ | Monetag شغال على ٣٢ موقع ومفيش له حساب في الڤولت | ذاكرة ٢٠/١٢ + الڤولت | P جديد: تسجيل الدخول في الڤولت |
| ٦ | ٢٥ قناة من ٥٦ في Search Console مش في اللوحة ولا ليها لينك عام | ذاكرة ١٩/١٢ + اللوحة | محتاج قراءة Search Console (تسجيل دخول) أو قايمة من main |
| ٧ | BLOG-42 «مدونة اكتشف العالم» لينكها مش متحقق (iktashif-alam.blogspot.com) والفيد مش راجع | حي ٢٦/١٢ | P جديد: اللينك الصح |
| ٨ | ٥ مدونات الفيد بتاعها مش راجع (BLOG-04 · 09 · 11 · 18 · 19) — مش معروف فيهم مقالات ولا لأ | حي ٢٦/١٢ | P جديد: فحص يدوي |
| ٩ | YT-07 وYT-16 وYT-29 وYT-30 وYT-31 صفوف قنوات بلا لينك في اللوحة | اللوحة ٢٦/١٢ | P جديد: لينك لكل واحدة |
| ١٠ | ٨ قنوات مشتركينها مخبّيين (أطلس المياه · Die Welt · El Mundo · Load Logic · Le Monde · Map Evidence · الرياض تمشي · مختبر السلوك) — العدد الحقيقي مش معروض للعامة | حي ٢٦/١٢ | معلومة: القياس العام مش كفاية، محتاج YouTube Data API |

## الدفعة الجاية (متفق عليها مع نفسي، مش محتاجة أمر)

1. **فيديو-فيديو:** لكل قناة من الـ٢٨، قايمة آخر ١٥ فيديو (العنوان · اللينك · تاريخ النشر · المشاهدات من RSS) — يتجمع بأمر واحد ويتكتب في `INVENTORY-VIDEOS.md`.
2. **مقال-مقال:** لكل مدونة، قايمة كل المقالات (العنوان · اللينك · التاريخ) من الفيد.
3. **صفوف P:** أرقام المشاكل اللي فوق تتحول لصفوف في `PROBLEMS.md` بعد قراءة آخر نسخة منه (عشان الأرقام متتصادمش).
4. **الأرقام الناقصة:** مشتركين القنوات المخبّيين ومشاهدات كل قناة محتاجة YouTube Data API — مش من غير تسجيل دخول.
