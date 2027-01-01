# -*- coding: utf-8 -*-
"""يبني صفحات موقع العقيدة بالدليل من content.json."""
import json, html, os, re

AR_NUM = r"[\u0660-\u0669]+"

def fixnums(x):
    """١٧-٢٠ بتتقلب في العرض بسبب الشرطة المحايدة، فنكتبها «١٧ إلى ٢٠»."""
    if isinstance(x, str):
        return re.sub(r"(%s)\s*[-\u2013\u2014]\s*(%s)" % (AR_NUM, AR_NUM), r"\1 إلى \2", x)
    if isinstance(x, list):
        return [fixnums(i) for i in x]
    if isinstance(x, dict):
        # «ref» بيتساب زي ما هو: الأرقام اللاتينية في المرجع مش بتتقلب، و«إلى» مش بتتحط مكان الشرطة
        return {k: (v if k == "ref" else fixnums(v)) for k, v in x.items()}
    return x

BASE = "https://msalah3003-blip.github.io/al-aqeedah/"

# main, 2026-12-26 13:25: A-09 writes some articles as standalone files with their own markup.
# They are not content.json entries, so build.py used to know nothing about them and the index
# rebuilt without their link. extra.json is the list: [{"file","title","desc","tag"}, ...].
EXTRA_PAGES = []
_extra = os.path.join(os.path.dirname(os.path.abspath(__file__)), "extra.json")
if os.path.exists(_extra):
    EXTRA_PAGES = json.load(open(_extra, encoding="utf-8"))

SITE = "العقيدة بالدليل"
CHANNEL = "https://www.youtube.com/@AlAqeedahBilDalil"
SUB = "/go/sub/alaqeedahbildalil/"  # صفحة الاشتراك على الموقع (خط /go/sub) — مطابقة للصفحات المخدومة
BLOG = "https://thiqa-oneworld.blogspot.com/"
ALL = "https://msalah3003-blip.github.io/book/all-channels.html"

# 2026-12-26: Monetag is out (main's rule: an ad in its own space stays, a floating one goes -
# the pop-under and the floating formats covered the header). Adsterra inline banners only.
MONETAG_HEAD = ""

def ad_banner():
    # 27 Dec 2026 (main): Adsterra is off this domain. The function stays and returns nothing,
    # so the template keeps its shape and a rebuild cannot put the unit back.
    return ''

def ad_box():
    return ''

STAR_SVG = ('<svg class="star" viewBox="0 0 100 100" aria-hidden="true">'
            '<defs><linearGradient id="g1" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0" stop-color="#e7cd8a"/><stop offset="1" stop-color="#a3812f"/></linearGradient></defs>'
            '<g fill="none" stroke="url(#g1)" stroke-width="3.4" stroke-linejoin="round">'
            '<path d="M50 4 62 30 90 30 74 50 90 70 62 70 50 96 38 70 10 70 26 50 10 30 38 30Z"/>'
            '<circle cx="50" cy="50" r="16"/></g></svg>')

YT_ICON = ('<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M23 12s0-3.9-.5-5.7a3 3 0 0 0-2.1-2.1C18.6 3.7 12 3.7 12 3.7'
           's-6.6 0-8.4.5A3 3 0 0 0 1.5 6.3C1 8.1 1 12 1 12s0 3.9.5 5.7a3 3 0 0 0 2.1 2.1c1.8.5 8.4.5 8.4.5'
           's6.6 0 8.4-.5a3 3 0 0 0 2.1-2.1C23 15.9 23 12 23 12zM9.8 15.6V8.4l6.2 3.6-6.2 3.6z"/></svg>')
PLAY_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>'

NAV_ITEMS = [
    ("index.html#masail", "المسائل"),
    ("index.html#videos", "الحلقات"),
    ("index.html#blog", "المدونة"),
]

def head(title, desc, canonical, jsonld, extra_css="", image="assets/photos/og/hero-1200x630.jpg"):
    ld = "\n".join('<script type="application/ld+json">%s</script>' % json.dumps(x, ensure_ascii=False)
                   for x in jsonld)
    return f"""<!doctype html>
<html lang="ar" dir="rtl" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{canonical}">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="theme-color" content="#0a0f18">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{SITE}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{BASE}{image}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:image" content="{BASE}{image}">
<meta property="og:locale" content="ar_AR">
<meta name="twitter:card" content="summary_large_image">
<script>(function(){{try{{var t=localStorage.getItem('aq-theme');if(t)document.documentElement.setAttribute('data-theme',t);}}catch(e){{}}}})();</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Reem+Kufi:wght@400;500;600;700&family=IBM+Plex+Sans+Arabic:wght@300;400;500;600&family=Amiri:wght@400;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="assets/design.css?v=16">
{MONETAG_HEAD}
<link rel="icon" href="/assets/brand/favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="/assets/brand/favicon-180.png">
{ld}
{extra_css}
</head>"""

def nav(active=""):
    links = ""
    for href, label in NAV_ITEMS:
        cls = ' class="active"' if label == active else ""
        links += f'<a href="{href}"{cls}>{label}</a>'
    return f"""<div class="progress"></div>
<header class="nav"><div class="wrap">
 <a class="brand" href="index.html">{STAR_SVG}<b>{SITE}</b></a>
 <nav class="nav-links">
  {links}
  <button class="theme-btn" type="button" aria-label="الوضع النهاري">
   <svg class="icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.4v2.4M12 19.2v2.4M2.4 12h2.4M19.2 12h2.4M5.2 5.2l1.7 1.7M17.1 17.1l1.7 1.7M18.8 5.2l-1.7 1.7M6.9 17.1l-1.7 1.7"/></svg>
   <svg class="icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M20.5 14.3A8.6 8.6 0 1 1 9.7 3.5a6.8 6.8 0 0 0 10.8 10.8z"/></svg>
  </button>
  <a class="btn primary small hide-sm" href="{SUB}" target="_blank" rel="noopener">{YT_ICON} اشترك</a>
 </nav>
</div></header>"""

def subscribe(title="الحلقات كلها على قناة «العقيدة بالدليل»",
              text="حلقة جديدة كل أسبوع، مسألة واحدة بدليلها. الاشتراك مجاني وبيوصل الحلقات أول ما تنزل."):
    return f"""<section class="subscribe rv"><span class="halo"></span>
 <div>
  <h2>{title}</h2>
  <p>{text}</p>
 </div>
 <div class="cta-row">
  <a class="btn primary" href="{SUB}" target="_blank" rel="noopener">{YT_ICON} اشترك في القناة</a>
  <a class="btn ghost" href="{CHANNEL}" target="_blank" rel="noopener">شوف الحلقات</a>
 </div>
</section>"""

