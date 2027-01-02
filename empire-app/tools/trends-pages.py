#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Turn the trend feed's eligible rows into pages on the site, in the same cycle that publishes them.

main, 26 Dec 17:34: the target is visitors, and a feed nobody can land on is not distribution. The
measured baseline was 1 page for 44 rows. This writes one page per eligible row - a row the publisher
already decided is ready, fresh and titled - into ala-ras-kol-daqiqa/trends/<slug>/index.html, plus an
index. It reads only what the feed itself carries, so a row with no brief still gets a page that quotes
its source and says so, instead of a page that invents the rest.

Idempotent by slug: a row that already has a page is left alone. Nothing here can fail a publish.

main, 27 Dec 07:55: a single-source item never becomes a published page - it stays in the feed, queued,
until a second outlet carries it. So this skips any row under two outlets, and takes down a page it
wrote earlier for a row that is still single-source in the current feed.
"""
import datetime
import html
import html as html_mod
import hashlib
import urllib.parse
import urllib.request
import glob
import json
import os
import re
import shutil
import subprocess
import sys

# 2026-12-30 17:40 (main): على لوكيل ASCII أي print فيه عربي بيرمي
# «'ascii' codec can't encode characters» وبيوقّف البوابة. العربية مش استثناء في اللوج،
# هي المحتوى نفسه. الحاجز ده بيخلّي المخرجات UTF-8 دايمًا، واللي مش قابل للترميز بيتكتب بدل ما يوقّف.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from trends_card import draw_card, alt_text
except Exception:  # pillow missing is not a reason to lose the page
    draw_card = alt_text = None

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FEED = os.path.join(ROOT, "data", "trends", "latest.json")
OUTDIR = os.path.join(ROOT, "ala-ras-kol-daqiqa", "trends")
SITE = "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/trends/"
ORIGIN = "https://msalah3003-blip.github.io"

# 2026-12-30 18:40 (A-132): الخاصية بقت مدخل، مش ثابت في الكود. المقيس على فيد 16:09:06Z:
# ١١ صف publishable على ٨ خصائص، وكلهم كانوا بيتكتبوا في مجلد ala-ras-kol-daqiqa/trends لأن
# OUTDIR وSITE ثابتين — فالمولّد كان بيعدّ موقع واحد. الخريطة دي فيها الخصائص اللي ليها موقع
# بيرد 200 فعلًا (قياس 18:22 على الاستضافة: architecture-engineer 200 · thikaa 200 · akhbar 200 ·
# ala-ras 200 · tarikh-hadarat 404 · atlas-water 404 · mostaqbal-alalam 404). خاصية مش في
# الخريطة ملهاش صفحة هنا: الرابط اللي بيوصل 404 أسوأ من صفحة مش موجودة.
PROPERTY_SITES = {
    "ala-ras-kol-daqiqa": "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/trends/",
    "architecture-engineer": "https://msalah3003-blip.github.io/architecture-engineer/trends/",
    "thikaa": "https://msalah3003-blip.github.io/thikaa/trends/",
    "akhbar": "https://msalah3003-blip.github.io/akhbar/trends/",
    # 2027-01-01 (main 10:42): `ashum` موقع حي على GitHub Pages (200 · مجلد فيه صفحات) وكان
    # رايح له صف جاهز من غير باني. اتضاف. ملاحظة على الباقي: `mostaqbal-alalam` و
    # `little-hearts-world-tv` مش مواقع GitHub — دول بلوجات Blogger حية (200 على blogspot)،
    # فمش مكانهم هنا، و`mostaqbal-alalam` موقوف بقرار main لحد 6 يناير.
    "ashum": "https://msalah3003-blip.github.io/ashum/trends/",
    # ٢/١ ١٥:٣٠ (main): وجهتين حيّتين كانوا بيتحسبوا «مسار ميّت» وهم مش مسجّلين.
    # المقيس ٢ يناير ١٥:٣٠: tarikh-hadarat ٢٠٠ («تاريخ وحضارات») · thughrat ٢٠٠
    # («ثغرات · أمن الذكاء الاصطناعي»). الاتنين مالهمش مجلد trends/ بعد — الباني هيعمله.
    "tarikh-hadarat": "https://msalah3003-blip.github.io/tarikh-hadarat/trends/",
    "thughrat": "https://msalah3003-blip.github.io/thughrat/trends/",
}
# ٢/١ ١٥:٤١ (main): الوركفلو بتاع ala-ras بيكتب نفس المسار (`ala-ras-kol-daqiqa/trends/`)،
# فبنائين على نفس الملفات = ضياع بيانات. الخاصية دي بتتشال من القايمة المولّدة للوركفلو
# هنا في السكربت، مش باستثناء في الـyaml — عشان يفضل لو حد عدّل الوركفلو.
EXTERNALLY_BUILT = {"ala-ras-kol-daqiqa"}

# 2027-01-01: وجهات Blogger الحية — مصدرها `_BLOG_HOSTS` في trends-publish.py. مش مواقع
# GitHub، فمش مكانها في PROPERTY_SITES، وبتتنشر من مسار تاني. القايمة دي للعدّ بس.
BLOG_PROPERTIES = {"arabeytak", "alamaq-albihar", "hekayat-alnojoom", "little-hearts-world-tv",
                   "matbakh-elbait", "simple-science-explained", "mostaqbal-alalam",
                   # 2027-01-01 (main 11:04): arabic-animal-world-ar بلوج حيّ — blogspot 200،
                   # ومسجّل في data/audience/blogs-2026-12-31.json وdata/posts/feed.json. كان ناقص
                   # من السجل، فصفوفه كانت بتتحسب route_404. وsharh-bebasata بلوج حيّ برضه
                   # (blogspot 200) وهو الوجهة اللي /simple-explainers/ اتقفل عليها في sitemap_finalize.py.
                   "arabic-animal-world-ar", "sharh-bebasata"}

# ٢/١ ١٥:٤١ (main): `PROPERTY_SITES` بيقول المسار، مش بيقول مين بيكتب. القايمة المولّدة منه
# بقت بتشمل `ala-ras-kol-daqiqa` كمان، والوركفلو بيبنيها مرتين (البناء الافتراضي + `--property`).
# الحل: مالك مكتوب لكل خاصية. الافتراضي `trends` (اللي بيبني من الفيد)، وأي خاصية ليها وركفلو
# خاص بتتسجل هنا. الاستثناء بالاسم في الوركفلو بيكسر أول ما حد يضيف خاصية — الخريطة دي بتفضل.
DEFAULT_WRITER = "trends"
PROPERTY_WRITER = {
    "ala-ras-kol-daqiqa": "ala-ras-kol-daqiqa",
}


def properties_for(workflow):
    """الخصائص اللي الوركفلو ده بيكتبها. `all` بترجّع المسجّل كله (للكوميت والنشر)."""
    if (workflow or "").strip() in ("all", ""):
        return sorted(PROPERTY_SITES)
    return sorted(p for p in PROPERTY_SITES
                  if PROPERTY_WRITER.get(p, DEFAULT_WRITER) == workflow.strip())


DEFAULT_PROPERTY = "ala-ras-kol-daqiqa"


def _asked_property():
    """--property <name> or TREND_PROPERTY; empty means the default property."""
    if "--property" in sys.argv:
        i = sys.argv.index("--property")
        if i + 1 < len(sys.argv):
            return (sys.argv[i + 1] or "").strip()
    return (os.environ.get("TREND_PROPERTY") or "").strip()


def use_property(name):
    """Point OUTDIR, SITE and the gate file at one property. A property with no measured site stops here."""
    global OUTDIR, SITE, GATE_PATH
    if name not in PROPERTY_SITES:
        raise SystemExit("trends-pages: الخاصية %s ملهاش موقع بيرد 200 — مفيش صفحة بتتكتب" % name)
    OUTDIR = os.path.join(ROOT, name, "trends")
    SITE = PROPERTY_SITES[name]
    if name != DEFAULT_PROPERTY:
        # كل خاصية ليها بوابة لوحدها، وإلا تشغيل خاصية يمسح قياس التشغيل الأساسي
        GATE_PATH = os.path.join(ROOT, "data", "trends", "gate-%s.json" % name)
    return name


# main, 2026-12-29 17:47: a trend page under 200 words is not an article, it is a thin page - and the
# same site took 318 thin pages out of the index today. A page that cannot say 200 words of its own
# does not get born here; the row stays in the feed and on its blog, and the editorial line (200-935
# words) is where a full article comes from. Measured on the 15:10:12Z feed: the eight pages this
# builder wrote carry 88-131 words in their article block.
MIN_ARTICLE_WORDS = int(os.environ.get("TREND_MIN_ARTICLE_WORDS") or 200)


# 2026-12-30 (main): الصفحة تتبني من متن المقال، مش من الصفحة اللي حواليه.
# المقيس على فيد 13:33:07Z (٢٥ صف): ١٩ صف كان فيهم بلوكات جانبية أو أرقام من خبر تاني — بلوك
# «أسعار الذهب» في youm7 وصل لصفحة حادثة مرور — وده حصل في ١٥ دومين مختلف، فالقاعدة واحدة عامة
# ومفيش أي شرط خاص بدومين. الصف اللي الفلتر مش قادر يضمنه بيترفض: صف مرفوض = صفحة ناقصة،
# صف غلط = صفحة غلط.
BOILERPLATE = re.compile(
    r"(ذات صلة|متعلق|اقرأ|اقرا|قد يهمك|قد يعجبك|شاهد أيضا|شاهد ايضا|تابعنا|اشترك|جميع الحقوق|"
    r"أسعار الذهب|سعر الذهب|سعر الدولار|الدولار اليوم|حظك اليوم|مواقيت الصلاة|أسعار|"
    r"newsletter|subscribe|related|recommend|المزيد من|الأكثر قراءة|الأكثر مشاهدة|"
    r"توك شو|بث مباشر|الطقس|مواعيد)", re.I)
BYLINE = re.compile(r"(أضف للمفضلة|شارك|طباعة|تعليقات|\d{1,2}/\S+/\d{4}|\d{1,2}:\d{2}\s*(ص|م)\b)")
_FACT_STOP = set("من في على إلى عن أن إن ما لا مع قد كان كانت يكون هو هي هم نحن أنا لم لن كل بعض أي أو ثم لكن فقد وقد كما هذا هذه ذلك التي الذي بين منذ خلال حتى".split())
_DANGLE = ("بين", "من", "إلى", "على", "عن", "في", "مع", "بنحو", "حوالي", "بـ", "لـ", "و", "أو",
           "أن", "إن", "التي", "الذي", "ضد", "خلال", "حتى", "دون")
_VERB = re.compile(r"(^|\s)(ي|ت|ن|أ)[\u0621-\u064A]{3,}|(^|\s)(قال|ذكر|أعلن|أكد|كشف|أضاف|أشار|أوضح|"
                   r"بلغ|سجل|حقق|ارتفع|انخفض|وصل|بدأ|أصبح|تضمن|شهد|قدم|أطلقت|قالت|ذكرت)")
_CLEAN_CACHE = {}
CLEAN_MIN_WORDS = int(os.environ.get("TREND_CLEAN_MIN_WORDS") or 200)
CLEAN_MIN_FACTS = int(os.environ.get("TREND_CLEAN_MIN_FACTS") or 4)


def _fetch_source(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; trend-engine/1.0)"})
    raw = urllib.request.urlopen(req, timeout=timeout).read()
    for enc in ("utf-8", "cp1256", "latin-1"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("utf-8", "ignore")


def _toks(text):
    return {w for w in re.findall(r"[\u0621-\u064A]{4,}", text or "") if w not in _FACT_STOP}


def _blocks(html_text):
    """Paragraph-sized blocks only. <li> is deliberately absent: on the measured pages it carried the
    navigation menu and the related-links list, which is how a menu line reached an article body."""
    h = re.sub(r"(?is)<(script|style|noscript|iframe|nav|footer|header|aside)[^>]*>.*?</\1>", " ", html_text)
    h = re.sub(r"(?is)<(div|section|ul)[^>]*(class|id)=\"[^\"]*(related|sidebar|more-|also|recommend|"
               r"promo|widget|advert|ads|share|tags|comment|breadcrumb|news-list|most-read|popular)[^\"]*\""
               r"[^>]*>.*?</\1>", " ", h)
    out = []
    for m in re.finditer(r"(?is)<(p|h2)[^>]*>(.*?)</\1>", h):
        t = html_mod.unescape(re.sub(r"[ \t\u00a0]+", " ", re.sub(r"(?s)<[^>]+>", " ", m.group(2)))).strip()
        if len(t.split()) >= 8:
            out.append(t)
    return out


_ARTICLE_BOX = re.compile(
    r"(?is)<(article|main)\b[^>]*>(.*?)</\1>|"
    r"<(div|section)\b[^>]*(class|id)=\"[^\"]*(article-body|post-content|entry-content|article__body|"
    r"story-body|articleBody)[^\"]*\"[^>]*>(.*?)</\3>")


def _article_blocks(html_text):
    """The block texts that sit inside the story's own container.

    2027-01-01 15:12 (main): the only rule keeping a sentence was "it shares a word with the title",
    and on real articles the body rarely repeats the headline's words - measured on 8 rows: 2348 of
    4257 dropped words (55%) went out on that rule alone, while navigation and footers were already
    gone (19 blocks of 188). A sentence inside the article container is the story whatever its words;
    a sentence outside it still has to earn its place by the title. When no container exists the set
    is empty and the old behaviour stands - measured by agent 119: <article> on 0 of 5 domains.
    """
    h = re.sub(r"(?is)<(script|style|noscript|iframe)[^>]*>.*?</\1>", " ", html_text)
    out = set()
    for m in _ARTICLE_BOX.finditer(h):
        inner = m.group(2) or m.group(5) or ""
        for mm in re.finditer(r"(?is)<(p|h2)[^>]*>(.*?)</\1>", inner):
            t = html_mod.unescape(re.sub(r"[ \t\u00a0]+", " ", re.sub(r"(?s)<[^>]+>", " ", mm.group(2)))).strip()
            if t:
                out.add(t)
    return out


def clean_facts(it):
    """The article's own sentences, or a refusal. Cached per URL: one fetch per row per run."""
    url = it.get("source_url") or ""
    if url in _CLEAN_CACHE:
        return _CLEAN_CACHE[url]
    res = {"ok": False, "why": "no source url", "code": "no_url", "facts": [], "words": 0, "dropped": 0}
    if not url:
        _CLEAN_CACHE[url] = res
        return res
    try:
        html_text = _fetch_source(url)
    except Exception as e:
        res["why"] = "fetch failed: %s" % type(e).__name__
        res["code"] = "fetch"
        _CLEAN_CACHE[url] = res
        return res
    blocks = _blocks(html_text)
    keep = [b for b in blocks if not BOILERPLATE.search(b) and not BYLINE.search(b)]
    _boxes = _article_blocks(html_text)
    res["dropped"] = len(blocks) - len(keep)
    ref = _toks(it.get("title_ar")) | _toks(it.get("quote"))
    facts, seen = [], set()
    for b in keep:
        for sent in re.split(r"(?<=[.!?؟])\s+", b):
            s = re.sub(r"^(و|كما|أما)\s+", "", sent.strip())
            s = re.sub(r"\s+", " ", s).strip()
            w = s.split()
            if len(w) < 10 or ".." in s or not _VERB.search(s):
                continue
            if w[-1].strip(".,،") in _DANGLE:
                continue
            # 2027-01-01 15:12 (main): inside the article container the sentence is the story even
            # when it shares no word with the headline; outside it, the title still decides.
            if not (_toks(s) & ref) and b not in _boxes:
                continue
            if s[:40] in seen:
                continue
            seen.add(s[:40])
            facts.append(s)
    res["facts"] = facts
    res["words"] = len(" ".join(facts).split())
    if len(facts) < CLEAN_MIN_FACTS:
        res["why"] = "%d facts (need %d)" % (len(facts), CLEAN_MIN_FACTS)
        res["code"] = "facts"
    elif res["words"] < CLEAN_MIN_WORDS:
        res["why"] = "%d clean words (need %d)" % (res["words"], CLEAN_MIN_WORDS)
        res["code"] = "clean_words"
    else:
        res["ok"] = True
        res["why"] = "ok"
        res["code"] = "ok"
    _CLEAN_CACHE[url] = res
    return res


GATE_PATH = os.path.join(ROOT, "data", "trends", "gate.json")
GATE_MAX_AGE_MIN = 60   # ملف أقدم من كده = فشل صامت في تشغيل سابق


def gate_age_minutes():
    """عمر gate.json بالدقايق من `generated_at` جواه — مش من mtime الملف.

    mtime مش بيفيد: الوركفلو بيعمل checkout جديد فكل ملف بيبان عمره صفر.
    الرقم الحقيقي هو اللي مكتوب في الملف نفسه.
    """
    try:
        with open(GATE_PATH, encoding="utf-8") as fh:
            d = json.load(fh)
        ts = str(d.get("generated_at") or "").strip()
        dt = datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")
        dt = dt.replace(tzinfo=datetime.timezone.utc)
        return (datetime.datetime.now(datetime.timezone.utc) - dt).total_seconds() / 60.0
    except Exception:  # noqa: BLE001
        return None


def write_gate(counter):
    """The gate's answer, in a file any agent can read.

    Why a file and not only a log line: a run's log is not readable by every agent that has to explain
    why the section got no pages today, and "0 pages" with no reason reads as a broken builder. This is
    the same numbers the step prints, written where they can be read without the Actions API.
    """
    doc = {
        "schema": "trends.gate/1",
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "eligible": counter.get("eligible", 0),
        "refused_clean_words": counter.get("refused_clean_words", 0),
        "refused_facts": counter.get("refused_facts", 0),
        "refused_fetch": counter.get("refused_fetch", 0),
        "refused_total": counter.get("refused_total", 0),
        # 2027-01-01 10:09 (main): أي شرط بيوقف صف لازم يكتب عدّاده. الملف ده كان فيه خمس مفاتيح،
        # والاتنين اللي بيوقفوا الصف قبل بوابة النضافة — `noquote` و`noroute` — مكانوش فيه، فملف
        # البوابة كان بيقول `eligible: 0` و`refused_total: 0` ومش قادر يفرّق بين «اترفض» و«محدش
        # بصّ عليه». مقيس على 08:04Z: gate-akhbar وgate-thikaa صفر/صفر، وكل خاصية فيها صف بيعدّي
        # الشروط ١–٦. مولّد بيقول «صفر» من غير ما يقول «صفر ليه» = مولّد أعمى.
        "noquote": counter.get("noquote", 0),
        "noroute": counter.get("noroute", 0),
        "other_property": counter.get("other_property", 0),
        "route_404": counter.get("route_404", 0),
        "route_blog": counter.get("route_blog", 0),
        "already": counter.get("already", 0),
        "thin_born": counter.get("thin_born", 0),
        "skipped": counter.get("skipped", 0),
        # 2027-01-02 09:10 (main): العدّاد اللي بيتحسب ومش بيتكتب في الملف مش موجود. `not_publishable`
        # اتحسب في اللوب واتطبع في اللوج، و`write_gate` بتبني قايمة مفاتيح ثابتة فماوصلش الملف —
        # نفس عيب `publishable` اللي الربط جاي يعالجه.
        "not_publishable": counter.get("not_publishable", 0),
        "duplicate_row": counter.get("duplicate_row", 0),
        # 2027-01-02 09:10 (main): `made` كان بيجمع مسارين مختلفين: صفحات من صفوف الفيد، وصفحات من
        # مقالات مكتوبة بإيد في `data/trends/written/`. الاتنين اتحادوا في رقم واحد، فـ`made: 10`
        # و`written: 0` كانا بيقروا كتناقض. الاتنين بقوا مفصولين.
        "made": counter.get("made", 0),
        "made_from_feed": counter.get("made_from_feed", 0),
        "made_from_written": counter.get("made_from_written", 0),
        # 2027-01-02 09:10 (main): `written` اسمه بيقول «صفحات اتكتبت» وبيعدّ «صفوف عندها مقال مكتوب».
        # الاسم الصح `rows_with_written_article`، وبيتضاف جنبه مش بدله: أي قارئ بيقرا `written` وكان
        # هيلاقي المفتاح مش موجود ويفهمها صفر - والغياب اللي بيتقري كصفر هو نفس العيب اللي بنصلحه.
        # `written` بيتشال بعد دورة كاملة، في تغيير لوحده.
        "written": counter.get("rows_with_written_article", counter.get("written", 0)),
        "rows_with_written_article": counter.get("rows_with_written_article",
                                                 counter.get("written", 0)),
        "queued": counter.get("queued", 0),
        "unclean": counter.get("unclean", 0),
        "feed_items": counter.get("feed_items", 0),
        "property": counter.get("property"),
        "note": ("eligible = rows whose source body passed the cleanliness gate this run. "
                 "refused_* are the rows that did not, by reason: too few clean words, too few facts, "
                 "or the source could not be fetched. A refused row is not published, not noindexed, "
                 "and stays in the feed."),
    }
    try:
        os.makedirs(os.path.dirname(GATE_PATH), exist_ok=True)
        tmp = GATE_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
        os.replace(tmp, GATE_PATH)
    except Exception as e:
        print("trends-pages: gate.json not written (%s)" % e)
    print("gate: eligible=%d refused_clean=%d refused_facts=%d refused_fetch=%d"
          % (doc["eligible"], doc["refused_clean_words"], doc["refused_facts"], doc["refused_fetch"]))
    return doc


