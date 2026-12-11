# ملاحظات مسار النشر الآلي (oneworld-pub)

## error code 1010 من كلاودفلير

أي طلب على `oneworld-pub.m-salah3003.workers.dev` بيتبعت من مكتبة HTTP ببصمة افتراضية
(بايثون `urllib`، `requests`، إلخ) بيرجع:

```
HTTP 403
error code: 1010
```

ده حجب بصمة الطلب من كلاودفلير، مش مشكلة في التوكن ولا في الـWorker. الحل: ابعت
`User-Agent` عادي، زي:

```
curl -A "Mozilla/5.0 (X11; Linux x86_64)" "https://oneworld-pub.m-salah3003.workers.dev/status"
```

ضيّعت المحاولة الأولى في المسار ده؛ متعيدهاش.

## المسارات

| المسار | المفتاح | بيعمل إيه |
| --- | --- | --- |
| `/status` | لا | العدّاد اليومي، حالة كل منصة، وسياسة النشر |
| `/plan` | لا | خطة اليوم |
| `/dryrun` | لا | بيجهّز البوستات من غير نشر |
| `/run` | `key` | نشر حقيقي (بيعدي على البوابة والسياسة) |
| `/flush` | `key` | إفراغ سطور لوج البوابة إلى جيت هاب |
| `/oauth/start` | لا | بداية ربط بلوجر |
| `/oauth/blogs` | `key` | قراءة مدونات الحساب من Blogger API |
| `/oauth/test` | `key` + `blog` | نشر/مسودة اختبار؛ `draft=1` يعمل مسودة |

## سياسة النشر

بتتقرأ من KV (`policy:publish`) مش من الكود:

`stop`, `telegram`, `facebook`, `max_per_page_per_day`, `min_gap_hours`, `start_hour`, `end_hour`, `tz_offset`

`stop: true` بيوقف كل نشر. أي تعديل على الأرقام يتعمل في KV، مش في `worker.js`.