def footer(links_html=""):
    return f"""<footer class="site"><div class="wrap">
 <div class="fgrid">
  <div class="about">
   <h5>عن الموقع</h5>
   <p>شرح مسائل العقيدة بدليلها: نصّ الآية أو الحديث في مكانه، والمذهب مسمّى عند الخلاف، ومن غير رأي شخصي.</p>
   <p>المحتوى مجاني بالكامل، والاشتراك في القناة طلب مش شرط.</p>
  </div>
  <div>
   <h5>صفحات الموقع</h5>
   <ul>{links_html}</ul>
  </div>
  <div>
   <h5>القناة والمدونة</h5>
   <ul>
    <li><a href="{CHANNEL}" target="_blank" rel="noopener">قناة العقيدة بالدليل</a></li>
    <li><a href="{BLOG}" target="_blank" rel="noopener">مدونة ثِقة — الشرح الكامل</a></li>
    <li><a href="{ALL}" target="_blank" rel="noopener">كل القنوات والمواقع</a></li>
    <li><a href="credits.html">مصادر الصور ورخصها</a></li>
    <li><a href="https://msalah3003-blip.github.io/about/" target="_blank" rel="noopener">من نحن</a></li>
   </ul>
  </div>
 </div>
 <p class="fine">الصور في الموقع من ويكيميديا كومنز برخص حرة، ومنسوخة على السيرفر — مفيش ربط مباشر بموقع تاني. مصدر كل صورة ورخصتها في صفحة «مصادر الصور». المحتوى الشرعي مبني على الآيات والأحاديث الصحيحة، وكل مسألة مذكورة بمصدرها؛ ولا نُصدر فتاوى من عندنا.</p>
</div></footer>
<script src="assets/design.js?v=14" defer></script>

<script src="/i18n.js" defer></script>
<script src="/assets/search.js" defer></script>
<script data-goatcounter="https://alasrkol-daqiqa.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
</body>
</html>"""

# ------------------------------------------------------------------ content
content = fixnums(json.load(open("content.json", encoding="utf-8")))

# ------------------------------------------------------------------ evidence check
# قاعدة محمد (١٨/١٢/٢٠٢٦): كل آية بـ«سورة:آية»، وكل حديث بالكتاب والرقم والدرجة، ومفيش فتوى من
# عندنا. الفحص ميكانيكي وبيوقف البناء قبل ما يتكتب أي ملف: الجدول إما فيه عمود «المرجع» وكل صف
# فيه مرجع بالصيغة المطلوبة، أو مفيش فيه نص دليل خالص.
_AR_TASHKEEL = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
AR2LAT = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _norm(s):
    s = _AR_TASHKEEL.sub("", s or "")
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ٱ", "ا"), ("ى", "ي")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


SURAHS = set(_norm(x) for x in """
الفاتحة البقرة ال عمران النساء المائدة الانعام الاعراف الانفال التوبة يونس هود يوسف الرعد
ابراهيم الحجر النحل الاسراء الكهف مريم طه الانبياء الحج المؤمنون النور الفرقان الشعراء النمل
القصص العنكبوت الروم لقمان السجدة الاحزاب سبا فاطر يس الصافات ص الزمر غافر فصلت الشوري الزخرف
الدخان الجاثية الاحقاف محمد الفتح الحجرات ق الذاريات الطور النجم القمر الرحمن الواقعة الحديد
المجادلة الحشر الممتحنة الصف الجمعة المنافقون التغابن الطلاق التحريم الملك القلم الحاقة المعارج
نوح الجن المزمل المدثر القيامة الانسان المرسلات النبا النازعات عبس التكوير الانفطار المطففين
الانشقاق البروج الطارق الاعلي الغاشية الفجر البلد الشمس الليل الضحي الشرح التين العلق القدر
البينة الزلزلة العاديات القارعة التكاثر العصر الهمزة الفيل قريش الماعون الكوثر الكافرون النصر
المسد الاخلاص الفلق الناس
""".split())

HADITH_BOOKS = ("صحيح البخاري", "صحيح مسلم", "سنن أبي داود", "سنن الترمذي", "سنن النسائي",
                "سنن ابن ماجه", "مسند أحمد", "صحيح ابن حبان", "صحيح ابن خزيمة", "المستدرك",
                "الاستذكار", "السلسلة الصحيحة", "الموطأ", "سنن الدارمي", "صحيح الجامع")
GRADES = ("صحيح", "حسن")
QURAN_REF = re.compile(r"^(?:سورة\s+)?(.+?)\s+(\d+):(\d+)(?:\s*-\s*(\d+))?$")
EVIDENCE = ("«", "»", "ﷺ", "رواه", "قال النبي", "رضي الله عنه")


def ref_ok(ref):
    """صيغة المرجع: «الأنعام 6:162» أو «صحيح البخاري 2856» — مفصولة بـ· لو أكتر من واحد."""
    if not (ref or "").strip():
        return False
    for part in [p.strip() for p in ref.split("·") if p.strip()]:
        p = _norm(part).translate(AR2LAT)
        m = QURAN_REF.match(p)
        if m and _norm(m.group(1)) in SURAHS:
            a, b = int(m.group(3)), int(m.group(4) or m.group(3))
            if a < 1 or b < a:
                return False
            continue
        book = next((bk for bk in HADITH_BOOKS if _norm(bk) in p), None)
        if book and re.search(r"\d", p) and (any(g in p for g in GRADES) or book.startswith("صحيح")):
            continue
        return False
    return True