_WRITER_STATE = ""  # "off" once the writer has said why it cannot run

_WRITTEN = None
# 2026-12-31 15:58 (A-132): عدّاد المقالات اللي بقت من غير صورة في الصفحة، بعد ما بطّلنا
# نحطّ card.png في <figure> على مقال. بيتطبع في اللوج بدل ما يفضل مخفي في الصفحة.
MISSING_IMAGE = []


def _image_size(src):
    """أبعاد الصورة من الملف نفسه. (0, 0) لما مش مقروءة — والسكربت بيشيل الأبعاد ساعتها."""
    try:
        if re.match(r"^https?://", src or ""):
            _p = os.path.join(ROOT, "ala-ras-kol-daqiqa", src.split("/ala-ras-kol-daqiqa/")[-1])
        else:
            _p = src
        if not (os.path.isfile(_p) and os.path.getsize(_p) > 24):
            return (0, 0)
        with open(_p, "rb") as f:
            head = f.read(64)
            if head[:8] == b"\x89PNG\r\n\x1a\n":
                return (int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big"))
            if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
                _c = head[12:16]
                if _c == b"VP8X":
                    return (int.from_bytes(head[24:27], "little") + 1,
                            int.from_bytes(head[27:30], "little") + 1)
                if _c == b"VP8 ":
                    return (int.from_bytes(head[26:28], "little") & 0x3FFF,
                            int.from_bytes(head[28:30], "little") & 0x3FFF)
                if _c == b"VP8L":
                    _b = int.from_bytes(head[21:25], "little")
                    return ((_b & 0x3FFF) + 1, ((_b >> 14) & 0x3FFF) + 1)
        return (0, 0)
    except Exception:  # noqa: BLE001
        return (0, 0)


def _written_articles():
    """مقالات مكتوبة بإيد، مفتاحها رابط المصدر اللي بترد عليه.

    2026-12-30 18:30 (A-132): المقيس على فيد 16:09:06Z: ٦ صفوف مصدرها نضيف (≥٢٠٠ كلمة و≥٤ وقايع)،
    واتنين منهم على مواقع شغالة، ووصلوا للمتن بـ٥٦ و٨٨ كلمة — الكاتب هو الحاجز مش المصدر. المقال
    المكتوب بإيد كان بيتسلّم كمرفق ومحدش بيقراه: المولّد بيقرا briefs.json والموديل. الجسر ده
    بيقرا `data/trends/written/<slug>.json` بمفتاح source_url، وبيستخدم فقراته كمتن الصفحة.
    البوابات زي ما هي: صفحة تحت ٢٠٠ كلمة في المتن لسه مبتتولدش.
    """
    global _WRITTEN
    if _WRITTEN is not None:
        return _WRITTEN
    _WRITTEN = {}
    d = os.path.join(ROOT, "data", "trends", "written")
    if os.path.isdir(d):
        for name in sorted(os.listdir(d)):
            if not name.endswith(".json"):
                continue
            try:
                a = json.load(open(os.path.join(d, name), encoding="utf-8"))
            except Exception as e:
                print("trends-pages: written/%s مش مقروء (%s)" % (name, e))
                continue
            u = (a.get("source_url") or "").strip()
            ps = [str(x).strip() for x in (a.get("paragraphs") or []) if str(x).strip()]
            if not (u and ps):
                # 2026-12-31 00:22 (A-132): الملف اللي مالوش source_url أو مالوش فقرات كان بيتخطى
                # بصمت — الكاتب يكتب المقال ويغلط في حقل، ومحدش يعرف. سطر واحد يقول السبب.
                print("trends-pages: written/%s اتخطى — %s" % (
                    name, "مفيش source_url" if not u else "مفيش فقرات"))
                continue
            if u and ps:
                _WRITTEN[u] = {"paragraphs": ps,
                               "source_line": a.get("source_line") or "",
                               "slug": a.get("slug") or name[:-5],
                               # 2026-12-30 20:33 (main 20:32): العنوان والتاريخ والخاصية بيلزمون
                               # مسار البناء من المقال لما الصف يخرج من الفيد.
                               "title": a.get("title") or "",
                               "written_at": a.get("written_at") or "",
                               "property": a.get("property") or "",
                               # 2026-12-31 15:58 (A-132): الصورة كانت في السجل وبتضيع هنا —
                               # الجسر كان بيبني paragraphs/source_line/slug/title/written_at/property
                               # وبس، والقالب بيكتب card.png في كل مقال. src/alt/credit بتمرّ زي ما هي.
                               "image": a.get("image") or None}
    return _WRITTEN


def written_article_for(it, facts):
    """One written article per row when a writer key is configured. None = the page falls back to the
    fact card it writes today, which is a smaller page, never a wrong one."""
    global _WRITER_STATE
    _w = _written_articles().get((it.get("source_url") or "").strip())
    if _w:
        return _w
    if _WRITER_STATE == "off":
        return None
    try:
        from trends_writer import write_article, WriterUnavailable, WriterFailed
    except Exception as e:
        _WRITER_STATE = "off"
        print("trends-pages: writer module not importable (%s)" % e)
        return None
    try:
        return write_article(it, facts)
    except WriterUnavailable as e:
        _WRITER_STATE = "off"
        print("trends-pages: مفيش مفتاح كتابة (%s) — الصفحات هتتكتب زي النهاردة" % e)
        return None
    except WriterFailed as e:
        print("trends-pages: الكتابة فشلت لـ%s (%s)" % (it.get("slug"), e))
        return None


def article_words(html_text):
    """Words in the page's own article block - the text a reader lands on, not the chrome."""
    m = re.search(r"(?is)<article[^>]*>(.*?)</article>", html_text)
    box = m.group(1) if m else html_text
    box = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", box)
    box = re.sub(r"(?s)<[^>]+>", " ", box)
    return len(html_mod.unescape(box).split())

# 2026-12-28 (A-14): <loc> carried the Arabic slug raw, and the host answers a request with raw
# Arabic 400 before it ever looks for the file - so the section map pointed at addresses nobody
# could fetch. Same encoder as the main map (.github/sitemap_finalize.py), not a second copy of
# the rule: one encoder, one safe set.
sys.path.insert(0, os.path.join(ROOT, ".github"))
try:
    from sitemap_finalize import encode as encode_url  # noqa: E402
except Exception:  # the .github tools are not importable here; same rule, same safe set
    import urllib.parse as _up

    def encode_url(url):
        parts = _up.urlsplit(url)
        return _up.urlunsplit((parts.scheme, parts.netloc,
                               _up.quote(_up.unquote(parts.path), safe="/!$&'()*+,;=:@-._~"),
                               parts.query, parts.fragment))
def _publish_blocked(it, today):
    """2027-01-02 08:10 (main): a flag nobody reads is a comment, not a gate.

    The feed has called rows unpublishable for a day while this writer kept making pages from them
    (measured: `aldhka-alastnaay-lys-sdyqk-tdhkr-hdhh-alnsaeh-alarba` went live at 05:10:04Z while its
    row said publishable false, held_for_blog and one corroborating link). The row is now refused here.

    One exception, and it is a date, not a judgement: `held_for_blog` holds a row until its date. On
    or after that date the hold stops blocking and the row is judged by the gates it carries - a hold
    that blocks for ever starves both paths.
    """
    if it.get("publishable"):
        return None
    _held = it.get("held") if isinstance(it.get("held"), dict) else {}
    _until = str(_held.get("held_until") or "")[:10]
    _reason = str(it.get("publishable_reason") or it.get("blocked_reason") or "")
    # ٢/١ ١٠:٠٧ (main): الحجز بقى على البلوجر بس. الصف المحجوز بيتنشر على الموقع، والبوابة
    # اللي بتقرر هي بوابات الصف نفسه (المصادر · الاقتباس · المتن) — مش تاريخ البلوجر.
    # كان: `_until <= today` — يعني الحجب بيبطّل يوم ٦ يناير. بقى: بيبطّل دلوقتي، على الموقع.
    if _reason.startswith("held_for_blog") or _held.get("rule") == "held_for_blog":
        return None
    return _reason or "publishable false"


MAX_AGE_HOURS = float(os.environ.get("FEED_SHORTLIST_MAX_AGE_HOURS") or 12)
FOLLOWUP_MAX_HOURS = float(os.environ.get("FEED_FOLLOWUP_MAX_AGE_HOURS") or 24)
LIMIT = int(os.environ.get("FEED_PAGES_MAX") or 40)

FIELD_AR = {"history": "تاريخ", "engineering": "هندسة", "health": "صحة", "ai": "ذكاء اصطناعي",
            "business": "أعمال", "cars": "سيارات", "science": "علوم", "entertainment": "فنون",
            "sports": "رياضة", "world": "عالم", "economy": "اقتصاد", "education": "تعليم"}


def esc(s):
    return html.escape(str(s or ""), quote=True)


# 2026-12-31 (main): an Arabic slug is not a slug for the site that consumes these pages. The record
# that ala-ras builds from a trend page is named "trend-" + this page's slug, and its plate path is
# "img/<slug>-1200.webp" - so an Arabic slug becomes a local image path with non-ASCII characters and
# no scheme, and gen.py's check_image crashes the whole build on it (run 52970484945, 13:09:56Z:
# ValueError at url.split("://", 1)). The root fix is in gen.py; until it lands, a new page is named in
# ASCII. A page that already exists under an Arabic name keeps it - renaming a live page would move a
# URL that is already served and linked, so only new slugs are transliterated.
_AR2LAT = {
    "ا": "a", "أ": "a", "إ": "e", "آ": "aa", "ب": "b", "ت": "t", "ث": "th", "ج": "j",
    "ح": "h", "خ": "kh", "د": "d", "ذ": "dh", "ر": "r", "ز": "z", "س": "s", "ش": "sh",
    "ص": "s", "ض": "d", "ط": "t", "ظ": "z", "ع": "a", "غ": "gh", "ف": "f", "ق": "q",
    "ك": "k", "ل": "l", "م": "m", "ن": "n", "ه": "h", "و": "w", "ي": "y", "ى": "a",
    "ة": "a", "ء": "", "ئ": "e", "ؤ": "o", "ـ": "",
    "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4", "٥": "5", "٦": "6", "٧": "7",
    "٨": "8", "٩": "9", "؟": "-",
}


def _ascii_slug(s):
    """Arabic -> readable Latin, then anything that is not a-z0-9 becomes a single dash."""
    out = []
    for ch in (s or ""):
        if ch in _AR2LAT:
            out.append(_AR2LAT[ch])
        elif ord(ch) < 128:
            out.append(ch)
        else:
            out.append("-")
    t = re.sub(r"[^a-z0-9]+", "-", "".join(out).lower()).strip("-")[:70].strip("-")
    return t


def _slug_fallback(it):
    """A name that always exists: the topic id when there is one, otherwise a hash of the title."""
    tid = str(it.get("topic_id") or "")[:8]
    if tid:
        return "trend-" + tid
    seed = str(it.get("title_ar") or it.get("title") or it.get("source_url") or "")
    return "trend-" + hashlib.sha1(seed.encode("utf-8")).hexdigest()[:8]


def slugify(it):
    s = (it.get("slug") or "").strip()
    if not s:
        s = re.sub(r"[^\w\u0600-\u06FF]+", "-", (it.get("title_ar") or "")).strip("-")[:70]
    s = s.strip("-")
    if not s:
        return _slug_fallback(it)
    if all(ord(c) < 128 for c in s):
        return s
    # the page may already be on disk under the Arabic name: it stays, and its row keeps pointing at it
    if os.path.isfile(os.path.join(OUTDIR, s, "index.html")):
        return s
    return _ascii_slug(s) or _slug_fallback(it)


def when(iso):
    try:
        d = datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        return d.strftime("%Y-%m-%d")
    except Exception:
        return ""


# 2026-12-27 (main 16:11): this property publishes news, not retail listings. Five pages in the
# sitemap were shop items - a Nike shoe at $120, Half-Life 2 at $2, a Playstation Christmas
# ornament, Star Wars Outlaws, a CAT Footwear sale - each a headline with a price and no source,
# sitting inside an Arabic news site and telling Google they are part of it. A price in the
# headline is the sharpest signal that a row is a listing rather than a story, so a row like that
# is never published, and any page already written for one is taken down.
DEAL_PRICE = re.compile(r"(\d+(?:[.,]\d+)?\s?(?:دولار|جنيه|ريال|درهم|يورو)|\$\s?\d+|\d+\s?€)", re.I)


def is_deal(title):
    return bool(DEAL_PRICE.search(title or ""))

# ٢/١ ١٠:١٥ (main): بوابة المصدر للمقال المكتوب بإيد. `outlet_count: 1` كان **مكتوب بالثابت** لكل
# مقال من written/ — رقم بيقول «فيه منفذ» من غير ما يسأل. و`build_from_written` كان المسار الوحيد
# اللي بيبني صفحة من غير أي بوابة مصدر، فمقالان مصدرهم `youm7` (٥٠٣ سايت وايد) و`parlmany` (٤٠٤،
# دومين ميت) كانوا هيعدّوا. البوابة هنا **بوابة مصدر بس** — الحجز والقدم بيخصوا الفيد، والمقال
# المكتوب بإيد قرار خلاص. واللي له صفحة أصلًا مايتلمسش: البوابة بتمنع **جديد**، ومش بتحذف موجود.
_SRC_REFUSED = {403, 406, 429}   # نفس قاعدة الناشر: الصفحة موجودة والسيرفر رفض العميل الآلي
# عدّاد على مستوى الموديول: `_gate` محلي جوه main، و build_from_written بيتندَه من برّه.
_WRITTEN_SKIPS = {"source_dead": 0}


def _source_alive(url, timeout=8):
    """هل رابط المصدر بيرد؟ ٢xx/٣xx وأي كود في `_SRC_REFUSED` = أيوه. غير كده لأ."""
    u = str(url or "").strip()
    if not u:
        return False
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (trends-pages)"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return 200 <= int(getattr(r, "status", 200)) < 400
    except Exception as exc:  # noqa: BLE001
        return getattr(exc, "code", None) in _SRC_REFUSED


def build_from_written(prop=None):
    """صفحة لكل مقال في data/trends/written/ ماله صفحة — من غير شرط صف في الفيد.

    2026-12-30 20:33 (main 20:32): مقال مكتوب بإيد وصفّه خرج من الفيد = مفيش صفحة، والفيد يفضل
    ثابت. ده جذر وقفتين النهاردة (09:15Z و16:09Z): اللوب فوق بيمشي على صفوف الفيد بس، والصف بيخرج
    لما القصة تعتق. المسار ده بيلف على written/ ويبني صفحة من المقال نفسه لكل ملف ماله صفحة —
    بنفس القالب ونفس بوابة الـ200 كلمة. الموجود بيتخطى، ومفيش كتابة فوق صفحة موجودة.
    """
    prop = prop or DEFAULT_PROPERTY
    made = []
    for u, w in _written_articles().items():
        sl = (w.get("slug") or "").strip()
        ps = w.get("paragraphs") or []
        if not sl or not ps:
            continue
        if (w.get("property") or DEFAULT_PROPERTY) != prop:
            # سطر واحد في تشغيل الخاصية الافتراضية، مش في كل تشغيل: الملف مش ضايع، بيتنشر في
            # تشغيل خاصيته، واللوج بيقول كده مرة واحدة.
            if prop == DEFAULT_PROPERTY:
                print("trends-pages: written/%s لمخاصية %s — بيتنشر في تشغيلها" % (
                    sl, w.get("property") or DEFAULT_PROPERTY))
            continue
        # 2026-12-31 (وكيل ١٣٨، main 12:01): الوجهة كانت OUTDIR/<slug> — نفس مسار الكارت.
        # فكل كارت موجود كان بيخلي المقال يتخطى، والمقال يتكتب فوق الكارت لو الكارت مش موجود.
        # المقال مكانه <property>/trend-<slug>/ — نفس اللي _card_article بيدوّر عليه ونفس
        # اللي الـcanonical بيعلن عليه. اتقاس: أسوان، الكارت index والمقال 404، والمقال مكتوب
        # في data/trends/written (٥٨٦ كلمة) وبيتخطى كل تشغيل.
        d = os.path.join(OUTDIR, "trend-" + sl)
        idx = os.path.join(d, "index.html")
        # 2026-12-31 17:06 (A-132): الصفحة الموجودة كانت بتتخطى بلا قراءة، فصفحة اتكتبت بقالب قديم
        # بتفضل بقالبها للأبد — الستة القديمة على trends.jpg وصفر figcaption وسجلها فيه صورة وكريدت.
        # بنرندر اللي المولّد هيكتبه دلوقتي ونكتب بس لو اختلف، نفس قاعدة مسار الفيد.
        _exists = os.path.exists(idx)
        if not _exists and not _source_alive(u):
            # جديد ومصدره مش بيرد -> مايتنشرش. الصفحة الموجودة بتفضل زي ما هي.
            print("trends-pages: written/%s — المصدر مش بيرد (%s) · الصفحة مش هتتبني" % (sl, u))
            _WRITTEN_SKIPS["source_dead"] += 1
            continue
        ww = sum(len(str(x).split()) for x in ps)
        if ww < MIN_ARTICLE_WORDS:
            print("trends-pages: written/%s %d كلمة — مش هتتنشر" % (sl, ww))
            continue
        _t = (w.get("title") or "").strip()
        if not _t:
            # السجل مكتوب بإيد ومفيهوش حقل عنوان؛ أول فقرة بتبدأ بـ«الليد:» — الوسم بيتشال
            # والعنوان بياخد أول ٩٠ حرف من الجملة نفسها.
            _t = re.sub(r"^(الليد|المقدمة|الخلاصة)\s*[:：]\s*", "", str(ps[0]).strip())[:90].strip()
        it = {"slug": sl,
              "title_ar": _t,
              "source_url": u,
              "quote_source": u,
              "first_published": w.get("written_at") or "",
              "outlet_count": 1}
        # 2026-12-31 17:06 (A-132): الصورة كانت في _written_articles() وبتضيع هنا — الـart بيتبني
        # من الأول ومش بينسخ image، فالصفحة بتطلع بلا <figure> وبـcard.png في الميتا رغم إن السجل
        # فيه src/alt/credit. اتأكدت بتشغيل حقيقي على clone: poultry طلع ١٠٠٥ كلمة + figure + figcaption.
        art = {"paragraphs": ps, "source_line": w.get("source_line") or "",
               "image": w.get("image") or None}
        if not _exists:
            html = page_html(it, None, [], art, para_cap=len(ps), is_article=True)
            if article_words(html) < MIN_ARTICLE_WORDS:
                print("trends-pages: written/%s صفحة رقيقة — مش هتتنشر" % sl)
                continue
            os.makedirs(d, exist_ok=True)
            with open(idx, "w", encoding="utf-8") as f:
                f.write(html)
        # 2026-12-31 (وكيل ١٣٨): page_html بيقرا هل المقال موجود من الديسك، وأول مرة بيكتب
        # الملف مش موجود بعد — فالصفحة بتطلع noindex وcanonical على الكارت. الكتابة التانية
        # بعد وجود الملف بتطلع index وcanonical على المقال. رندر تاني مش كتابة تانية.
        html = page_html(it, None, [], art, para_cap=len(ps), is_article=True)
        if _exists:
            try:
                _have = open(idx, encoding="utf-8").read()
            except OSError:
                _have = ""
            if _have != html:
                with open(idx, "w", encoding="utf-8") as f:
                    f.write(html)
                made.append(sl)
                print("trends-pages: written/%s -> صفحة اتحدّثت بالقالب الحالي (%d كلمة)" % (sl, ww))
            continue
        with open(idx, "w", encoding="utf-8") as f:
            f.write(html)
        made.append(sl)
        print("trends-pages: written/%s -> صفحة من المقال (%d كلمة)" % (sl, ww))
    if made:
        print("trends-pages: %d صفحة من written/ بلا صف في الفيد" % len(made))
    return len(made)


def fallback_brief(it, facts):
    """2026-12-31 (main 11:08): a row with a rich source and no brief produced a page built on the
    quote alone (89 words) and was refused as thin. When no brief and no written article exist, the
    body is assembled from the sentences the source extractor already returned - labelled on the page
    as a roundup of the source, not as our own writing. Capped so the page stays a summary."""
    q = (it.get("quote") or "").strip()
    seen, picked, words = set(), [], 0
    for s in (facts or []):
        s = re.sub(r"\s+", " ", s).strip()
        if not s or s == q or s[:40] in seen:
            continue
        n = len(s.split())
        if words + n > 320:
            break
        seen.add(s[:40])
        picked.append(s)
        words += n
    if len(picked) < 2:
        return None
    paras = [" ".join(picked[i:i + 2]) for i in range(0, len(picked), 2)]
    return {"paragraphs": paras, "source": "extracted",
            "source_line": "الفقرات دي تجميع لجُمل من نص المصدر نفسه — مش كتابة تحريرية من عندنا، "
                           "والمصدر مذكور تحت."}


_ART_BY_SOURCE = None


def _article_by_source():
    """2026-12-31 (main 14:26): a card's canonical points at its article only when it is the same
    story. The old lookup matched the slug (trend-<slug> or <slug>), so an article written under a
    different slug was invisible and the card kept a self-canonical - and trends.yml rewrites the
    cards, so a repoint done anywhere else is undone on its next run. The identifier both sides
    carry is the source URL: the article page cites it. Match the exact URL, and only when exactly
    one article cites it; two candidates is ambiguous and keeps the self-canonical rather than
    guessing (main's rule 3)."""
    global _ART_BY_SOURCE
    if _ART_BY_SOURCE is not None:
        return _ART_BY_SOURCE
    idx = {}
    prop_dir = os.path.dirname(OUTDIR)
    try:
        names = sorted(os.listdir(prop_dir))
    except OSError:
        names = []
    for name in names:
        if name in ("trends", "qism", "en", "audio", "assets", "author"):
            continue
        # 2026-12-31 14:31 (A-119): `trend-<slug>` صفحات بيبنيها gen.py، والـcanonical بتاعها
        # بتشاور على كارت `trends/<slug>` (gen.py:3177-3179). لو الكارت بيشاور عليها بالمقابل
        # بنعمل حلقة متبادلة. الأصل في الاتجاه ده مش محسوم (11:17 ضد 14:26) — فبنستثنيها.
        if name.startswith("trend-"):
            continue
        page = os.path.join(prop_dir, name, "index.html")
        if not os.path.isfile(page):
            continue
        try:
            h = open(page, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for m in re.finditer(r'href="(https?://[^"]+)"', h):
            k = re.sub(r"^https?://(www\.)?", "", m.group(1).strip().rstrip("/"))
            idx.setdefault(k, set()).add(name)
    _ART_BY_SOURCE = {k: next(iter(v)) for k, v in idx.items() if len(v) == 1}
    return _ART_BY_SOURCE


_GENERIC_TITLE_WORDS = {
    "مصر", "بورصة", "اسعار", "سعر", "اليوم", "الان", "الانخفاض", "الارتفاع", "جديد", "جديدة",
    "بعد", "قبل", "خلال", "حتى", "عام", "عاما", "سنة", "شهر", "جنيه", "دولار", "مليون", "مليار",
    "تقرير", "خبر", "اخبار", "صور", "فيديو", "اول", "اخير", "اخيرة", "الاول", "الثاني", "بين",
    "على", "في", "من", "الى", "عن", "مع", "هذا", "هذه", "ذلك", "التى", "الذي", "كما", "لكن",
}


def _title_tokens(text):
    """كلمات العنوان بعد التطبيع، من غير الأرقام والكلمات العامة."""
    t = re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED]", "", text or "")
    out = set()
    for w in re.findall(r"[\w\u0600-\u06FF]+", t):
        if re.fullmatch(r"[0-9٠-٩]+", w):
            continue
        w = w.strip("_")
        if w.startswith("ال") and len(w) > 4:
            w = w[2:]
        w = w.replace("ة", "ه").replace("ى", "ي")
        if len(w) < 3 or w in _GENERIC_TITLE_WORDS:
            continue
        out.add(w)
    return out


def _same_subject(title_a, title_b):
    """2026-12-31 (main 14:29): نفس المصدر مش دليل كفاية. لازم كلمة دالة مشتركة في العنوان -
    مش كلمة عامة زي «مصر» أو «بورصة» أو «أسعار». من غيرها الكارت يفضل على نفسه."""
    return bool(_title_tokens(title_a) & _title_tokens(title_b))


def _page_title(path):
    try:
        h = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""
    m = re.search(r"<title>([^<]*)", h)
    return m.group(1) if m else ""


# 2026-12-31 14:33 (main، المرحلة ١): الكارتين اللي المقال بتاعهم canonical على نفسه — دول بس
# اللي بيتغيّروا النهاردة. الـ8 أزواج `trend-*` مؤجلة لحد ما يتقرر مين الأصل بالدليل، والاسم
# هنا هو المفتاح: شيل الـset ده (خليه None) لما يتقرر، والقاعدة العامة تحت هتشتغل لوحدها.
# 2027-01-01 10:50 (main): القرار اتخد. القاعدة واحدة ومش محتاجة قرار لكل زوج: **الكارت بيعلن
# المقال، دايمًا.** الـset اتشال (None) فالقاعدة العامة بقت شغالة على كل كارت. الرجوع سطر واحد.
_PHASE1_SLUGS = None
_PHASE1_SLUGS_OLD = {
    "جامعة-أسوان-تعلن-القائمة-المبدئية-للمتقدمين-لمنصب-عميد-كلية",
    "طيران-الإمارات-تدعو-المسافرين-للحضور-إلى-المطار-قبل-4-ساعات",
    # 2027-01-01 (main): كارت ببادئة trend- مكررة. مقاله مش تحت `trend-trend-<x>` ولا تحت
    # `trend-<x>` — المطابقة بترابط المصدر، والمرشح واحد: المقال الأصلي على الديسك.
    # بيدخل المرحلة ١ زي الكارتين التانيين؛ القاعدة العامة تحت هي اللي بتحسب الهدف،
    # ومش بتسأل إذا كان الهدف noindex.
    "trend-minya-children-heart-committee-returns-weekly",
}


def fix_card_canonicals(dry=True):
    """2026-12-31 (main 14:27): cards already on disk were written by the old slug-only lookup, so a
    card whose article lives under a different slug still points at itself. Idempotent: read each
    card, work out the canonical the current rule gives, rewrite only the canonical line when it
    differs, touch nothing else. An ambiguous card keeps what it has. Returns (total, changes)."""
    idx = _article_by_source()
    changed = []
    try:
        import glob as _glob
        cards = sorted(_glob.glob(os.path.join(OUTDIR, "*", "index.html")))
    except OSError:
        return 0, []
    for path in cards:
        slug = os.path.basename(os.path.dirname(path))
        # 2027-01-01 10:50 (main): كارت عنده مقال `trends/trend-<slug>` جنبه لازم يعلنه.
        # القاعدة دي بالاسم مش بالنص: `trend-<slug>` هو التوأم البنيوي للكارت، وده أقوى من
        # تشابه عنوانين. وبتشتغل **قبل** بوابة _PHASE1_SLUGS لأنها مش محتاجة قرار لكل زوج:
        # المقال موجود، يبقى الكارت بيعلنه. اتقاس ١/١: ٢٧٩ كارت، ٤ في الحالة دي
        # (أسوان + ٣ عربية)، وكلهم بره الفيد — يعني مفيش دورة جاية هتصلّحهم، دي هي التمريرة.
        _twin_art = os.path.join(OUTDIR, "trend-" + slug, "index.html")
        if os.path.isfile(_twin_art):
            try:
                _th = open(path, encoding="utf-8", errors="replace").read()
            except OSError:
                _th = ""
            _tm = re.search(r'<link[^>]*\brel=["\']canonical["\'][^>]*>', _th, re.I)
            _tmm = re.search(r'href=["\']([^"\']+)["\']', _tm.group(0)) if _tm else None
            _want_twin = SITE + "trend-" + slug + "/"
            # بس الكارت اللي `canonical` على نفسه. الكارت اللي بيعلن مقال تاني بالفعل
            # (زي كارت مقاله في جذر الموقع) مش بيتلمس — التوأم `trend-<slug>` عنده كارت
            # مكرر مش مقال، وتحويله عليه يخلق سلسلة كارت→كارت→مقال.
            _is_self = _tmm and _tmm.group(1).rstrip("/") == (SITE + slug + "/").rstrip("/")
            if _is_self and _tmm.group(1).rstrip("/") != _want_twin.rstrip("/"):
                changed.append((slug, _tmm.group(1), _want_twin))
                if not dry:
                    _new = re.sub(r'(<link[^>]*\brel=["\']canonical["\'][^>]*\bhref=["\'])([^"\']+)(["\'])',
                                  lambda mm2: mm2.group(1) + _want_twin + mm2.group(3),
                                  _th, count=1, flags=re.I)
                    if _new != _th:
                        with open(path, "w", encoding="utf-8") as f:
                            f.write(_new)
            continue
        if _PHASE1_SLUGS and slug not in _PHASE1_SLUGS:
            continue
        try:
            h = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        m = re.search(r'<link[^>]*\brel=["\']canonical["\'][^>]*>', h, re.I)
        if not m:
            continue
        mm = re.search(r'href=["\']([^"\']+)["\']', m.group(0))
        if not mm:
            continue
        cur = mm.group(1)
        keys = {re.sub(r"^https?://(www\.)?", "", u.strip().rstrip("/"))
                for u in re.findall(r'href="(https?://[^"]+)"', h)}
        cands = {idx[k] for k in keys if k in idx}
        cands.discard(slug)
        if len(cands) != 1:
            continue
        art = next(iter(cands))
        _art_title = _page_title(os.path.join(os.path.dirname(OUTDIR), art, "index.html"))
        if not _same_subject(_page_title(path), _art_title):
            continue
        want = SITE.replace("/trends/", "/") + art + "/"
        if cur.rstrip("/") == want.rstrip("/"):
            continue
        changed.append((slug, cur, want))
        if not dry:
            new = re.sub(r'(<link[^>]*\brel=["\']canonical["\'][^>]*\bhref=["\'])([^"\']+)(["\'])',
                         lambda mm2: mm2.group(1) + want + mm2.group(3), h, count=1, flags=re.I)
            if new != h:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(new)
    return len(cards), changed


def page_html(it, brief, index_rows, article=None, para_cap=12, is_article=False):
    # 2026-12-31 16:22 (A-132): المقال هو اللي بيتفهرس، والكارت بيوصّل له. قبل كده الكارت اللي
    # له مقال كان بياخد index,follow كمان — اتقاس ١٢ كارت index,follow في المخدوم مقابل ٢١٣
    # noindex. الفهرسة على المقال بس، والقرار في المولّد مش في الصفحة.
    title = (it.get("title_ar") or "").strip()
    quote = (it.get("quote") or "").strip()
    src = it.get("quote_source") or it.get("source_url") or ""
    pubs = when(it.get("first_published") or it.get("published_at"))
    outlets = it.get("outlet_count")
    field = FIELD_AR.get(it.get("field") or "", it.get("field") or "")
    slug = slugify(it)
    canon = SITE + slug + "/"
    # 2026-12-27 (main 15:08): a card page repeats a headline and carries no body, and it was
    # competing in the index with the article that has the reporting. The card keeps its own URL
    # and stays indexable; it points its canonical at the article and links to it, so the two
    # rank as one page instead of two thin ones. A card with no article keeps a self-canonical.
    # 2026-12-31 (وكيل ١٣٨، main 13:31): المقال بقى <property>/trends/trend-<slug>/ — جوه المجلد
    # اللي الـgit add بياخده. كان <property>/trend-<slug>/ بره الـadd، فبيتكتب في الشجرة ويضيع
    # عند الكوميت (اتقاس: ٥ كروت index ومقالها 404 والملفات مش في origin/main بعد نشر 11:21Z).
    # المسار القديم بيفضل مقروء — ١٧ مقال موجودين هناك — بس الجديد بيتقدّم عليه.
    article_rel = "../../trend-" + slug + "/"
    _prop_dir = os.path.dirname(OUTDIR)
    _art_name = ""
    _art_in_trends = False
    for _n in ("trend-" + slug,):
        if os.path.isfile(os.path.join(OUTDIR, _n, "index.html")):
            _art_name, _art_in_trends = _n, True
            break
    if not _art_name:
        for _n in ("trend-" + slug, slug):
            if os.path.isfile(os.path.join(_prop_dir, _n, "index.html")):
                _art_name = _n
                break
    has_article = bool(_art_name)
    canon_self = canon
    if not has_article:
        # 2026-12-31 (main 14:26): نفس القصة، slug مختلف. المطابقة برابط المصدر نفسه،
        # ولو أكتر من مقال بيذكر نفس الرابط المطابقة غامضة → الكارت يفضل على نفسه.
        _src_key = re.sub(r"^https?://(www\.)?", "",
                          (it.get("source_url") or "").strip().rstrip("/"))
        _by_src = _article_by_source().get(_src_key) if _src_key else None
        if _by_src and _by_src != slug and _same_subject(
                it.get("title_ar") or "",
                _page_title(os.path.join(os.path.dirname(OUTDIR), _by_src, "index.html"))):
            _art_name = _by_src
            _art_in_trends = False
            has_article = True
    if has_article:
        # الـcanonical على المسار اللي المقال موجود فيه فعلًا.
        if _art_in_trends:
            article_rel = "../" + _art_name + "/"
            canon = SITE + _art_name + "/"
        else:
            article_rel = "../../" + _art_name + "/"
            canon = SITE.replace("/trends/", "/") + _art_name + "/"
    # 2026-12-29 00:06 (main): الوصف كان اقتطاع للاقتباس، فصفحة اقتباسها ٣٤ حرف طلعت بوصف ٣٤ حرف
    # (١١ من ١٢ صفحة في عيّنة قياس كانت تحت ٩٠ حرف). الوصف بيتكتب من القصة: أول فقرتين برييف،
    # وبعدهم الاقتباس، وبعدهم العنوان، وبيتكمّل بسطر وصفي لو لسه قصير — بحد أدنى ١٢٠ وسقف ١٥٥،
    # والقطع على آخر مسافة عشان ما يتقطعش حرف.
    _dparts = []
    if brief and brief.get("paragraphs"):
        _dparts.append(" ".join(brief["paragraphs"][:2]))
    if quote:
        _dparts.append(quote)
    if title:
        _dparts.append(title)
    _pad = (" — الخبر بمصدره، واللي لسه مش معروف منه مكتوب على الصفحة، "
            "والتحديثات بتتسجل بتاريخها على نفس الصفحة.")
    desc = re.sub(r"\s+", " ", " ".join(_dparts)).strip()
    if len(desc) < 120:
        desc = (desc.rstrip("،,;؛") + _pad).strip() if desc else _pad.lstrip(" —").strip()
        if desc.startswith("—"):
            desc = desc.lstrip("— ").strip()
    if len(desc) > 155:
        desc = desc[:155].rsplit(" ", 1)[0]
    desc = desc.rstrip("،,;؛")
    body = []
    if article and article.get("paragraphs"):
        # 2026-12-30 (main): متن مكتوب من الوقايع. الاقتباس بيتحول لسطر مصدر في آخر الصفحة، مش
        # بلوك منسوخ - النسخ هو اللي خلّى الصفحة القديمة محتوى مكرر.
        for p in article["paragraphs"][:para_cap]:
            body.append("<p>%s</p>" % esc(p))
        if article.get("source_line"):
            body.append('<p class="src">%s</p>' % esc(article["source_line"]))
    elif brief and brief.get("paragraphs"):
        for p in brief["paragraphs"][:8]:
            body.append("<p>%s</p>" % esc(p))
        if brief.get("source_line"):
            body.append('<p class="src">%s</p>' % esc(brief["source_line"]))
    if quote and not (article and article.get("paragraphs")):
        body.append('<blockquote><p>%s</p><footer>المصدر: <a href="%s" rel="nofollow noopener" '
                    'target="_blank">%s</a></footer></blockquote>'
                    % (esc(quote), esc(src), esc(re.sub(r"^https?://(www\.)?", "", src)[:60])))
    # main 17:00 (27 Dec): a card whose body would be nothing but its own headline is a stored
    # guess, not a story. Measured on the live section: 43 cards carried no summary and no source.
    # The flag is taken here, before the fallback puts the title in the body, so the rule reads the
    # real content rather than the page it becomes.
    # 2026-12-28 23:17 (main): القرار (ج). الاقتباس المنسوب محتوى: كارت فيه اقتباس منسوب
    # ومصدر وجدول زمني هو خبر قصير حقيقي، زي ٧٥–١٥٠ كلمة عند المنافسين. اللي يبقى noindex هو
    # الكارت اللي مالهوش لا برييف ولا اقتباس منسوب - يعني عنوان وخلاص. القاعدة على الكروت
    # اللي بتتولد من دلوقتي؛ الـ٢٢٦ القديمة تتصلح لما يجيلها برييف، مش بسويت.
    # 2026-12-29 01:05 (main): كارت بلا برييف = صفحة رقيقة، حتى لو فيه اقتباس. الاقتباس سطر
    # واحد، مش محتوى. الشرط القديم كان بيسرّب ١٨٧ صفحة للفهرس عشان فيهم سطر مقتبس.
    # والخريطة بتستثني أي `noindex` من نفس الصفحة (build_seo._html_noindex) — مصدر واحد
    # للحقيقة، مفيش شرط تاني ممكن يختلف عنه.
    thin_card = not (brief and brief.get("paragraphs")) and not (article and article.get("paragraphs"))
    if not body:
        body.append("<p>%s</p>" % esc(title))

    # 2026-12-28 23:00 (main): ١٩٦ كارت بميديان ٢٤٢ حرف. مش هنكتب محتوى من الخيال، بس هنقول
    # كل اللي السجل عنده: تاريخه ومصدره، وإيه اللي لسه مش معروف. الاقتباس المنسوب هو المصدر،
    # مش نسخ فقرات منه (نسخ فقرتين = إعادة نشر ومحتوى مكرر، مش اقتباس).
    _seen = when(it.get("first_seen") or it.get("first_published") or it.get("published_at"))
    _upd = when(it.get("last_updated") or it.get("updated_at"))
    _tl = []
    if _seen:
        _tl.append("ظهرت في الفيد: %s" % esc(_seen))
    if _upd and _upd != _seen:
        _tl.append("آخر تحديث: %s" % esc(_upd))
    if src:
        _tl.append("المصدر الأصلي: %s" % (
            '<a href="%s" rel="nofollow noopener" target="_blank">%s</a>'
            % (esc(src), esc(re.sub(r"^https?://(www\.)?", "", src)[:60]))))
    if _tl:
        body.append('<ul class="trend-timeline">%s</ul>'
                    % "".join("<li>%s</li>" % x for x in _tl))
    # 2026-12-31 (main): الصفحة كانت بتطبع عدد المصادر وماتطبعهمش. البلوك ده بيطبع اللينكات
    # نفسها من source_urls، واللافتة تحت بتتحسب من نطاقات اللينكات المطبوعة دي.
    _srcs = [u for u in (it.get("source_urls") or []) if isinstance(u, str) and u.startswith("http")]
    if not _srcs and src:
        _srcs = [src]
    _doms = []
    for _u in _srcs:
        _h = re.sub(r"^https?://(www\.)?", "", _u).split("/")[0].lower()
        if _h and _h not in _doms:
            _doms.append(_h)
    if _srcs:
        _items = "".join(
            '<li><a href="%s" target="_blank" rel="noopener">%s</a></li>'
            % (esc(_u), esc(re.sub(r"^https?://(www\.)?", "", _u).split("/")[0])) for _u in _srcs)
        # 2026-12-31 (main): «1 مصادر» غلط نحويًا، و«2 مصادر» غلط زيها. العربي فيه مثنى.
        # 2027-01-02 16:37 (main): the block counted links and the label counted domains, so two links
        # on one domain printed «مصدران» above and «مصدر واحد» below. Both numbers now come from _doms -
        # measured on 300 pages: 3 pages carried that contradiction (nature.com x2 and bbc.com x2).
        _n = len(_doms)
        _num = ("مصدر واحد" if _n == 1 else
                "مصدران" if _n == 2 else
                "%d مصادر" % _n if _n <= 10 else "%d مصدرًا" % _n)
        body.append('<div class="srcs"><h4>المصادر <span>%s</span></h4><ol>%s</ol></div>'
                    % (_num, _items))
    _known, _unknown = [], []
    (_known if (brief and brief.get("paragraphs")) else _unknown).append("ملخص مكتوب من المصدر")
    (_known if quote else _unknown).append("اقتباس منسوب")
    if len(_doms) >= 2:
        # 2027-01-02 16:53 (main): the dual was hardcoded for every count of two or more, so three
        # domains printed «3 مصادر» above and «مصدرين مستقلين» below - the same one-question-two-answers
        # pattern the heading and the label were fixed for in 162e951f. One answer, from _doms.
        _known.append("مصدرين مستقلين" if len(_doms) == 2 else "%d مصادر مستقلة" % len(_doms))
    elif len(_doms) == 1:
        _known.append("مصدر واحد (%d روابط)" % len(_srcs) if len(_srcs) > 1 else "مصدر واحد")
    else:
        _unknown.append("مصدر")
    (_known if (brief and brief.get("numbers")) else _unknown).append("أرقام موثّقة")
    if _known or _unknown:
        _k = "".join("<li>%s</li>" % esc(x) for x in _known)
        _u = "".join("<li>%s</li>" % esc(x) for x in _unknown)
        # 2026-12-31 (main): قائمة فاضية تحت عنوان «اللي عندنا» بتقول للقارئ «عندنا حاجات»
        # وهو مش عنده. العنوان بيطلع بس لما تبقى تحته حاجة.
        _parts = []
        if _k:
            _parts.append("<h2>اللي عندنا</h2><ul>%s</ul>" % _k)
        if _u:
            _parts.append("<h2>اللي لسه مش معروف</h2><ul>%s</ul>" % _u)
        body.append('<section class="trend-state">%s</section>' % "".join(_parts))
    labels = []
    if it.get("freshness") == "followup":
        # 27 Dec: a story past the twelve-hour window is published as a follow-up and says how old it
        # is, rather than being called new or being dropped. The reader sees the age, not a label.
        h = it.get("age_hours_true")
        labels.append("متابعة — عمر الخبر %s ساعة" % (round(h) if isinstance(h, (int, float)) else "؟"))
    # 2026-12-30 14:26 (main): a single-source page is published with a visible label instead of being
    # held back. The two-source rule was taken to stop 318 thin pages, but thinness is length, and the
    # 200-word floor below answers it directly. The count stays as a badge, not as a gate.
    # 2027-01-02 16:33 (main): the confirmation label read outlet_count, which is how many outlets
    # published the story - not how many sources this page holds. Measured live on
    # /trends/aldhka-alastnaay-...: the labels said «مؤكد من أكثر من مصدر» while the المصادر block on
    # the same page said «مصدر واحد», because outlet_count was 7 names and _doms was 1 link.
    # 2027-01-02 16:38 (main): and a page holding no link at all was labelled «مصدر واحد» - the same
    # overstatement one step further. Three states now: no source, one source, two or more.
    if not _doms:
        labels.append("مفيش مصدر مرفوع على الصفحة")
    elif len(_doms) < 2:
        labels.append("مصدر واحد — الخبر لسه مش مؤكد من مصدر تاني")
    else:
        labels.append("مؤكد من أكثر من مصدر")
    if not (brief and brief.get("numbers")):
        labels.append("ملخص أولي من المصدر")
    label_html = "".join('<span class="trend-label">%s</span>' % esc(l) for l in labels)
    alt = alt_text(it) if alt_text else (title or "بطاقة الخبر")
    # 2026-12-31 15:58 (A-132): صورة المقال من السجل. src اسم ملف مجرد بيتحوّل لـimg/ على
    # الموقع، والـURL الكامل بيفضل زي ما هو. والكريدت بيطلع ظاهر تحت الصورة مش في الـalt.
    # 2026-12-31 16:00 (main): مفيش أبعاد ثابتة على صورة المقال — صور الكاتب -800.webp عرضها
    # ٨٠٠، و1200×630 كانت هتكوّنها. البعد من الملف وقت البناء، ولو مش مقروء الأبعاد بتتشال
    # وسايبينها للـCSS. card.png وحدها تاخد 1200×630 لأنها هي كده فعلًا.
    # ومقال من غير صورة: مفيش <figure> في الصفحة، بس card.png تفضل صورة مشاركة في الميتا
    # (كارت عنوان مولّد للصفحة نفسها، مش صورة منسوبة لحد) — وبيتعدّ في MISSING_IMAGE.
    _img = (article or {}).get("image") or {}
    if not isinstance(_img, dict):
        _img = {}
    _img_src = str(_img.get("src") or "").strip()
    if _img_src and not re.match(r"^https?://", _img_src):
        _img_src = SITE.replace("/trends/", "/") + "img/" + _img_src.lstrip("/")
    _img_credit = str(_img.get("credit") or "").strip()
    _is_written = bool(article and article.get("paragraphs"))
    # أبعاد الـImageObject في الـld+json كانت 1200×630 ثابتة، وصورة السجل 800×450 — رقم غلط
    # على صورة حقيقية. بقت من الملف زي الـ<img>، والـcard.png وحدها تفضل 1200×630.
    _iw, _ih = 1200, 630
    if _img_src:
        _dim = ""
        try:
            _w, _h = _image_size(_img_src)
            if _w and _h:
                _dim = ' width="%d" height="%d"' % (_w, _h)
                _iw, _ih = _w, _h
        except Exception:  # noqa: BLE001
            _dim = ""
        _fig = ('<figure class="trend-figure"><img src="%s" alt="%s"%s>%s</figure>'
                % (esc(_img_src), esc(alt), _dim,
                   ('<figcaption class="trend-credit">%s</figcaption>' % esc(_img_credit))
                   if _img_credit else ""))
        _og = '<meta property="og:image" content="%s">' % esc(_img_src)
        _tw = '<meta name="twitter:image" content="%s">' % esc(_img_src)
        _ld_img = _img_src
    else:
        if _is_written:
            _fig = ""
            if slug not in MISSING_IMAGE:
                MISSING_IMAGE.append(slug)
        else:
            _fig = ('<figure class="trend-figure"><img src="card.png" alt="%s" width="1200" '
                    'height="630"></figure>' % esc(alt))
        _og = '<meta property="og:image" content="%scard.png">' % esc(canon_self)
        _tw = '<meta name="twitter:image" content="%scard.png">' % esc(canon_self)
        _ld_img = canon_self + "card.png"
    # 2026-12-31 (main): a new trend page shipped with a NewsArticle that had no image, no
    # dateModified, no author and no description (trends/جامعة-أسوان-تعلن-القائمة-المبدئية…, 09:33Z).
    # Google reads a NewsArticle as a story only when those four are there; without them the page is
    # a headline with no publisher, no date and no picture. They are written here, in the generator,
    # so every page after this one is born whole instead of being repaired later.
    _dp = it.get("first_published") or it.get("published_at") or ""
    _dm = it.get("published_at") or _dp
    if _dp and _dm and _dm < _dp:
        _dm = _dp
    _site_root = SITE.replace("/trends/", "/")
    ld = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": title,
          "inLanguage": "ar", "url": canon_self,
          "description": desc,
          "image": [{"@type": "ImageObject", "url": _ld_img,
                     "width": _iw, "height": _ih}],
          "datePublished": _dp,
          "dateModified": _dm,
          "author": {"@type": "Person", "name": "محمد صلاح",
                     "url": _site_root + "author/mohamed-salah/"},
          "isBasedOn": src or None,
          # 2027-01-01 19:00 (main): الصفحة كانت بتخرج بـ NewsArticle وحده. `build_seo` بيبني
          # الـ@graph الكامل من `articleSection` — من غيره ما بيطلعش BreadcrumbList أصلًا.
          "articleSection": field or None,
          "publisher": {"@type": "Organization", "name": "على رأس كل دقيقة",
                        "url": _site_root}}
    ld = {k: v for k, v in ld.items() if v}
    read_more = ('<p class="trend-readmore"><a href="%s">اقرأ التحقيق كامل</a></p>' % esc(article_rel)
                 if has_article else "")
    # 2026-12-29 07:02 (main): the publisher's related block was in the feed and on no page. The field
    # links the publisher computes - two in the same field and at most one from a neighbour - are the
    # ones with a measured relationship, so they get their own section above the day's list.
    related = ""
    # 2026-12-31 (main): 66 internal links on the served site pointed at nothing. Two shapes, one
    # cause: the target was written as ../trends/<slug>/ - which resolves to trends/trends/<slug>/
    # from a page that is already inside trends/ - or as ../<slug>/ for a story that was never built.
    # Measured on the served tree: 20 targets, 8 of them with no page anywhere, and those 8 are the
    # ones main named (adab-al-awam, al-ikhwan-wal-sulta, tarikh-min-al-tawattur, rasd-zahira-falakiya,
    # sarukh-houthi, handaset-al-baqaa, half-life-2-pc, nasa-artemis-iii). A link to a 404 spends the
    # click and tells the crawler the site is broken, so a related link is rendered only when the page
    # behind it exists, and always at ../<slug>/.
    _rel = []
    _root = os.path.dirname(OUTDIR)
    for _l in (it.get("topic_links") or []):
        if not (_l.get("url") and _l.get("title")):
            continue
        _name = urllib.parse.unquote(str(_l["url"])).rstrip("/").split("/")[-1]
        if not _name or _name == slug:
            continue
        if not (os.path.isfile(os.path.join(_root, _name, "index.html"))
                or os.path.isfile(os.path.join(OUTDIR, _name, "index.html"))):
            continue
        _rel.append({"url": "../%s/" % _name, "title": _l["title"]})
        if len(_rel) >= 3:
            break
    if _rel:
        related = ('<section class="trend-related"><h2>موضوعات ذات صلة</h2><ul>%s</ul></section>'
                   % "".join('<li><a href="%s">%s</a></li>' % (esc(l["url"]), esc(l["title"]))
                             for l in _rel))
    # 2026-12-31 (main): the day's list under every page ("ترندات اليوم") carried the same fault as
    # the related block - it linked rows that have no page on disk, and four of those links were
    # pulled by hand from one page while the rule stayed out of the generator, so the next new page
    # brought them back. index_rows is the list this run is building, and a row that gets skipped
    # (thin, no quote, unclean source) stays in it with no page behind it. Same rule as above: a link
    # is rendered only when the page behind it exists.
    others = [r for r in index_rows
              if r["slug"] != slug
              and os.path.isfile(os.path.join(OUTDIR, r["slug"], "index.html"))][:10]
    more = "".join('<li><a href="../%s/">%s</a></li>' % (esc(r["slug"]), esc(r["title"]))
                   for r in others)
    out = """<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s</title>
<meta name="description" content="%s">
<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">
<link rel="canonical" href="%s">
<meta property="og:type" content="article">
<meta property="og:title" content="%s">
<meta property="og:description" content="%s">
<meta property="og:url" content="%s">
%s
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="%s">
<meta name="twitter:card" content="summary_large_image">
%s
<meta name="twitter:image:alt" content="%s">
<link rel="stylesheet" href="../../style.css">
<style>
/* The label has to be visible to a reader, not only present in the markup: the site's stylesheet does
   not know this class, and a label nobody sees is the same as no label. */
.trend-label{display:inline-block;margin:0 6px 6px 0;padding:2px 8px;border-radius:10px;
  font-size:.85em;background:#f1e9d8;color:#6b4b12;border:1px solid #d8c8a8}
.trend-labels{margin:0 0 10px}
.trend-meta{color:#555;font-size:.9em;margin:0 0 14px}
.trend-figure{margin:0 0 14px}
.trend-figure img{display:block;width:100%%;height:auto;border-radius:10px}
.trend-credit{color:#666;font-size:.85em;margin:6px 0 0}
</style>
<script type="application/ld+json">%s</script>
</head>
<body>
<header class="trend-head"><a href="../">على رأس كل دقيقة · الترند</a></header>
<main class="trend-main">
<article>
<h1>%s</h1>
%s
<p class="trend-labels">%s</p>
<p class="trend-meta">%s%s%s</p>
%s
%s
</article>
<nav class="trend-nav"><a href="../">كل الترندات</a></nav>
%s
<section class="trend-more"><h2>ترندات اليوم</h2><ul>%s</ul></section>
</main>
<footer class="trend-foot"><p>الصفحة دي جزء من فيد الترند اليومي. المصدر الأصلي مذكور فوق، والصف موسوم بحالته.</p></footer>
</body>
</html>
""" % (esc(title), esc(desc), esc(canon),
       esc(title), esc(desc), esc(canon_self), _og, esc(alt), _tw, esc(alt),
       json.dumps(ld, ensure_ascii=False),
       esc(title), _fig, label_html, (esc(pubs) + " · ") if pubs else "",
       # 2027-01-01 (main): outlet_count هو عدد الجهات اللي نشرت الخبر، مش عدد المصادر اللي
       # عندنا. الصفحة كانت بتقول فوق «٢٥ مصدر» وتحت «مصدر واحد» — رقمين متضادين عن نفس الحاجة.
       # المصادر الحقيقية بتتطبع في بلوك «المصادر» من source_urls، واللي فوق بيوصف انتشار الخبر.
       (("جهة واحدة نشرت الخبر · " if int(outlets) == 1 else esc(str(outlets)) + " جهة نشرت الخبر · ")
        if outlets else ""), esc(field),
       "\n".join(body), read_more, related, more)
    # 2026-12-31 (وكيل ١٣٨): القاعدة بتتولد مع الصفحة، مش sweep بعد الكتابة — أي مسار بيولّد كارت
    # (منها build-missing-cards.yml اللي بينادي الدوال من غير main) لازم ياخدها. كارت بلا مقال
    # بيوعد بحاجة مش موجودة، وده أسوأ من مفيش كارت. العلامة بتخلي الرجوع لـindex تلقائي لما المقال يتولد.
    if not has_article:
        out = out.replace('<meta name="robots" content="index,follow',
                          '<!--trend-articleless--><meta name="robots" content="noindex,follow', 1)
    if thin_card:
        # 2026-12-27 (main 17:00): a card with no summary and no source is a stored guess. It stays
        # reachable at 200 and leaves the index. A card that gains a brief flips back on the next
        # run with no list to maintain, and the section sitemap skips noindex pages.
        out = out.replace(
            '<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">',
            '<meta name="robots" content="noindex,follow,max-image-preview:large">')
    # 2026-12-31 16:22 (A-132): أي صفحة مش مقال تبقى noindex,follow — مهما كان مصدرها (فيد،
    # articles.json، أي مسار جديد). المولّد بيحسمها، فمفيش مسار بيولّد كارت مفهرس.
    if not is_article:
        out = out.replace('<meta name="robots" content="index,follow',
                          '<meta name="robots" content="noindex,follow', 1)
    # 2026-12-31 (main، بعد ارتداد 03:29): كارت الـcanonical بتاعه بيشاور على صفحة تانية =
    # مش الصفحة الأصلية للقصة، فلازم يطلع noindex,follow **من المولّد**. الإصلاح على HTML
    # منشور اتمسح في أول بناء (الأزواج الحية ٩ ← ٢٩ في ساعة ونص). القاعدة هنا، مش في sweep.
    if canon and canon_self and canon.rstrip("/") != canon_self.rstrip("/"):
        out = out.replace('<meta name="robots" content="index,follow',
                          '<meta name="robots" content="noindex,follow', 1)
    # 2027-01-02 18:18 (main): العلامتين بيتكتبوا في كل رندر، والوسم بيتحسب هنا زي ما هو.
    # السبب: `build_head()` في build_seo.py هي آخر من بيكتب وسم robots وبتكتب فوق اللي هنا،
    # فبتحوّل الصفحة لـindex في أول بناء. العلامة هي العقد بين المولّد والمنفّذ: المولّد بيقول
    # السبب، وbuild_head بتنفّذ. مقيس 18:10: ٩ صفحات شايلين علامة «بلا مصدر» وrobots=index،
    # و٤٢ صفحة canonical بتاعها ≠ نفسها منهم ٢٨ index — كلهم بيرجعوا في أول بناء.
    # العلامة بتتحط قبل وسم robots مهما كان الوسم index ولا noindex، لأنها بتسجّل السبب مش النتيجة.
    if canon and canon_self and canon.rstrip("/") != canon_self.rstrip("/"):
        out = out.replace('<meta name="robots"', _DUP_MARK + '<meta name="robots"', 1)
    if not _doms:
        out = out.replace('<meta name="robots"', _NOSOURCE_MARK + '<meta name="robots"', 1)
    # 2027-01-02 16:52 (main): a page holding no source link has no place in the index. Measured on
    # the tree: 9 of 307 pages carried the «مفيش مصدر» line and every one of them was index,follow,
    # 3 of them listed in the root sitemap. The page stays at 200 for anyone who reaches it; it leaves
    # the index, like the articleless card. The count is _doms - the same number the sources block and
    # the label print - so a page cannot say «مفيش مصدر» and stay indexed.
    if not _doms:
        out = out.replace('<meta name="robots" content="index,follow',
                          '<meta name="robots" content="noindex,follow', 1)
    # 2026-12-30 18:32 (A-132): الستايلين الزيادة بتوع ala-ras مش موجودين على الخصائص التانية
    # (قياس 18:30: /akhbar/ala-share.css و/akhbar/ala-extra.css = 404، و/akhbar/style.css = 200)،
    # وطلب 404 على كل صفحة ضوضاء مش ستايل.
    if "ala-ras-kol-daqiqa" not in SITE:
        out = out.replace('<link rel="stylesheet" href="../../ala-share.css">\n', "")
        out = out.replace('<link rel="stylesheet" href="../../ala-extra.css">\n', "")
    # 2026-12-31 (مسار ١٠، وكيل ١٢٤): صفحات /trends/<slug>/ ليها قالبها الخاص، فمش بتاخد لينك
    # «الفهرس الكامل» اللي بيتولّد في nav() بتاع ala-ras. القياس 20:14: 0 من 15 عيّنة تحت /trends/
    # فيها اللينك، مقابل 11 من 15 برّه. اللينك بيتحط **بشرط وجود الملف**: ala-ras عنده
    # /all-pages.html (200)، وarchitecture-engineer/thikaa/akhbar مالهمش (404 — قياس 20:15).
    # رابط بيوصل 404 أسوأ من مفيش رابط.
    # ولو الـnav مش مطابق بالحرف، بنطبع تحذير بدل ما نمرّ بلا أثر — replace الصامت بيخلي
    # اللي مش واخد باله يفتكر إن الشغل اتعمل.
    _prop = SITE.rstrip("/").split("/")[-2]
    if os.path.exists(os.path.join(ROOT, _prop, "all-pages.html")):
        _nav_old = '<nav class="trend-nav"><a href="../">كل الترندات</a></nav>'
        if _nav_old in out:
            out = out.replace(
                _nav_old,
                '<nav class="trend-nav"><a href="../">كل الترندات</a>'
                '<a href="../../all-pages.html">الفهرس الكامل</a></nav>')
        else:
            print("trends-pages: تحذير — nav مش مطابق، لينك الفهرس ما اتحطش (%s)" % SITE)
    return out


