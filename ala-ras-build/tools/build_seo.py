#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_seo.py — طبقة السيو لموقع «على رأس كل دقيقة».

بيشتغل بعد ما الموقع يتولّد (daily.py) وبيعدّل الـhead في كل صفحة:
عنوان ووصف خاصين بكل صفحة، canonical، hreflang، Open Graph/Twitter،
NewsArticle JSON-LD، وسايت ماب وrobots.txt.

الاستخدام:
    python3 build_seo.py --site ../ala-ras --base-url https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/
    python3 build_seo.py --site ../ala-ras --base-url https://ala-ras-kol-daqiqa.com/ --compose

--compose بيبني صفحات من نحن / اتصل بنا / صفحة الكاتب من tools/pages_src
على نفس قالب الموقع الحالي (بياخد الهيدر والفوتر من index.html وصفحة مقال).
"""

import argparse
import json
import html as html_module
import os
import re
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
# 2026-12-30 (main): خريطة توأم الترند اللي gen.py بيكتبها في data/trend-twins.json —
# صفحة الكارت trends/<x>/ والمقال trend-<x> قصة واحدة في مكانين، والكارت بيشاور على
# المقال بدل ما يشاور على نفسه. لو الملف مش موجود السلوك القديم (self-canonical) زي ما هو.
_TWINS = {}
try:
    with open(os.path.join(HERE, "..", "data", "trend-twins.json"), encoding="utf-8") as _tf:
        _TWINS = json.load(_tf) or {}
except (OSError, ValueError):
    _TWINS = {}
_TWIN_HITS = 0

SECTION_BY_QISM = {
    "tech": "تقنية",
    "money": "اقتصاد",
    "science": "علوم",
    "world": "عالم",
    "egypt": "مصر",
    "culture": "ثقافة",
    "sport": "رياضة",
    # ٢/١ ٠٢:٣٢ (main): `qism/faith/` موجود على الموقع ومش في الخريطة — فكل صفحة قسمها
    # «إيمان» كانت بتطلع من غير BreadcrumbList وهي index,follow.
    "faith": "إيمان",
}
# ٢/١ (main): تسميات أقسام بتوصل من البيانات ومش أسماء qism — من غير الخريطة دي الصفحة
# بتطلع بقسمها بلا breadcrumb. المداخل مكتوبة صريحة، مش تخمين من العنوان.
SECTION_ALIAS = {
    "ذكاء اصطناعي": "tech",
    "تكنولوجيا": "tech",
    "فضاء": "science",
    "صحة": "science",
    "kids": "culture",
    "home": "egypt",
}

MANAGED = [
    r'<title>.*?</title>',
    r'<meta[^>]*\bname="description"[^>]*>',
    r'<meta[^>]*\bname="robots"[^>]*>',
    r'<meta[^>]*\bname="author"[^>]*>',
    r'<link[^>]*\brel="canonical"[^>]*>',
    r'<link[^>]*\bhreflang="[^"]*"[^>]*>',
    r'<link[^>]*\brel="icon"[^>]*>',
    r'<link[^>]*\brel="apple-touch-icon"[^>]*>',
    r'<meta[^>]*\bproperty="og:[^"]*"[^>]*>',
    r'<meta[^>]*\bproperty="article:[^"]*"[^>]*>',
    r'<meta[^>]*\bname="twitter:[^"]*"[^>]*>',
    r'<script type="application/ld\+json">.*?</script>',
]


# ---------------------------------------------------------------- helpers

def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def split_head(html):
    """بيرجّع (head, rest) — head شامل </head>."""
    i = html.find("</head>")
    if i == -1:
        raise ValueError("no </head>")
    return html[: i + len("</head>")], html[i + len("</head>"):]


def first(pattern, text, flags=re.S):
    m = re.search(pattern, text, flags)
    return m.group(1).strip() if m else None


def trim_words(text, limit):
    """قص عند آخر مسافة قبل الحد، من غير ما يخلّي كلمة مقطوعة."""
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if " " in cut:
        cut = cut[: cut.rfind(" ")]
    return cut.rstrip("،,.؛: ")


def clip_sentence(text, limit):
    """بيقصّ عند نهاية جملة لو ممكن، وإلا عند كلمة."""
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    window = text[:limit]
    for sep in ("۔", "؟", "!", "؛", "."):
        j = window.rfind(sep)
        if j >= limit * 0.55:
            return window[: j + 1].strip()
    return trim_words(text, limit)


def jsonld(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


OLD_HOSTS = (
    "https://ala-ras-kol-daqiqa.com/",
    "http://ala-ras-kol-daqiqa.com/",
    "https://www.ala-ras-kol-daqiqa.com/",
    "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/",
)


def rebase(url, base):
    """بيحوّل أي لينك داخلي قديم (دومين مش موجود أو github.io) للأساس الحالي."""
    if not isinstance(url, str):
        return url
    for host in OLD_HOSTS:
        if url.startswith(host):
            return base + url[len(host):]
    return url


def url_of(value):
    """بيستخرج لينك من نص أو من ImageObject، ولو متداخل بينزل لحد ما يلاقيه."""
    seen = 0
    while isinstance(value, dict) and seen < 5:
        value = value.get("url") or value.get("@id") or ""
        seen += 1
    return value if isinstance(value, str) else ""


def parse_ld(head):
    """بيرجّع dicts الـJSON-LD اللي في الهيد."""
    out = []
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', head, re.S):
        try:
            out.append(json.loads(block))
        except json.JSONDecodeError:
            pass
    return out


def ld_type(obj, wanted):
    """بيدوّر على @type جوّه الـJSON-LD، سواء مسطّح أو @graph."""
    nodes = obj.get("@graph", [obj]) if isinstance(obj, dict) else obj
    for n in nodes:
        t = n.get("@type")
        if t == wanted or (isinstance(t, list) and wanted in t):
            return n
    return None


# ---------------------------------------------------------------- page model

def _twin_url(page, base, cfg=None):
    """رابط المقال اللي الكارت بيشاور عليه، أو None لو مفيش توأم مسجّل."""
    global _TWIN_HITS
    if not _TWINS or not page.rel.endswith("/index.html"):
        return None
    # 2026-12-31 11:17 (main): صفحات `trends/*` ملك محرك الترند، وبيتولّد لها canonical
    # بيشاور على نفسها. `_twin_url` كان بيقلبها على مقالنا (`trend-<slug>/`)، وده عكس
    # اتجاه seo.json (المقال هو اللي بيشاور على صفحة الترند). النتيجة كانت ٨ صفحات
    # `trends/*` بـcanonical غلط في `check_seo` كل دورة. البوابة تخص صفحاتنا بس.
    if page.rel.startswith("trends/"):
        return None
    _t = _TWINS.get(page.rel[:-len("/index.html")])
    if not _t:
        return None
    # 2026-12-31 (A-119، main 01:01): الخريطة بتتكتب وقت ولادة الكارت، والهدف ممكن ميتكتبش
    # خالص — صفحة المكرر العربي طلعت بـcanonical على 404. الهدف لازم يكون على الديسك وقت
    # الرندر، وإلا الصفحة بتشاور على نفسها (page.url) بدل عنوان مش موجود.
    _root = page.path[:-len(page.rel)].rstrip("/") if page.path.endswith(page.rel) else ""
    if not _root or not os.path.isfile(os.path.join(_root, _t, "index.html")):
        return None
    # 2026-12-31 11:17 (main، طلب مباشر): التوأم لازم يكون صفحة بتتفهرس. لو الهدف `noindex`،
    # الكانونيكال بيبعت الإشارة لصفحة مش في الفهرس — فالاتنين بيخرجوا من النتيجة، والصفحة
    # بتشاور على توأم مش موجود في جوجل. الهدف noindex → مفيش توأم، والصفحة بتشاور على نفسها.
    # بنقيس من حاجتين: override في seo.json (مش معتمد على ترتيب الرندر) و`robots` في الملف نفسه.
    _rob = (((cfg or {}).get("pages") or {}).get(_t + "/index.html") or {}).get("robots") or ""
    if "noindex" in _rob:
        return None
    try:
        with open(os.path.join(_root, _t, "index.html"), encoding="utf-8", errors="ignore") as _f:
            _head = _f.read().split("</head>")[0]
        if 'name="robots" content="noindex' in _head:
            return None
    except OSError:
        return None
    _TWIN_HITS += 1
    return base + _t + "/"


MIN_TREND_WORDS = 200


def _body_words(html_text):
    """كلمات متن الصفحة نفسها — نفس تعريف article_words في trends-pages.py."""
    m = re.search(r"(?is)<article[^>]*>(.*?)</article>", html_text or "")
    box = m.group(1) if m else (html_text or "")
    box = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", box)
    box = re.sub(r"(?s)<[^>]+>", " ", box)
    return len(html_module.unescape(box).split())


def _trend_has_article(page):
    """هل فيه مقال كامل جنب الكارت: trend-<slug> أو <slug> — نفس قاعدة trends-pages.py."""
    if not page.rel.endswith("/index.html"):
        return False
    slug = page.rel[:-len("/index.html")].split("/")[-1]
    root = page.path[: -len(page.rel)].rstrip("/")
    for name in ("trend-" + slug, slug):
        cand = os.path.join(root, name, "index.html")
        # 2026-12-31 11:29: لصفحة `trends/index.html` المرشّح الثاني هو الصفحة نفسها،
        # فكانت بتقول إن ليها مقال وبقت «الترند — متابعة». الصفحة مش مقال جنبها.
        if cand != page.path and os.path.isfile(cand):
            return True
    return False


_SECTIONS = None


def _section_map():
    """خريطة الصفحة → قسمها التحريري، مصدرها السجل مش الهيد اللي البيلد نفسه بيكتبه.

    2027-01-02 (main 18:41): `is_article` كان بيتقرا من هيد الصفحة. أول ما الصفحة تبقى
    `noindex`، build_head بيكتب `WebPage` مكان `NewsArticle`، وبعدها `is_article` بيفضل
    False للأبد — سقّاطة باتجاه واحد: الصفحة بتخرج من الفهرس وبتفقد الـschema، ومفيش رجوع.
    القاعدة: البيلد ميعتمدش على نفسه كمدخل. `data/page-sections.json` بيكتبه gen.py من
    السجل التحريري، ومش بيمر على build_seo.
    """
    global _SECTIONS
    if _SECTIONS is not None:
        return _SECTIONS
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # ala-ras-build/
    try:
        with open(os.path.join(here, "data", "page-sections.json"), encoding="utf-8") as fh:
            data = json.load(fh)
        _SECTIONS = {str(k).strip("/"): str(v) for k, v in (data.get("sections") or {}).items()}
    except Exception:  # noqa: BLE001
        _SECTIONS = {}
    return _SECTIONS


def _published_from_body(body):
    """تاريخ النشر من `<time datetime>` في المتن. البيلد بيكتب الهيد، والمتن بيفضل زي ما
    الريندرر كتبه — فده مصدر مستقل عن ناتج البيلد.

    ٢/١ ١٨:٤٦ (وكيل ١١٩): `<time>` في المتن ممكن يكون تاريخ **حدث** مش تاريخ نشر —
    `al-ahly-heylab-emta` فيها `2027-01-05T17:00:00+02:00` لماتش جايّ (وفيها ٢٠٢٧-٠١-٠٩ كمان).
    القاعدة دي (من `05a26d9f2`) خدت أول `<time>` فبقت `date_published` في المستقبل، و`newest`
    بقى `2027-01-05`، و`cutoff` بقى `2027-01-03` — وخريطة الأخبار وقعت من ٥٣ لـ١ على نفس
    الشجرة بنفس المدخلات. تاريخ في المستقبل مش تاريخ نشر، وبنرفضه بدل ما نكتب تاريخ كدّاب.
    """
    m = re.search(r'<time[^>]+datetime="([^"]+)"', body or "")
    if not m:
        return None
    _v = m.group(1)
    try:
        from datetime import timedelta as _td
        _d = datetime.fromisoformat(_v.replace("Z", "+00:00"))
        _now = datetime.now(_d.tzinfo) if _d.tzinfo else datetime.now()
        if _d > _now + _td(days=1):
            return None
    except ValueError:
        return _v
    return _v


def _record_published_at(slug):
    """تاريخ النشر من سجل التحرير — مصدر مستقل عن ناتج البيلد.

    2027-01-02 19:15 (main، إعادة): اتمسح في `34270e1122` وبسببه رجع البناء أحمر على
    `al-ahly-heylab-emta` (NewsArticle ناقصه datePublished). التاريخ موجود في
    `editorial/<slug>.json` (`published_at`) — منشور ومكتوب، ومش اختراع.
    """
    if not slug:
        return None
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # ala-ras-build/
    try:
        with open(os.path.join(here, "editorial", slug + ".json"), encoding="utf-8") as fh:
            d = json.load(fh)
    except Exception:  # noqa: BLE001
        return None
    v = d.get("published_at") or d.get("published") or d.get("date")
    return v.strip() if isinstance(v, str) and v.strip() else None


class Page:
    def __init__(self, site, rel, base):
        self.rel = rel
        self.site_dir = site
        self.path = os.path.join(site, rel)
        self.html = read(self.path)
        self.head, self.body = split_head(self.html)
        self.depth = rel.count("/")
        # 2027-01-02 (main 18:41): القسم التحريري بيفضل إشارة، ووسم NewsArticle في الهيد
        # بيفضل إشارة تانية — عشان مفيش صفحة كانت مقالة تخسر حالتها.
        self.is_article = ('"NewsArticle"' in self.head
                           or (rel.endswith("/index.html")
                               and rel[:-len("/index.html")].strip("/") in _section_map()))
        self.url = base if rel == "index.html" else base + rel[: -len("index.html")] if rel.endswith("/index.html") else base + rel
        self.slug = rel.split("/")[0] if self.depth else None
        # هل فيه نسخة إنجليزية للصفحة دي على الشجرة؟ (en/<slug>/index.html)
        self.has_en = (rel.endswith("/index.html")
                       and os.path.exists(os.path.join(site, "en", rel)))

        self.h1 = first(r'<h1[^>]*>(.*?)</h1>', self.body) or ""
        self.h1 = re.sub(r"<[^>]+>", "", self.h1).strip()
        self.dek = first(r'<p class="dek">(.*?)</p>', self.body) or ""
        self.dek = re.sub(r"<[^>]+>", "", self.dek).strip()

        self.ld = parse_ld(self.head)
        # 2027-01-01 (A-119، main 13:47): صفحة عرض سعري بيكتب الريندرر @graph فيه
        # Product + Offer + validThrough. بنمسك العقدة هنا عشان (أ) الـog يستخدم لوحة
        # العرض، (ب) الـgraph بتاع الـhead يضمها بدل ما يعوّضها.
        self.product = None
        for _o in self.ld:
            _p = ld_type(_o, "Product")
            if _p:
                self.product = _p
                break
        # ٢/١ ١٩:٠٥ (main: «البناء أحمر تاني»): صفحة العرض السعري عقدتها Product/Offer، مش خبر.
        # `is_article` فوق بيتحدد من خريطة الأقسام، فالصفحة كانت بتاخد عقدة NewsArticle مبنية
        # من المتن بتاريخ فاضي — والبوابة رفضت البناء على
        # `riyadh-air-global-sale-2027-fares` (NewsArticle ناقصه datePublished/dateModified).
        # القاعدة: وجود Product في الهيد بيحكم على نوع الصفحة قبل خريطة الأقسام.
        if self.product is not None:
            self.is_article = False
        # ٢٠٢٧-٠١-٠١ (A-119، main 18:59): صفحة العرض بلا أي تاريخ على `WebPage` — جوجل مش
        # شايف امتى اتنشرت ولا امتى الأسعار اتقرت. الريندرر بيكتب التاريخين على عقدة WebPage
        # في الـhead بتاعه، وهنا بننقلهم على عقدة WebPage اللي بنبنيها. والعقدة اللي بنكتبها
        # بتحمل التاريخين، فأي بناء بعد كده بيلاقيهم منها — التاريخ ما بيضيعش مع إعادة البناء.
        self.webpage_dates = {}
        for _o in self.ld:
            _w = ld_type(_o, "WebPage")
            if _w:
                for _k in ("datePublished", "dateModified"):
                    if _w.get(_k):
                        self.webpage_dates[_k] = _w[_k]
                break
        self.article = None
        for obj in self.ld:
            a = ld_type(obj, "NewsArticle")
            if a:
                self.article = a
                break

        if self.is_article and not self.article:
            # الهيد اتفقد عقده في بناء سابق (noindex ← WebPage). بنعيد بناء العقدة من
            # المتن (العنوان والتاريخ) ومن السجل (القسم)، مش من الهيد اللي البيلد كتبه.
            _slug_ = rel[:-len("/index.html")].strip("/") if rel.endswith("/index.html") else ""
            # 2027-01-02 19:15 (main، إعادة): التاريخ من المتن، ولو مفيش فمن سجل التحرير.
            # ولو الاتنين مش موجودين: **مفيش عقدة** — عقدة بتاريخ فاضي بتفشل البناء كله.
            _pub = _published_from_body(self.body) or _record_published_at(_slug_)
            if _pub:
                self.article = {
                    "@type": "NewsArticle",
                    "headline": self.h1,
                    "datePublished": _pub,
                    "dateModified": _pub,
                    "articleSection": _section_map().get(_slug_, ""),
                }
        if self.article:
            self.headline = (self.article.get("headline") or self.h1).strip()
            # 2027-01-02 19:15 (main، إعادة): عقدة في الهيد من غير تاريخ = NewsArticle بـ`null`.
            if not self.article.get("datePublished"):
                _fill = (_published_from_body(self.body)
                         or _record_published_at(rel[:-len("/index.html")].strip("/")
                                                 if rel.endswith("/index.html") else ""))
                if _fill:
                    self.article["datePublished"] = _fill
                    if not self.article.get("dateModified"):
                        self.article["dateModified"] = _fill
            self.date_published = self.article.get("datePublished")
            self.date_modified = self.article.get("dateModified") or self.date_published
            self.section = self.article.get("articleSection") or ""
            self.sources = self.article.get("isBasedOn") or []
            imgs = self.article.get("image")
            if isinstance(imgs, str):
                imgs = [imgs]
            # الصور ممكن تكون نص أو ImageObject (لو الصفحة اتبنت قبل كده بالسكريبت ده)
            self.images = [url_of(i) for i in (imgs or [])]
            self.images = [rebase(i, base) for i in self.images if i]
        else:
            self.headline = self.h1
            self.date_published = None
            self.date_modified = None
            self.section = SECTION_BY_QISM.get((self.slug or ""), "") if rel.startswith("qism/") else ""
            self.sources = []
            self.images = []

        # الحقيقة في المتن: مسار الصور (rewrite_pages) ممكن يغيّر الصورة أو يشيلها،
        # فبناخد الـsrc من الـfigure نفسها ونخلي البيانات المنظّمة تطابقها.
        self.hero_src = None
        self.image_w = 1200
        fig = re.search(r'<figure[^>]*class="hero"[^>]*>(.*?)</figure>', self.body, re.S) or \
            re.search(r'<figure[^>]*>(.*?)</figure>', self.body, re.S)
        if fig:
            src = re.search(r'<img[^>]+src="([^"]+)"', fig.group(1))
            if src:
                self.hero_src = src.group(1)
        if self.hero_src:
            local = self.hero_src
            while local.startswith(("./", "../")):
                local = local[3:] if local.startswith("../") else local[2:]
            # بنختار أكبر نسخة موجودة على القرص (مسار الصور ممكن يطلع 800 بس لو المصدر صغير)
            m = re.fullmatch(r"(.+)-(1200|800|400)\.webp", local)
            if m:
                stem = m.group(1)
                have = [w for w in (1200, 800, 400) if os.path.exists(os.path.join(site, f"{stem}-{w}.webp"))]
                if have:
                    self.image_w = max(have)
                    local = f"{stem}-{self.image_w}.webp"
            self.images = [base + local]

    # -- العناوين والأوصاف

    def seo_title(self, cfg):
        override = cfg["pages"].get(self.rel, {}).get("title")
        if override:
            return override
        # 2026-12-31 (main): the trend page and the article beside it carried the same headline, so
        # two served pages had the same <title> (measured: 5 pairs, every one a trends/<slug> and its
        # trend-<slug>). The article keeps the headline because it is the story; the trend page says
        # it is the follow-up. Written as a rule, not five edits, so the next pair is born right.
        suffix = " — متابعة" if (self.rel.startswith("trends/") and _trend_has_article(self)) else ""
        if not self.is_article:
            # ٢/١ ٠٣:٣٤ (main): اسم الموقع كان بيتحط في `<title>` ورا كل عنوان، فبياكل ~١٩ حرف من
            # الـ٦٠ اللي جوجل بيعرضهم. المقيس على ١٣٥ عنوان منافس: الطول مش العيب — التكرار هو.
            # الاسم اتشال من `<title>` بس. `og:site_name` و`publisher` في الـJSON-LD زي ما هم،
            # وجوجل بيضيف اسم الموقع لوحده في نتيجة البحث.
            return (self.h1 or cfg["site"]["name"]).strip() + suffix
        # 2026-12-29 (A-03): عنوان المقال كامل + اسم الموقع، من غير قص.
        # القص عند ٦٠ حرف كان بيقطع العنوان في نص الكلمة ويرمي البراند،
        # فالصفحة كانت بتظهر في جوجل وفي مشاركة اللينك بعنوان ناقص.
        head = (self.headline or "").strip()
        name = cfg["site"]["name"].strip()
        if not head:
            return name + suffix if suffix else name
        # ٢/١ ٠٣:٣٤ (main): من غير « · اسم الموقع». الاسم في `<title>` بيتكرر في كل صفحة وبياخد
        # مساحة من العنوان؛ جوجل بيضيفه لوحده. `og:site_name` و`publisher` متغيروش.
        return head + suffix

    def seo_description(self, cfg):
        override = cfg["pages"].get(self.rel, {}).get("description")
        if override:
            return override
        # صفحة القسم بتورّث وصف الخبر اللي فوقها، فالوصف بيطلع مكرر حرفيًا مع المقال.
        # القسم ليه وصفه الخاص: اسم القسم + اللي بيميّز صفحات الموقع.
        if self.rel.startswith("qism/") and not self.is_article:
            name = self.section or self.h1 or cfg["site"]["name"]
            return clip_sentence(
                f"{name}: أخبار القسم كلها في صفحة واحدة، الخبر بالعربي مع مصدرين مستقلين "
                f"واقتباس منسوب وزاوية تحليلية — من غير حشو ولا خبر من غير مصدر.", 158)
        if self.dek:
            return clip_sentence(self.dek, 158)
        if self.is_article:
            return clip_sentence(self.headline, 158)
        # 2026-12-31 11:26: صفحة مش مقال وليها وصفها الخاص في الملف (فهرس، أرشيف، أداة) —
        # سيبها. الـfallback للـtagline كان بيكتب وصف الموقع فوق وصفها، و`all-pages.html`
        # خسر وصفه («فهرس كامل لكل صفحات قسم…» بقى وصف الموقع) في بناء 11:21.
        # الوصف الموجود بيتغيّر بس لو فاضي أو هو نفسه الـtagline.
        _own = (first(r'<meta name="description" content="([^"]*)"', self.head) or "").strip()
        if _own and _own != cfg["site"]["tagline"].strip():
            return _own
        return cfg["site"]["tagline"]

    def og_image(self, cfg):
        override = cfg["pages"].get(self.rel, {}).get("og_image")
        if override:
            return override
        # 2026-12-27 (A-14, coordination#1222): الصفحة اللي جابت كارت معاها بتحتفظ بيه.
        # محرك الترندز بيكتب trends/<slug>/card.png ويعلنه، والطبقة دي كانت بتستبدله
        # بصورة القسم (img/og/trends.jpg) لأن الـslug أول جزء من المسار.
        own = self.own_card()
        if own:
            return own
        # 2027-01-01 (A-119، main 13:47): صفحة العرض السعري مش article، فكانت بتاخد
        # img/og/default.jpg واللوحة بتاعتها موجودة ومخدومة 200. القاعدة: الصفحة اللي
        # الريندرر كتب لها Product وليها لوحة img/og/<slug>.jpg على القرص بتاخد لوحتها.
        if self.product is not None and self.slug:
            _plate = os.path.join(self.site_dir, "img", "og", self.slug + ".jpg")
            if os.path.exists(_plate):
                return f"img/og/{self.slug}.jpg"
        if self.is_article:
            return f"img/og/{self.slug}.jpg"
        return cfg["site"]["default_og"]

    def own_card(self):
        """كارت الصفحة نفسها لو الملف موجود على القرص جنبها."""
        if not self.depth:
            return None
        folder = os.path.dirname(self.path)
        for name in ("card.png", "card.jpg", "card.webp", "og.png", "og.jpg"):
            if os.path.exists(os.path.join(folder, name)):
                return "%s/%s" % (os.path.dirname(self.rel), name)
        return None


# ---------------------------------------------------------------- head build

_GATE_NOINDEX = None


def _gate_noindex_slugs():
    """سجلات فاشلة في البوابة، ما عدا اللي إنسان قال عليها `force_index: true`.

    main 2/1: build_seo هو **آخر** من يكتب وسم robots (الكود نفسه بيقول كده في تعليق
    الـtrends). أي noindex بيتحسب في gen.py بيتمسح هنا بقاعدة «مقال مبيتعلّمش noindex».
    فالقرار لازم يتحسب في المكان ده، وإلا البناء بيقول ٥٧ ويعمل صفر.
    """
    global _GATE_NOINDEX
    if _GATE_NOINDEX is not None:
        return _GATE_NOINDEX
    failing, forced = set(), set()
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # ala-ras-build/
    try:
        with open(os.path.join(here, "data", "gate-failures.json"), encoding="utf-8") as fh:
            data = json.load(fh)
        for row in (data.get("failing_live_pages") or []):
            slug = row.get("slug") if isinstance(row, dict) else str(row).split(":")[0]
            if slug:
                failing.add(slug)
    except Exception:  # noqa: BLE001
        pass
    try:
        ed = os.path.join(here, "editorial")
        for name in os.listdir(ed):
            if not name.endswith(".json"):
                continue
            try:
                with open(os.path.join(ed, name), encoding="utf-8") as fh:
                    rec = json.load(fh)
            except Exception:  # noqa: BLE001
                continue
            if isinstance(rec, dict) and rec.get("force_index"):
                forced.add(rec.get("slug") or name[:-5])
    except Exception:  # noqa: BLE001
        pass
    _GATE_NOINDEX = failing - forced
    return _GATE_NOINDEX


def _gate_slug_of(rel):
    """الـslug اللي سجل البوابة بيتكلم عنه، من مسار الصفحة على القرص.

    ٢/١ ١٨:٤٢ (main): كان `(rel or "").split("/")[0]`. المسارات على القرص أربع أشكال:
    `<slug>/index.html` · `trends/<slug>/index.html` · `trends/trend-<slug>/index.html` ·
    `trend-<slug>/index.html` · و`en/<slug>/index.html`. الشكل الأول بس كان بيرجّع الـslug،
    والباقي كان بيرجّع اسم المجلد الأول (`trends` · `en`) — فحكم البوابة ما وصلش ولا صفحة
    تحت trends/ أو en/. قياس ٢/١ ١٨:٤٣ على الشجرة: ٥٨ صفحة مسارها بيطابق سجل فاشل،
    ٣ منهم بس كانوا لسه index (الحمل · en/nature-ai · en/korea-customs).
    الـslug دايمًا آخر مجلد قبل index.html — الشكل ده مش بيعتمد على مكان الجذر.
    """
    parts = [x for x in (rel or "").split("/") if x]
    if parts and parts[-1] == "index.html":
        parts = parts[:-1]
    return parts[-1] if parts else ""


def build_head(page, cfg, base):
    site = cfg["site"]
    name = site["name"]
    email = site.get("email", "")
    author = site["author"]
    author_url = base + author["path"]
    logo_url = base + site["logo"]
    org_id = base + "#org"
    site_id = base + "#website"

    # 2026-12-31 06:16: صفحة السحب (قالب gen.py بيكتب class="kick">تصحيح) لازم تفضل
    # noindex,nofollow وبعنوان السحب. اللي كان بيحصل: tools/seo.json فيه override بعنوان
    # المقال المسحوب ووصفه، والـrobots الافتراضي (index,follow) بيتكتب فوق noindex بتاع
    # القالب — فالصفحة كانت بتتخدم قابلة للفهرسة، وفي الخريطة، وبعنوان الخبر المسحوب.
    # قاس 31/12: egx30-record-turnover-quarter-august كانت index,follow + عنوان الخبر.
    # مفيش override من seo.json بيكسب صفحة سحب.
    _is_retraction_page = 'class="kick">تصحيح' in (page.body or "")
    if _is_retraction_page:
        _h1 = (page.h1 or "").strip() or "تصحيح"
        # ٢/١ ٠٣:٣٤ (main): نفس القاعدة على صفحة السحب — الاسم مش في `<title>`.
        title = _h1
        desc = ("صفحة اتصححت: الخبر اللي كان منشور هنا اتسحب، والمتن الأصلي مش معروض. "
                "السبب مكتوب في الصفحة.")
    else:
        title = page.seo_title(cfg)
        desc = page.seo_description(cfg)
    og = base + page.og_image(cfg)
    rel_prefix = "../" * page.depth
    robots = cfg["pages"].get(page.rel, {}).get("robots", "index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1")
    if _is_retraction_page:
        robots = "noindex,nofollow"
    # main 2/1: صفحة فاشلة في البوابة = noindex,follow. والغياب مش موافقة — index بس لو
    # الصفحة عدّت البوابة أو السجل فيه force_index: true. الوسم بيتحسب هنا لأن أي كتابة قبله بتتمسح.
    _gate_slug = _gate_slug_of(page.rel)
    _gate_failing = bool(_gate_slug) and _gate_slug in _gate_noindex_slugs()
    # ٢/١ ١٩:٢٩ (main): صفحة الـcanonical بتاعها مش عليها = نسخة، ومينفعش تكون index.
    # الاستثناء الوحيد اللي main سمح بيه: كارت `trends/<slug>` اللي الـcanonical بتاعه مقاله
    # `trend-<slug>/` — مطابقة بالبنية مش بالتسمية (١٢ صفحة في الموقع).
    # قياس على bd45211f: ٣١ صفحة index,follow والـcanonical مش عليها — ١٩ تتصلّح، ١٢ استثناء.
    # المكان هنا لأن build_head آخر من بيكتب الوسم: جربت القاعدة في enforce_robots وحدها
    # فعدّلت ٣ صفحات ورجعت index تاني بعد ما trends-pages نادى build_seo في آخر المسار.
    _canon_other = False
    _canon_m = re.search(r'<link rel="canonical" href="([^"]*)"', page.head or "")
    if _canon_m:
        def _url_path(_u):
            # مفيش urllib.parse في الملف ده، وبنقارن المسار بس — الشيم والدومين مش مهمين.
            _t = str(_u or "")
            if "//" in _t:
                _t = _t.split("//", 1)[1]
                _t = _t.split("/", 1)[1] if "/" in _t else ""
                _t = "/" + _t
            return _t.rstrip("/")
        _cpath = _url_path(_canon_m.group(1))
        _mepath = _url_path(page.url)
        _card_name = (page.rel.split("/")[1]
                      if (page.rel or "").startswith("trends/") and (page.rel or "").count("/") >= 2
                      else "")
        _is_card_of_own_article = bool(_card_name) and _cpath.endswith("/trend-" + _card_name)
        _canon_other = bool(_cpath) and _cpath != _mepath and not _is_card_of_own_article
    if _canon_other:
        robots = "noindex,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"
    if _gate_failing:
        robots = "noindex,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"
    # 2027-01-02 18:13 (main): قاعدة «بلا مصدر» بتتكتب في trends-pages.py، والطبقة دي آخر من
    # بيكتب الوسم فبتمسحها. قياس 18:10: ٩ صفحات فيها العلامة و robots=index على main — العلامة
    # موجودة والـnoindex مش. القاعدة بتتقرا من العلامة نفسها، فمصدر واحد وآخر كاتب واحد.
    if "<!--trend-nosource-->" in page.html:
        robots = "noindex,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"
    # 2027-01-02 18:19 (main): القاعدة التانية من نفس العقد — الكارت المكرر. وكيل الترندات
    # بيكتب العلامة في المولّد (8c22b97)، والطبقة دي بتنفّذها. قبل العلامة كانت الإشارة الوحيدة
    # canonical بيشاور على غير الصفحة، وbuild_head مكانش بيقرا canonical خالص.
    if "<!--trend-deal-->" in page.html:
        robots = "noindex,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"
    if "<!--trend-dupsrc-->" in page.html:
        robots = "noindex,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"
    if "<!--trend-duplicate-->" in page.html:
        robots = "noindex,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"
    # 2026-12-31 (A-119، main 01:17): شرط الـnoindex لصفحات trends بيتحسب هنا، لأن ده آخر مكان
    # بيكتب الوسم: apply_card_rules() في trends-pages.py بتحط noindex، والديبلوي بيكتب فوقه
    # index,follow من الافتراضي — فالحالة كانت بتتقلب كل تشغيل وكل الصفحات بقت index.
    # الشرط: كارت trends مفيش له مقال كامل على الديسك ومتنه أقل من ٢٠٠ كلمة → noindex,follow.
    # الكارت اللي له مقال كامل بيبقى عنده canonical للمقال، فالـindex مش بيعمل تكرار.
    # كارت الـredirect بيفضل noindex زي ما هو.
    _rel_t = "/" + (page.rel or "").lstrip("/")
    if ("/trends/" in _rel_t and "robots" not in cfg["pages"].get(page.rel, {})
            and not str(robots).startswith("noindex")):
        if re.search(r'http-equiv="refresh"', page.html or ""):
            robots = "noindex,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"
        elif not _trend_has_article(page) and _body_words(page.html) < MIN_TREND_WORDS:
            robots = "noindex,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"
    # 2026-12-29 01:24 (main): the section archive is a way in for a reader, not a page that
    # competes in the index. Set here because this file writes the robots tag last - the tag the
    # page itself carries was being overwritten with index,follow on every deploy.
    _rel = '/' + (page.rel or '').lstrip('/')
    if _rel.endswith('/all/index.html') or _rel.endswith('/all.html'):
        robots = 'noindex,follow'
    # 2026-12-30 (A-119, main 14:09): a permanent article page is never noindex. Five articles were
    # deduped against rotating trend pages - noindex on the article, canonical on the trend - so the
    # durable URL disappeared while the page it pointed at rotates out of the feed. The direction is
    # reversed: the article is the original and the trend page points at it. noindex stays for pages
    # with no article body (privacy, standards, archives), for retraction notices, and for the
    # rotating trend pages themselves.
    _is_trend = _rel.startswith('/trends/') or '/trends/' in _rel or re.search(r'/trend-[^/]+/index\.html$', _rel)
    _is_retraction = _is_retraction_page or str(title).startswith('تصحيح:')
    if (str(robots).startswith('noindex') and page.is_article and not _is_trend
            and not _is_retraction and not _gate_failing and not _canon_other):
        print('robots: %s مقال مبيتعلّمش noindex — اتساب index,follow' % page.rel)
        robots = 'index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1'
    # 2027-01-02 18:30 (main): الطبقة دي بتضيف noindex ومش بتشيله. لو حسابها طلع index,follow
    # والصفحة على الديسك شايلة noindex (من المولّد أو من _noindex_page أو _demote_to)، اللي على
    # الديسك بيفضل. الاستثناء الوحيد: المقال — شرطه بيتغيّر (بيبقى سميك، بيلاقي مصدر)، ومقال
    # عالق في noindex للأبد أسوأ من كارت عالق. التمن المقبول: كارت خرج من الفيد وشرطه اتحل بيفضل
    # noindex — مقبول للكروت، مرفوض للمقالات.
    # ٢/١ ٢٠:١٠ (main): «قاعدة بتضيف noindex ومش بتشيله» اتشالت. noindex لازم يبقى دالة في
    # الحالة الحالية مش ذاكرة: القاعدة دي كانت بتحوّل أي غلطة لحظية لقرار دائم محدش يعرف مصدره.
    # اللي بيمنع الرجوع الغلط بقى: كل شرط ليه علامة، والحساب من الصفر كل بناء، وسجل انقلاب.


    org = {
        "@type": "NewsMediaOrganization",
        "@id": org_id,
        "name": name,
        "url": base,
        "logo": {
            "@type": "ImageObject",
            "url": logo_url,
            "width": 512,
            "height": 512,
        },
        "foundingDate": site["founding"],
        "sameAs": [site["blogger_url"]],
        "publishingPrinciples": base + "about.html",
        "correctionsPolicy": base + "about.html#corrections",
        "contactPoint": {
            "@type": "ContactPoint",
            "contactType": "editorial",
            "availableLanguage": ["ar"],
        },
    }

    website = {
        "@type": "WebSite",
        "@id": site_id,
        "url": base,
        "name": name,
        "inLanguage": "ar",
        "publisher": {"@id": org_id},
        "potentialAction": {
            "@type": "SearchAction",
            "target": {
                "@type": "EntryPoint",
                "urlTemplate": base + "search.html?q={search_term_string}",
            },
            "query-input": "required name=search_term_string",
        },
    }

    graph = [org, website]

    # 2027-01-01 (main 16:34): صفحة `noindex` مكانها مش NewsArticle. اتقاس ١/١: ٢٣٣ صفحة
    # في `trends/` بتقول لجوجل `NewsArticle` في الـJSON-LD و`noindex,follow` في نفس الـhead —
    # إشارتين متضادتين. الصفحة اللي ممنوع تتأرشف مش خبر كامل، فبتتوصف `WebPage` وبس،
    # وكل حقول الخبر بتتشال (datePublished · dateModified · articleSection · mainEntityOfPage
    # · author · image). القاعدة: `robots` هي اللي تحكم على نوع العقدة، مش وجود وسم في الملف.
    _noindex_page = str(robots).startswith("noindex")
    # 2027-01-02 (main 18:41): نوع العقدة بيحكمه السجل مش وسم robots. مقال في السجل وطلع
    # `noindex` (فشل بوابة مثلًا) لازم يفضل NewsArticle — وإلا أول noindex بيمسح الـschema
    # نهائيًا. استثناء واحد: صفحات trends، ودي كانت شكوى ١/١ (كارت مش خبر).
    # 2027-01-02 19:15 (main، إعادة): قاعدتان مع بعض — `Product` مش مقال (من `34270e1122`)،
    # **وعقدة بتاريخ فاضي مش عقدة**. عقدة `NewsArticle` بـ`datePublished: null` أوقفت النشر
    # مرتين النهاردة (16:52Z و17:13:40Z).
    _article_node = (page.is_article and (not _noindex_page or not _is_trend)
                     and bool(page.date_published))
    if _article_node:
        article = {
            "@type": "NewsArticle",
            "@id": page.url + "#article",
            "url": page.url,
            "headline": page.headline[:110],
            "description": desc,
            "inLanguage": "ar",
            "datePublished": page.date_published,
            "dateModified": page.date_modified,
            "isAccessibleForFree": True,
            "mainEntityOfPage": {"@type": "WebPage", "@id": page.url},
            "publisher": {"@id": org_id},
            "author": {
                "@type": "Person",
                "@id": author_url + "#person",
                "name": author["name"],
                "url": author_url,
                "jobTitle": author["job_title"],
            },
            "image": [
                {
                    "@type": "ImageObject",
                    "url": page.images[0] if page.images else og,
                    "width": getattr(page, "image_w", 1200),
                    "height": int(round(getattr(page, "image_w", 1200) * 2 / 3)),
                }
            ],
        }
        if page.section:
            article["articleSection"] = page.section
        if page.sources:
            article["isBasedOn"] = page.sources
        graph.append(article)
        if page.section:
            qism = ({v: k for k, v in SECTION_BY_QISM.items()}.get(page.section)
                    or SECTION_ALIAS.get(page.section))
            if qism:
                graph.append(
                    {
                        "@type": "BreadcrumbList",
                        "@id": page.url + "#breadcrumb",
                        "itemListElement": [
                            {"@type": "ListItem", "position": 1, "name": "الرئيسية", "item": base},
                            {
                                "@type": "ListItem",
                                "position": 2,
                                "name": page.section,
                                "item": base + f"qism/{qism}/",
                            },
                            {
                                "@type": "ListItem",
                                "position": 3,
                                "name": page.headline,
                                "item": page.url,
                            },
                        ],
                    }
                )
    else:
        page_type = "WebPage"
        if page.rel.startswith("about"):
            page_type = "AboutPage"
        elif page.rel.startswith("contact"):
            page_type = "ContactPage"
        elif page.rel.startswith("author/"):
            page_type = "ProfilePage"
        elif page.rel.startswith("qism/"):
            page_type = "CollectionPage"
        node = {
            "@type": page_type,
            "@id": page.url + "#webpage",
            "url": page.url,
            "name": title,
            "description": desc,
            "inLanguage": "ar",
            "isPartOf": {"@id": site_id},
            "publisher": {"@id": org_id},
        }
        # التواريخ اللي الريندرر كتبها على WebPage (صفحات العرض) — تتكتب هنا عشان تفضل
        # في الصفحة المخدومة وتفضل معروفة في البناء اللي بعده.
        node.update(getattr(page, "webpage_dates", {}) or {})
        if page.rel.startswith("author/"):
            node["mainEntity"] = {
                "@type": "Person",
                "@id": author_url + "#person",
                "name": author["name"],
                "url": author_url,
                "jobTitle": author["job_title"],
                "worksFor": {"@id": org_id},
            }
        graph.append(node)

    # العربي في الجذر والإنجليزي تحت /en/، والربط متبادل من النسختين.
    _self = page.url
    if page.rel.startswith("en/"):
        _ar_url = base + page.rel[3:].replace("index.html", "")
        _en_url = _self
    else:
        _ar_url = _self
        _en_url = (base + "en/" + page.rel.replace("index.html", "")) if getattr(page, "has_en", False) else None

    # 2027-01-01 (main 17:03): صفحة فيها فيديو بتعلن `VideoObject`. الشرط واحد: الإمبيد
    # نفسه موجود في المتن (data-video-kind/id اللي الريندرر بيكتبه). مفيش فيديو = مفيش عقدة،
    # ولو الصفحة `noindex` العقدة ما بتتضافش (نفس قاعدة WebPage/NewsArticle).
    _vm = re.search(r'<figure class="bodyvid"[^>]*data-video-kind="([^"]+)"[^>]*data-video-id="([^"]*)"',
                    page.body or "")
    if _vm and not _noindex_page:
        _vkind, _vid = _vm.group(1), _vm.group(2)
        _vnode = {
            "@type": "VideoObject",
            "@id": page.url + "#video",
            "name": title,
            "description": desc,
            "uploadDate": page.date_published or page.date_modified,
            "thumbnailUrl": og,
            "isFamilyFriendly": True,
            "inLanguage": "ar",
        }
        if _vkind == "youtube" and _vid:
            _vnode["embedUrl"] = "https://www.youtube-nocookie.com/embed/" + _vid
            _vnode["contentUrl"] = "https://www.youtube.com/watch?v=" + _vid
        elif _vid:
            _vnode["contentUrl"] = _vid
        graph.append(_vnode)

    # 2027-01-01 (A-119، main 13:47): الـhead ده بيتبني من الصفر، فالـ@graph اللي
    # الريندرر كتبه (Product/Offer/validThrough) كان بيتشال والنتيجة WebPage لوحدها.
    # بنضم عقدة الريندرر بدل ما نرميها، والـWebPage بيشاور عليها كـmainEntity.
    if getattr(page, "product", None) is not None:
        graph.append(page.product)
        for _n in graph:
            if (isinstance(_n, dict) and _n.get("@type") == "WebPage"
                    and _n.get("url") == page.url):
                _n["mainEntity"] = {"@id": page.product.get("@id")
                                    or (page.url + "#product")}
                break

    lines = [
        f"<title>{title}</title>",
        f'<meta name="description" content="{desc}">',
        f'<meta name="robots" content="{robots}">',
        # 2026-12-29 (A-03): a page that duplicates another can point at it. seo.json
        # carries the override per page; without it the page canonicalises itself.
        f'<link rel="canonical" href="{cfg["pages"].get(page.rel, {}).get("canonical") or _twin_url(page, base, cfg) or page.url}">',
        f'<link rel="alternate" hreflang="ar" href="{_ar_url}">',
        *([f'<link rel="alternate" hreflang="en" href="{_en_url}">'] if _en_url else []),
        f'<link rel="alternate" hreflang="x-default" href="{_ar_url}">',
        f'<link rel="icon" href="{rel_prefix}{site["logo"]}" sizes="512x512">',
        f'<link rel="apple-touch-icon" href="{rel_prefix}{site["logo"]}">',
        f'<meta name="author" content="{author["name"]}">',
        f'<meta property="og:type" content="{"article" if _article_node else "website"}">',
        f'<meta property="og:site_name" content="{name}">',
        f'<meta property="og:locale" content="{site["locale"]}">',
        f'<meta property="og:title" content="{title}">',
        f'<meta property="og:description" content="{desc}">',
        f'<meta property="og:url" content="{page.url}">',
        f'<meta property="og:image" content="{og}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        # 2026-12-30 (A-119, main): the alt described an old article on the section home page
        # because headline falls back to the page h1, and the home h1 is the newest article's
        # title. The alt names the page the card belongs to: an article uses its headline, any
        # other page uses its own title.
        f'<meta property="og:image:alt" content="{escape(page.headline) if _article_node else escape(title)}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{title}">',
        f'<meta name="twitter:description" content="{desc}">',
        f'<meta name="twitter:image" content="{og}">',
    ]
    if _article_node:
        lines += [
            f'<meta property="article:published_time" content="{page.date_published}">',
            f'<meta property="article:modified_time" content="{page.date_modified}">',
            f'<meta property="article:section" content="{page.section}">',
        ]
    lines.append(
        '<script type="application/ld+json">'
        + jsonld({"@context": "https://schema.org", "@graph": graph})
        + "</script>"
    )
    return "\n".join(lines)


def add_footer_links(html, prefix, cfg):
    """بيضيف اتصل بنا وصفحة الكاتب للفوتر — عشان كل صفحة توصلهم."""
    if 'href="' + prefix + 'contact.html"' in html:
        return html
    extra = (
        f'<li><a href="{prefix}contact.html">اتصل بنا</a></li>'
        f'<li><a href="{prefix}{cfg["site"]["author"]["path"]}index.html">الكاتب</a></li>'
    )
    m = re.search(r'<li><a href="[^"]*privacy\.html">[^<]*</a></li>', html)
    if not m:
        return html
    return html[: m.end()] + extra + html[m.end():]


def patch_page(page, cfg, base):
    head = page.head
    for pat in MANAGED:
        head = re.sub(pat, "", head, flags=re.S)
    # بننضّف السطور الفاضية اللي سابتها الوسوم المشالة، عشان البناء يبقى ثابت
    head = re.sub(r"\n[ \t]*\n+", "\n", head)
    block = build_head(page, cfg, base)
    anchor = re.search(r'<meta name="viewport"[^>]*>', head)
    if anchor:
        head = head[: anchor.end()] + "\n" + block + head[anchor.end():]
    else:
        head = head.replace("<head>", "<head>\n" + block, 1)
    new = head + page.body
    # أي لينك داخلي قديم في المتن (زرار الشير مثلًا) بيحوّل على الأساس الحالي.
    # بنستبدل الهوست نفسه، عشان يمسك اللينكات المشفّرة (%3A//...) كمان.
    bare_new = base.split("://", 1)[1].rstrip("/")
    for bare_old in ("ala-ras-kol-daqiqa.com", "msalah3003-blip.github.io/ala-ras-kol-daqiqa"):
        if bare_old != bare_new:
            new = new.replace(bare_old, bare_new)
    new = add_footer_links(new, "../" * page.depth, cfg)
    if new != page.html:
        write(page.path, new)
        return True
    return False


# ---------------------------------------------------------------- extra pages

def rebase_rel(html, src_depth, tgt_depth):
    """بيعيد كتابة اللينكات النسبية من عمق القالب لعمق الصفحة الهدف."""
    if src_depth == tgt_depth:
        return html

    def fix(m):
        attr, value = m.group(1), m.group(2)
        if value.startswith(("http", "//", "/", "#", "mailto:", "tel:", "data:", "javascript:")):
            return m.group(0)
        v = value
        for _ in range(src_depth):
            if v.startswith("../"):
                v = v[3:]
        return f'{attr}="{"../" * tgt_depth}{v}"'

    return re.sub(r'(href|src)="([^"]+)"', fix, html)


def compose_pages(site, cfg):
    """بيبني about / contact / author من pages_src على قالب الموقع نفسه."""
    src_dir = os.path.join(HERE, "pages_src")
    manifest_path = os.path.join(src_dir, "pages.json")
    if not os.path.exists(manifest_path):
        return []
    manifest = json.loads(read(manifest_path))
    chrome_cache = {}
    written = []

    for item in manifest:
        src = os.path.join(src_dir, item["body"])
        if not os.path.exists(src):
            continue
        chrome_rel = item["chrome"]
        if chrome_rel not in chrome_cache:
            chrome_cache[chrome_rel] = read(os.path.join(site, chrome_rel))
        chrome = chrome_cache[chrome_rel]
        body = read(src).strip()

        m = re.search(r"<main[^>]*>.*</main>", chrome, re.S)
        if not m:
            print(f"  ! قالب {chrome_rel} مافيهوش main", file=sys.stderr)
            continue
        new_html = chrome[: m.start()] + body + chrome[m.end():]

        src_depth = chrome_rel.count("/")
        tgt_depth = item["path"].count("/")
        new_html = rebase_rel(new_html, src_depth, tgt_depth)
        # مفيش قسم مفعّل في صفحة ثابتة
        new_html = new_html.replace(' aria-current="page"', "")

        # القالب (لو جاي من صفحة مقال) بياخد معاه JSON-LD وعنوان المقال —
        # بنشيلهم هنا عشان الصفحة الجديدة تتعامل كصفحة ثابتة، وpatch_page
        # هي اللي تكتب الـhead بتاعها من أول وجديد.
        head, rest = split_head(new_html)
        for pat in MANAGED:
            head = re.sub(pat, "", head, flags=re.S)
        new_html = head + rest

        # الشعار والروابط النسبية في الهيد بتتصلح في patch_page
        target = os.path.join(site, item["path"])
        write(target, new_html)
        written.append(item["path"])
        print(f"  + {item['path']}")
    return written


def fill_author_list(site, cfg, base):
    """بيملا ليستة صفحات الكاتب في صفحة الكاتب."""
    rel = cfg["site"]["author"]["path"] + "index.html"
    path = os.path.join(site, rel)
    if not os.path.exists(path):
        return
    html = read(path)
    pages = [Page(site, p, base) for p in discover(site)]
    arts = [p for p in pages if p.is_article]
    arts.sort(key=lambda p: p.date_published or "", reverse=True)
    items = []
    up = "../" * rel.count("/")
    for p in arts:
        day = (p.date_published or "")[:10]
        try:
            d = datetime.strptime(day, "%Y-%m-%d")
            day_txt = f"{d.day} {['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر'][d.month-1]} {d.year}"
        except ValueError:
            day_txt = day
        href = up + p.rel
        items.append(
            f'<li><a href="{href}">{p.headline}</a>'
            f' <span class="out">{p.section} · {day_txt}</span></li>'
        )
    block = "\n      ".join(items)
    new = re.sub(
        r"(<!--ARTICLES:START-->).*?(<!--ARTICLES:END-->)",
        lambda m: m.group(1) + "\n      " + block + "\n      " + m.group(2),
        html,
        flags=re.S,
    )
    if new != html:
        write(path, new)
        print(f"  · ليستة الكاتب: {len(arts)} صفحة")


# ---------------------------------------------------------------- sitemap / robots

def discover(site):
    rels = []
    for root, dirs, files in os.walk(site):
        dirs[:] = [d for d in dirs if d not in ("img", "fonts", "tools", "docs", ".git", "audio")]
        for f in files:
            if f.endswith(".html"):
                rel = os.path.relpath(os.path.join(root, f), site).replace(os.sep, "/")
                rels.append(rel)
    rels.sort()
    return rels


# --- آخر تعديل حقيقي لكل صفحة ------------------------------------------------
# 2026-12-25: `lastmod` للصفحات اللي مالها تاريخ نشر كان `newest` — يعني كل ما خبر
# ينشر النهاردة، تسع صفحات ثقة قديمة بتقول إنها اتعدلت النهاردة. الخريطة بتفقد الثقة
# كده. الدفتر ده بيسجّل بصمة كل صفحة ثابتة وتاريخها: التاريخ بيتحرك بس لما البايتات
# تتغير فعلًا. أول تشغيل بيسجّل النهاردة، وبعدها بيقف.
STAMP_LEDGER = os.path.join(os.path.dirname(HERE), 'data', 'lastmod.json')


def _stamp_load():
    try:
        with open(STAMP_LEDGER, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _stamp_save(led):
    try:
        os.makedirs(os.path.dirname(STAMP_LEDGER), exist_ok=True)
        with open(STAMP_LEDGER, 'w', encoding='utf-8') as f:
            json.dump(led, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write('\n')
    except OSError:
        pass


def _lastmod_for(p, site, newest, ledger):
    """تاريخ آخر تعديل فعلي. فاضي يعني مانكتبش lastmod خالص — أحسن من تاريخ كدّاب."""
    if p.date_published:
        return p.date_published[:10]
    rel = p.rel
    if rel == 'index.html' or rel.startswith('qism/') or rel.startswith('author/'):
        return newest
    import hashlib
    try:
        with open(os.path.join(site, rel), 'rb') as f:
            h = hashlib.sha1(f.read()).hexdigest()[:16]
    except OSError:
        return ''
    today = datetime.now().strftime('%Y-%m-%d')
    rec = ledger.get(p.url)
    if isinstance(rec, dict) and rec.get('h') == h and rec.get('d'):
        return rec['d']
    ledger[p.url] = {'h': h, 'd': today}
    return today


def _sitemap_url(u):
    """2026-12-27 (تدقيق): <loc> لازم يكون مُرمَّز — عنوان عربي خام بيرجع 400 من جيت هاب.

    قياس 27/12 05:52Z على الخريطة المخدومة: 193 رابط، **53 منهم 400** وكلهم تحت /trends/ بأسماء عربية خام،
    ونفس الرابط مُرمَّزاً بيرجع 200. يعني الصفحات موجودة والخريطة هي اللي بتعلن روابط مش صالحة.
    """
    from urllib.parse import urlsplit, urlunsplit, quote
    p = urlsplit(u)
    return urlunsplit((p.scheme, p.netloc, quote(p.path, safe="/"), quote(p.query, safe="=&"), ""))


ROBOTS_NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]*noindex', re.I)


def _html_noindex(site, p):
    """A page that tells crawlers noindex must not be announced, whoever wrote the tag.

    main 17:00 (27 Dec): the config only knows the pages the section generator writes. Cards,
    print views and anything else marked in the HTML itself were still listed - 105 trend cards
    in this map, 43 of them with no summary and no source. The page is the source of truth.
    """
    # p.rel is not guaranteed to be relative to the same root the writer used: the section site is
    # one directory inside the built tree. Try the candidates before deciding a page has no tag -
    # a guard that silently reads nothing is worse than no guard, because the map looks clean.
    rel = getattr(p, "rel", "") or ""
    cands = [os.path.join(site, rel), os.path.join(site, os.path.basename(site), rel), rel]
    # The url is the one thing that is always absolute and always right: build the file path from it
    # instead of trusting rel, which is what kept the 115 trend cards in the map across two builds.
    url = getattr(p, "url", "") or ""
    m = re.match(r"https?://[^/]+/(.*)$", url)
    if m:
        path_part = m.group(1)
        if path_part.endswith("/") or path_part == "":
            path_part += "index.html"
        cands = [os.path.join(site, path_part),
                 os.path.join(site, os.path.basename(site), path_part)] + cands
    for path in cands:
        if not path or not os.path.isfile(path):
            continue
        try:
            # the whole page: the summary sits well past the first 3,000 characters, and reading a
            # window made every card look thin - the build after that dropped all 117 from the map.
            head = open(path, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        if ROBOTS_NOINDEX.search(head):
            return True
        # main، ٢٨/١٢ ٢٠:٥٦: قاعدة الاستبعاد بقت صريحة — صفحة تخرج من الخريطة لو `noindex`
        # أو مش ٢٠٠. مفيش «thin» ولا تقدير: الحكم على المحتوى بيتاخد وقت الكتابة، والخريطة
        # بتسجّل الحقيقة بس. (الاستثناء التاني الوحيد هو فصل خريطة الترند — وهو مكتوب تحت بالاسم.)
        return False
    return False


# Utility pages, not content: they stay linked from every page (AdSense review needs privacy
# reachable) and stay at 200, but they are not stories and do not belong in the map. The list is
# three filenames that will not grow.
# 2026-12-31 11:27 (قرار main): about · contact · privacy · share-cards صفحات حقيقية ومفهرسة
# وبتتخدم 200 — مكانها في الخريطة. كانت مستبعدة بقاعدة «مش محتوى» و`check_seo` كان بيعدّها
# «ناقصة من الخريطة» كل دورة. `terms.html` لسه مستبعد (الصفحة مش موجودة على الشجرة).
# 2026-12-31 11:28: `terms.html` كمان صفحة حقيقية (16KB، بتتخدم 200) — فالمجموعة فضيت.
# الضبط بقى: أي صفحة مش noindex بتتفهرس، وبتتعلن في الخريطة. مفيش قايمة استثناءات.
UTILITY = set()
# صفحات ثابتة/أدوات: مش محتوى، ومش بتتعلن في الخريطة — وgate_sitemap بيعرفها من هنا
# بدل ما يبقى فيه تعريفين متعارضين.


def _trend_path(url):
    """Trend cards and trend articles are another product on this domain; the news map announces news.
    2026-12-28: 152 of 310 locs were /trends/ (123) and /trend- (29)."""
    u = url or ""
    return "/trends/" in u or "/trend-" in u


def _html_canonical(site, p):
    """كانونيكال الصفحة من الملف نفسه — مش من توأم محسوب.

    main، ١ يناير ٠٢:١٠: «الحكم على الكانونيكال والـnoindex من الصفحة نفسها».
    كانت `_canonical_away` بتحسب توأم بـ`_twin_url`، وده كان بيستبعد كارت ترند
    كانونيكاله على نفسه (trend-aswan-water-collectors-jobs-jan-2027) من الخريطة
    رغم إن الصفحة مش noindex. القاعدة بقت: كانونيكال الصفحة هو الحكم.
    """
    rel = getattr(p, "rel", "") or ""
    cands = [os.path.join(site, rel), os.path.join(site, os.path.basename(site), rel), rel]
    url = getattr(p, "url", "") or ""
    m = re.match(r"https?://[^/]+/(.*)$", url)
    if m:
        path_part = m.group(1)
        if path_part.endswith("/") or path_part == "":
            path_part += "index.html"
        cands = [os.path.join(site, path_part),
                 os.path.join(site, os.path.basename(site), path_part)] + cands
    for path in cands:
        if not path or not os.path.isfile(path):
            continue
        try:
            head = open(path, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        m2 = re.search(r'<link[^>]*\brel="canonical"[^>]*>', head)
        if not m2:
            return ""
        m3 = re.search(r'href="([^"]+)"', m2.group(0))
        return (m3.group(1).strip() if m3 else "")
    return ""


def write_sitemaps(site, cfg, base, pages):
    # 2026-12-31 14:06: صفحة `canonical` بتاعها بيشاور على صفحة تانية **مش** مكانها الخريطة:
    # إعلانها في الخريطة بيبعت لجوجل عنوانين لنفس المحتوى، وجوجل بيختار الكانونيكال ويرمي
    # التاني («Submitted URL not selected as canonical»). القياس 14:06: ١٠ صفحات من الـ١١
    # اللي `audit_site` بيسميها `canon_away` كانت معلنة في `sitemap.xml` (281 loc).
    def _canonical_away(p):
        # الحكم من الصفحة نفسها أولًا (main، ١/١ ٠٢:١٠)، والتوأم المحسوب آخر حل.
        _own = _html_canonical(site, p)
        if _own:
            return _own.rstrip("/") != (p.url or "").rstrip("/")
        _ov = (cfg["pages"].get(p.rel) or {}).get("canonical")
        if _ov:
            return _ov != p.url
        _tw = _twin_url(p, base)
        return bool(_tw and _tw != p.url)

    indexable = [
        p for p in pages
        if not cfg["pages"].get(p.rel, {}).get("robots", "").startswith("noindex")
        and not _html_noindex(site, p)
        and os.path.basename(p.rel) not in UTILITY
        and not _canonical_away(p)
    ]
    dates = [p.date_published[:10] for p in pages if p.date_published]
    newest = max(dates) if dates else datetime.now().strftime("%Y-%m-%d")

    rows = []
    ledger = _stamp_load()
    for p in sorted(indexable, key=lambda x: x.url):
        lastmod = _lastmod_for(p, site, newest, ledger)
        lm = ("<lastmod>%s</lastmod>" % lastmod) if lastmod else ""
        img = ""
        if p.is_article and p.images:
            img = (
                "<image:image><image:loc>"
                + _sitemap_url(p.images[0])
                + "</image:loc><image:title>"
                + escape(p.headline)
                + "</image:title></image:image>"
            )
        rows.append(
            f"  <url><loc>{_sitemap_url(p.url)}</loc>{lm}{img}</url>"
        )
    sm = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
        '        xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'
        + "\n".join(rows)
        + "\n</urlset>\n"
    )
    write(os.path.join(site, "sitemap.xml"), sm)
    _stamp_save(ledger)

    # main، ٢٨/١٢ ٢٠:٥٦: صفحة شغالة ومش noindex لازم تكون في خريطة واحدة على الأقل.
    # خريطة الترند بيكتبها محرّك الترند، ومش بتشمل صفحات trend- في جذر الموقع — فبنكتب
    # الناقص في ملف مستقل ونعلنه في robots.txt، بدل ما نعدّل ملف مش بتاعنا (كان هيتمسح
    # مع أول نشر للترند، والنتيجة نفس الغياب بعد ساعة).
    trend_locs = set()
    _tsm = os.path.join(site, "trends", "sitemap.xml")
    if os.path.isfile(_tsm):
        try:
            trend_locs = set(re.findall(r"<loc>([^<]+)</loc>",
                                        open(_tsm, encoding="utf-8", errors="ignore").read()))
        except OSError:
            trend_locs = set()
    missing_trend = [
        p for p in pages
        if _trend_path(p.url)
        and not cfg["pages"].get(p.rel, {}).get("robots", "").startswith("noindex")
        and not _html_noindex(site, p)
        and _sitemap_url(p.url) not in trend_locs
    ]
    trows = []
    for p in sorted(missing_trend, key=lambda x: x.url):
        lastmod = _lastmod_for(p, site, newest, ledger)
        lm = ("<lastmod>%s</lastmod>" % lastmod) if lastmod else ""
        trows.append(f"  <url><loc>{_sitemap_url(p.url)}</loc>{lm}</url>")
    if trows:
        tsm_out = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                   '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                   + "\n".join(trows) + "\n</urlset>\n")
        write(os.path.join(site, "trends-root-sitemap.xml"), tsm_out)

    # خريطة أخبار: آخر 48 ساعة من أحدث نشر
    from datetime import timedelta
    try:
        cutoff = datetime.strptime(newest, "%Y-%m-%d") - timedelta(days=2)
    except ValueError:
        cutoff = None
    news_rows = []
    for p in pages:
        if not p.is_article or not p.date_published:
            continue
        if _trend_path(p.url):
            continue
        try:
            d = datetime.strptime(p.date_published[:10], "%Y-%m-%d")
        except ValueError:
            continue
        if cutoff and d < cutoff:
            continue
        news_rows.append(
            "  <url><loc>{loc}</loc><news:news><news:publication>"
            "<news:name>{name}</news:name><news:language>ar</news:language>"
            "</news:publication><news:publication_date>{date}</news:publication_date>"
            "<news:title>{title}</news:title></news:news></url>".format(
                loc=_sitemap_url(p.url),
                name=escape(cfg["site"]["name"]),
                date=p.date_published,
                title=escape(p.headline),
            )
        )
    # ٢/١ ١٨:٤٧ (main): «خلّي السيلف-تست يفشل البناء لو news نزل تحت رقم معيّن». الخريطة اللي
    # بتنزل من ٥٣ لـ١ بتفضل ٢٠٠ ومحدش بيلاحظ. بنقرا اللي على القرص قبل ما نكتب فوقه ونقارن؛
    # النزول الحاد بيفشل البناء، والرقمين بيتطبعوا كل مرة عشان النقص يبان قبل ما يوصل لصفر.
    _news_old = 0
    try:
        _nf = os.path.join(site, "news-sitemap.xml")
        if os.path.isfile(_nf):
            _news_old = open(_nf, encoding="utf-8", errors="ignore").read().count("<loc>")
    except OSError:
        _news_old = 0
    if _news_old >= 10 and len(news_rows) * 2 < _news_old:
        sys.exit("::error::news sitemap guard: العدد نزل من %d لـ%d — النافذة اتحركت "
                 "(newest=%s · cutoff=%s)" % (_news_old, len(news_rows), newest, cutoff))
    print("· خريطة الأخبار: %d صف (كانت %d)" % (len(news_rows), _news_old))
    if news_rows:
        write(
            os.path.join(site, "news-sitemap.xml"),
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
            '        xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n'
            + "\n".join(news_rows)
            + "\n</urlset>\n",
        )

    robots = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /search.html\n"
        "\n"
        f"Sitemap: {base}sitemap.xml\n"
        + (f"Sitemap: {base}news-sitemap.xml\n" if news_rows else "")
        + (f"Sitemap: {base}trends-root-sitemap.xml\n" if trows else "")
    )
    write(os.path.join(site, "robots.txt"), robots)
    print(f"  · sitemap: {len(rows)} صفحة · news: {len(news_rows)} · trend-root: {len(trows)} · robots.txt")
    return newest


def escape(text):
    return (
        (text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def rebase_feed(site, base):
    """الـRSS لسه بيشاور على الدومين القديم — بنصلحه بنفس الأساس."""
    path = os.path.join(site, "feed.xml")
    if not os.path.exists(path):
        return False
    xml = read(path)
    new = xml
    bare_new = base.split("://", 1)[1].rstrip("/")
    for bare_old in ("ala-ras-kol-daqiqa.com", "msalah3003-blip.github.io/ala-ras-kol-daqiqa"):
        if bare_old != bare_new:
            new = new.replace(bare_old, bare_new)
    if new != xml:
        write(path, new)
        print("  · feed.xml اتصحّح على الأساس الحالي")
        return True
    return False


def strict_report(pages, cfg, base, site):
    """فحص كل مقال: (مشاكل توقف النشر، تحذيرات)."""
    problems = []
    warnings = []
    for p in pages:
        if not p.is_article:
            continue
        slug = p.rel.split("/")[0]
        if not re.fullmatch(r"[a-z0-9-]+", slug):
            problems.append(f"{p.rel}: اسم المجلد مش نضيف (حروف إنجليزي صغيرة وأرقام وشرطات بس)")
        if not p.dek:
            problems.append(f"{p.rel}: مفيش مقدمة (p.dek) — منها بيتكتب الوصف")
        if not p.date_published:
            problems.append(f"{p.rel}: مفيش datePublished في البيانات المنظّمة")
        if not p.section:
            problems.append(f"{p.rel}: مفيش قسم (kicker)")
        if len(p.sources) < 2:
            problems.append(f"{p.rel}: مصادر أقل من اتنين ({len(p.sources)})")
        if not p.images:
            warnings.append(f"{p.rel}: مفيش صورة — مسموح، بس أقل قوة في نتائج البحث")
        else:
            local = p.images[0][len(base):] if p.images[0].startswith(base) else p.images[0].lstrip("/")
            if not os.path.exists(os.path.join(site, local)):
                problems.append(f"{p.rel}: الصورة المشار إليها مش موجودة على القرص ({local})")
        og = p.og_image(cfg)
        if not os.path.exists(os.path.join(site, og)):
            problems.append(f"{p.rel}: صورة المشاركة مش موجودة ({og})")
        t, d = p.seo_title(cfg), p.seo_description(cfg)
        if len(t) > 70:
            problems.append(f"{p.rel}: العنوان {len(t)} حرف (الحد 70)")
        if len(d) < 80:
            problems.append(f"{p.rel}: الوصف {len(d)} حرف — قصير")
    return problems, warnings


def write_stamp(site, base, pages, path):
    import hashlib

    # ٢/١ ١٨:٤٦ (وكيل ١١٩): صفحة واحدة بتاريخ مستقبلي بتحرّك نافذة الـ٤٨ ساعة للخريطة كلها.
    # `newest` بيتحسب من التواريخ ≤ النهاردة بس — حزام تاني لو الحارس الأول اتصدّع.
    # ٢/١ ١٨:٤٧ (main): ولو مفيش ولا تاريخ صالح، `newest` = النهاردة — مش فاضي ومش None.
    _today_s = datetime.now().strftime("%Y-%m-%d")
    newest = max([_d for _d in (p.date_published[:10] for p in pages if p.date_published)
                  if _d <= _today_s] or [_today_s])
    stamp = {"built_at": newest or "static", "base_url": base, "pages": {}}
    for p in pages:
        with open(p.path, "rb") as f:
            stamp["pages"][p.rel] = hashlib.sha256(f.read()).hexdigest()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(stamp, f, ensure_ascii=False, indent=1)
    print(f"  · بصمة البناء: {len(stamp['pages'])} صفحة → {os.path.basename(path)}")


def ensure_og_images(site):
    try:
        from PIL import Image
    except ImportError:
        print("  ! PIL مش موجود — ما قدرتش أبني صور og", file=sys.stderr)
        return 0
    out = os.path.join(site, "img", "og")
    os.makedirs(out, exist_ok=True)
    made = 0
    # بنجمّع المتاح لكل slug وناخد أكبر عرض موجود — مصدر أصغر من 1200 مش هيمنع صورة المشاركة
    best = {}
    for f in sorted(os.listdir(os.path.join(site, "img"))):
        m = re.fullmatch(r"(.+)-(1200|800|400)\.webp", f)
        if not m:
            continue
        slug, w = m.group(1), int(m.group(2))
        if slug not in best or w > best[slug][0]:
            best[slug] = (w, f)
    for slug, (w, f) in sorted(best.items()):
        src = os.path.join(site, "img", f)
        dst = os.path.join(out, slug + ".jpg")
        if os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
            continue
        im = Image.open(src).convert("RGB")
        w, h = im.size
        target_ratio = 1200 / 630
        if w / h > target_ratio:
            new_w = int(h * target_ratio)
            left = (w - new_w) // 2
            im = im.crop((left, 0, left + new_w, h))
        else:
            new_h = int(w / target_ratio)
            top = int((h - new_h) * 0.35)
            im = im.crop((0, top, w, top + new_h))
        im = im.resize((1200, 630), Image.LANCZOS)
        im.save(dst, "JPEG", quality=82, optimize=True, progressive=True)
        made += 1
    if made:
        print(f"  · صور og اتبنت: {made}")
    return made


# ---------------------------------------------------------------- main

def gate_guard(pages):
    """كل صفحة سجلها في gate-failures.json لازم تطلع noindex على المخرج النهائي.

    ٢/١ ١٨:٤٢ (main): «صفحة قديمة معروفة، البناء يشيلها، وبعد البناء نتأكد إنها بقت noindex
    أو ٤٠٤. مش تم.» الحارس بيقيس الملفات مش النية: البسط = صفحات فاشلة طلعت noindex،
    والمقام = كل الصفحات اللي مسارها بيطابق سجل فاشل. المقام لو كبر عن البسط يبقى فيه
    مسار تاني حكم البوابة مش واصلاله — وده بالظبط اللي كان بيحصل تحت trends/ وen/.
    """
    bad = set(_gate_noindex_slugs())
    ok, miss = 0, []
    for p in pages:
        if _gate_slug_of(getattr(p, "rel", "")) not in bad:
            continue
        try:
            t = open(p.path, encoding="utf-8", errors="ignore").read(4000)
        except OSError:
            continue
        if 'content="noindex' in t:
            ok += 1
        else:
            miss.append(p.rel)
    return {"ok": ok, "tot": ok + len(miss), "miss": miss}


def gate_guard_line(g):
    return "· حارس البوابة: %d/%d صفحة فاشلة طلعت noindex" % (g["ok"], g["tot"])


def _canon_of(text):
    """مسار الـcanonical ومسار الصفحة، من نصّين. مفيش urllib.parse في الملف ده."""
    def _up(_u):
        _t = str(_u or "")
        if "//" in _t:
            _t = _t.split("//", 1)[1]
            _t = _t.split("/", 1)[1] if "/" in _t else ""
            _t = "/" + _t
        return _t.rstrip("/")
    m = re.search(r'<link rel="canonical" href="([^"]*)"', text)
    return (_up(m.group(1)) if m else ""), m


def _is_own_card(rel, cpath):
    nm = (rel.split("/")[1]
          if (rel or "").startswith("trends/") and (rel or "").count("/") >= 2 else "")
    return bool(nm) and cpath.endswith("/trend-" + nm)


def canon_sweep(pages):
    """كنس أخير: أي صفحة `index,follow` والـcanonical مش عليها → `noindex,follow`.

    ٢/١ ١٩:٣٠ (main): القاعدة في build_head لوحدها مش كفاية — وقت بناء الـhead الـcanonical
    بيكون على الصفحة، وبعدها بيرجع لمسار المقال. الكنس على الملفات بعد كل كاتب هو اللي يثبّت.
    """
    fixed, exempt = [], 0
    for p in pages:
        try:
            t = open(p.path, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        cpath, _m = _canon_of(t)
        mepath = _canon_of('<link rel="canonical" href="%s">' % (p.url or ""))[0]
        if not cpath or cpath == mepath:
            continue
        if _is_own_card(p.rel, cpath):
            exempt += 1
            continue
        if 'content="index' not in t:
            continue
        new = t.replace('content="index,follow', 'content="noindex,follow', 1)
        if new == t:
            continue
        try:
            with open(p.path, "w", encoding="utf-8") as fh:
                fh.write(new)
            fixed.append(p.rel)
        except OSError:
            pass
    return {"fixed": fixed, "exempt": exempt}


def canon_sweep_line(g):
    return "· كنس الـcanonical: %d صفحة اتحوّلت noindex · %d استثناء (كارت→مقاله)" % (
        len(g["fixed"]), g["exempt"])


def _robots_token(text):
    m = re.search(r'<meta name="robots" content="([^"]*)"', text or "")
    return (m.group(1).split(",")[0] if m else "")


def _robots_reason(page, want_noindex):
    """السبب من الكود، مكتوب — مش استنتاج بعد كده. بيرجّع '' لو مفيش سبب معروف."""
    h = page.html or ""
    if "<!--trend-nosource-->" in h:
        return "marker:nosource"
    if "<!--trend-duplicate-->" in h:
        return "marker:duplicate"
    if "<!--trend-deal-->" in h:
        return "marker:deal"
    if "<!--trend-dupsrc-->" in h:
        return "marker:dupsrc"
    if _gate_slug_of(getattr(page, "rel", "")) in _gate_noindex_slugs():
        return "gate:failed-live-page"
    if re.search(r'http-equiv="refresh"', h):
        return "redirect"
    _cm = re.search(r'<link rel="canonical" href="([^"]*)"', h)
    if _cm:
        def _up(_u):
            _t = str(_u or "")
            if "//" in _t:
                _t = _t.split("//", 1)[1]
                _t = _t.split("/", 1)[1] if "/" in _t else ""
                _t = "/" + _t
            return _t.rstrip("/")
        if _up(_cm.group(1)) and _up(_cm.group(1)) != _up(getattr(page, "url", "")):
            _nm = (page.rel.split("/")[1]
                   if (page.rel or "").startswith("trends/") and (page.rel or "").count("/") >= 2 else "")
            if _nm and _up(_cm.group(1)).endswith("/trend-" + _nm):
                return "canonical:card-to-own-article(exempt)"
            return "canonical:not-self"
    if not want_noindex:
        return "article:conditions-met"
    return ""


def flip_ledger(pages, before):
    """سجل الانقلاب: كل صفحة بتتغيّر حالتها بين بناء وبناء، بسطر فيه السبب من الكود."""
    flips, unknown = [], []
    for p in pages:
        try:
            now = _robots_token(open(p.path, encoding="utf-8", errors="ignore").read())
        except OSError:
            continue
        was = before.get(p.rel, "")
        if not was or not now or was == now:
            continue
        row = {"rel": p.rel, "from": was, "to": now,
               "why": _robots_reason(p, now == "noindex")}
        flips.append(row)
        if not row["why"]:
            unknown.append(row)
    return {"flips": flips, "unknown": unknown}


def flip_ledger_line(g):
    idx = sum(1 for f in g["flips"] if f["to"] == "index")
    ni = sum(1 for f in g["flips"] if f["to"] == "noindex")
    return ("· انقلاب robots: %d انقلاب (%d → index · %d → noindex) · %d من غير سبب معروف"
            % (len(g["flips"]), idx, ni, len(g["unknown"])))


def canon_guard(pages):
    """أي صفحة `index,follow` والـcanonical مش عليها = فشل البناء (main 19:29).

    الاستثناء الوحيد: كارت `trends/<slug>` اللي الـcanonical بتاعه مقاله `trend-<slug>/`،
    مطابقة بالبنية. الحارس بيطبع التلات أرقام كل بناء: اتقاس · استثناء · مخالف — عشان
    الاستثناء لو كبر يبان، والحالة ترجع تبان قبل ما توصل لـGoogle.
    """
    scanned = exempt = 0
    bad = []
    for p in pages:
        try:
            t = open(p.path, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        cm = re.search(r'<link rel="canonical" href="([^"]*)"', t)
        if not cm:
            continue
        scanned += 1

        def _up(_u):
            _t = str(_u or "")
            if "//" in _t:
                _t = _t.split("//", 1)[1]
                _t = _t.split("/", 1)[1] if "/" in _t else ""
                _t = "/" + _t
            return _t.rstrip("/")
        _c = _up(cm.group(1))
        _me = _up(p.url)
        if not _c or _c == _me:
            continue
        _nm = (p.rel.split("/")[1]
               if (p.rel or "").startswith("trends/") and (p.rel or "").count("/") >= 2 else "")
        if _nm and _c.endswith("/trend-" + _nm):
            exempt += 1
            continue
        if 'content="index' in t:
            bad.append(p.rel)
    return {"scanned": scanned, "exempt": exempt, "bad": bad}


def canon_guard_line(g):
    return ("· حارس الـcanonical: %d صفحة اتقاست · %d استثناء (كارت→مقاله) · %d مخالف"
            % (g["scanned"], g["exempt"], len(g["bad"])))


def marker_guard(pages):
    """يعدّ العلامتين على المخرج النهائي. بيرجّع أعداد ومجموع من مصدرين مختلفين.

    2027-01-02 18:29 (main): السطر كان بيطبع `_ok_src, _ok_src` — يعني «X/X» دايمًا ومستحيل
    يبان ناقص. البسط من اللي عدّى، والمقام من اللي عدّى + اللي رجع، ويتحسبوا في مكان واحد
    عشان الاختبار يقدر يشوف الفرق.
    """
    ok_src = ok_dup = 0
    bad_src, bad_dup = [], []
    for p in pages:
        try:
            t = open(p.path, encoding="utf-8", errors="ignore").read(4000)
        except OSError:
            continue
        is_ni = 'content="noindex' in t
        if "<!--trend-nosource-->" in t:
            if is_ni:
                ok_src += 1
            else:
                bad_src.append(p.rel)
        if "<!--trend-duplicate-->" in t:
            if is_ni:
                ok_dup += 1
            else:
                bad_dup.append(p.rel)
    return {"ok_src": ok_src, "tot_src": ok_src + len(bad_src), "bad_src": bad_src,
            "ok_dup": ok_dup, "tot_dup": ok_dup + len(bad_dup), "bad_dup": bad_dup}


def marker_guard_line(g):
    return ("· حارس robots: بلا مصدر %d/%d noindex · مكرر %d/%d noindex"
            % (g["ok_src"], g["tot_src"], g["ok_dup"], g["tot_dup"]))


def _self_test():
    """الحالة المتعمّدة اللي كسرت ٤٣ مقالة النهاردة: مقال في السجل + noindex.

    المفروض: العقدة تفضل NewsArticle (والـnoindex يفضل مكانه). اللي كان بيحصل: WebPage،
    وبعد كده `is_article` بيفضل False للأبد لأن البيلد بيقرا ناتجه.
    """
    import shutil
    import tempfile
    global _SECTIONS, _GATE_NOINDEX
    site = tempfile.mkdtemp(prefix="seo-selftest-")
    base = "https://example.test/site/"
    cfg = json.loads(read(os.path.join(HERE, "seo.json")))
    slug = "zz-selftest-article"
    filler = "كلمة " * 240
    page_html = ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
                 '<title>عنوان الاختبار</title>'
                 '<meta name="robots" content="noindex,follow">'
                 '<script type="application/ld+json">{"@context":"https://schema.org",'
                 '"@type":"WebPage","url":"https://example.test/site/zz-selftest-article/"}</script>'
                 '</head><body><main id="main"><article class="story"><header class="ahead">'
                 '<h1>عنوان الاختبار</h1></header><p class="dek">وصف الاختبار</p>'
                 '<p><time datetime="2027-01-02T10:00:00+02:00">٢ يناير</time> ' + filler +
                 '</p></article></main></body></html>')
    card_html = ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
                 '<title>كارت الاختبار</title><meta name="robots" content="noindex,follow">'
                 '</head><body><main class="trend-main"><h1>كارت الاختبار</h1>'
                 '<p>' + filler + '</p></main></body></html>')
    try:
        os.makedirs(os.path.join(site, slug))
        os.makedirs(os.path.join(site, "trends", "zz-selftest-card"))
        with open(os.path.join(site, slug, "index.html"), "w", encoding="utf-8") as fh:
            fh.write(page_html)
        with open(os.path.join(site, "trends", "zz-selftest-card", "index.html"), "w", encoding="utf-8") as fh:
            fh.write(card_html)
        _SECTIONS = {slug: "tech"}
        _GATE_NOINDEX = {slug}   # الحالة الحقيقية: مقال فشل البوابة، فبقى noindex
        art = Page(site, slug + "/index.html", base)
        assert art.is_article, "self-test: مقال في السجل اتقرا كارت (is_article من الهيد)"
        assert art.date_published, "self-test: تاريخ النشر ماتقريش من المتن"
        ahead = build_head(art, cfg, base)
        assert re.search(r'"@type"\s*:\s*"NewsArticle"', ahead), "self-test: المقال طلع WebPage"
        assert 'noindex' in ahead, "self-test: الـnoindex اتمسح من المقال"
        card = Page(site, "trends/zz-selftest-card/index.html", base)
        assert not card.is_article, "self-test: الكارت اتحسب مقال"
        chead = build_head(card, cfg, base)
        assert not re.search(r'"@type"\s*:\s*"NewsArticle"', chead), "self-test: الكارت طلع NewsArticle"
        assert 'noindex' in chead, "self-test: الكارت فقد الـnoindex"
    finally:
        _SECTIONS = None
        _GATE_NOINDEX = None
        shutil.rmtree(site, ignore_errors=True)
    print("✓ self-test: مقال noindex → NewsArticle بـnoindex · كارت → WebPage بـnoindex")


def _self_test_future_date():
    """٢/١ ١٨:٤٧ (main): `<time>` في المتن ممكن يكون تاريخ حدث مش تاريخ نشر.

    الحالة الحقيقية: `al-ahly-heylab-emta` فيها `2027-01-05T17:00:00+02:00` لماتش جايّ.
    القاعدة اللي بتاخد أول `<time>` بتحوّل تاريخ الحدث لتاريخ نشر، و`newest` بيتحرك،
    ونافذة الـ٤٨ ساعة بتسقّط خريطة الأخبار كلها. الاختبار بيمنع رجوعها.
    """
    _future = ('<article><header><time datetime="2027-01-05T17:00:00+02:00">5 يناير</time>'
               '</header><p>متن</p></article>')
    assert _published_from_body(_future) is None, \
        "self-test: تاريخ في المستقبل اتحسب تاريخ نشر"
    _today = ('<article><header><time datetime="2027-01-02T10:00:00+02:00">2 يناير</time>'
              '</header><p>متن</p></article>')
    assert _published_from_body(_today), "self-test: تاريخ النهاردة اترفض"
    _none = '<article><p>مفيش وقت خالص</p></article>'
    assert _published_from_body(_none) is None, "self-test: متن بلا وقت رجّع تاريخ"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true",
                    help="اختبار الحالة المتعمّدة: مقال noindex لازم يفضل NewsArticle")
    ap.add_argument("--site", required=False)
    ap.add_argument("--base-url", required=False)
    ap.add_argument("--config", default=os.path.join(HERE, "seo.json"))
    ap.add_argument("--compose", action="store_true")
    ap.add_argument("--no-og", action="store_true")
    ap.add_argument("--strict", action="store_true", help="يفشل لو مقال ناقصه حاجة أساسية")
    ap.add_argument("--stamp", default=None, help="مكان ملف بصمة البناء (افتراضي: جنب فولدر الموقع)")
    args = ap.parse_args()

    if args.self_test:
        _self_test()
        _self_test_future_date()
        print("✓ self-test: is_article + تاريخ النشر في المستقبل")
        return
    if not args.site:
        ap.error("--site مطلوب (أو --self-test)")

    site = os.path.abspath(args.site)
    base = args.base_url.rstrip("/") + "/"
    cfg = json.loads(read(args.config))

    if args.compose:
        print("· بناء صفحات ثابتة:")
        compose_pages(site, cfg)

    pages = [Page(site, rel, base) for rel in discover(site)]
    print(f"· {len(pages)} صفحة، الأساس: {base}")

    # ٢/١ ٢٠:١٠ (main): حالة كل صفحة قبل البناء — أساس سجل الانقلاب.
    _robots_before = {p.rel: _robots_token(p.head) for p in pages}
    changed = sum(1 for p in pages if patch_page(p, cfg, base))
    print(f"  · اتعدّل الـhead في {changed} صفحة")

    fill_author_list(site, cfg, base)
    newest = write_sitemaps(site, cfg, base, pages)
    rebase_feed(site, base)
    if not args.no_og:
        ensure_og_images(site)

    if not os.path.exists(os.path.join(site, cfg["site"]["logo"])):
        print(f"  ! {cfg['site']['logo']} مش موجود — شغّل make_brand_assets.sh", file=sys.stderr)

    stamp_path = args.stamp or os.path.join(os.path.dirname(site), ".seo-stamp.json")
    write_stamp(site, base, pages, stamp_path)

    if args.strict:
        problems, warnings = strict_report(pages, cfg, base, site)
        if warnings:
            print("\n· تحذيرات (مش بتوقف النشر):")
            for w in warnings:
                print("   - " + w)
        if problems:
            print("\n✗ المقالات دي مش جاهزة للنشر:")
            for pr in problems:
                print("   - " + pr)
            sys.exit(1)
        print("  ✓ كل المقالات عدّت الفحص الصارم")

    # 2027-01-02 18:13 (main): حارس على المخرج النهائي — أي صفحة عليها علامة «بلا مصدر» وطلعت
    # index معناها إن كاتب تالت مسح القاعدة. البناء يفشل بدل ما ينجح وهو رجّع صفحة واحدة.
    # 2027-01-02 18:19 (main): رقمين منفصلين، مش رقم مجمّع. رقم واحد بيخفي اللي رجع.
    _g = marker_guard(pages)
    if _g["bad_src"] or _g["bad_dup"]:
        sys.exit("::error::robots guard: بلا مصدر %d/%d رجع index (أول: %s) · مكرر %d/%d رجع index (أول: %s)"
                 % (len(_g["bad_src"]), _g["tot_src"], _g["bad_src"][0] if _g["bad_src"] else "-",
                    len(_g["bad_dup"]), _g["tot_dup"], _g["bad_dup"][0] if _g["bad_dup"] else "-"))
    print(marker_guard_line(_g))

    # ٢/١ ١٨:٤٢ (main): حارس تاني على نفس المخرج — حكم البوابة لازم يوصل لكل مسار.
    _gg = gate_guard(pages)
    if _gg["miss"]:
        sys.exit("::error::robots guard: %d من %d صفحة فاشلة لسه index (أول: %s)"
                 % (len(_gg["miss"]), _gg["tot"], _gg["miss"][0]))
    print(gate_guard_line(_gg))

    # ٢/١ ١٩:٣٠ (main): الحارس على الـcanonical — بس مش حارس وبس. جربته حارس فمسك ٢ صفحات
    # وbuild_head ما كانش بيحلّها: وقت ما بيتبني الـhead الـcanonical بيكون على الصفحة، وبعد
    # ما build_seo يخلص بيرجع لمسار المقال. فالكنس بيحصل هنا في الآخر، على الملفات، بعد كل
    # كاتب — وبعده الحارس بيتأكد إن مفيش ولا واحدة فاضلة.
    _cs = canon_sweep(pages)
    print(canon_sweep_line(_cs))
    _cg = canon_guard(pages)
    if _cg["bad"]:
        sys.exit("::error::canonical guard: %d صفحة index,follow والـcanonical مش عليها "
                 "(أول: %s)" % (len(_cg["bad"]), _cg["bad"][0]))
    print(canon_guard_line(_cg))

    # ٢/١ ٢٠:١٠ (main): سجل الانقلاب + حارس. صفحة انقلبت من غير سبب في الكود = البناء يفشل.
    _fl = flip_ledger(pages, _robots_before)
    if _fl["unknown"]:
        sys.exit("::error::flip ledger: %d صفحة غيّرت حالتها من غير سبب معروف (أول: %s %s→%s)"
                 % (len(_fl["unknown"]), _fl["unknown"][0]["rel"],
                    _fl["unknown"][0]["from"], _fl["unknown"][0]["to"]))
    print(flip_ledger_line(_fl))
    _toks = []
    for _p in pages:
        try:
            _toks.append(_robots_token(open(_p.path, encoding="utf-8", errors="ignore").read()))
        except OSError:
            pass
    _idx = sum(1 for _t in _toks if _t == "index")
    print("· robots على المخرج: %d index · %d noindex" % (_idx, len(_toks) - _idx))
    if _fl["flips"]:
        try:
            _lp = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               "data", "robots-flips.jsonl")
            with open(_lp, "a", encoding="utf-8") as _fh:
                for _f in _fl["flips"]:
                    _fh.write(json.dumps({"at": datetime.now().isoformat(timespec="seconds"),
                                          **_f}, ensure_ascii=False) + "\n")
        except OSError:
            pass

    # تقرير سريع
    print("\n· عيّنة:")
    for p in pages[:3]:
        print(f"  {p.rel} | {len(p.seo_title(cfg))} حرف عنوان | {len(p.seo_description(cfg))} وصف")
    print(f"\n· أحدث نشر: {newest}")
    if _TWINS:
        print(f"· توأم الترند: {_TWIN_HITS} كارت بيشاور على مقاله (من {len(_TWINS)} في الخريطة)")


if __name__ == "__main__":
    main()