def check_tables():
    bad = []
    for fname, d in content.items():
        t = d.get("table")
        if not t:
            continue
        cols, rows = t.get("cols") or [], t.get("rows") or []
        keys = [c.get("k") for c in cols]
        if not cols or not rows or None in keys or len(set(keys)) != len(keys):
            bad.append("%s: بنية الجدول ناقصة (cols/rows)" % fname)
            continue
        refcol = next((c["k"] for c in cols if c.get("ref")), None)
        for i, row in enumerate(rows, 1):
            extra = set(row) - set(keys)
            if extra:
                bad.append("%s صف %d: عمود مش معرّف: %s" % (fname, i, ", ".join(sorted(extra))))
            for k in keys:
                v = (row.get(k) or "").strip()
                if not v:
                    bad.append("%s صف %d: خلية فاضية (%s)" % (fname, i, k))
                if k == refcol:
                    continue
                if "رواه" in v and not re.search(r"\d", v.translate(AR2LAT)):
                    bad.append("%s صف %d: «رواه» من غير رقم" % (fname, i))
                if not refcol and any(e in v for e in EVIDENCE):
                    bad.append("%s صف %d: نص دليل في جدول مالوش عمود مرجع" % (fname, i))
            if refcol:
                ref = (row.get(refcol) or "").strip()
                if not ref:
                    bad.append("%s صف %d: دليل من غير مرجع" % (fname, i))
                elif not ref_ok(ref):
                    bad.append("%s صف %d: المرجع مش بالصيغة المطلوبة: %s" % (fname, i, ref))
    return bad

ARTICLES = [
    # file, nav-ish kicker, tag, image, alt, credit, credit_url, blog link
    dict(file="ala-1-5.html", tag="تفسير · سورة الأعلى", img="maran.jpg",
         alt="مرعى أخضر ترعاه البهائم في مرج جبلي", credit="Kim Hansen · CC BY-SA 3.0",
         credit_url="https://commons.wikimedia.org/wiki/File:Cow_(Fleckvieh_breed)_Oeschinensee_Slaunger_2009-07-07.jpg",
         blog="https://thiqa-oneworld.blogspot.com/2026/12/blog-post_835.html",
         blog_label="مقال المدونة: قصار السور — معانيها ومقاصدها"),
    dict(file="altariq.html", tag="تفسير · سورة الطارق", img="night-sky.jpg",
         alt="سماء ليل صافية ومجرّة درب التبانة بنجومها", credit="Guillaume · CC0",
         credit_url="https://commons.wikimedia.org/wiki/File:Milky_Way_Night_Sky_(Unsplash).jpg",
         blog=BLOG, blog_label="مقال المدونة: قصار السور — معانيها ومقاصدها"),
    dict(file="ghashiyeh-17-20.html", tag="تفسير · سورة الغاشية", img="camels.jpg",
         alt="قافلة جمال على كثيب رملي في الصحراء", credit="Jernej Furman · CC BY 2.0",
         credit_url="https://commons.wikimedia.org/wiki/File:Camels_Caravan_In_Desert_(44467205510).jpg",
         blog=BLOG, blog_label="مقال المدونة: قصار السور — معانيها ومقاصدها"),
    dict(file="lakum-dinikum.html", tag="تفسير · سورة الكافرون", img="quran.jpg",
         alt="صفحة من مصحف مخطوط بخط حجازي قديم", credit="مصحف برمنجهام · ملكية عامة",
         credit_url="https://commons.wikimedia.org/wiki/File:Birmingham_Quran_manuscript_full.jpg",
         blog="https://thiqa-oneworld.blogspot.com/2026/12/blog-post_835.html",
         blog_label="مقال المدونة: قصار السور — معانيها ومقاصدها"),
    dict(file="shurut-la-ilaha-illa-allah.html", tag="التوحيد", img="bukhari.jpg",
         alt="صفحة من مخطوط صحيح البخاري بخط عربي", credit="مخطوط صحيح البخاري · CC0",
         credit_url="https://commons.wikimedia.org/wiki/File:Manuscript_of_Sahih_Bukhari.jpg",
         blog="https://thiqa-oneworld.blogspot.com/2026/12/blog-post_746.html",
         blog_label="مقال المدونة: شروط لا إله إلا الله السبعة"),
    dict(file="mana-la-ilaha-illa-allah.html", tag="التوحيد", img="mihrab-calligraphy.jpg",
         alt="محراب عثماني بمقرنصات وكتابات مذهّبة على الجدار", credit="بلال الدويك · CC BY-SA 3.0",
         credit_url="https://commons.wikimedia.org/wiki/File:Mihrab_Othmani.jpg",
         blog="https://thiqa-oneworld.blogspot.com/2026/12/blog-post_24.html",
         blog_label="مقال المدونة: ما معنى لا إله إلا الله؟"),
    dict(file="haq-allah-ala-ibad.html", tag="الحديث", img="camel-rider.jpg",
         alt="راكب على بعير في أرض صحراوية مفتوحة", credit="Peter Dowley · CC BY 2.0",
         credit_url="https://commons.wikimedia.org/wiki/File:Camel_rider_in_Qatar_(3204838350).jpg",
         blog=BLOG, blog_label="مقال المدونة: مدونة ثِقة — الشرح الكامل"),
]

# كل حلقات القناة. الترتيب هنا هو ترتيب الترقيم في صفحة كل مسألة (v1..v13.jpg)،
# فالحلقات السبعة الأولى ما تتزحزحش: صفحات المسائل بتشاور على أرقامها.
VIDEOS = [
    ("4fjIcyzvnqU", "شروط «لا إله إلا الله» — خمسة شروط بالدليل"),
    ("BBCCwWT1b1Y", "إيه معنى لكم دينكم ولي دين؟ | سورة الكافرون"),
    ("1AGtxXrE94w", "إيه هو النجم الطارق؟ | سورة الطارق"),
    ("8SaqtikdXu8", "سورة الغاشية: الآيات ١٧-٢٠"),
    ("z6jUXR5Orf0", "سورة الأعلى: الآيات ١-٥"),
    ("7vOUfJVetDM", "معنى «لا إله إلا الله» — نفي وإثبات، بالدليل من القرآن"),
    ("I10WAx4ks8I", "حق الله على العباد | حديث معاذ بن جبل | العقيدة بالدليل"),
    ("MXdWcKRFG_g", "الإبل: ربنا قال «انظروا»… مش «آمنوا»"),
    ("4pqfyK6eW08", "العنكبوت: بيته أوهن بيت، وهو نفسه فخّه"),
    ("DroDGzQ2fk0", "النملة: جملة واحدة… والنبي ضحك"),
    ("Fc3NZMkzApM", "الهدهد: طير صغير جاب خبر إمبراطورية"),
    ("H1wS31SIeTk", "الحديد اللي في دمك جاي من نجم انفجر قبل ما الأرض تتكوّن"),
    ("zEXIoyZQWv8", "سورة تعدل ثلث القرآن: أربع آيات قال النبي عنها كده"),
]