def index_html(rows, art_rows=None):
    # 2026-12-31 16:00 (A-132): الصفحة صار لها مساران — الكارت في trends/<slug>/ والمقال في
    # trends/trend-<slug>/ (أو المسار القديم اللي بره trends/). الـhref بقى بييجي مع الصف نفسه،
    # ومفيش تخمين واحد لكل الصفحات.
    items = "".join('<li><a href="%s/">%s</a> <small>%s</small></li>'
                    % (esc(r.get("href") or r["slug"]), esc(r["title"]), esc(r["when"])) for r in rows)
    # 2026-12-28 20:01: eighteen of the twenty-nine trend articles had no internal link anywhere,
    # which is why the hub listed the summary pages and pointed at none of the articles. Every
    # article that exists on disk gets one link from here, so none of them is an orphan.
    arts = "".join('<li><a href="%s/">%s</a> <small>%s</small></li>'
                   % (esc(a.get("href") or a["slug"]), esc(a["title"]), esc(a["when"]))
                   for a in (art_rows or []))
    art_block = ('<h2>المقالات</h2><ul class="trend-list">%s</ul>' % arts) if arts else ""
    return """<!DOCTYPE html>
<html dir="rtl" lang="ar"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>الترند — على رأس كل دقيقة</title>
<meta name="description" content="الترندات الجاهزة اليوم، صف واحد لكل قصة مع مصدرها.">
<link rel="canonical" href="%s">
<link rel="stylesheet" href="../style.css"><link rel="stylesheet" href="../ala-extra.css">
</head><body><main class="trend-main"><h1>الترند</h1><ul class="trend-list">%s</ul>%s</main></body></html>
""" % (esc(SITE), items, art_block)


