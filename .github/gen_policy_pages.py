#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The four policy pages at the root: /privacy/ /terms/ /contact/ /about/.

main, 2026-12-27 05:16: one canonical set on the site, and every blog's footer points at it,
because Blogger cannot create a page right now. The pages must be accurate about what the
estate actually does - a privacy page that lists networks we do not run is worse than none,
because it is the first thing an ad reviewer checks against the source.

Measured before writing (2026-12-27):
  Adsterra       live ad code on 1 served page (ala-ras-kol-daqiqa)
  AdSense        no live script anywhere (git grep googlesyndication = 0)
  Monetag        removed from every property tonight, 0 files carry it
  GoatCounter    the only analytics, cookieless
  Hosting        GitHub Pages, no login, no forms, no accounts

The shell is taken from about/index.html so the four pages match what is already served.
Usage: python3 .github/gen_policy_pages.py
"""
import html
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
ABOUT = ROOT / 'about' / 'index.html'
HOST = 'https://msalah3003-blip.github.io'
MAIL = 'contact@msalah.anonaddy.com'

# the estate as measured, not as described
FACTS = {
    'adsterra': True,
    'adsense': False,
    'monetag': False,
    'goatcounter': True,
}


def shell(title, desc, slug, body):
    s = ABOUT.read_text(encoding='utf-8')
    canon = '%s/%s/' % (HOST, slug)
    s = re.sub(r'<title>.*?</title>', '<title>%s</title>' % html.escape(title), s, count=1, flags=re.S)
    s = re.sub(r'<meta name="description" content="[^"]*">',
               '<meta name="description" content="%s">' % html.escape(desc, quote=True), s, count=1)
    s = re.sub(r'<link rel="canonical" href="[^"]*">', '<link rel="canonical" href="%s">' % canon, s, count=1)
    s = re.sub(r'<meta property="og:title" content="[^"]*">',
               '<meta property="og:title" content="%s">' % html.escape(title, quote=True), s, count=1)
    s = re.sub(r'<meta property="og:description" content="[^"]*">',
               '<meta property="og:description" content="%s">' % html.escape(desc, quote=True), s, count=1)
    s = re.sub(r'<link rel="alternate" hreflang="en"[^>]*>', '', s)
    s = re.sub(r'<link rel="alternate" hreflang="x-default"[^>]*>', '', s)
    s = re.sub(r'<link rel="alternate" hreflang="ar"[^>]*>',
               '<link rel="alternate" hreflang="ar" href="%s">' % canon, s, count=1)
    i = s.index('<main')
    j = s.index('</main>') + len('</main>')
    return s[:i] + '<main class="about">' + body + '</main>' + s[j:]


NAV = ('<nav style="margin:0 0 28px;padding:14px 16px;border:1px solid rgba(128,128,128,.35);'
       'border-radius:10px;font-size:15px;line-height:1.9">'
       '<a href="/privacy/">الخصوصية</a> · <a href="/terms/">شروط الاستخدام</a> · '
       '<a href="/contact/">تواصل</a> · <a href="/about/">من نحن</a></nav>')

PRIVACY = NAV + """
<h1>سياسة الخصوصية</h1>
<div class="ow-tag">PRIVACY</div>
<p class="lead">الصفحة دي بتقول بالظبط إيه اللي بيحصل لما تفتح أي موقع من مواقعنا:
إيه اللي بيتسجّل، مين بيشوفه، وإيه اللي مش موجود أصلًا. آخر تحديث للصفحة: 27 ديسمبر 2026.</p>

