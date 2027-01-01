# mostaqbal-alalam — blogspot records

`https://mostaqbal-alalam.blogspot.com/` — بلوج حيّ (HTTP 200، مقيس 2027-01-01 04:29)،
ومسجّل في `empire-app/tools/properties.json` كـ`"kind": "blog"`.

## الحالة
- الخاصية اتضافت `_BLOG_HOSTS` في `empire-app/tools/trends-publish.py` (تحضيرًا).
- **النشر موقوف** في **نقطة الكتابة نفسها**: `BLOGSPOT_HOLD = {"mostaqbal-alalam"}` في
  `empire-app/tools/blogspot_publish.py`، والفحص أول سطر في `publish_one()` **قبل أي طلب شبكة
  وقبل بناء الـpayload**. وكمان `_BLOGSPOT_HOLD` في `trends-publish.py` قبل فلتر `_bs_only`.
- **ليه في المكانين:** `.github/workflows/blogspot-publish.yml` بينادي `blogspot_publish.py`
  مباشرةً بـ`--only`، فحص `trends-publish.py` وحده كان هيسيب الباب ده مفتوح.
- الوقف بيتشال بقرار من main، مش بالتاريخ.

## شكل السجل
ملف لكل slug: `<property>/<slug>.json`، بيقراه `record_path()` في
`empire-app/tools/blogspot_publish.py`. مفيش سجل = `blogspot_status: "no_record"` = مفيش نشر.