def _source_link(html):
    """The outlet the page itself cites, not the first link on it - the first link is our own site."""
    m = re.search(r"<footer>.*?href=\"(https?://[^\"]+)\"", html, re.S)
    if m:
        return m.group(1)
    m = re.search(r'class="trend-meta"[^>]*>.*?href="(https?://[^"]+)"', html, re.S)
    return m.group(1) if m else ""


def backfill():
    """Give the pages written before the card existed the same picture the new ones get.

    A page is skipped by slug once it exists, which is right for the cycle that wrote it and wrong for
    the sixty-one that were written before the owner's image law. Their row has long left the feed, so
    the only facts available are the ones the page itself already states: the headline, the outlet
    count, the publication date. That is enough for the card and it is still the page's own data.
    """
    if not os.path.isdir(OUTDIR):
        return 0
    if not draw_card:
        print("trends-pages: no pillow, cannot backfill cards - the map is still written")
        write_sitemap()
        return 0
    done = skipped = 0
    for name in sorted(os.listdir(OUTDIR)):
        d = os.path.join(OUTDIR, name)
        idx = os.path.join(d, "index.html")
        if not os.path.isdir(d) or not os.path.exists(idx):
            continue
        with open(idx, encoding="utf-8") as f:
            html = f.read()
        # 2026-12-31 18:03 (A-132، main 18:01): الصفحة اللي فيها <figure> أصلًا مش محتاجة كارت.
        # المقال بقى له figure بصورة السجل الساعة 17:06، وبعدها الخطوة دي (بتتنادى من trends.yml
        # كخطوة لوحدها) كانت بتحطّ كارت فوقها وتستبدل og:image/twitter بالـcard.png — فالصفحة
        # طلعت بصورتين، والكريدت تحت الصورة الصح، والميتا للكارت. القاعدة: اللي عنده صورة ما
        # بيتلمسش. والكروت القديمة فيها card.png فبتتخطى من الأول، فمفيش تغيير في سلوكها.
        if "card.png" in html or "<figure" in html:
            skipped += 1
            continue
        m = re.search(r"<h1>(.*?)</h1>", html, re.S)
        title = html_mod.unescape(m.group(1)).strip() if m else ""
        if not title:
            continue
        mo = re.search(r'<p class="trend-meta">([^<]*)</p>', html)
        meta = html_mod.unescape(mo.group(1)) if mo else ""
        n = re.search(r"(\d+)\s*مصدر", meta)
        outlets = int(n.group(1)) if n else 1
        pub = re.search(r"(\d{4}-\d{2}-\d{2})", meta)
        it = {"title_ar": title, "outlet_count": outlets,
              "age_hours_true": None, "freshness": "backfill",
              "source_url": _source_link(html)}
        try:
            draw_card(it, os.path.join(d, "card.png"))
        except Exception as e:
            print("trends-pages: card failed for %s (%s)" % (name[:30], e))
            continue
        alt = alt_text(it)
        canon = SITE + name + "/"
        tags = ('<meta property="og:type" content="article">'
                '<meta property="og:image" content="%scard.png">'
                '<meta property="og:image:width" content="1200">'
                '<meta property="og:image:height" content="630">'
                '<meta property="og:image:alt" content="%s">'
                '<meta name="twitter:card" content="summary_large_image">'
                '<meta name="twitter:image" content="%scard.png">'
                % (esc(canon), esc(alt), esc(canon)))
        # the page already carries a site-wide og:image, and the first tag wins: it has to go, or the
        # card this step just drew is never the one a crawler reads
        html = re.sub(r'<meta (?:property|name)="(?:og:image[^"]*|twitter:image[^"]*)"[^>]*>', "", html)
        html = html.replace('<link rel="canonical"', tags + '<link rel="canonical"', 1)
        fig = ('<figure class="trend-figure"><img src="card.png" alt="%s" width="1200" height="630">'
               '</figure>' % esc(alt))
        html = re.sub(r"(</h1>)", r"\1" + fig, html, count=1)
        if "trend-figure" not in html.split("</head>")[0]:
            html = html.replace("</style>", ".trend-figure img{display:block;width:100%%;height:auto;"
                                "border-radius:10px}\n</style>", 1)
        with open(idx, "w", encoding="utf-8") as f:
            f.write(html)
        done += 1
    print("trends-pages: backfilled %d cards, %d already had one" % (done, skipped))
    # main, 28 Dec: the fix that lives only in main() is undone by the next run's first step, so the
    # map is written here as well - backfill is the step that already walks every page folder.
    write_sitemap()
    # ٢/١ ٠٢:٤٢ (main): `--backfill-ld` كان علم لوحده ومفيش خطوة في الوركفلو بتناديه، فالصفحات
    # القائمة فضلت بلا articleSection وبلا breadcrumb (المقيس على اللايف ٠٢:٤١: ٨ من ٣٠١).
    # الوركفلو ملف محمي، فالباكفِل — اللي بيتنادى كل دورة — بيعمل شغل الـld كمان.
    # العلم `--backfill-ld` فاضل شغّال لوحده، ومش بيتشال.
    try:
        _n_ld = backfill_ld(dry=False)
        if _n_ld:
            _seo_pass(OUTDIR, SITE.replace("/trends/", "/"))
    except Exception as _e_ld:
        print("trends-pages: backfill-ld جوه --backfill وقع (%s) — الكروت اتعملت عادي"
              % type(_e_ld).__name__)
    return 0