# الحلقات مرتبة بالموضوع على صفحة القناة، وكل حلقة جنبها الصفحة اللي بتشرحها لو موجودة.
VIDEO_TOPICS = [
    ("التوحيد: لا إله إلا الله",
     "المسألة اللي عليها مدار الدين: معناها، وشروطها، وحق الله على العباد — كل واحدة بدليلها.",
     ["4fjIcyzvnqU", "7vOUfJVetDM", "I10WAx4ks8I"]),
    ("تفسير سور قصيرة",
     "آية آية: إيه اللي بتقوله السورة، وليه ابتدت بالشكل ده.",
     ["z6jUXR5Orf0", "1AGtxXrE94w", "8SaqtikdXu8", "BBCCwWT1b1Y", "zEXIoyZQWv8"]),
    ("آيات في الكون والحيوان",
     "الآيات اللي بتوجّه النظر للخلق نفسه: الإبل، والنملة، والهدهد، والعنكبوت، والحديد اللي في الدم.",
     ["MXdWcKRFG_g", "DroDGzQ2fk0", "Fc3NZMkzApM", "4pqfyK6eW08", "H1wS31SIeTk"]),
]
VIDEO_PAGE = {
    "4fjIcyzvnqU": "shurut-la-ilaha-illa-allah.html",
    "7vOUfJVetDM": "mana-la-ilaha-illa-allah.html",
    "I10WAx4ks8I": "haq-allah-ala-ibad.html",
    "z6jUXR5Orf0": "ala-1-5.html",
    "1AGtxXrE94w": "altariq.html",
    "8SaqtikdXu8": "ghashiyeh-17-20.html",
    "BBCCwWT1b1Y": "lakum-dinikum.html",
    "MXdWcKRFG_g": "ghashiyeh-17-20.html",
}

BLOG_CARDS = [
    ("https://thiqa-oneworld.blogspot.com/2026/12/blog-post.html", "أركان الإيمان",
     "العقيدة: الأركان الستة بالدليل ومعنى كل ركن",
     "الأركان الستة اللي سأل عنها جبريل، ونص الحديث اللي عدّها، ومعنى كل ركن باختصار من غير زيادة على النص."),
    ("https://thiqa-oneworld.blogspot.com/2026/12/blog-post_308.html", "التوحيد",
     "ما معنى التوحيد لغة واصطلاحًا؟",
     "التوحيد لغةً مصدر «وحَّد»، ولا يكون إلا بنفي وإثبات. واصطلاحًا إفراد الله بما يخصه من الربوبية والألوهية والأسماء والصفات، والأقسام الثلاثة في جدول."),
    ("https://thiqa-oneworld.blogspot.com/2026/12/blog-post_24.html", "التوحيد",
     "ما معنى لا إله إلا الله؟",
     "معناها لا معبود بحق إلا الله، وهي ركنان: نفي وإثبات. الجدول بيفصل اللي بيقتضيه كل ركن، ومنه الكفر بالطاغوت."),
    ("https://thiqa-oneworld.blogspot.com/2026/12/blog-post_618.html", "أركان الإيمان",
     "ما المراد بالإيمان باليوم الآخر؟",
     "التصديق بكل ما أخبر الله عنه بعد الموت: القبر، والنفخ في الصور، والحشر والحساب، والجنة والنار، ومراحل ما بين الموت والبعث."),
    ("https://thiqa-oneworld.blogspot.com/2026/12/blog-post_970.html", "أركان الإيمان",
     "ما معنى الإيمان بالرسل؟",
     "أربعة أمور: التصديق بأن الله بعث في كل أمة رسولًا، والإيمان بمن عُلم اسمه، والإيمان إجمالًا بمن لم يُعلم، والعمل بشريعة خاتمهم ﷺ."),
    ("https://thiqa-oneworld.blogspot.com/2026/12/blog-post_788.html", "القضاء والقدر",
     "ما الفرق بين القضاء المبرم والقضاء المعلق؟",
     "المبرم هو القدر الأزلي المكتوب في اللوح ولا يتغير، والمعلق ما في صحف الملائكة وهو اللي يتغير. الفرق في موضع الكتابة والتغير، لا في علم الله."),
    ("https://thiqa-oneworld.blogspot.com/2026/12/blog-post_705.html", "المسائل",
     "ما معنى الولاء والبراء في الإسلام؟",
     "موالاة المسلم إخوته ومحبة الدين، وبغض الكفر وأهله والبراءة منهم، مع محبة المؤمن العاصي بقدر طاعته وبغضه بقدر عصيانه."),
    ("https://thiqa-oneworld.blogspot.com/2026/12/blog-post_528.html", "مسألة خلافية",
     "ما حكم التوسل بجاه النبي ﷺ؟",
     "مسألة خلافية: ابن باز وإسلام ويب على أنه لا يشرع، ودار الإفتاء المصرية على الجواز. القولان وحججهما في جدول، والخلاف في الوسيلة لا في الدعاء."),
]

BLOG_MORE = [
    ("https://thiqa-oneworld.blogspot.com/2026/12/blog-post_22.html",
     "الصلاة: الأركان والواجبات والسنن ومواضع الخلاف", "تفصيل أركان الصلاة وواجباتها وسننها، والفرق بينها في السهو."),
    ("https://thiqa-oneworld.blogspot.com/2026/12/blog-post_205.html",
     "الوضوء خطوة بخطوة: الفروض والسنن والنواقض", "الخطوات بترتيب الآية، ثم الفروض منفصلة عن السنن."),
    ("https://thiqa-oneworld.blogspot.com/2026/12/blog-post_835.html",
     "قصار السور: معانيها ومقاصدها سورة سورة", "لكل سورة: موضوعها في سطر، ومعناها، وتنبيه لو اختلف المفسرون."),
    ("https://thiqa-oneworld.blogspot.com/2026/12/blog-post_21.html",
     "التواشيح: معناها، ومنين جت، وحكم سماعها", "الكلمة بتتقال على شعر أندلسي وإنشاد ديني، والصفحة بتفصل الاتنين."),
]

def wc(s):
    return len(re.sub(r"[^\w\u0600-\u06FF]+", " ", s or "").split())

