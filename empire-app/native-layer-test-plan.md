# خطة اختبار الطبقة الـnative — أندرويد 7 (API 24) وأندرويد 13 (API 33)

التطبيق: `com.empire.control` · الملف: `EmpireControl-2.8.2.apk` (محلي، غير منشور)
الغرض: إثبات 4 حالات على إصدارين. كل حالة مكتوب فيها **الخطوات**، **أمر adb**، و**اللي المفروض يتشاف**. أي انحراف يتكتب بالنص زي ما ظهر.

---

## 0. التحضير (مرة واحدة لكل جهاز/محاكي)

```bash
adb devices                       # لازم يظهر جهاز واحد على الأقل، حالته device
adb shell getprop ro.build.version.sdk    # 24 لأندرويد 7 · 33 لأندرويد 13
adb install -r EmpireControl-2.8.2.apk    # Success
adb shell pm clear com.empire.control     # يبدأ من صفر: مفيش أذونات ولا ملفات قديمة
adb logcat -c                             # ينضّف اللوج قبل كل حالة
adb shell am start -n com.empire.control/.MainActivity
```

للوصول لشاشة الاختبار (لوحة الرسم ← تاب «المدخلات»):

```bash
# اطبع شجرة العناصر وحدد مكان التاب والزرار
adb shell uiautomator dump /sdcard/ui.xml && adb pull /sdcard/ui.xml
# دوّر في ui.xml على: المدخلات · أضف صورة · الرسمة من الكاميرا
# وبعدين اضغط بإحداثيات المنتصف من bounds="[x1,y1][x2,y2]"
adb shell input tap <x> <y>
```