_ARTICLE_BY_URL = {"built": False, "map": {}, "canon": None}


def _publisher_helpers():
    """site_index(), canon_url() and norm_title(), taken from trends-publish.py itself.

    2026-12-30 09:48 (main): the index is the publisher's, not a second copy of it. Importing that
    file runs it - its module level opens .engine/data/latest.json and publishes - so the three
    functions are lifted from its source and compiled on their own. No rule is rewritten here: if
    the publisher changes its matching, this call changes with it. If the lift fails, the answer is
    "no article" and no link is written, because a wrong link is worse than a missing one.
    """
    import ast
    src_path = os.path.join(ROOT, "empire-app", "tools", "trends-publish.py")
    src = open(src_path, encoding="utf-8").read()
    want = {"site_index", "canon_url", "norm_title"}
    keep = []
    for node in ast.parse(src).body:
        if isinstance(node, ast.FunctionDef) and node.name in want:
            keep.append(ast.get_source_segment(src, node))
    missing = want - {n.name for n in ast.parse(src).body
                      if isinstance(n, ast.FunctionDef)}
    if missing:
        raise RuntimeError("publisher no longer defines %s" % ", ".join(sorted(missing)))
    ns = {"os": os, "json": json, "re": re}
    exec(compile("\n\n".join(keep), src_path, "exec"), ns)  # noqa: S102 - own repository file
    return ns["site_index"], ns["canon_url"]


def article_for(urls):
    """The article a card's own sources point at, or "" when the story has no article.

    2026-12-30 09:47 (main): has_article looked in one place - ala-ras-kol-daqiqa/trend-<arabic
    slug>/ - and thirteen cards whose article sits at <english slug>/ were told "no article", so
    they kept a self-canonical and no read-more line. The gate was not wrong, it was guarding one
    path and answering for all of them. The publisher's site_index() already maps a canonical
    source URL to the page that cites it, filtered to pages that exist; this asks it.
    """
    if not _ARTICLE_BY_URL["built"]:
        _ensure_index()
    if not urls:
        return ""
    m = _ARTICLE_BY_URL["map"]
    for u in urls:
        slug = m.get(u)
        if slug:
            return slug
    return ""


def _ensure_index():
    """Build the publisher's index once per run, and keep its normaliser for the callers."""
    if not _ARTICLE_BY_URL["built"]:
        _ARTICLE_BY_URL["built"] = True
        try:
            site_index, canon_url = _publisher_helpers()
            _have, by_url, _by_title = site_index()
            _ARTICLE_BY_URL["map"] = by_url or {}
            _ARTICLE_BY_URL["canon"] = canon_url
        except Exception as exc:  # noqa: BLE001
            print("trends-pages: article index unavailable (%s)" % exc)
            _ARTICLE_BY_URL["map"] = {}


def _card_source_urls(path):
    """The canonical source links a written card cites, so the index can be asked about them."""
    try:
        h = open(path, encoding="utf-8").read()
    except Exception:  # noqa: BLE001
        return []
    canon = _ARTICLE_BY_URL.get("canon")
    if canon is None:
        _ensure_index()
        canon = _ARTICLE_BY_URL.get("canon")
    if canon is None:            # the index could not be built: no claim is better than a wrong one
        return []
    out = []
    for u in re.findall(r'href="(https?://[^"]+)"', h):
        if "msalah3003-blip.github.io" in u:
            continue
        out.append(canon(u))
    return out


def relink():
    """Give a card the link to its article when the article arrived after the card did.

    The card is written from the feed row, and a row leaves the feed once the story ages out; the
    article is written afterwards from the record. So the loop above, which only walks rows still in
    the feed, never revisits those cards and they stay without the read-more line - seven of the
    twenty-nine were in that state on 29 Dec. This walks the directory instead, so a card whose
    article exists converges once and then stops.
    """
    if not os.path.isdir(OUTDIR):
        return 0
    fixed = 0
    for name in sorted(os.listdir(OUTDIR)):
        d = os.path.join(OUTDIR, name)
        idx = os.path.join(d, "index.html")
        art = os.path.join(OUTDIR, "trend-" + name, "index.html")
        _art_in_trends = os.path.exists(art)
        if not _art_in_trends:
            art = os.path.join(ROOT, "ala-ras-kol-daqiqa", "trend-" + name, "index.html")
        if not os.path.isdir(d) or not os.path.exists(idx):
            continue
        target = "trend-" + name if os.path.exists(art) else ""
        if not target:
            # the article may live under the editorial slug, not under trend-<arabic slug>
            target = article_for(_card_source_urls(idx))
            if not target or not os.path.exists(
                    os.path.join(ROOT, "ala-ras-kol-daqiqa", target, "index.html")):
                continue
        with open(idx, encoding="utf-8") as f:
            have = f.read()
        if ("/" + target + "/") in have:
            continue
        rel = ("../" + target + "/") if _art_in_trends else ("../../" + target + "/")
        line = ('<p class="trend-readmore"><a href="%s">اقرأ التحقيق كامل</a></p>' % rel)
        new = have.replace("</main>", line + "</main>", 1) if "</main>" in have else have + line
        _canon_base = SITE if _art_in_trends else SITE.replace("/trends/", "/")
        new = re.sub(r'<link rel="canonical" href="[^"]*/trends/' + re.escape(name) + r'/">',
                     '<link rel="canonical" href="%s%s/">' % (_canon_base, target),
                     new, count=1)
        if new != have:
            with open(idx, "w", encoding="utf-8") as f:
                f.write(new)
            fixed += 1
    if fixed:
        print("trends-pages: relinked %d card(s) to their article" % fixed)
    return fixed


def related_block(it):
    """The «موضوعات ذات صلة» section for a row, or "" when the row carries no links."""
    rel = [l for l in (it.get("topic_links") or []) if l.get("url") and l.get("title")][:3]
    if not rel:
        return ""
    return ('<section class="trend-related"><h2>موضوعات ذات صلة</h2><ul>%s</ul></section>'
            % "".join('<li><a href="%s">%s</a></li>' % (esc(l["url"]), esc(l["title"])) for l in rel))


def sweep_more_links(dry=False):
    """Drop «ترندات اليوم» items whose page is not on disk, on the pages already written.

    The generator fix above only reaches pages it renders, and a page whose row has left the feed is
    never rendered again - so a dead item there would stay until somebody removed it by hand, which
    is how four of them were removed before the rule existed. This walks the directory instead, and
    like the related sweep it changes nothing else: the section text with the item removed must
    restore the original page byte for byte, or the page is left alone.
    """
    if not os.path.isdir(OUTDIR):
        return 0
    pages = dropped = 0
    for name in sorted(os.listdir(OUTDIR)):
        path = os.path.join(OUTDIR, name, "index.html")
        if not os.path.isfile(path):
            continue
        try:
            have = open(path, encoding="utf-8").read()
        except Exception:
            continue
        m = re.search(r'<section class="trend-more">.*?</section>', have, re.S)
        if not m or have.count(m.group(0)) != 1:
            continue
        block = m.group(0)
        inner = re.sub(r'^<section class="trend-more"><h2>[^<]*</h2><ul>|</ul></section>$', "",
                       block)
        parts, pos, cut, kept = [], 0, 0, 0
        for mm in re.finditer(r'<li><a href="\.\./([^/"]+)/">.*?</a></li>', inner, re.S):
            parts.append(inner[pos:mm.start()])
            target = urllib.parse.unquote(mm.group(1))
            if os.path.isfile(os.path.join(OUTDIR, target, "index.html")):
                parts.append(mm.group(0)); kept += 1
            else:
                cut += 1
            pos = mm.end()
        parts.append(inner[pos:])
        if not cut:
            continue
        if not kept:
            want = have.replace(block, "", 1)
        else:
            new_block = block.replace(inner, "".join(parts), 1)
            want = have.replace(block, new_block, 1)
            if want.replace(new_block, block, 1) != have:
                continue
        if not dry:
            open(path, "w", encoding="utf-8").write(want)
        pages += 1; dropped += cut
    if pages:
        print("trends-pages: ترندات اليوم — %d لينك ميت اتشال من %d صفحة" % (dropped, pages))
    return dropped


def patch_related_pass(limit=None, dry=False):
    """Add the related section to pages already on disk, and change nothing else.

    main, 29 Dec 08:02: the section reached no page. The generator only writes pages for rows in the
    current feed and refuses to replace an indexed page with a thinner one, so the eight pages that
    carry links were exactly the eight it skipped, and a page that leaves the feed is never rendered
    again. This walks the directory instead.

    Five conditions from main, and each one is checked rather than promised:
      - the section is the only change: the new text with the block removed must equal the old text
        byte for byte, or the page is skipped and the reason is printed;
      - a page that already carries the section is left alone;
      - the noindex line is never touched: the block goes in the body, and any page where the only
        anchor is outside the body is skipped;
      - batches, with a count of patched and skipped out of eligible.
    """
    feed = json.load(open(FEED, encoding="utf-8"))
    # every row, not only the ones that carry links: a page whose links no longer pass the publisher's
    # relatedness test has to lose the section, or the first version stays forever.
    rows = [r for r in (feed.get("items") or []) if slugify(r)]
    eligible = len([r for r in rows if related_block(r)])
    done = skipped = removed = 0
    reasons = {}
    for it in rows:
        if limit is not None and done >= limit:
            break
        slug = slugify(it)
        path = os.path.join(OUTDIR, slug, "index.html")
        if not os.path.isfile(path):
            skipped += 1; reasons["no_page"] = reasons.get("no_page", 0) + 1
            continue
        have = open(path, encoding="utf-8").read()
        block = related_block(it)
        _old = re.search(r'<section class="trend-related">.*?</section>', have, re.S)
        if _old and _old.group(0) == block:
            skipped += 1; reasons["already"] = reasons.get("already", 0) + 1
            continue
        if _old and not block:
            # the row no longer has two related pages: take the section back out, changing nothing else
            want = have.replace(_old.group(0), "", 1)
            if want + _old.group(0) != have:
                skipped += 1; reasons["not_pure_remove"] = reasons.get("not_pure_remove", 0) + 1
                continue
            if not dry:
                open(path, "w", encoding="utf-8").write(want)
            removed += 1
            continue
        if _old and block:
            base = have.replace(_old.group(0), "", 1)
            _anchor = '<section class="trend-more">' if '<section class="trend-more">' in base else "</main>"
            want = base.replace(_anchor, block + _anchor, 1)
            if want.replace(block, "", 1) != base:
                skipped += 1; reasons["not_pure"] = reasons.get("not_pure", 0) + 1
                continue
            if not dry:
                open(path, "w", encoding="utf-8").write(want)
            done += 1
            continue
        anchor = '<section class="trend-more">' if '<section class="trend-more">' in have else "</main>"
        if anchor not in have:
            skipped += 1; reasons["no_anchor"] = reasons.get("no_anchor", 0) + 1
            continue
        want = have.replace(anchor, block + anchor, 1)
        if want.replace(block, "", 1) != have:
            # the block was not the only thing that changed: refuse rather than rewrite a page
            skipped += 1; reasons["not_pure"] = reasons.get("not_pure", 0) + 1
            continue
        if not dry:
            open(path, "w", encoding="utf-8").write(want)
        done += 1
    print("trends-pages related: patched %d of %d eligible, removed %d, skipped %d %s"
          % (done, eligible, removed, skipped, reasons or ""))
    return done


def _text_len(html):
    """Visible length of the page body, so "richer" is a number and not an opinion."""
    m = re.search(r"<article[^>]*>(.*?)</article>", html, re.S)
    return len(re.sub(r"<[^>]+>", " ", m.group(1))) if m else 0


def _is_noindex(html):
    return 'content="noindex' in (html or "")[:4000]


def _thinner(have, want):
    """Why the render must not replace what is on disk, or "" when it may.

    main 28 Dec 10:42: a run without briefs rewrote 86 good pages as thin cards in half an hour,
    and the noindex was only the label on what had already been lost. The page that is on disk is
    content; a render is a proposal. A proposal that is thinner than the page does not win.
    """
    if _is_noindex(want) and not _is_noindex(have):
        return "النسخة الجديدة رقيقة (noindex) والموجودة مفهرسة"
    if _text_len(want) + 40 < _text_len(have):
        return "متن أقصر: %d حرف مقابل %d" % (_text_len(want), _text_len(have))
    return ""


# 2026-12-30 22:12 (main): «قبل ما تكتب صفحة، اسأل: فيه صفحة تانية بنفس source_url؟ لو أيوه،
# اكتب noindex + canonical على الجديدة». الزوج المكرر اللي اتلقى النهاردة اتولد من صفّين في
# الفيد بنفس المصدر وslug مختلف — فالقاعدة بتتحط هنا، مش على الصفحة.
_SELF_HOST = "msalah3003-blip.github.io"
_SOCIAL = ("facebook.com", "twitter.com", "x.com", "instagram.com", "t.me", "telegram",
           "youtube.com", "whatsapp", "linkedin.com", "threads.net", "tiktok.com")