# ------------------------------------------------------------------ article page
def article_page(a):
    d = content[a["file"]]
    secs = {s["h"]: s for s in d["sections"]}
    body = []
    body.append('<div class="answer rv">%s</div>' % html.escape(d["ans"]))
    if a["blog"]:
        body.append('<p class="rv"><a href="%s" target="_blank" rel="noopener"><strong>%s ←</strong></a></p>'
                    % (a["blog"], html.escape(a["blog_label"])))

    if d["table"]:
        cols = d["table"]["cols"]
        has_ref = any(c.get("ref") for c in cols)
        # عرض الأعمدة في design.css مربوط بعددها؛ عمود المرجع بياخد كلاس لوحده عشان يبان صغير
        tcls = "ev ev4" if has_ref and len(cols) == 4 else ("ev ev3r" if has_ref else "ev")
        rows = ""
        for r in d["table"]["rows"]:
            cells = "".join("<td%s>%s</td>" % (' class="ref"' if c.get("ref") else "",
                                               html.escape(r.get(c["k"], ""))) for c in cols)
            rows += "<tr>%s</tr>" % cells
        body.append('<div class="table-wrap rv"><table class="%s"><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>'
                    % (tcls, "".join("<th>%s</th>" % html.escape(c["h"]) for c in cols), rows))

    if "التفصيل" in secs:
        body.append('<h2 id="tafsil" class="rv">التفصيل</h2>')
        for p in secs["التفصيل"]["ps"]:
            body.append("<p class='rv'>%s</p>" % html.escape(p))

    if "اللي بيتردد" in secs:
        body.append('<h2 id="radd" class="rv">اللي بيتردد</h2>')
        for p in secs["اللي بيتردد"]["ps"]:
            body.append("<p class='rv'>%s</p>" % html.escape(p))

    faq_html = ""
    if "أسئلة شائعة" in secs:
        items = ""
        for q, ansr in secs["أسئلة شائعة"]["faq"]:
            items += ('<details class="rv"><summary>%s</summary><div class="a">%s</div></details>'
                      % (html.escape(q), html.escape(ansr)))
        body.append('<h2 id="faq" class="rv">أسئلة شائعة</h2>')
        body.append('<div class="faq">%s</div>' % items)

    vid = d["yt"][0] if d["yt"] else ""
    vtitle = ""
    for vid_id, t in VIDEOS:
        if vid_id == vid:
            vtitle = t
    if vid:
        idx = [v[0] for v in VIDEOS].index(vid) + 1 if vid in [v[0] for v in VIDEOS] else 1
        body.append('<h2 id="video" class="rv">الحلقة</h2>')
        body.append(f"""<a class="vblock rv" href="https://www.youtube.com/watch?v={vid}" target="_blank" rel="noopener">
 <span class="th"><img src="assets/photos/v{idx}.jpg" alt="غلاف حلقة: {html.escape(vtitle)}" loading="lazy" decoding="async" width="480" height="360">
  <span class="play"><i>{PLAY_SVG}</i></span></span>
 <span class="txt"><strong>{html.escape(vtitle or "الحلقة على يوتيوب")}</strong><span>شوف الحلقة على قناة العقيدة بالدليل · يوتيوب</span></span>
</a>""")

    # related
    rel = ""
    for other in ARTICLES + EXTRA_PAGES:
        if other["file"] == a["file"]:
            continue
        od = content.get(other["file"], {"h1": other.get("title","")})
        rel += '<li><a href="%s"><span class="n">◇</span><span class="t">%s<span>%s</span></span></a></li>' % (
            other["file"], html.escape(od["h1"]), html.escape(other["tag"]))
    body.append('<h2 id="more" class="rv">اقرأ كمان</h2>')
    body.append('<ul class="vlist rv">%s</ul>' % rel[:len(rel)])

    toc = ['<li><a href="#tafsil">التفصيل</a></li>']
    if "اللي بيتردد" in secs:
        toc.append('<li><a href="#radd">اللي بيتردد</a></li>')
    if faq_html or "أسئلة شائعة" in secs:
        toc.append('<li><a href="#faq">أسئلة شائعة</a></li>')
    if vid:
        toc.append('<li><a href="#video">الحلقة</a></li>')
    toc.append('<li><a href="#more">اقرأ كمان</a></li>')

    plain = d["ans"] + " " + " ".join(p for s in d["sections"] for p in s["ps"])
    mins = max(2, round(wc(plain) / 150))

    chips = ""
    if any("مكية" == a2.strip() for _, a2 in secs.get("أسئلة شائعة", {}).get("faq", [])):
        chips += '<span class="chip">السورة <b>مكية</b></span>'
    chips += '<span class="chip">قراية <b>%d</b> دقايق</span>' % mins
    chips += '<span class="chip">بالدليل من <b>القرآن والسنة</b></span>'

    jsonld = [
        {"@context": "https://schema.org", "@type": "Article",
         "headline": d["h1"], "inLanguage": "ar", "about": d["h1"],
         "mainEntityOfPage": BASE + a["file"],
         "image": BASE + "assets/photos/" + a["img"],
         "publisher": {"@type": "Organization", "name": SITE}},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": SITE, "item": BASE},
            {"@type": "ListItem", "position": 2, "name": d["h1"], "item": BASE + a["file"]}]},
    ]
    faq_items = secs.get("أسئلة شائعة", {}).get("faq", [])
    if faq_items:
        jsonld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": x}} for q, x in faq_items]})

    # 2026-12-28 (agent-01MAVAQEGFY027E91946DHW2GY, main 11:20): a figure added straight into the
    # generated HTML disappears on the next build, because this file renders the page from
    # content.json. The figure now lives in content.json and is rendered from there, so a rebuild
    # reproduces the page with its image instead of deleting it.
    _fig = d.get("figure") or {}
    if _fig.get("src"):
        body.append(
            '<figure class="inline-figure"><img src="%s" alt="%s" width="%s" height="%s" '
            'loading="lazy" decoding="async">%s</figure>'
            % (html.escape(_fig["src"]), html.escape(_fig.get("alt", "")),
               _fig.get("width", 1200), _fig.get("height", 800),
               ('<figcaption>%s</figcaption>' % html.escape(_fig["caption"]))
               if _fig.get("caption") else ""))
    return (head(d["h1"], d["desc"], BASE + a["file"], jsonld,
                 image=f"assets/photos/og/{a['img'].rsplit('.', 1)[0]}-1200x630.jpg")
            + "\n<body class=\"site-aqeedah\">" + nav() + f"""
<main id="main">
<section class="ahero">
 <img src="assets/photos/{a['img']}" alt="{html.escape(a['alt'])}" width="1600" height="760" fetchpriority="high" decoding="async">
 <span class="credit">{html.escape(a['credit'])}</span>
 <div class="wrap">
  <nav class="crumbs" aria-label="مسار"><a href="index.html">الرئيسية</a><i>/</i><span>{html.escape(a['tag'])}</span></nav>
  <span class="kicker"><span class="dot"></span>{html.escape(a['tag'])}</span>
  <h1>{html.escape(d['h1'])}</h1>
  <div class="chips">{chips}</div>
 </div>
</section>
<div class="wrap">{ad_banner()}</div>
<div class="wrap article-layout">
 <article class="article">
{''.join(body)}
 </article>
 <aside class="side">
  <div class="side-card"><h4>في الصفحة</h4><ul class="toc">{''.join(toc)}</ul></div>
  <div class="side-card side-sub">
   <h4>القناة</h4>
   <p>حلقة كل أسبوع، مسألة واحدة بدليلها.</p>
   <a class="btn primary small" href="{SUB}" target="_blank" rel="noopener">{YT_ICON} اشترك</a>
  </div>
 </aside>
</div>
<div class="wrap">{ad_box()}</div>
<div class="wrap">{subscribe()}</div>
<div class="wrap">{ad_banner()}</div>
</main>
""" + footer("".join('<li><a href="%s">%s</a></li>' % (o["file"], html.escape(content[o["file"]]["h1"]))
                     for o in ARTICLES)))