للتحقق من الـURI الراجع (content:// وليس file://):

```bash
adb logcat -d | grep -iE "content://|file://|FileUriExposed|SecurityException"
```

---

## حالة ١ — اختيار ملف (صورة أو PDF)

**الخطوات:** المدخلات ← «أضف صورة» ← chooser يفتح ← اختار صورة من المعرض (أو PDF من «اختار PDF»).

```bash
adb logcat -c
adb shell input tap <x_أضف_صورة> <y>
adb shell uiautomator dump /sdcard/ui.xml && adb pull /sdcard/ui.xml   # للتأكد إن الـchooser فتح
adb shell input tap <x_العنصر_في_الـchooser> <y>
sleep 3
adb logcat -d | tail -80
```

**المفروض يتشاف:**
- الـchooser بيفتح وفيه مصدرين: الكاميرا + الملفات.
- الملف المختار بيظهر في اللوحة/قائمة الطبقات فورًا.
- في اللوج: `content://com.empire.control.cap/...` أو `content://com.android.providers.media.documents/...`.
- **ممنوع** يظهر `FileUriExposedException` أو `SecurityException`.

**إشارات الفشل:** مفيش أي حاجة بتحصل بعد الضغط (onShowFileChooser رجّع false) · التطبيق بيتجمد (callback مش اترد عليه) · استثناء أمني في اللوج.

---

## حالة ٢ — الكاميرا

**الخطوات:** المدخلات ← «أضف صورة» ← من الـchooser اختار «الكاميرا» ← صوّر ← موافق.

```bash
adb logcat -c
adb shell input tap <x_أضف_صورة> <y>
adb shell input tap <x_الكاميرا> <y>
sleep 3
adb shell input keyevent KEYCODE_CAMERA      # أو اضغط زرار الغالق على الشاشة
sleep 2
adb shell input tap <x_موافق> <y>
sleep 4
adb logcat -d | tail -100
adb shell ls -l /data/data/com.empire.control/files/cap 2>/dev/null || adb shell run-as com.empire.control ls -l files/cap
```

**المفروض يتشاف:**
- تطبيق الكاميرا بيفتح عادي **من غير أي طلب إذن CAMERA** (التطبيق مش بيطلب الإذن ده أصلًا).
- الصورة بتتحفظ في مجلد `cap/` جوه بيانات التطبيق، والـURI الراجع `content://com.empire.control.cap/...`.
- الصورة بتظهر في اللوحة كطبقة تحت الرسم.
- ملف الصورة حجمه أكبر من صفر.

**إشارات الفشل:** الكاميرا بتفتح وترجع من غير صورة (ملف صفر بايت) · `FileUriExposedException` · التطبيق رجع لشاشة فاضية.

---

## حالة ٣ — الإلغاء (أهم حالة، لأن الفشل هنا صامت)

**الخطوات:** نفس حالة ١، وبعد ما الـchooser يفتح اضغط زر الرجوع. وكررها مع الكاميرا: افتحها وبعدين ارجع.

```bash
adb logcat -c
adb shell input tap <x_أضف_صورة> <y>
sleep 2
adb shell input keyevent KEYCODE_BACK        # إلغاء الـchooser
sleep 2
adb shell input tap <x_أضف_صورة> <y>          # لازم يفتح تاني فورًا
sleep 2
adb shell input keyevent KEYCODE_BACK
sleep 1
adb logcat -d | tail -60
adb shell dumpsys activity activities | grep -m3 "mResumedActivity"
```

**المفروض يتشاف:**
- بعد الإلغاء التطبيق بيرجع لشاشته العادية، مفيش رسالة خطأ، ومفيش صورة بتتضاف.
- **الضغط على «أضف صورة» تاني بيفتح الـchooser فورًا** — ده إثبات إن الـcallback اترد عليه بـnull ومفضلش معلّق.
- مفيش `ANR` ولا `Application Not Responding` في اللوج.

**إشارات الفشل:** الزرار بيبقى ميّت بعد الإلغاء (callback معلّق) · التطبيق بيتجمد · رسالة خطأ حمرا.

---

## حالة ٤ — رفض إذن الموقع، وبعدين منحه

**الخطوات:** امسح الإذن، اطلب تحديد موقع من لوحة الرسم، ارفض، جرّب تاني، امنح.

```bash
adb shell pm revoke com.empire.control android.permission.ACCESS_FINE_LOCATION
adb shell pm revoke com.empire.control android.permission.ACCESS_COARSE_LOCATION
adb logcat -c
adb shell input tap <x_زرار_الموقع> <y>
sleep 2
adb shell uiautomator dump /sdcard/ui.xml && adb pull /sdcard/ui.xml   # لازم يبان حوار الإذن
adb shell input tap <x_رفض> <y>                                        # رفض
sleep 2
adb logcat -d | tail -60
# المحاولة التانية مع المنح
adb shell input tap <x_زرار_الموقع> <y>
sleep 2
adb shell input tap <x_سماح> <y>
sleep 3
adb emu geo fix 29.9187 31.2001      # محاكي فقط: إحداثيات الإسكندرية
sleep 2
adb shell dumpsys location | head -20
adb logcat -d | grep -iE "geolocation|location" | tail -20
```

**المفروض يتشاف:**
- حوار إذن الموقع بيظهر عند أول طلب (مش قبل كده).
- بعد الرفض: التطبيق بيرجع لشاشته ويقول إن الموقع مش متاح — **مش بيتجمد ومش بيكرر الحوار في حلقة**.
- بعد المنح: الموقع بيوصل، ولو حطيت إحداثيات المحاكي بتظهر في اللوحة/المدخلات.

**إشارات الفشل:** حوار الإذن بيظهر كل ما تضغط (callback مش اترد عليه) · مفيش رد خالص · التطبيق بيقفل.

---

## 5. توثيق النتيجة (لكل حالة × كل إصدار = 8 صفوف)

اكتب لكل صف:

| الحالة | الإصدار | النتيجة (نجح/فشل) | اللي شفته بالنص | مقتطف لوج |
|---|---|---|---|---|
| ١ اختيار ملف | 7 / 13 | | | |
| ٢ كاميرا | 7 / 13 | | | |
| ٣ إلغاء | 7 / 13 | | | |
| ٤ رفض إذن | 7 / 13 | | | |

**قاعدة:** صف من غير مقتطف لوج أو وصف مشاهد = غير منفّذ، مش ناجح.

---

## 6. الفروق المتوقعة بين الإصدارين (مش أعطال)

- **أندرويد 13**: بيطلب إذن `POST_NOTIFICATIONS` عند أول تشغيل — حوار منفصل عن الموقع.
- **أندرويد 13**: حوارات الإذن فيها اختيار «مرة واحدة» — اختار «أثناء استخدام التطبيق» عشان الحالة ٤ تبان صح.
- **أندرويد 7**: مفيش حوار إشعارات، والـchooser بيبان بشكل أقدم (قائمة مش sheet).
- الكاميرا على الاتنين بتفتح بـ`ACTION_IMAGE_CAPTURE` من غير إذن CAMERA — لو ظهر طلب إذن كاميرا، ده عيب.

---

## 7. ما تم التحقق منه ساكنًا (لا يغني عن الاختبار)

من قراءة الكود والمانيفست، الطبقة موجودة من 2.7.1:

- `onShowFileChooser` بيرجع **true**، وينادي أي callback قديم بـ`null` قبل ما يمسك الجديد (سطر 321–327).
- الكاميرا بـ`ACTION_IMAGE_CAPTURE` والـURI من `CapProvider` (**content://**) — **مفيش `Uri.fromFile` في المشروع**.
- `onActivityResult` بيرد على الـcallback في كل الفروع، بما فيها الإلغاء (`out = null`).
- `onGeolocationPermissionsShowPrompt` + `onRequestPermissionsResult` + `setGeolocationEnabled`.
- المانيفست: `ACCESS_FINE_LOCATION` و`ACCESS_COARSE_LOCATION`، **مفيش `CAMERA`**.
- **مخالف للمواصفة في الاسم بس:** مستخدم `ContentProvider` خاص (`com.empire.control.cap`) بدل `androidx FileProvider` + `res/xml/file_paths`. النتيجة العملية واحدة (content:// + `grantUriPermissions`) ومفيش اعتماد على androidx.