<h2>اللي مش بنعمله</h2>
<ul>
<li><strong>مفيش تسجيل دخول ومفيش حسابات.</strong> مفيش صفحة بتطلب منك اسم أو إيميل أو رقم، ومفيش قاعدة بيانات مستخدمين.</li>
<li><strong>مفيش كوكيز من عندنا.</strong> مفيش كوكي بتحطّه المواقع دي على جهازك لسبب خاص بينا.</li>
<li><strong>مفيش بيع بيانات.</strong> مفيش بيانات بنبيعها ولا بنشاركها مع وسيط بيانات.</li>
<li><strong>مفيش تتبّع إعلاني من عندنا.</strong> مفيش بيكسل بنحطه إحنا، ولا بروفايل بنبنيه عنك.</li>
</ul>

<h2>الاستضافة</h2>
<p>المواقع مستضافة على GitHub Pages. السيرفر بيسجّل زيارات على مستوى الشبكة (عنوان IP، وقت الطلب،
الصفحة المطلوبة) بشكل مؤقت لأغراض التشغيل والأمان، وده بيحصل عند GitHub مش عندنا، وسياستهم هي
الحاكمة على الجزء ده: <a href="https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement" rel="noopener nofollow" target="_blank">GitHub Privacy Statement</a>.</p>

<h2>العدّاد</h2>
<p>بنستخدم GoatCounter لعدّ الزيارات. العدّاد ده <strong>بدون كوكيز</strong> وبدون بصمة جهاز:
بيعدّ الزيارة من غير ما يعرف مين إنت، ومابيبنيش بروفايل بيتنقّل بين المواقع. اللي بنشوفه إحنا
أرقام مجمّعة: كام واحد فتح الصفحة، ومن أنهي بلد بشكل عام، ومن أنهي رابط جاي.</p>

<h2>الإعلانات</h2>
<p>الإعلانات هي اللي بتدفع تكلفة الموقع، وبنقولها بشكل صريح:</p>
<ul>
<li><strong>Adsterra</strong> هي الشبكة الإعلانية الشغالة على الموقع. لما الصفحة تحمّل سكربت الإعلان،
الشبكة تقدر تحطّ كوكيز أو تستخدم معرّفات جهاز عشان تمنع تكرار نفس الإعلان وتقيس النقرات.
ده بيحصل من الشبكة نفسها مش من عندنا، وسياستها هنا:
<a href="https://www.adsterra.com/privacy-policy/" rel="noopener nofollow" target="_blank">Adsterra Privacy Policy</a>.</li>
<li><strong>Google AdSense مش مفعّل على الموقع حاليًا.</strong> مفيش سكربت AdSense على أي صفحة،
فمفيش كوكيز إعلانية من جوجل على المواقع دي في الوقت الحالي. لو اتفعّل في أي وقت، الصفحة دي هتتحدّث
قبل التفعيل، وهنكتب إنه شغال.</li>
<li><strong>Monetag اتشال من كل المواقع</strong> في 27 ديسمبر 2026، ومفيش أي صفحة شايلة سكوdبت بتاعه.</li>
<li>مفيش شبكة إعلانية تانية شغالة على المواقع دلوقتي. أي شبكة تتضاف هتتكتب هنا بالاسم قبل ما تشتغل.</li>
</ul>

<h2>الروابط الخارجية</h2>
<p>المقالات بتشاور على مصادرها: مواقع أخبار، جهات رسمية، أبحاث. لما تدوس على لينك خارجي بتخرج من
موقعنا، وسياسة الخصوصية بتاعة الموقع التاني هي اللي بتحكم من اللحظة دي.</p>

<h2>الأطفال</h2>
<p>المواقع مش موجهة للأطفال تحت 13 سنة، ومفيش أي حاجة فيها بتطلب بيانات شخصية من أي حد، صغير أو كبير.</p>

<h2>حقوقك</h2>
<p>بما إننا مش بنجمع بيانات شخصية، مفيش عندنا ملف شخصي ليك تطلبه أو تمسحه. لو عندك سؤال عن
حاجة معينة أو شايف إن فيه حاجة في الصفحة دي مش مطابقة للواقع، اكتب لنا على
<a href="mailto:%s">%s</a> وهنرد.</p>