# ------------------------------------------------------------------ index
def index_page():
    cards = ""
    for i, a in enumerate(ARTICLES):
        d = content[a["file"]]
        card_img = "card-" + {
            "maran.jpg": "maran.jpg", "night-sky.jpg": "night.jpg", "camels.jpg": "camels.jpg",
            "bukhari.jpg": "bukhari.jpg", "mihrab-calligraphy.jpg": "mihrab.jpg",
            "camel-rider.jpg": "rider.jpg", "quran.jpg": "quran.jpg"}.get(a["img"], a["img"])
        cards += f"""<article class="card rv d{min(i+1,6)}">
 <a class="shot" href="{a['file']}"><img src="assets/photos/{card_img}" alt="{html.escape(a['alt'])}" loading="lazy" decoding="async" width="900" height="600"><span class="tag">{html.escape(a['tag'])}</span></a>
 <div class="body">
  <h3><a href="{a['file']}">{html.escape(d['h1'])}</a></h3>
  <p>{html.escape(d['ans'][:150])}{'…' if len(d['ans']) > 150 else ''}</p>
  <a class="more" href="{a['file']}">اقرأ المسألة ←</a>
 </div>
</article>"""

    for a in EXTRA_PAGES:
        cards += f"""<article class="card rv d1">
 <div class="body">
  <span class="tag" style="position:static;align-self:flex-start;margin-bottom:4px">{html.escape(a.get('tag', ''))}</span>
  <h3><a href="{a['file']}">{html.escape(a['title'])}</a></h3>
  <p>{html.escape(a.get('desc', ''))}</p>
  <a class="more" href="{a['file']}">اقرأ المسألة ←</a>
 </div>
</article>"""

    VTITLES = dict(VIDEOS)
    VINDEX = {v[0]: i for i, v in enumerate(VIDEOS, 1)}
    vcards = ""
    for gtitle, gdesc, gids in VIDEO_TOPICS:
        inner = ""
        for n, vid in enumerate(gids, 1):
            title = VTITLES[vid]
            page = VIDEO_PAGE.get(vid)
            plink = (f'\n   <a class="vpage" href="{page}">الصفحة اللي بتشرحها ←</a>') if page else ""
            inner += f"""
   <div class="vcard rv d{min(n,6)}">
    <a class="thumb" href="https://www.youtube.com/watch?v={vid}" target="_blank" rel="noopener"><img src="assets/photos/v{VINDEX[vid]}.jpg" alt="غلاف حلقة: {html.escape(title)}" loading="lazy" decoding="async" width="480" height="360">
     <span class="play"><i>{PLAY_SVG}</i></span></a>
    <span class="cap"><span>{n:02d}</span>{html.escape(title)}</span>{plink}
   </div>"""
        vcards += f"""
 <div class="vgroup">
  <h3 class="vgroup-h">{html.escape(gtitle)}</h3>
  <p class="vgroup-p">{html.escape(gdesc)}</p>
  <div class="vgrid">{inner}
  </div>
 </div>"""

    bcards = ""
    for href, tag, title, desc in BLOG_CARDS:
        bcards += f"""<article class="card rv">
 <div class="body">
  <span class="tag" style="position:static;align-self:flex-start;margin-bottom:4px">{html.escape(tag)}</span>
  <h3><a href="{href}" target="_blank" rel="noopener">{html.escape(title)}</a></h3>
  <p>{html.escape(desc)}</p>
  <a class="more" href="{href}" target="_blank" rel="noopener">اقرأ على المدونة ←</a>
 </div>
</article>"""

    bmore = ""
    for i, (href, title, desc) in enumerate(BLOG_MORE, 1):
        bmore += '<li><a href="%s" target="_blank" rel="noopener"><span class="n">%02d</span><span class="t">%s<span>%s</span></span></a></li>' % (
            href, i, html.escape(title), html.escape(desc))

    jsonld = [
        {"@context": "https://schema.org", "@type": "WebSite", "name": SITE, "url": BASE, "inLanguage": "ar",
         "publisher": {"@type": "Organization", "name": SITE}},
        {"@context": "https://schema.org", "@type": "CollectionPage", "name": SITE + " — مسائل العقيدة بدليلها",
         "url": BASE, "inLanguage": "ar",
         "hasPart": [{"@type": "Article", "name": content[a["file"]]["h1"], "url": BASE + a["file"]} for a in ARTICLES]},
        {"@context": "https://schema.org", "@type": "ItemList", "name": "حلقات قناة العقيدة بالدليل",
         "url": BASE + "#videos", "numberOfItems": len(VIDEOS),
         "itemListElement": [{"@type": "ListItem", "position": i,
                              "item": {"@type": "VideoObject", "name": t,
                                       "url": "https://www.youtube.com/watch?v=" + vid}}
                             for i, (vid, t) in enumerate(VIDEOS, 1)]},
    ]
    desc = ("مسائل العقيدة بالدليل من القرآن والسنة: التوحيد، وأركان الإيمان، والقضاء والقدر، والولاء والبراء. "
            "كل مسألة بدليلها ومصدرها، وكل المحتوى مجاني.")
    return (head("العقيدة بالدليل — مسائل الاعتقاد بدليلها", desc, BASE, jsonld)
            + "\n<body class=\"site-aqeedah\">" + nav() + f"""
<main id="main">
<section class="hero">
 <div class="hero-media"><img src="assets/photos/hero.jpg" alt="قبة مسجد من الداخل بمحراب مذهّب وكتابات، وضوء نهار يدخل من النوافذ" width="1800" height="1000" fetchpriority="high" decoding="async"></div>
 <div class="wrap">
  <span class="kicker"><span class="dot"></span>قناة العقيدة بالدليل · عالم واحد</span>
  <h1>العقيدة <em>بالدليل</em></h1>
  <p class="lead">مسائل الاعتقاد تُشرح بدليلها: نصّ الآية أو الحديث في مكانه، والمذهب مسمّى عند الخلاف، ومن غير رأي شخصي.</p>
  <div class="cta-row">
   <a class="btn primary" href="{SUB}" target="_blank" rel="noopener">{YT_ICON} اشترك في القناة</a>
   <a class="btn ghost" href="#masail">ابدأ بالمسائل</a>
  </div>
  <div class="chips">
   <span class="chip"><b data-count="7">7</b> مسائل مكتوبة</span>
   <span class="chip"><b data-count="{len(VIDEOS)}">{len(VIDEOS)}</b> حلقة على القناة</span>
   <span class="chip"><b data-count="12">12</b> مسألة على المدونة</span>
   <span class="chip">كل المحتوى <b>مجاني</b></span>
  </div>
 </div>
 <div class="scroll-cue"><span></span></div>
</section>
<div class="wrap">{ad_banner()}</div>
<section class="verse rv">
 <p>﴿فَاعْلَمْ أَنَّهُ لَا إِلَٰهَ إِلَّا اللَّهُ﴾</p>
 <cite>محمد: ١٩</cite>
</section>
<section class="band" id="masail"><div class="wrap">
 <div class="sec-head rv"><span class="orn">المسائل</span><h2>مسائل مشروحة على الموقع</h2>
  <p>كل مسألة ليها صفحة كاملة: الجواب في أول سطر، والأدلة في جدول، والخلاف لو موجود.</p></div>
 <div class="grid">{cards}
<article class="card cta-card rv">
 <div class="body">
  <span class="tag" style="position:static;align-self:flex-start;margin-bottom:6px">المدونة</span>
  <h3><a href="{BLOG}" target="_blank" rel="noopener">مسائل تانية كتير على مدونة ثِقة</a></h3>
  <p>الأركان الستة، والقضاء والقدر، والولاء والبراء، ومسائل خلافية بعرض القولين وحججهما — الشرح الكامل بالأدلة والجداول.</p>
  <a class="more" href="{BLOG}" target="_blank" rel="noopener">افتح المدونة ←</a>
 </div>
</article>
</div>
</div></section>
<div class="wrap">{ad_box()}</div>
<section class="band tight" id="videos"><div class="wrap">
 <div class="sec-head rv"><span class="orn">القناة</span><h2>الحلقات على يوتيوب</h2>
  <p>{len(VIDEOS)} حلقة على القناة، مرتبة بالموضوع. وجنب كل حلقة صفحتها على الموقع لو المسألة مشروحة هنا.</p></div>
 <div class="vgroups">{vcards}
 </div>
</div></section>
<div class="wrap">{ad_banner()}</div>
<section class="band" id="blog"><div class="wrap">
 <div class="sec-head rv"><span class="orn">المدونة</span><h2>مسائل كاملة على مدونة ثِقة</h2>
  <p>الشرح الكامل بالأدلة والجداول على المدونة، والملخص هنا.</p></div>
 <div class="grid">{bcards}</div>
 <div class="sec-head left rv" style="margin-top:52px;margin-bottom:18px"><h2 style="font-size:1.35rem">مسائل تانية على المدونة</h2></div>
 <ul class="vlist rv">{bmore}</ul>
</div></section>
<div class="wrap">{lesson_links()}</div>
<div class="wrap">{subscribe()}</div>
</main>
""" + footer("".join('<li><a href="%s">%s</a></li>' % (a["file"], html.escape(content[a["file"]]["h1"])) for a in ARTICLES)))