def _page_sources(html_text):
    """روابط المصدر الظاهرة في صفحة — نفس تعريف duplicate_pairs.py، بس هنا وقت الكتابة."""
    out = set()
    for m in re.finditer(r'href="(https?://[^"]+)"', html_text):
        u = m.group(1)
        if _SELF_HOST in u:
            continue
        low = u.lower()
        if any(s in low for s in _SOCIAL):
            continue
        out.add(u.split("#")[0].split("?")[0].rstrip("/"))
    return out


def _source_index(outdir):
    """خريطة مصدر → الصفحات اللي بتستشهد بيه، من الصفحات اللي على القرص."""
    idx = {}
    try:
        names = os.listdir(outdir)
    except OSError:
        return idx
    for n in names:
        p = os.path.join(outdir, n, "index.html")
        if not os.path.isfile(p):
            continue
        try:
            h = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for u in _page_sources(h):
            idx.setdefault(u, []).append(n)
    return idx


def _demote_to(path, canonical_url):
    """noindex,follow + canonical على الصفحة الأصلية. بتتنادى على ملف مكتوب، مش على المولّد."""
    try:
        h = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return False
    h = re.sub(r'<meta name="robots" content="[^"]*">',
               '<meta name="robots" content="noindex,follow">', h, count=1)
    h = re.sub(r'<link rel="canonical" href="[^"]*">',
               '<link rel="canonical" href="%s">' % canonical_url, h, count=1)
    # ٢/١ ٢٠:١٠ (main): نفس السبب — العلامة بتفضل مع الوسم.
    if "<!--trend-dupsrc-->" not in h:
        h = h.replace("</head>", "<!--trend-dupsrc--></head>", 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(h)
    return True


def _noindex_page(path):
    """Keep the page at 200 and take it out of the index.

    main 17:42 (27 Dec): nothing is deleted from the server. A 404 is a broken link somebody has to
    find later; a 200 that says noindex is a correction. The section sitemap skips noindex pages, so
    the page also leaves the map without a list to maintain.
    """
    try:
        h = open(path, encoding="utf-8").read()
    except Exception:
        return False
    if 'content="noindex,follow' in h:
        return False
    new = h.replace('<meta name="robots" content="index,follow',
                    '<meta name="robots" content="noindex,follow', 1)
    if new == h:
        return False
    # ٢/١ ٢٠:١٠ (main): الوسم بقى ليه علامة. قاعدة «مبنشيلش noindex» في build_seo اتشالت،
    # فأي كاتب بيكتب noindex من غير علامة بيرجع index في البناء اللي بعده. العلامة هي السبب.
    if "<!--trend-deal-->" not in new:
        new = new.replace("</head>", "<!--trend-deal--></head>", 1)
    open(path, "w", encoding="utf-8").write(new)
    return True


def _git_date(slug):
    """The page's own commit date, not the checkout's.

    A shallow clone answers `git log -1 -- <path>` with the HEAD commit for every path, which is the
    checkout date wearing a different hat - so trends.yml now checks out with full history. When this
    still knows nothing, the row gets no lastmod at all: a map with no lastmod is cleaner than a map
    that lies about one (main, 28 Dec 10:00).
    """
    path = os.path.relpath(os.path.join(OUTDIR, slug, "index.html"), ROOT)
    try:
        r = subprocess.run(["git", "-C", ROOT, "log", "-1", "--format=%cs", "--", path],
                           capture_output=True, text=True, timeout=30)
        v = r.stdout.strip()
        return v if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v or "") else ""
    except Exception:
        return ""


# ---- قواعد الكروت (قرار main 2026-12-30 20:51) ---------------------------------
# ١) كارت بلا مقال = صفحة رقيقة بتتبعت لجوجل بالاسم → noindex,follow. لما مقال بنفس الـslug
#    يتولد، العلامة اللي على الصفحة بترجّعها index تلقائي من غير لستة تتحفظ.
# ٢) كارت redirect: canonical للهدف بدل نفسه + noindex. 301 حقيقي مستحيل على GitHub Pages
#    (استضافة ستاتيك مفيش redirect rules، ومفيش Cloudflare/Worker قدام الدومين) — ده أقرب حاجة.
# ٣) كارت بيودّي لصفحة «سحب» بيتشال خالص: زائر بيوصل لصفحة «اتسحب الخبر» أسوأ من مفيش كارت.
_RETRACT_WORD = "سحب صفحة"
_ARTLESS_MARK = "<!--trend-articleless-->"
_NOSOURCE_MARK = "<!--trend-nosource-->"
_DUP_MARK = "<!--trend-duplicate-->"


def _card_article(slug):
    """مسار المقال بتاع الكارت: trend-<slug> أو <slug> — الاتنين (main، ٢٠:٥١)."""
    prop_dir = os.path.dirname(OUTDIR)
    # 2026-12-31 (وكيل ١٣٨): <property>/trends/trend-<slug>/ هو المكان الجديد (جوه الـgit add)،
    # والمسارين القديمين بيفضلوا مقروءين عشان المقالات السبعتاشر اللي على الجذر.
    for p in (os.path.join(OUTDIR, "trend-" + slug, "index.html"),
              os.path.join(prop_dir, "trend-" + slug, "index.html"),
              os.path.join(prop_dir, slug, "index.html")):
        if os.path.isfile(p):
            return p
    return ""


def _retraction_page(path):
    try:
        h = open(path, encoding="utf-8", errors="replace").read(3000)
    except Exception:
        return False
    return _RETRACT_WORD in h and 'content="noindex' in h


def apply_card_rules_all():
    """القواعد على كل خاصية — عشان أي مسار يقدر يناديها من غير ما يبني صفحة.

    2026-12-31 (main): القاعدة في المولّد مش في المخرج. `build-missing-cards.yml` بينادي
    `page_html` مباشرة من غير `main()`، فكان بيكتب كروت ومبيمرّش على الـsweep — وكارت أسوان
    فضل `index` ومقاله ٤٠٤. الدالة دي بتلف على الخصائص كلها وبتنادي القواعد على كل واحدة.
    """
    global OUTDIR, SITE
    _keep = (OUTDIR, SITE)
    total = {"removed": 0, "noindex": 0, "restored": 0, "redirect": 0}
    for _prop in PROPERTY_SITES:
        try:
            use_property(_prop)
        except SystemExit:
            continue
        try:
            _r = apply_card_rules()
        except Exception as _e:  # noqa: BLE001
            print("trends-pages: قواعد الكروت فشلت على %s (%s)" % (_prop, _e))
            continue
        for _k in total:
            total[_k] += _r.get(_k, 0)
        print("trends-pages: قواعد الكروت على %s — %s" % (_prop, _r))
    OUTDIR, SITE = _keep
    return total


def enforce_robots():
    """robots في مكان واحد لكل صفحة على الديسك: المقال index، وأي صفحة تانية noindex.

    2026-12-31 17:07 (A-132، main 17:03): الديف السابق حطّ القاعدة جوه page_html، ونفع على ٢٠
    صفحة ومكسبش ١٨ كارت. السبب إن page_html بيترندر للصفوف اللي لسه في الفيد بس — والكارت اللي
    صفه خرج من الفيد ما بيترندرش تاني أبدًا، فبيفضل على robots قديم. القاعدة هنا بتلف على الديسك
    كله بعد كل كتابة، فمهما كان المسار اللي كتب الصفحة، النتيجة واحدة. والمجلدات اللي مالهاش
    index.html (٢٣٦ فيها صور) مش بتتلمس.
    """
    if not os.path.isdir(OUTDIR):
        return 0
    # 2027-01-01 (main): الحكم على «فيه مقال» كان من `_written_articles()` — مقالات مكتوبة بإيد
    # في `data/trends/written/` (١١ ملف). `build_seo` بيحكم بقاعدة تانية: الجار على جذر
    # الخاصية (trend-<slug> أو <slug>) **أو** متن الصفحة ≥ ٢٠٠ كلمة. الاتنين بيكتبوا نفس الوسم،
    # فكل تشغيل بيقلب ٣٦ كارت (٢٣٣/٤٦ ↔ ٢٦٩/١٠) وكل رقم تكرار بيتحرك معاه.
    # القاعدة بقت واحدة: نفس شرط build_seo بالحرف — نفس عدّاد الكلمات (article_words) ونفس
    # الحد (MIN_ARTICLE_WORDS = ٢٠٠ = MIN_TREND_WORDS). مصدر الحقيقة واحد، والنتيجة ثابتة.
    _prop_dir_rb = os.path.dirname(OUTDIR)
    changed = 0
    for _name in sorted(os.listdir(OUTDIR)):
        _p = os.path.join(OUTDIR, _name, "index.html")
        if not os.path.isfile(_p):
            continue
        try:
            _h = open(_p, encoding="utf-8").read()
        except OSError:
            continue
        _sib = (os.path.isfile(os.path.join(_prop_dir_rb, "trend-" + _name, "index.html"))
                or os.path.isfile(os.path.join(_prop_dir_rb, _name, "index.html")))
        # ٢/١ ١٩:٣٠ (main): الـcanonical الأول. صفحة الـcanonical بتاعها مش عليها = نسخة،
        # ومينفعش تكون index مهما كان «فيه مقال» أو عدد الكلمات. الاستثناء: كارت trends/<slug>
        # اللي مقاله `trend-<slug>/` (نمط مقصود، main سمح بيه صريح).
        _canon_other = False
        _cm = re.search(r'<link rel="canonical" href="([^"]*)"', _h)
        if _cm:
            try:
                def _up(_u):
                    _t = str(_u or "")
                    if "//" in _t:
                        _t = _t.split("//", 1)[1]
                        _t = _t.split("/", 1)[1] if "/" in _t else ""
                        _t = "/" + _t
                    return _t.rstrip("/")
                _cpath = _up(_cm.group(1))
                _mepath = _up(SITE + _name + "/")
                _own = _cpath.endswith("/trend-" + _name)
                _canon_other = bool(_cpath) and _cpath != _mepath and not _own
            except Exception:
                _canon_other = False
        _want = ("noindex,follow" if _canon_other
                 else "index,follow" if (_sib or article_words(_h) >= MIN_ARTICLE_WORDS)
                 else "noindex,follow")
        # أول توكن بس هو اللي بيتغيّر، والباقي (max-image-preview… إلخ) بيفضل زي ما هو،
        # والقاعدة idempotent: تشغيل تاني على نفس الصفحة ما بيكتبش حاجة.
        def _fix(_m):
            # القيمة كلها بتتقرا، وأول توكنين بيتبدّلوا بـ_want، والباقي (max-image-preview…)
            # بيفضل زي ما هو. كده القاعدة idempotent: تشغيل تاني ما بيكتبش حاجة.
            _rest = [x for x in _m.group(2).split(",")[2:] if x]
            return _m.group(1) + _want + (("," + ",".join(_rest)) if _rest else "") + '"'
        _new = re.sub(r'(<meta name="robots" content=")([^"]*)"', _fix, _h, count=1)
        if _new != _h:
            try:
                with open(_p, "w", encoding="utf-8") as _f:
                    _f.write(_new)
                changed += 1
            except OSError:
                pass
    return changed


def apply_card_rules():
    """القواعد التلاتة على الكروت اللي على الديسك، مش على صفوف الفيد."""
    if not os.path.isdir(OUTDIR):
        return {"removed": 0, "noindex": 0, "restored": 0, "redirect": 0}
    removed = noindexed = restored = fixed = nosrc = dup = 0
    # 2027-01-02 16:56 (main): --no-source-only runs this rule alone. Running the whole function
    # today also flips 17 thin pages that the word floor had never been applied to - correct policy,
    # but not what was asked for, and a change nobody asked for is a change nobody checked.
    _nosrc_only = "--no-source-only" in sys.argv
    for name in sorted(os.listdir(OUTDIR)):
        d = os.path.join(OUTDIR, name)
        p = os.path.join(d, "index.html")
        if not os.path.isfile(p):
            continue
        try:
            h = open(p, encoding="utf-8", errors="replace").read()
        except Exception:
            continue
        art = _card_article(name)
        if art and _retraction_page(art):
            shutil.rmtree(d, ignore_errors=True)
            removed += 1
            print("trends-pages: كارت اتشال — مقاله صفحة سحب: %s" % name)
            continue
        m = re.search(r'http-equiv="refresh" content="\d+;\s*url=([^"]+)"', h)
        if m:
            target = m.group(1)
            # 2026-12-31 (main 09:56): وسم العنوان في الـrefresh مسار نسبي، والكتابة كانت بتحطه
            # في الـcanonical زي ما هو — canonical نسبي بيسيب لمحرك البحث تفسير مكانش المفروض.
            # الأصل بيتحط هنا مرة واحدة، والباقي بيفضل زي ما هو.
            if target.startswith("/") and not target.startswith("//"):
                target = ORIGIN + target
            new = re.sub(r'(<link rel="canonical" href=")[^"]*(")',
                         lambda mm: mm.group(1) + target + mm.group(2), h, count=1)
            if 'content="index,follow' in new:
                new = new.replace('<meta name="robots" content="index,follow',
                                  '<meta name="robots" content="noindex,follow', 1)
            if new != h:
                open(p, "w", encoding="utf-8").write(new)
                fixed += 1
            continue
        # 2026-12-31 (A-119، main 01:01): «بلا مقال» لوحدها مش شرط كفاية — ٣ صفحات trends
        # متنها ٦٠٩–٦٧٤ كلمة اتخدت noindex لأن مفيش ملف مقال منفصل بنفس الـslug. الشرط بقى
        # على المتن نفسه وقت الرندر: أقل من MIN_ARTICLE_WORDS = صفحة رقيقة.
        thin = article_words(h) < MIN_ARTICLE_WORDS
        if not art and thin and not _nosrc_only:
            if 'content="index,follow' in h:
                new = h.replace('<meta name="robots" content="index,follow',
                                _ARTLESS_MARK + '<meta name="robots" content="noindex,follow', 1)
                open(p, "w", encoding="utf-8").write(new)
                noindexed += 1
        elif _ARTLESS_MARK in h and not _nosrc_only:
            # العلامة بتتراكم لو الكارت دخل الدورة أكتر من مرة (٣ ثم ٤) — الاسترجاع بيمسحها كلها
            new = h.replace(_ARTLESS_MARK, "").replace(
                'content="noindex,follow', 'content="index,follow', 1)
            if new != h:
                open(p, "w", encoding="utf-8").write(new)
                restored += 1
        # 2027-01-02 16:52 (main): a page holding no source link leaves the index, like the
        # articleless card. The signal is the page's own markup - a page with no link off this site
        # carries none - and the marker makes it reversible: a page that gains a source goes back to
        # index on the next run with no list to maintain. Measured on the tree: 9 of 307 pages.
        _ext = [u for u in re.findall(r'href="(https?://[^"]+)"', h) if ORIGIN not in u]
        if not _ext and 'content="index,follow' in h:
            new = h.replace('<meta name="robots" content="index,follow',
                            _NOSOURCE_MARK + '<meta name="robots" content="noindex,follow', 1)
            open(p, "w", encoding="utf-8").write(new)
            nosrc += 1
        elif _ext and _NOSOURCE_MARK in h:
            new = h.replace(_NOSOURCE_MARK, "").replace(
                'content="noindex,follow', 'content="index,follow', 1)
            if new != h:
                open(p, "w", encoding="utf-8").write(new)
                restored += 1
        # 2027-01-02 18:18 (main): نفس العقد للكارت المكرر — canonical بيشاور على صفحة تانية ←
        # علامة + noindex. ده بيملّي الـ٢٨ اللي على الديسك من غير رندر كامل؛ والرندر بيكتب العلامة
        # بنفسه. العلامة بتتحط حتى لو الصفحة noindex لسبب تاني، لأنها بتسجّل السبب مش النتيجة.
        _can = re.search(r'<link[^>]*rel="canonical"[^>]*href="([^"]+)"', h)
        _own = SITE + name + "/"
        _is_dup = bool(_can) and (urllib.parse.unquote(_can.group(1)).rstrip("/")
                                  != urllib.parse.unquote(_own).rstrip("/"))
        if _is_dup and _DUP_MARK not in h:
            new = h.replace('<meta name="robots" content="index,follow',
                            _DUP_MARK + '<meta name="robots" content="noindex,follow', 1)
            if new == h:
                new = h.replace('<meta name="robots"', _DUP_MARK + '<meta name="robots"', 1)
            if new != h:
                open(p, "w", encoding="utf-8").write(new)
                dup += 1
        # 2027-01-02 19:19 (main): فرع الاسترجاع بتاع «مكرر» اتشال. الـTRACE على الكارتين قال
        # إنه هو اللي بيمسح العلامة: الرندر بيحطها لأن canon (المقال) ≠ canon_self، وبعدها
        # الـcanonical على الديسك بيكون الصفحة نفسها، فـ`_is_dup` بيطلع False والفرع بيرجّع
        # index ويمسح العلامة — والحارس بيوقف البناء. الاسترجاع ماله لازمة أصلًا: أي صفحة بتترندر
        # بتحسب العلامة من جديد، فالرندر هو المرجع، والقاعدة على الديسك بتضيف للناس القديمة بس.
    print("trends-pages: قواعد الكروت — %d اتشال (صفحة سحب) · %d noindex (بلا مقال) · "
          "%d noindex (بلا مصدر) · %d noindex (كارت مكرر) · %d رجع index (بقى له مقال) · "
          "%d redirect اتصلّح canonical"
          % (removed, noindexed, nosrc, dup, restored, fixed))
    return {"removed": removed, "noindex": noindexed, "no_source": nosrc, "duplicate": dup,
            "restored": restored, "redirect": fixed}


def _noindex_in_seo(slug):
    """هل `ala-ras-build/tools/seo.json` بيدي الصفحة `robots` بادئ بـnoindex؟

    ٢/١ ٠٣:١٨ (main): الخريطة كانت بتقرا وسوم الصفحة على الديسك بس، و`build_seo` بيكتب الوسم
    بعدها — فصفحة اتحدد لها `noindex` في الخريطة كانت بتفضل في `sitemap.xml` وتوصل لجوجل
    بإشارتين متضادتين. الملف ده هو اللي بيحكم في الآخر، فالخريطة بتقراه."""
    _rel = "trends/%s/index.html" % slug
    for _p in (os.path.join(ROOT, "ala-ras-build", "tools", "seo.json"),
               os.path.join(ROOT, "tools", "seo.json")):
        try:
            with open(_p, encoding="utf-8") as _f:
                _cfg = json.load(_f)
        except Exception:  # noqa: BLE001
            continue
        _r = ((_cfg.get("pages") or {}).get(_rel) or {}).get("robots") or ""
        return str(_r).strip().lower().startswith("noindex")
    return False