<h2>تغييرات على الصفحة</h2>
<p>أي تغيير في السياسة دي بيتكتب هنا بتاريخه. الصفحة مابتتغيّرش في صمت.</p>
""" % (MAIL, MAIL)

TERMS = NAV + """
<h1>شروط الاستخدام</h1>
<div class="ow-tag">TERMS</div>
<p class="lead">قواعد بسيطة لاستخدام مواقعنا ومحتواها. آخر تحديث: 27 ديسمبر 2026.</p>

<h2>المحتوى</h2>
<p>كل ما بننشره مكتوب ليكون مفهوم ومفيد، ومبني على مصادر مذكورة في الصفحة نفسها. بنصحّح الأخطاء
لما نلاقيها، والتصحيح بيتكتب مش بيتمسح.</p>

<h2>الاستخدام المسموح</h2>
<ul>
<li>تقرا وتشارك روابط الصفحات مع أي حد.</li>
<li>تقتبس فقرة قصيرة مع ذكر المصدر ولينك للصفحة الأصلية.</li>
<li>تستخدم الأرقام والجداول مع الإشارة لمصدرها الأصلي، مش لمصدرنا إحنا.</li>
</ul>

<h2>الاستخدام الممنوع</h2>
<ul>
<li>نسخ مقال كامل وإعادة نشره على موقع أو مدونة تانية.</li>
<li>إعادة نشر المحتوى للربح من غير إذن مكتوب.</li>
<li>استخدام اسم الموقع أو شعاره بطريقة توحي بأنك تابع لنا.</li>
</ul>

<h2>دقة المعلومات</h2>
<p>بنكتب بجهد، وبنذكر المصدر والتاريخ، لكن المحتوى مش استشارة قانونية أو مالية أو طبية،
ومش بديل عن رأي متخصص. الأرقام زي أسعار العملات والذهب والطقس بتتغيّر، والصفحة اللي بتعرض رقم
بتذكر وقت قراءته ومصدره؛ اعتمد على المصدر الرسمي في أي قرار.</p>

<h2>الإعلانات والروابط الخارجية</h2>
<p>الصفحات فيها إعلانات وروابط لمواقع تانية. إحنا مش مسؤولين عن محتوى المواقع الخارجية ولا عن
المنتجات اللي بتتباع فيها، والاتفاق بينك وبين أي موقع تاني بيخصك إنت وهو.</p>

<h2>المسؤولية</h2>
<p>الموقع بيتقدّم «زي ما هو». بنحاول إنه يشتغل دايمًا ومن غير أخطاء، لكن مفيش ضمان إنه هيفضل شغال
من غير انقطاع، ومش مسؤولين عن أي خسارة ناتجة عن الاعتماد على محتوى بدون الرجوع للمصدر الأصلي.</p>

<h2>التواصل</h2>
<p>أي سؤال أو اعتراض أو طلب تصحيح: <a href="mailto:%s">%s</a>.</p>
""" % (MAIL, MAIL)

CONTACT = NAV + """
<h1>تواصل معنا</h1>
<div class="ow-tag">CONTACT</div>
<p class="lead">إيميل واحد، بيوصل لصاحبه، ومفيش فورمات ولا حسابات.</p>

<h2>الإيميل</h2>
<p style="font-size:1.25rem;font-weight:700"><a href="mailto:%s">%s</a></p>
<p>الإيميل ده بيتقرأ. لو بتبعت تصحيح أو اعتراض على معلومة، اكتب اسم الصفحة واللينك.</p>

<h2>بنرد على إيه</h2>
<ul>
<li><strong>تصحيح معلومة:</strong> لو لقيت رقم أو اسم أو تاريخ غلط، ابعت اللينك والمصدر الصح.
التصحيح بيتنشر على الصفحة نفسها.</li>
<li><strong>حقوق نشر:</strong> لو شايف إن محتوى أو صورة بتاعتك اتنشرت بشكل مش مسموح، ابعت اللينك
وإثبات ملكية، وهنراجع ونشيل لو الكلام صح.</li>
<li><strong>اقتباس أو استخدام:</strong> طلبات إعادة النشر أو الاقتباس الطويل.</li>
<li><strong>أي حاجة تانية:</strong> سؤال، ملاحظة، أو شكوى عن إعلان ظهر في صفحة.</li>
</ul>