# ------------------------------------------------------------ lesson-links
# 2026-12-30 (main): البلوك ده كان بيتحط بالإيد في index.html، وبيتشال في أول
# rebuild، وكان بيتولّد في credits.html لوحده. دلوقتي بيتولّد في الصفحتين من
# نفس الدالة، فأي rebuild بيحافظ عليه.
ISLAMIYYAT_LINKS = [
    ("/molakhas/islamiyyat/", "إسلاميات — نظرة عامة"),
    ("/molakhas/islamiyyat/ayman/", "باب الإيمان"),
    ("/molakhas/islamiyyat/tawbah/", "باب التوبة"),
    ("/molakhas/islamiyyat/dhikr/", "باب الذكر"),
]

def lesson_links():
    lis = "".join(
        '<li><a href="%s" style="color:#0f5c4a;text-decoration:underline">%s</a></li>' % (href, html.escape(title))
        for href, title in ISLAMIYYAT_LINKS)
    return ("""<section class="lesson-links" dir="rtl" lang="ar" style="margin:34px auto 10px;max-width:1080px;padding:20px 22px;border:1px solid #d8d0bf;border-radius:14px;background:#fbf9f4;color:#1d1b16">
<h2 style="margin:0 0 6px;font-size:1.25rem;color:#1d1b16">مسائل قريبة على ملخّص — إسلاميات</h2>
<p style="margin:0 0 12px;color:#4a453a;font-size:.95rem">أبواب كاملة من منصة ملخّص، بنفس طريقة عرض المسألة: النص، والدليل، والخلاف، والخلاصة.</p>
<ul style="margin:0;padding-inline-start:1.1em;line-height:2;color:#0f5c4a">
""" + lis + """
</ul>
</section>""")