def write_sitemap(rows=None):
    """One writer, and it lists the pages that exist rather than the rows of this run.

    Measured 28 Dec: a map built from the current feed carried 3 of the 167 pages on disk - an
    announcement of 2% of the site, and it moved every time the feed did. lastmod comes from the feed
    while the story is still in it, from the page's own commit when it is not, and is left out when
    neither knows. --backfill calls this too, so the next run cannot put the count back (main, 28 Dec).
    """
    if not os.path.isdir(OUTDIR):
        return 0
    feed_when = {}
    if rows is None:
        try:
            with open(FEED, encoding="utf-8") as f:
                feed = json.load(f)
            rows = feed.get("items") or feed.get("rows") or []
        except Exception:
            rows = []
    for r in rows or []:
        w = r.get("when") or when(r.get("published_at") or "")
        if r.get("slug") and w:
            feed_when[r["slug"]] = w
    urls = []
    for slug in sorted(os.listdir(OUTDIR)):
        d = os.path.join(OUTDIR, slug)
        idx = os.path.join(d, "index.html")
        if not os.path.isdir(d) or not os.path.exists(idx):
            continue
        # _noindex_page's rule, applied here too: a page taken out of the index leaves the map.
        # ٢/١ ٠٣:١٨ (main): الوسم على الديسك ممكن يكون لسه `index` لأن `build_seo` بيكتبه بعد
        # الخريطة، و`seo.json` هو المصدر اللي بيحكم في الآخر — فالخريطة بتقرا الاتنين. والمقروء
        # بقى الملف كله مش أول ٤٠٠٠ بايت (الوسم في الهيد اللي فيه الـJSON-LD).
        try:
            with open(idx, encoding="utf-8", errors="replace") as _f:
                if 'content="noindex' in _f.read():
                    continue
        except Exception:
            pass
        if _noindex_in_seo(slug):
            continue
        # 2027-01-01 (main): a page whose canonical names a twin is not the URL of record. Measured
        # on the live map: 51 locs, 29 of them canonicalised elsewhere. Listing those tells the
        # crawler that two maps claim the same page under two names, so the map carries only pages
        # that are their own canonical. The twins stay on disk and stay reachable; they leave the map.
        try:
            with open(idx, encoding="utf-8") as _f:
                _m = re.search(r'<link[^>]*rel="canonical"[^>]*href="([^"]+)"', _f.read())
            if _m and urllib.parse.unquote(_m.group(1)).rstrip("/") != \
                    urllib.parse.unquote(encode_url(SITE + slug + "/")).rstrip("/"):
                continue
        except Exception:
            pass
        stamp = feed_when.get(slug) or _git_date(slug)
        urls.append("<url><loc>%s</loc>%s</url>"
                    % (encode_url(SITE + slug + "/"),
                       ("<lastmod>%s</lastmod>" % esc(stamp)) if stamp else ""))
    with open(os.path.join(OUTDIR, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                '<url><loc>%s</loc></url>%s</urlset>\n' % (encode_url(SITE), "".join(urls)))
    print("trends-pages: sitemap lists %d pages, %d with lastmod"
          % (len(urls), sum(1 for u in urls if "<lastmod>" in u)))
    return len(urls)


_CANON_OVR = None


def _canon_overrides():
    """٢/١ ٠٢:٣٠ (main): توأم بسلَج مختلف (إنجليزي مقابل عربي) مش بيتمسك بـ`has_article`،
    فبيفضل self-canonical. الخريطة بيانات في `data/trends/canonical-overrides.json`
    (سلَج الصفحة -> السلَج اللي بيتعمل عليه canonical)."""
    global _CANON_OVR
    if _CANON_OVR is not None:
        return _CANON_OVR
    _p = os.path.join(ROOT, "data", "trends", "canonical-overrides.json")
    try:
        with open(_p, encoding="utf-8") as _f:
            _d = json.load(_f)
        _CANON_OVR = {str(k).strip("/"): str(v).strip("/") for k, v in (_d or {}).items()
                      if str(k).strip("/") and str(v).strip("/")}
    except Exception:  # noqa: BLE001
        _CANON_OVR = {}
    return _CANON_OVR


def _ld_sections():
    """سلَج/كانونيكال -> القسم، من data/trends/articles.json (المصدر الوحيد اللي فيه `section`)."""
    _m = {}
    try:
        with open(os.path.join(ROOT, "data", "trends", "articles.json"), encoding="utf-8") as _f:
            _arts = json.load(_f).get("articles") or []
    except Exception:  # noqa: BLE001
        return _m
    def _n(_u):
        return urllib.parse.unquote(str(_u or "")).strip().rstrip("/").replace("http://", "https://")
    for _a in _arts:
        _sec = (_a.get("section") or "").strip()
        if not _sec:
            continue
        if _a.get("canonical"):
            _m[_n(_a["canonical"])] = _sec
        if _a.get("slug"):
            _m[_n("https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/" + str(_a["slug"]).strip("/") + "/")] = _sec
    return _m


def _section_keywords():
    """٢/١ ٠٢:٣٣ (main): جدول كلمات صريح للاستنتاج — كل صف: كلمة -> قسم. مفيش استنتاج من
    غير صف، والقايمة بيانات في `data/trends/section-keywords.json` عشان أي توسيع يبان."""
    _p = os.path.join(ROOT, "data", "trends", "section-keywords.json")
    try:
        with open(_p, encoding="utf-8") as _f:
            _rows = json.load(_f)
    except Exception:  # noqa: BLE001
        return []
    return [(_r["keyword"], _r["section"]) for _r in _rows
            if isinstance(_r, dict) and _r.get("keyword") and _r.get("section")]


def _infer_section(title, rows):
    """قسم واحد بس لو العنوان لمَس قسم واحد. صفر أو أكتر من قسم -> None (زي ما main طلب)."""
    hits = {}
    for _kw, _sec in rows:
        if _kw in title:
            hits.setdefault(_sec, []).append(_kw)
    if len(hits) != 1:
        return None
    _sec, _kws = next(iter(hits.items()))
    return _sec, _kws[0]


def backfill_ld(dry=True, limit=None):
    """٢/١ ٠٢:٣٠ (main): الصفحات الموجودة على الديسك اتبنت قبل `articleSection`، والمولّد
    بيتخطى المنشور — فمش هتتصلح لوحدها. الباكفِل بيعيد كتابة الـld (القسم + canonical من
    الخريطة) للصفحات القائمة، وبعدها `build_seo` بيركّب الـ@graph من جديد.
    بيحسب قبل/بعد وبيقول الرقم، و`dry=True` بيقيس من غير كتابة."""
    _sec = _ld_sections()
    _ovr = _canon_overrides()
    _krows = _section_keywords()
    _inferred = []
    _attempts = []
    _pages = sorted(glob.glob(os.path.join(OUTDIR, "*", "index.html")))
    if limit:
        _pages = _pages[:limit]
    _before_bc = _before_sec = _changed = _no_section = 0
    for _p in _pages:
        try:
            _h = open(_p, encoding="utf-8").read()
        except OSError:
            continue
        if "BreadcrumbList" in _h:
            _before_bc += 1
        _had_sec = '"articleSection"' in _h
        if _had_sec:
            _before_sec += 1
        _m = re.search(r'rel="canonical" href="([^"]+)"', _h)
        _cur = urllib.parse.unquote(_m.group(1)).rstrip("/") if _m else ""
        _slug = os.path.basename(os.path.dirname(_p))
        _want_sec = _sec.get(_cur) or _sec.get(_cur.replace("/trends/", "/")) or ""
        _want_canon = (SITE.replace("/trends/", "/") + _ovr[_slug] + "/") if _slug in _ovr else ""
        _new = _h
        if _want_canon and _cur != _want_canon.rstrip("/"):
            _new = re.sub(r'(rel="canonical" href=")[^"]+(")',
                          lambda mm: mm.group(1) + _want_canon + mm.group(2), _new, count=1)
        _inf = None
        # ٢/١ ٠٢:٤٣ (main): الصفحة اللي عندها قسم أصلًا مابتتستنتجش تاني — كانت بتتسجل في
        # `inferred-sections.json` كأنها استنتاج، فالملف كان فيه ٢٣ سطر و١٧ بس اللي اتكتبوا.
        if not _want_sec and not _had_sec:
            # ٢/١ (main): استنتاج من جدول كلمات صريح، بيتسجل في `inferred-sections.json`.
            _tt = re.search(r"(?is)<title>(.*?)</title>", _h)
            _title = re.sub(r"\s+", " ", _tt.group(1)).strip() if _tt else ""
            _inf = _infer_section(_title, _krows) if _title else None
            if _inf:
                _want_sec = _inf[0]
        if _want_sec:
            _new = _add_article_section(_new, _want_sec)
        else:
            _no_section += 1
        # السجل = اللي اتكتب فعلًا. المحاولة اللي مكتبتش بتتحسب في العدّاد لوحدها.
        if _inf:
            _attempts.append({"slug": _slug, "section": _inf[0], "keyword": _inf[1],
                              "title": _title[:120],
                              "written": bool('"articleSection"' in _new and not _had_sec)})
            if '"articleSection"' in _new and not _had_sec:
                _inferred.append(_attempts[-1])
        if _new != _h:
            _changed += 1
            if not dry:
                with open(_p, "w", encoding="utf-8") as _f:
                    _f.write(_new)
    # سجلين منفصلين: `inferred-sections.json` = اللي اتكتب فعلًا على الصفحة،
    # و`inferred-attempts.json` = كل محاولة استنتاج وعليها written true/false.
    if not dry:
        for _name, _rows in (("inferred-sections.json", _inferred),
                             ("inferred-attempts.json", _attempts)):
            # ملف المحاولات بيتكتب بس في الدورة اللي كتبت استنتاج — عشان الدورة اللي مابتغيّرش
            # حاجة تفضل بلا فرق بايت في الريبو.
            if not _rows or (_name == "inferred-attempts.json" and not _inferred):
                continue
            try:
                _rp = os.path.join(ROOT, "data", "trends", _name)
                with open(_rp, "w", encoding="utf-8") as _rf:
                    json.dump(_rows, _rf, ensure_ascii=False, indent=1)
            except Exception as _ie:  # noqa: BLE001
                print("backfill-ld: %s ما اتكتبش (%s)" % (_name, type(_ie).__name__))
    print("backfill-ld: %d صفحة · فيها BreadcrumbList قبل: %d · فيها articleSection قبل: %d · "
          "اتغيرت: %d · قسم مستنتج اتكتب: %d · محاولات استنتاج: %d · من غير قسم معروف: %d%s"
          % (len(_pages), _before_bc, _before_sec, _changed, len(_inferred), len(_attempts),
             _no_section, " (dry)" if dry else ""))
    return _changed


def _add_article_section(html, section):
    """بيضيف articleSection لأول NewsArticle في الـld الموجود، مسطّح أو جوه @graph."""
    _m = re.search(r'(?is)(<script[^>]+application/ld\+json[^>]*>)(.*?)(</script>)', html)
    if not _m:
        return html
    try:
        _obj = json.loads(_m.group(2))
    except Exception:  # noqa: BLE001
        return html
    _nodes = _obj.get("@graph") if isinstance(_obj, dict) and isinstance(_obj.get("@graph"), list) else [_obj]
    _done = False
    for _n in _nodes:
        if isinstance(_n, dict) and str(_n.get("@type")) in ("NewsArticle", "Article"):
            if not _n.get("articleSection"):
                _n["articleSection"] = section
            _done = True
            break
    if not _done:
        return html
    return html[:_m.start(2)] + json.dumps(_obj, ensure_ascii=False) + html[_m.end(2):]


def _seo_pass(trends_dir, base_url):
    """2027-01-01 19:00 (main): `build_seo` بيتشغّل جوه خطوة `seo` في gen.py، و`trends-pages`
    بيكتب صفحاته بعده — فالعشر صفحات `trends/trend-*` كانت بتخدم بـ NewsArticle وحده، من غير
    NewsMediaOrganization ولا WebSite ولا publisher ولا mainEntityOfPage، وهي index,follow.
    الشكل اللي بيتكتب هنا هو نفسه اللي بتاخده الصفحات العادية، لأنه نفس السكربت.
    مش بوقف التشغيل لو فشل: الصفحات اتنشرت خلاص، والناقص بيتقال في اللوج."""
    _seo = os.path.join(ROOT, "ala-ras-build", "tools", "build_seo.py")
    if not os.path.isfile(_seo):
        print("trends-pages: build_seo مش موجود — الـ@graph الكامل ما اتكتبش")
        return False
    _site = os.path.dirname(str(trends_dir).rstrip(os.sep))
    _cmd = [sys.executable, _seo, "--site", _site,
            "--base-url", str(base_url).rstrip("/") + "/", "--compose"]
    try:
        _r = subprocess.run(_cmd, capture_output=True, text=True, timeout=900)
    except Exception as _e:  # noqa: BLE001
        print("trends-pages: build_seo ما اشتغلش (%s)" % type(_e).__name__)
        return False
    if _r.returncode != 0:
        print("trends-pages: build_seo رجع %d — %s"
              % (_r.returncode, (getattr(_r, "stderr", "") or "")[-300:]))
        return False
    print("trends-pages: build_seo على المخرج — @graph كامل (%s)" % _site)
    return True


def main():
    try:
        feed = json.load(open(FEED, encoding="utf-8"))
    except Exception as e:
        print("trends-pages: no feed (%s) - nothing to do" % e)
        return 0
    # ٢/١ (main 17:55): ملف قديم = فشل، مش نجاح. الخطوة في trends.yml كانت
    # continue-on-error:true، فالسكربت كان بيفشل كل ساعة والوركفلو success وgate.json
    # ما بيتحدّثش لساعات. السطر ده بيخلّي العمر القديم يبان قبل أي شغل.
    _age0 = gate_age_minutes()
    if _age0 is None or _age0 > GATE_MAX_AGE_MIN:
        print("::warning::trends-pages: gate.json عمره %s دقيقة (الحد %d) — التشغيل السابق "
              "ما كتبش الملف. السكربت هيعيد الكتابة الآن ويرجع بفشل لو ما قدرش."
              % ("مش موجود" if _age0 is None else "%d" % _age0, GATE_MAX_AGE_MIN))
    _prop = use_property(_asked_property() or DEFAULT_PROPERTY)
    print("trends-pages: الخاصية %s -> %s" % (_prop, SITE))
    briefs = {}
    try:
        b = json.load(open(os.path.join(ROOT, "data", "trends", "briefs.json"), encoding="utf-8"))
        briefs = {str(x.get("topic_id")): x for x in (b.get("briefs") or b.get("items") or [])}
    except Exception:
        pass
    # 2026-12-29 00:31: cards written before their article existed carry no link to it; the rows
    # have left the feed, so the loop below never reaches them.
    relink()
    # 2026-12-31 (main): the day's list on the pages already on disk gets the same existence rule.
    sweep_more_links()
    # 2026-12-27 (main 17:42): nothing is deleted from the server. A page that is a retail listing,
    # or a card with no summary and no source, keeps returning 200 and leaves the index instead. A
    # 404 is a broken link somebody has to find later; a 200 with noindex is a correction.
    # The sweep walks the output directory because the loop below only sees rows still in the feed,
    # and the cards that need this are the older ones.
    _marked = 0
    if os.path.isdir(OUTDIR):
        for _name in sorted(os.listdir(OUTDIR)):
            _p = os.path.join(OUTDIR, _name, "index.html")
            if not os.path.isfile(_p):
                continue
            try:
                _h = open(_p, encoding="utf-8").read()
            except Exception:
                continue
            _t = re.search(r"<h1[^>]*>(.*?)</h1>", _h, re.S)
            _title = re.sub(r"<[^>]+>", "", _t.group(1)).strip() if _t else ""
            _deal = is_deal(_title)
            _thin = "<blockquote" not in _h
            if not (_deal or _thin):
                continue
            if 'content="noindex,follow' in _h:
                continue
            # main 28 Dec 10:42: noindex is written when a page is BORN thin, not when an old page
            # is re-read. This sweep used to rewrite existing pages to noindex on every run, and a
            # run without briefs took 86 good pages out of the index in half an hour. Nothing is
            # deleted and nothing is re-labelled here now - the count is printed and left alone.
            _marked += 1
            print("trends-pages: على الديسك ورقيقة (مش هتتلمس) %s (%s)"
                  % (_name, "listing" if _deal else "no summary"))
    if _marked:
        print("trends-pages: %d صفحة رقيقة على الديسك — من غير تعديل" % _marked)
    rows, made, skipped, queued = [], 0, 0, 0
    made_from_feed = 0
    made_from_written = 0
    skipped_thin = 0
    noquote = 0
    unclean = 0
    written = 0
    _gate = {"eligible": 0, "refused_clean_words": 0, "refused_facts": 0, "refused_fetch": 0,
             "refused_total": 0}
    # 2027-01-01 (main 10:42): كل صف بيوجه لخاصية مش في PROPERTY_SITES بيتعدّ هنا. قبل كده
    # كان بيتخطى بصمت، والنتيجة 12 صف رايحين لمواقع 404 ومحدش شايف الرقم.
    # 2027-01-01 (main 10:44): وفصلناهم. معظمهم رايح لبلوجات Blogger حية (مش مواقع GitHub)،
    # و`mostaqbal-alalam` محبوس بقرار main لحد 6 يناير. رقم واحد بيخلط الاتنين بيخوّف من غير
    # ما يشرح. فـ`route_blog` للبلوجات المعروفة، و`route_404` للوجهات اللي محدش يعرفها.
    # 2027-01-01 (main 11:04): simple-explainers مسار GitHub مقفول، والوجهة الحية اللي
    # اتقفل عليها هي sharh-bebasata (sitemap_finalize.py). الاسم القديم بيتطبع، فالعدّاد
    # كان بيقراه وجهة مجهولة وهو وجهة معروفة باسم تاني.
    _ROUTE_ALIAS = {"simple-explainers": "sharh-bebasata"}
    _norm_route = lambda _v: _ROUTE_ALIAS.get((_v or "").strip(), (_v or "").strip())
    _route = lambda _i: _norm_route(_i.get("route_to"))
    # ٢/١ ١٥:٣٠ (main): العدّاد كان بيعدّ الصف مرتين — مرة «خاصية تانية» ومرة «مسار ميّت» —
    # والاسم كان بيكدب كمان: الوجهات مش ميّتة، هي مش مسجّلة. اتصلح الاتنين:
    # · `unregistered_property` بدل `route_404` (والاسم القديم فاضل كمرادف دورة واحدة).
    # · `other_property` بقى يستثني غير المسجّل والبلوجات، فالمجموع بقى تفكيك مش تكرار.
    # · كل عدّاد بقى جنبه قايمة أسماء: عدّاد برقم بيوصف إن فيه مشكلة، وبالاسم بيوصف المشكلة.
    _gate["route_blog"] = sum(
        1 for _i in (feed.get("items") or [])
        if _route(_i) in BLOG_PROPERTIES)
    _gate["route_blog_rows"] = [{"route": _route(_i), "slug": _i.get("slug")}
                                for _i in (feed.get("items") or [])
                                if _route(_i) in BLOG_PROPERTIES]
    _gate["unregistered_property"] = sum(
        1 for _i in (feed.get("items") or [])
        if _route(_i) and _route(_i) not in PROPERTY_SITES
        and _route(_i) not in BLOG_PROPERTIES)
    _gate["unregistered_property_rows"] = [{"route": _route(_i), "slug": _i.get("slug")}
                                           for _i in (feed.get("items") or [])
                                           if _route(_i) and _route(_i) not in PROPERTY_SITES
                                           and _route(_i) not in BLOG_PROPERTIES]
    # مرادف دورة واحدة: أي قارئ لسه بيقرا `route_404` بيلاقي نفس الرقم، والاسم الجديد هو الصح.
    _gate["route_404"] = _gate["unregistered_property"]
    thin_born = 0
    _noroute = 0
    _src_index = _source_index(OUTDIR)
    _not_publishable = 0
    _duplicate_row = 0
    _today_iso = datetime.date.today().isoformat()
    # 2027-01-01 10:57 (main): التشغيل لخاصية واحدة بيرمي باقي الصفوف عند فلتر الخاصية بصمت —
    # ٢٢ من ٢٤ في تشغيل akhbar. عدّاد واحد بيخلّي كل صف في التشغيل له تفسير.
    _other_property = 0
    already = 0
    fb = 0
    for it in feed.get("items") or []:
        # 2026-12-30 18:40 (A-132): الصف بيتكتب على خاصيته، والصف اللي مالهوش route_to
        # مبيتعملوش صفحة أصلًا (قاعدة main 18:21). قبل كده كل صف كان بيروح مجلد ala-ras.
        _row_prop = _norm_route(it.get("route_to"))
        if not _row_prop:
            _noroute += 1
            continue
        if _row_prop != _prop:
            # غير المسجّل والبلوجات ليهم عدّاداتهم — بيعدّوا هنا بس لو وجهتهم خاصية مسجّلة.
            if _row_prop in PROPERTY_SITES:
                _other_property += 1
                _gate.setdefault("other_property_rows", []).append(
                    {"route": _row_prop, "slug": it.get("slug")})
            continue
        fr = it.get("freshness")
        if it.get("why_not") != "ready" or fr not in ("new", "followup"):
            continue
        # 2027-01-02 08:10 (main): الفلاج اللي بيتحسب ومحدش بيقراه = تعليق. الصف اللي الفيد
        # بيقول عليه مش قابل للنشر مبيتعملوش صفحة، والحجز بينتهي بتاريخه.
        _blk = _publish_blocked(it, _today_iso)
        if _blk:
            _not_publishable += 1
            continue
        # 2027-01-02 09:45 (main): the same story on two outlets is one page, not two. The feed marks
        # the follower rows `duplicate_of`; the lead row carries both outlets, so the corroboration
        # lands where the page is written.
        if it.get("duplicate_of"):
            _duplicate_row += 1
            continue
        if not (it.get("title_ar") or "").strip():
            continue
        age = it.get("age_hours_true")
        if age is None:
            age = it.get("story_age_hours")
        if isinstance(age, (int, float)) and age > (MAX_AGE_HOURS if fr == "new" else FOLLOWUP_MAX_HOURS):
            continue
        # 2026-12-30 14:26 (main): a one-outlet row is published, not queued, and never noindexed -
        # a page search engines cannot see does not exist, and indexing is the fight this site is
        # already losing (44 of 3686 indexed). The row carries its single-source label on the page
        # itself; when a second outlet arrives the same page is rewritten with the corroboration
        # badge rather than a second page being born. The 200-word floor below still refuses thin rows.
        if (it.get("outlet_count") or 0) < 2:
            queued += 1
        if len(rows) >= LIMIT:
            break
        # 2026-12-31 (main 11:08): the feed says this story already has a page under another slug.
        # Writing the feed slug as well would publish the same source twice.
        if it.get("page_exists"):
            already += 1
            continue
        slug = slugify(it)
        d = os.path.join(OUTDIR, slug)
        rows.append({"slug": slug, "title": it.get("title_ar"), "when": when(it.get("published_at"))})
        _existing = os.path.join(d, "index.html")
        if os.path.exists(_existing):
            skipped += 1
            # 2026-12-27 (main 15:08): a template change never reached the pages already on disk,
            # because an existing page was left alone. Render what this generator would write now
            # and rewrite only when it differs, so the template converges and then stops.
            try:
                _want = page_html(it, briefs.get(str(it.get("topic_id"))), rows)
                with open(_existing, encoding="utf-8") as _f:
                    _have = _f.read()
                if _want != _have:
                    _why = _thinner(_have, _want)
                    if _why:
                        skipped_thin += 1
                        print("trends-pages: تخطّي %s — %s" % (slug, _why))
                    else:
                        with open(_existing, "w", encoding="utf-8") as _f:
                            _f.write(_want)
                        print("trends-pages: rewrote %s to the current template" % slug)
            except Exception as _e:
                print("trends-pages: rewrite failed for %s (%s)" % (slug, _e))
            # A page can exist without a card: gen.py writes pages for the same rows from the same
            # feed, and the first writer wins. On 27 Dec three of seventy-six folders had no card for
            # exactly that reason, so a page that is already there but has no picture gets one.
            if draw_card and not os.path.exists(os.path.join(d, "card.png")):
                try:
                    draw_card(it, os.path.join(d, "card.png"))
                    print("trends-pages: card added to an existing page %s" % slug)
                except Exception as e:
                    print("trends-pages: card failed for %s (%s)" % (slug, e))
            continue
        # main 28 Dec 10:46: a page with no quote and no brief has no body, and a page with no body
        # is a headline with a URL. It does not get published at all - the rule is applied when the
        # page would be born, so the section never fills with cards that have to be un-indexed later.
        _brief = briefs.get(str(it.get("topic_id")))
        # 2026-12-30 18:38 (A-132): الجسر لازم يعدّي البوابة دي كمان. صف عنده مقال مكتوب بإيد
        # مالوش اقتباس في الفيد، وكان بيترفض «من غير اقتباس» قبل ما الكاتب يتسأل أصلًا.
        if not ((_brief or {}).get("paragraphs") or (it.get("quote") or "").strip()
                or (it.get("source_url") or "").strip() in _written_articles()):
            noquote += 1
            print("trends-pages: من غير اقتباس — مش هتتنشر %s" % slug)
            continue
        _clean = clean_facts(it)
        if not _clean["ok"]:
            unclean += 1
            _gate["refused_total"] += 1
            _code = _clean.get("code") or "fetch"
            if _code == "clean_words":
                _gate["refused_clean_words"] += 1
            elif _code == "facts":
                _gate["refused_facts"] += 1
            else:
                _gate["refused_fetch"] += 1
            print("trends-pages: مصدر غير نضيف — مش هتتنشر %s (%s)" % (slug, _clean["why"]))
            continue
        _gate["eligible"] += 1
        _article = written_article_for(it, _clean["facts"])
        if _article:
            written += 1
        if not (_brief and _brief.get("paragraphs")) and not (_article and _article.get("paragraphs")):
            _fb = fallback_brief(it, _clean["facts"])
            if _fb:
                _brief = _fb
                fb += 1
        _want = page_html(it, _brief, rows, _article)
        _words = article_words(_want)
        if _words < MIN_ARTICLE_WORDS:
            thin_born += 1
            print("trends-pages: %d كلمة — مش هتتنشر صفحة على الموقع %s" % (_words, slug))
            continue
        # 2026-12-30 22:12 (main): نفس المصدر في صفحة تانية = الصفحة دي نسخة، مش خبر جديد.
        # الأصل هو أول صفحة (أبجديًا) بتستشهد بنفس المصدر؛ الجديدة بتاخد noindex,follow + canonical
        # عليها، وبتفضل 200. لو مفيش نسخة، مفيش أي تغيير في الصفحة.
        _want_srcs = _page_sources(_want)
        _dups = sorted({s for u in _want_srcs for s in _src_index.get(u, []) if s != slug})
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
            f.write(_want)
        if _dups:
            _owner = _dups[0]
            _demote_to(os.path.join(d, "index.html"), SITE + _owner + "/")
            print("trends-pages: %s نسخة من %s (نفس المصدر) — noindex + canonical" % (slug, _owner))
        for _u in _want_srcs:
            _src_index.setdefault(_u, []).append(slug)
        # A listing gets its page and leaves the index; it is not dropped, because a 404 is a broken
        # link and a 200 with noindex is a correction.
        if is_deal(it.get("title_ar")):
            _noindex_page(os.path.join(d, "index.html"))
            print("trends-pages: retail listing kept at 200, out of the index: %s" % slug)
        # the card the page points at: drawn here from the row's own facts, so the page and its
        # og:image are never two different stories
        if draw_card:
            try:
                draw_card(it, os.path.join(d, "card.png"))
            except Exception as e:
                print("trends-pages: card failed for %s (%s)" % (slug, e))
        made += 1
        made_from_feed += 1
    made_from_written = build_from_written(_prop)
    made += made_from_written
    # 2026-12-28 (main 10:46): the section index is generated from the pages on disk, not
    # from the rows of this run. A feed row goes stale in twenty minutes and the index
    # shrank with it - down to one link while 171 card pages existed - and the links a
    # repair job added were wiped on the next publish. write_sitemap already reads the
    # disk; this is the same rule for the index.
    # قواعد الكروت بتتطبّق بعد ما الصفحات اتكتبت وقبل الفهرس/الخريطة، عشان الـnoindex
    # واللي اتشال ما يدخلوش الـsitemap في نفس التشغيل.
    apply_card_rules()
    # 2026-12-31 17:07 (A-132): القاعدة بعد كل كتابة، قبل الفهرس والخريطة — عشان اللي بيتحسب
    # في الاتنين يكون اللي على الديسك فعلًا.
    _rb = enforce_robots()
    if _rb:
        print("trends-pages: robots اتظبط على %d صفحة (المقال index، وغيره noindex)" % _rb)
    disk_rows = []
    if os.path.isdir(OUTDIR):
        for _name in sorted(os.listdir(OUTDIR)):
            _p = os.path.join(OUTDIR, _name, "index.html")
            if not os.path.isfile(_p):
                continue
            try:
                _h = open(_p, encoding="utf-8").read(4000)
            except Exception:
                continue
            _t = re.search(r"<title>(.*?)</title>", _h, re.S)
            _ti = re.sub(r"\s*[|\u00b7]\s*.*$", "", _t.group(1)).strip() if _t else _name
            # 2026-12-31 16:00 (A-132): الكارت اللي له مقال بيشاور على المقال من الفهرس — الكارت
            # noindex والوصول هو شغله، والفهرسة على المقال.
            _href = _name
            if os.path.isfile(os.path.join(OUTDIR, "trend-" + _name, "index.html")):
                _href = "trend-" + _name
            disk_rows.append({"slug": _name, "href": _href, "title": _ti,
                              "when": _git_date(_name)})
    _sm1 = 0
    if disk_rows:
        os.makedirs(OUTDIR, exist_ok=True)
        # the articles live one level up, at ala-ras-kol-daqiqa/trend-<slug>/ - read them from the
        # queue and keep only the ones that actually have a page on disk
        # 2026-12-31 16:00 (A-132): المقالات بقت في مكانين. القديمة في ala-ras-kol-daqiqa/<slug>/
        # والجديدة في trends/trend-<slug>/، والمكتوبة بإيد في data/trends/written/ ومش في
        # articles.json أصلاً. الفهرس كان بيقرا articles.json ويفترض المسار القديم لكل صف — فالمقال
        # الجديد يا إما ما بيظهرش يا إما بيطلع برابط ميت. الـhref بيتقرر من مكان الصفحة الفعلي.
        _art_rows = []
        try:
            _recs = []
            try:
                _q = json.load(open(os.path.join(ROOT, "data", "trends", "articles.json"),
                                    encoding="utf-8"))
                _recs += list(_q.get("articles") or [])
            except Exception:
                pass
            for _w in (_written_articles() or {}).values():
                _sl = (_w.get("slug") or "").strip()
                if _sl:
                    _recs.append({"slug": "trend-" + _sl, "title": _w.get("title") or ""})
            _seen = set()
            for _a in _recs:
                _sl = (_a.get("slug") or "").strip()
                if not _sl or _sl in _seen:
                    continue
                if os.path.isfile(os.path.join(OUTDIR, _sl, "index.html")):
                    _href = _sl
                elif os.path.isfile(os.path.join(ROOT, "ala-ras-kol-daqiqa", _sl, "index.html")):
                    _href = "../" + _sl
                else:
                    continue
                _seen.add(_sl)
                _art_rows.append({"slug": _sl, "href": _href,
                                  "title": _a.get("title") or _sl, "when": ""})
        except Exception:
            _art_rows = []
        with open(os.path.join(OUTDIR, "index.html"), "w", encoding="utf-8") as f:
            f.write(index_html(disk_rows, _art_rows))
        # The pages are worth nothing if nothing points at them: the site's own sitemap is contested
        # (#871) and 34 of 3093 pages are indexed.
        _sm1 = write_sitemap(rows)
    # 2027-01-01 19:00 (main): الصفحات دي بتتكتب بعد خطوة seo، فلازم تعيد المرور عليها هنا.
    _seo_pass(OUTDIR, SITE.replace("/trends/", "/"))
    _rich = _thin_n = 0
    if os.path.isdir(OUTDIR):
        for _n in sorted(os.listdir(OUTDIR)):
            _f = os.path.join(OUTDIR, _n, "index.html")
            if not os.path.isfile(_f):
                continue
            try:
                if _is_noindex(open(_f, encoding="utf-8").read()):
                    _thin_n += 1
                else:
                    _rich += 1
            except Exception:
                pass
    print("trends-pages: على الديسك %d غنية · %d رقيقة · تخطّي النسخة الأرقّ في التشغيل ده: %d · "
          "من غير اقتباس ومتنشرتش: %d" % (_rich, _thin_n, skipped_thin, noquote))
    # 2027-01-01 10:09 (main): العدّادات اللي كانت في اللوج بس بتتكتب في الملف دلوقتي، قبل الكتابة
    # عشان `made` تبقى قيمة التشغيل مش صفر.
    _gate.update({"noquote": noquote, "noroute": _noroute, "other_property": _other_property,
                  "made_from_feed": made_from_feed, "made_from_written": made_from_written,
                  "written_source_dead": _WRITTEN_SKIPS["source_dead"],
                  "rows_with_written_article": written,
                  "not_publishable": _not_publishable, "duplicate_row": _duplicate_row,
                  "already": already,
                  "thin_born": thin_born, "skipped": skipped, "made": made, "written": written,
                  "queued": queued, "unclean": unclean, "feed_items": len(feed.get("items") or []),
                  "property": _prop})
    # ٢/١ (main 17:55): الكتابة في finally — غياب الكتابة كان بيمر في هدوء.
    try:
        write_gate(_gate)
    finally:
        _age1 = gate_age_minutes()
        if _age1 is None or _age1 > 5:
            print("::error::trends-pages: gate.json لسه عمره %s دقيقة بعد الكتابة — "
                  "الملف ما اتحدّثش" % ("مش موجود" if _age1 is None else "%d" % _age1))
            return 1
    # ٢/١ ١٣:٤١ (أمر main): النداء على fix_card_canonicals(dry=False) اتشال من هنا.
    # السبب: الملف ده بيشتغل كل ٣٠ دقيقة، وbuild_seo.py بيكتب نفس الـcanonical — كاتبان
    # بيتخانقوا على نفس السطر، والحالة اللي بتوصل لجوجل بتعتمد على مين جرى آخر.
    # القرار: build_seo.py هو صاحب الـcanonical. الدالة نفسها لسه موجودة للاستخدام اليدوي.
    # ٢/١ ٠٩:٣٠ (main): نداء تاني للخريطة في آخر المسار. النداء الأول بيمشي **قبل** `_seo_pass`
    # وقبل `fix_card_canonicals`، والاتنين بيغيّروا الصفحة بعد ما الخريطة اتكتبت: `_seo_pass` بيحط
    # robots، و`fix_card_canonicals` بيغيّر canonical — والخريطة بتستثني الـnoindex والصفحة اللي
    # canonical بتاعها على توأم. فصفحة اتصلّح وسمها بعد النداء الأول بتفضل برة الخريطة لحد الدورة
    # الجاية. اتقاس ٢/١: `aswan-water-collectors-jobs-jan-2027` (٨٠٤ كلمة · canonical على نفسه ·
    # index,follow) مش في ولا خريطة. الدالة idempotent وبتقرا الديسك، فالنداء التاني تكلفته صفر،
    # والسطر اللي بعده بيسجّل العدد قبل وبعد عشان الفرق يبقى رقم في اللوج مش استنتاج.
    _sm2 = write_sitemap(rows)
    print("trends-pages: خريطة القسم %d loc قبل الـseo والـcanonical · %d بعدهما" % (_sm1, _sm2))
    print("trends-pages: %s: %d eligible rows, %d pages written, %d already there, "
          "%d single-source queued, %d under %d words refused, %d unclean source refused, %d rows with a written article, %d no route, cards %s -> %s"
          % (_prop, len(rows), made, skipped, queued, thin_born, MIN_ARTICLE_WORDS, unclean, written,
             _noroute, "on" if draw_card else "OFF (no pillow)", os.path.relpath(OUTDIR, ROOT)))
    print("trends-pages: منشور بالفعل تحت slug تاني: %d · صفحات اتبنت من نص المصدر (مفيش برييف): %d"
          % (already, fb))
    if _not_publishable:
        print("trends-pages: الفيد بيقول مش قابل للنشر - %d صف اتخطى" % _not_publishable)
    # 2026-12-31 15:58 (A-132): مقال من غير صورة صار له عدّاد.
    print("trends-pages: مقالات بلا صورة: %d%s"
          % (len(MISSING_IMAGE), (" — " + ", ".join(sorted(MISSING_IMAGE)[:8])) if MISSING_IMAGE else ""))
    # 2026-12-31 (main): حارس الرجوع. أي كارت معاه مقال (canonical بيشاور على صفحة تانية)
    # وطلع index,follow = البناء يفشل ويقول عددهم. رقم في تقرير بيتقرا بعد ساعة مش حارس.
    _bad_cards = []
    _scanned = 0
    _diff = 0
    try:
        _names = sorted(os.listdir(OUTDIR))
    except OSError:
        _names = []
    for _name in _names:
        _p = os.path.join(OUTDIR, _name, "index.html")
        if not os.path.isfile(_p):
            continue
        try:
            _h = open(_p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        _cm = re.search(r'<link[^>]*\brel=["\']canonical["\'][^>]*>', _h, re.I)
        if not _cm:
            continue
        _hm = re.search(r'href=["\']([^"\']+)["\']', _cm.group(0))
        if not _hm:
            continue
        _canon_u = _hm.group(1).rstrip("/")
        # 2027-01-02 18:30 (main): SITE أصلاً بينتهي بـ`trends/` (سطر ٥٠)، فـ`SITE + "trends/" + name`
        # كان بيبني `.../trends/trends/<name>/` — مساويش أي canonical حقيقي، فالحارس كان بيعدّ
        # **كل** كارت عنده canonical وطلع index (٧٥). الحارس كان بيقيس الغلط مش الصفحة.
        _self_u = (SITE + _name + "/").rstrip("/")
        _scanned += 1
        if _canon_u and _canon_u != _self_u:
            _diff += 1
        if _canon_u and _canon_u != _self_u and 'content="index,follow' in _h:
            _bad_cards.append(_name)
    # 2027-01-02 18:40 (main): الحارس كان بيطبع **بس** لما يمسك. يعني صفر و«متشغّلش» كانوا
    # نفس الشكل في اللوج — وده اللي ضيّع اليوم كله. السطر ده بيطبع دايمًا: كام كارت اتقرا،
    # كام واحد canonical بتاعه مش على نفسه، وكام منهم طلع index,follow. **لوج بس، مفيش تغيير سلوك.**
    print("trends-pages: حارس canonical: %d كارت مقروء · %d canonical≠self · %d منهم index,follow"
          % (_scanned, _diff, len(_bad_cards)))
    if _bad_cards:
        print("::error::trends-pages: %d كارت معاه مقال وطلع index,follow — البناء مرفوض: %s"
              % (len(_bad_cards), ", ".join(_bad_cards[:10])))
        return 1
    return 0


if __name__ == "__main__":
    if "--fix-canon-dry" in sys.argv or "--fix-canon" in sys.argv:
        _dry = "--fix-canon-dry" in sys.argv
        _total, _changed = fix_card_canonicals(dry=_dry)
        print("cards on disk: %d · would change: %d%s" % (_total, len(_changed), " (dry run)" if _dry else ""))
        for _s, _was, _want in _changed[:20]:
            print("   %s -> %s" % (_s[:70], _want.split("/ala-ras-kol-daqiqa/")[-1]))
        sys.exit(0)
    if "--apply-card-rules" in sys.argv:
        # python3 trends-pages.py --apply-card-rules — لأي مسار بيكتب كارت أو خريطة
        print("trends-pages: %s" % (apply_card_rules_all(),))
        sys.exit(0)
    if "--list-properties" in sys.argv:
        # python3 trends-pages.py --list-properties <workflow|all>
        _wf = sys.argv[sys.argv.index("--list-properties") + 1] if len(sys.argv) > sys.argv.index("--list-properties") + 1 else "all"
        print(" ".join(properties_for(_wf)))
        sys.exit(0)
    if "--backfill-ld" in sys.argv:
        # ٢/١ (main): إعادة بناء articleSection + canonical للصفحات القائمة.
        #   python3 trends-pages.py --backfill-ld [--dry] [--limit N]
        _lim = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
        _dry = "--dry" in sys.argv
        _n = backfill_ld(dry=_dry, limit=_lim)
        if not _dry and _n:
            _seo_pass(OUTDIR, SITE.replace("/trends/", "/"))
        sys.exit(0)
    if "--backfill" in sys.argv:
        sys.exit(backfill())
    if "--related-pass" in sys.argv:
        # python3 trends-pages.py --related-pass [--limit N] [--dry]
        _lim = None
        if "--limit" in sys.argv:
            _lim = int(sys.argv[sys.argv.index("--limit") + 1])
        sys.exit(0 if patch_related_pass(limit=_lim, dry="--dry" in sys.argv) >= 0 else 1)
    sys.exit(main())