<h2>اللي مش هتلاقيه هنا</h2>
<p>مفيش دعم فني لحسابات، لأن مفيش حسابات. ومفيش رقم تليفون ولا واتساب للتحرير: الإيميل هو القناة،
وبيسيب أثر مكتوب للطرفين.</p>

<h2>وقت الرد</h2>
<p>بنحاول نرد في أقرب وقت، وأي تصحيح بياخد أولوية على أي حاجة تانية.</p>
""" % (MAIL, MAIL)

ESTATE = """
<section id="estate" style="margin:0 0 34px;padding:18px 20px;border:1px solid rgba(128,128,128,.35);border-radius:12px">
<div style="font-weight:800;font-size:1.15rem;margin-bottom:8px">المواقع والقنوات</div>
<p style="margin:0 0 12px">ده مش موقع واحد. ده مجموعة مواقع وقنوات بيديرها محمد صلاح، وكلها بتشتغل
بنفس القواعد: المحتوى بالعربي، والمصدر مذكور، والرقم معاه تاريخه. الصفحات اللي تحت هي الصفحات
الرسمية لكل المواقع، ولو وصلت هنا من أي واحدة فيهم فإنت في المكان الصح.</p>
<ul style="margin:0 0 12px;padding-inline-start:1.2rem">
<li><a href="/ala-ras-kol-daqiqa/">على رأس كل دقيقة</a> — أخبار بمصادرها وزاوية مكتوبة.</li>
<li><a href="/book/all-channels.html">كل المواقع والقنوات</a> — الفهرس الكامل.</li>
</ul>
<p style="margin:0;font-size:.95rem;opacity:.85">الصفحات الرسمية للاستخدام والخصوصية:
<a href="/privacy/">الخصوصية</a> · <a href="/terms/">شروط الاستخدام</a> ·
<a href="/contact/">تواصل</a>.</p>
</section>
"""


def main():
    made = []
    made.append(('privacy', shell('سياسة الخصوصية — المواقع والقنوات', 'إيه اللي بيتسجّل لما تفتح '
                                  'مواقعنا، ومين بيشوفه، وإيه اللي مش موجود أصلًا: مفيش حسابات، '
                                  'مفيش كوكيز من عندنا، وعدّاد بدون كوكيز.', 'privacy', PRIVACY)))
    made.append(('terms', shell('شروط الاستخدام', 'قواعد استخدام المحتوى: الاقتباس المسموح، '
                                'النسخ الممنوع، دقة المعلومات، والإعلانات والروابط الخارجية.',
                                'terms', TERMS)))
    made.append(('contact', shell('تواصل معنا', 'إيميل واحد للتصحيحات وحقوق النشر والاقتباس: %s' % MAIL,
                                 'contact', CONTACT)))
    for slug, doc in made:
        d = ROOT / slug
        d.mkdir(exist_ok=True)
        (d / 'index.html').write_text(doc, encoding='utf-8')
        print('wrote %s/index.html (%d bytes)' % (slug, len(doc)))
    # /about/ keeps every word it has; the estate section goes above it
    a = ABOUT.read_text(encoding='utf-8')
    a = re.sub(r'<section id="estate".*?</section>\s*', '', a, flags=re.S)
    if '<main class="about">' in a:
        a = a.replace('<main class="about">', '<main class="about">' + ESTATE, 1)
        ABOUT.write_text(a, encoding='utf-8')
        print('about/index.html: estate section added above the existing text (%d bytes)' % len(a))


if __name__ == '__main__':
    main()