# ------------------------------------------------------------------ credits
CREDITS = [
    ("صورة الغلاف (قبة ومحراب)", "بلال الدويك", "CC BY-SA 3.0",
     "https://creativecommons.org/licenses/by-sa/3.0", "Mihrab Othmani",
     "https://commons.wikimedia.org/wiki/File:Mihrab_Othmani.jpg"),
    ("معنى «لا إله إلا الله» (محراب وكتابات)", "بلال الدويك", "CC BY-SA 3.0",
     "https://creativecommons.org/licenses/by-sa/3.0", "Mihrab Othmani",
     "https://commons.wikimedia.org/wiki/File:Mihrab_Othmani.jpg"),
    ("سورة الطارق (سماء الليل)", "Guillaume", "CC0",
     "https://creativecommons.org/publicdomain/zero/1.0/", "Milky Way Night Sky (Unsplash)",
     "https://commons.wikimedia.org/wiki/File:Milky_Way_Night_Sky_(Unsplash).jpg"),
    ("سورة الغاشية (الإبل)", "Jernej Furman", "CC BY 2.0",
     "https://creativecommons.org/licenses/by/2.0", "Camels Caravan In Desert",
     "https://commons.wikimedia.org/wiki/File:Camels_Caravan_In_Desert_(44467205510).jpg"),
    ("سورة الغاشية (السماء)", "ADARSHluck", "CC BY-SA 4.0",
     "https://creativecommons.org/licenses/by-sa/4.0", "Cirrus uncinus clouds in the morning sky",
     "https://commons.wikimedia.org/wiki/File:Cirrus_uncinus_clouds_in_the_morning_sky.jpg"),
    ("سورة الغاشية (الجبال)", "Wajahatmr", "CC BY-SA 3.0",
     "https://creativecommons.org/licenses/by-sa/3.0", "The Ridges of Sarawat Mountains",
     "https://commons.wikimedia.org/wiki/File:The_Ridges_of_Sarawat_Mountains.jpg"),
    ("سورة الغاشية (الأرض)", "Jernej Furman", "CC BY 2.0",
     "https://creativecommons.org/licenses/by/2.0", "Camels Caravan In Desert",
     "https://commons.wikimedia.org/wiki/File:Camels_Caravan_In_Desert_(44467205510).jpg"),
    ("سورة الأعلى (المرعى)", "Kim Hansen", "CC BY-SA 3.0",
     "https://creativecommons.org/licenses/by-sa/3.0", "Cow (Fleckvieh breed) Oeschinensee",
     "https://commons.wikimedia.org/wiki/File:Cow_(Fleckvieh_breed)_Oeschinensee_Slaunger_2009-07-07.jpg"),
    ("سورة الكافرون (مصحف برمنجهام)", "مؤلف غير معروف — مخطوط", "ملكية عامة",
     "https://creativecommons.org/publicdomain/mark/1.0/", "Birmingham Quran manuscript",
     "https://commons.wikimedia.org/wiki/File:Birmingham_Quran_manuscript_full.jpg"),
    ("شروط «لا إله إلا الله» (مخطوط البخاري)", "مخطوط صحيح البخاري", "CC0",
     "https://creativecommons.org/publicdomain/zero/1.0/", "Manuscript of Sahih Bukhari",
     "https://commons.wikimedia.org/wiki/File:Manuscript_of_Sahih_Bukhari.jpg"),
    ("حق الله على العباد (راكب على بعير)", "Peter Dowley", "CC BY 2.0",
     "https://creativecommons.org/licenses/by/2.0", "Camel rider in Qatar",
     "https://commons.wikimedia.org/wiki/File:Camel_rider_in_Qatar_(3204838350).jpg"),
    ("أغلفة الحلقات", "قناة العقيدة بالدليل", "ملك القناة",
     "", "صور مصغّرة من يوتيوب", "https://www.youtube.com/@AlAqeedahBilDalil"),
]

def credits_page():
    rows = ""
    for place, artist, lic, licurl, title, page in CREDITS:
        lic_cell = '<a href="%s" target="_blank" rel="noopener">%s</a>' % (licurl, lic) if licurl else lic
        rows += ("<tr><td>%s</td><td>%s</td><td>%s</td><td><a href=\"%s\" target=\"_blank\" rel=\"noopener\">%s</a></td></tr>"
                 % (html.escape(place), html.escape(artist), lic_cell, page, html.escape(title)))
    jsonld = [{"@context": "https://schema.org", "@type": "WebPage", "name": "مصادر الصور ورخصها",
               "url": BASE + "credits.html", "inLanguage": "ar"}]
    return (head("مصادر الصور ورخصها — العقيدة بالدليل",
                 "مصدر كل صورة مستخدمة في العقيدة بالدليل: المؤلف، والرخصة الحرة، ورابط الملف الأصلي على ويكيميديا كومنز. كل الصور منسوخة على السيرفر، مفيش ربط مباشر.",
                 BASE + "credits.html", jsonld)
            + "\n<body class=\"site-aqeedah\">" + nav() + f"""
<main id="main">
<section class="band"><div class="wrap">
 <div class="sec-head rv"><span class="orn">الشفافية</span><h1 style="font-size:inherit;font-weight:inherit;line-height:inherit;margin:0">مصادر الصور ورخصها</h1>
  <p>كل صورة في الموقع من ويكيميديا كومنز برخصة حرة، ومنسوخة على السيرفر ده — مفيش ربط مباشر بموقع تاني. الجدول بيذكر المؤلف، والرخصة، ورابط الملف الأصلي.</p></div>
 <div class="table-wrap rv"><table class="ev"><thead><tr><th>الموضع</th><th>المؤلف</th><th>الرخصة</th><th>المصدر</th></tr></thead>
 <tbody>{rows}</tbody></table></div>
 <p class="rv" style="margin-top:22px;color:var(--txt-dim);font-size:14.5px">الرخص المستخدمة: CC0، وCC BY، وCC BY-SA، وملكية عامة. رخصة CC BY-SA بتسمح بالاستخدام التجاري وبالنسخ مع نسبة العمل لأصحابه وترخيص أي عمل مشتق بنفس الرخصة.</p>
</div></section>
<div class="wrap">{ad_banner()}</div>
<div class="wrap">{ad_box()}</div>
<div class="wrap">{ad_banner()}</div>
{lesson_links()}
</main>
""" + footer("".join('<li><a href="%s">%s</a></li>' % (a["file"], html.escape(content[a["file"]]["h1"])) for a in ARTICLES)))

# ------------------------------------------------------------------ write
_bad = check_tables()
if _bad:
    print("البناء اتوقف — فحص المراجع فشل:")
    for _b in _bad:
        print("  -", _b)
    raise SystemExit(1)

for a in ARTICLES:
    open(a["file"], "w", encoding="utf-8").write(fixnums(article_page(a)))
    print("wrote", a["file"])
open("index.html", "w", encoding="utf-8").write(fixnums(index_page()))
print("wrote index.html")
open("credits.html", "w", encoding="utf-8").write(fixnums(credits_page()))
print("wrote credits.html")
