#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
على رأس كل دقيقة — gate + builder.

Reads the trend engine's published feed, gates every candidate, and renders
the board and the article pages. Stdlib only: this runs in GitHub Actions.

  python3 gen.py sources --feed ../data/trends/latest.json   # discovery -> data/queue.json
  python3 gen.py build   --feed ../data/trends/latest.json   # editorial/ -> html
  python3 gen.py all     --feed ../data/trends/latest.json

The gate is the property's whole reason to exist. A page publishes only when
every check below passes, per language:

  1. Arabic title, and it is a real Arabic headline (not a machine translation)
     unless an editor supplied one.
  2. Two independent sources publishing in that language, with links
     (distinct eTLD+1 domains).
  3. Not already covered: the engine's dedupe ledger is not TAKEN, and the slug
     is not in our own published ledger.
  4. Our own angle: an analysis paragraph written for that language, not a
     translation of the Arabic one.
  5. A short attributed quote with a link to the publisher, when a source carries one. A
     piece whose sources carry no direct statement says so in one line instead.
  6. Media is licensed: Commons (licence + attribution) or the publisher's own
     image with credit and a link.
"""

import argparse
import datetime as dt
import email.utils
import hashlib
import html
import json
import os
import math
import posixpath
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import concurrent.futures
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.join(HERE, "tools") not in sys.path:
    sys.path.insert(0, os.path.join(HERE, "tools"))
import site_config as _sitecfg  # per-site config, main 31/12 20:28
_CFG = _sitecfg.load()
SITE = _CFG["site"]
BASE = _CFG["base"]
BRAND = _CFG["brand"]

LANGS = [
    ("ar", "العربية", "rtl"),
    ("en", "English", "ltr"),
    ("tr", "Türkçe", "ltr"),
    ("de", "Deutsch", "ltr"),
    ("es", "Español", "ltr"),
    ("fr", "Français", "ltr"),
]
LANG_NAMES = {c: n for c, n, _ in LANGS}
LANG_DIR = {c: d for c, _, d in LANGS}

# Bing News locale per language: (setlang, cc)
BING_LOCALE = {
    "ar": ("ar", "eg"),
    "en": ("en", "us"),
    "tr": ("tr", "tr"),
    "de": ("de", "de"),
    "es": ("es", "es"),
    "fr": ("fr", "fr"),
}

FIELDS = {
    "ai": ("🤖", "ذكاء اصطناعي"),
    "money": ("💰", "مال وأعمال"),
    "science": ("🧪", "علوم"),
    "space": ("🔭", "فضاء"),
    "history": ("📜", "تاريخ"),
    "health": ("🩺", "صحة"),
    "education": ("🎓", "تعليم"),
    "entertainment": ("🎬", "ترفيه"),
    "mystery": ("🧩", "غموض"),
    "home": ("🏠", "بيت"),
    "cars": ("🚗", "سيارات"),
    "engineering": ("🏗️", "هندسة"),
    "kids": ("🧸", "أطفال"),
    "politics": ("🌍", "عالم"),
    "roundup": ("🗂️", "راوند أب"),
    "tech": ("💻", "تقنية"),
    "sport": ("⚽", "رياضة"),
    "culture": ("🎭", "ثقافة"),
}

STOP_AR = set("""في من على إلى عن أن إن ما لا مع هذا هذه ذلك التي الذي كان كانت قد كل بعد قبل بين أو ثم حتى هو هي هم لكن عند لدي حول ضمن خلال ضد نحو دون سوف لم لن كما أي به بها له لها منه منها عليه عليها ولا وما وهو وهي إنه أنها أيضا كذلك جدا يوم اليوم عام سنة شهر الان الآن منذ نحو بخصوص إزاي كيف لماذا هل شيء شيء الذي""".split())
STOP_EN = set("""the a an and or of to in on for with at by from as is are was were be been being that this these those it its his her their our your my not no but if then than so about after before over under more most new says said will would can could may might have has had do does did who whom which what when where why how""".split())


# ---------------------------------------------------------------- utilities

def norm_words(text, lang="ar"):
    text = text or ""
    text = re.sub(r"[^\w\u0600-\u06FF\s]", " ", text)
    stop = STOP_AR if lang == "ar" else STOP_EN
    out = []
    for w in text.split():
        w = w.strip("_")
        if len(w) < 3:
            continue
        if w.lower() in stop or w in stop:
            continue
        out.append(w.lower())
    return out


AGGREGATORS = {"msn.com", "yahoo.com", "news.google.com", "google.com", "bing.com", "flipboard.com",
               "newsbreak.com", "smartnews.com", "apple.com", "facebook.com", "x.com", "twitter.com"}

SECOND_LEVEL = {"com", "org", "net", "co", "gov", "edu", "ac", "or", "ne", "go", "gob", "info", "biz"}

def eTLD1(url):
    try:
        host = (urllib.parse.urlparse(url).hostname or "").lower()
    except Exception:
        return ""
    for p in ("www.", "m.", "amp.", "news."):
        if host.startswith(p):
            host = host[len(p):]
            break
    parts = [p for p in host.split(".") if p]
    if len(parts) >= 3 and parts[-2] in SECOND_LEVEL and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    if len(parts) >= 2:
        return ".".join(parts[-2:])
    return host


def slugify(text, maxlen=64):
    """A slug that stops at a word boundary.

    27 Dec: the old version did text[:maxlen], which cut in the middle of a word. Arabic words are
    longer than English ones, so a 64-character cut landed inside a word on most trends headlines:
    the published slug ended in fragments like "…البالغ-500-م" or "…التلفزيون-ا". Those pages were
    written under one name and announced in the sitemap under another, which is how five 404s ended
    up in a map of 3737 links.
    maxlen counts characters, not bytes - slicing bytes splits an Arabic letter in half.
    """
    text = (text or "").strip()
    text = re.sub(r"[\"'«»“”\(\)\[\]،,\.\!\?؟:;|/\\]", " ", text)
    words = [w for w in re.sub(r"\s+", " ", text).split(" ") if w]
    out = ""
    for w in words:
        cand = w if not out else out + "-" + w
        if len(cand) > maxlen:
            break
        out = cand
    if not out and words:
        out = words[0][:maxlen]   # one word longer than maxlen: no boundary to cut at
    return out.strip("-")


def title_hash(text):
    n = " ".join(norm_words(text, "ar")) or (text or "")
    return hashlib.sha1(n.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- event identity
# A headline is not an identity. The same event comes back with different wording,
# so duplicates and source coherence are judged on the who/where/what tokens.

_AR_DIAC = re.compile(r"[\u0617-\u061A\u064B-\u0652\u0670\u0640]")

def norm_token(w):
    w = _AR_DIAC.sub("", w or "")
    w = re.sub(r"[^\w\u0600-\u06FF]", "", w)
    w = w.translate({0x060C: None, 0x061B: None, 0x061F: None, 0x066A: None, 0x066B: None,
                     0x066C: None, 0x066D: None, 0x06D4: None, 0x200C: None, 0x200D: None})
    w = (w.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
          .replace("ى", "ي").replace("ئ", "ي").replace("ؤ", "و"))
    if w.startswith("و") and len(w) > 5:
        w = w[1:]
    if w.startswith("ال") and len(w) > 4:
        w = w[2:]
    if w.endswith("ه") and len(w) > 3:
        w = w[:-1] + "ة"
    return w.lower()

ENTITY_STOP = {norm_token(w) for w in (STOP_AR | set("""
الذكاء الاصطناعي ذكاء اصطناعي خبر أخبار تقرير دراسة جديد جديدة عام سنة اول أول
حسب وفق وفقا نقلا نقل قول قال يقول بينما حيث كذلك ايضا أيضا فقط عدد نحو
""".split()))}

def entity_sig(text):
    """Who / where / what tokens of a headline. Wording-independent."""
    out = set()
    for raw in re.findall(r"[A-Za-z][A-Za-z0-9\-\.]*|[\u0600-\u06FF]+", text or ""):
        t = norm_token(raw)
        if len(t) < 3 or t.isdigit():
            continue
        if t in ENTITY_STOP:
            continue
        out.add(t)
    return out

def df_map(texts):
    """token -> number of texts that carry it (rarity = specificity)."""
    df = {}
    for t in texts:
        for w in entity_sig(t):
            df[w] = df.get(w, 0) + 1
    return df

def _distinct_limit(n):
    return max(3, int(round(0.15 * max(n, 1))))

def same_event(a, b, df=None, n=0):
    """Two signatures are one event: three shared entities, most of the smaller
    set, and at least one of them specific enough to carry an identity."""
    if not a or not b:
        return False
    sh = a & b
    if len(sh) < 3:
        return False
    if len(sh) / min(len(a), len(b)) < 0.45:
        return False
    if df is None:
        return True
    lim = _distinct_limit(n)
    return any(df.get(t, 0) <= lim for t in sh)

def _linked(a, b):
    """Two headlines describe the same event when they share at least two
    entities and most of their vocabulary (Jaccard >= 0.30). Short headlines in
    different outlets rarely clear this unless they are about the same thing."""
    sh = a & b
    if len(sh) < 2:
        return False
    return len(sh) / len(a | b) >= 0.30

def cluster_sources(title, sources, df=None, n=0):
    """Group sources by the event their headline describes and return
    (the largest coherent group, number of groups). A pile of six sources that
    splits into three events is not six sources: the rest are dropped."""
    srcs = list(sources or [])
    if len(srcs) < 2:
        return srcs, len(srcs)
    groups = []
    for s in srcs:
        sig = entity_sig(s.get("title") or "")
        for g in groups:
            if _linked(sig, g["sig"]):
                g["items"].append(s)
                g["sig"] |= sig
                break
        else:
            groups.append({"sig": set(sig), "items": [s]})
    def doms(items):
        return len({x.get("domain") or eTLD1(x.get("url")) for x in items})
    best = max(groups, key=lambda g: (doms(g["items"]), len(g["items"])))
    if doms(best["items"]) >= 2:
        return best["items"], len(groups)
    # nothing clustered: fall back to the closest pair of sources, so a story
    # reported in different words still keeps two independent outlets
    pair, pair_sh = None, 0
    sigs = [(s, entity_sig(s.get("title") or "")) for s in srcs]
    for i in range(len(sigs)):
        for j in range(i + 1, len(sigs)):
            if doms([sigs[i][0], sigs[j][0]]) < 2:
                continue
            sh = len(sigs[i][1] & sigs[j][1])
            if sh > pair_sh:
                pair, pair_sh = [sigs[i][0], sigs[j][0]], sh
    if pair and pair_sh >= 2:
        return pair, len(groups)
    return [], len(groups)

def _pub_ts(s):
    """Publication time of a source, or None when it carries no usable date.

    Accepts RFC-2822 (what we write) and ISO-8601 (what scrapers hand us).
    A source marked undated:true is an explicit "no date", never a silent one.
    """
    if s.get("undated"):
        return None
    p = (s.get("published") or "").strip()
    if not p:
        return None
    try:
        return email.utils.parsedate_to_datetime(p).timestamp()
    except Exception:
        pass
    try:
        return dt.datetime.fromisoformat(p.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


EVENT_MAX_DAYS = 3      # one event's coverage lands within a few days
EVENT_JACCARD = 0.10    # shared vocabulary floor for two outlets' headlines
EVENT_DF_LIMIT = 4      # a shared token this rare is specific, not topic filler


_UNDATED_NOTES = []


def _undated_pair_note(a, b, rejected=False):
    """Record that a pair was judged without a date window, so the build log
    can say why instead of looking like a clean pass."""
    _UNDATED_NOTES.append({
        "a": (a.get("outlet") or a.get("url") or "")[:120],
        "b": (b.get("outlet") or b.get("url") or "")[:120],
        "reason": ("both sources undated: pair rejected"
                   if rejected else "undated source: EVENT_MAX_DAYS window unverified"),
        "rejected": bool(rejected),
    })
    if len(_UNDATED_NOTES) > 500:
        del _UNDATED_NOTES[:-500]


def same_event_pair(a, b):
    """Two outlets, one event. Needs a shared token rare enough to be specific
    (a name, a place, a number) AND a headline that overlaps beyond topic words,
    AND coverage inside a few days. Articles months apart on the same topic share
    the topic words and nothing else - that is the case this rejects."""
    ta, tb = _pub_ts(a), _pub_ts(b)
    if ta is not None and tb is not None and abs(ta - tb) > EVENT_MAX_DAYS * 86400:
        return False
    if ta is None and tb is None:
        # Neither side carries a date: no temporal evidence at all, so this
        # cannot be asserted as one event.
        _undated_pair_note(a, b, rejected=True)
        return False
    if ta is None or tb is None:
        # One side undated: the EVENT_MAX_DAYS window cannot be verified.
        # The title test still decides, but the pass is never silent - the
        # reason is recorded for the build log.
        _undated_pair_note(a, b)
    # ٢٩/١٢ ٢٢:٠٨ (main): إصدار إحصائي واحد بيتغطّى بعناوين مختلفة على أسبوع. القاعدة التالتة:
    # نفس الإصدار مسمّى بالاسم في المصدرين + رقم أساسي متطابق = نفس الحدث، مهما اختلف العنوان.
    # بتحل مشكلة CAPMAS من غير ما تفتح الباب: الرقم لوحده مش كفاية (إصدار مختلف = False)،
    # واسم الإصدار لوحده مش كفاية (رقمين مختلفين = False).
    _ra = (a.get("release") or "").strip()
    _rb = (b.get("release") or "").strip()
    # إصدارين مسمّيين بالاسم ومختلفين = حدثين، حتى لو العنوانين متشابهين (نفس الرقم في إصدار تاني).
    if _ra and _rb and _ra != _rb:
        return False
    if _ra and _ra == _rb:
        # الرقم لازم يتطابق بالحرف: 40.2% و40% رقمين مختلفين، ومطابقة «40» جوه «40.2»
        # كانت بتخلي إصدار واحد برقمين مختلفين يعدّي — وده بالظبط اللي الاختبار التالت بيمنعه.
        def _nums(x):
            return set(re.findall(r"\d+(?:[.,]\d+)?", (x.get("title") or "") + " "
                                  + (x.get("headline_number") or "")))
        if _nums(a) & _nums(b):
            return True
    sa, sb = entity_sig(a.get("title") or ""), entity_sig(b.get("title") or "")
    sh = sa & sb
    if not sh:
        return False
    jac = len(sh) / max(1, len(sa | sb))
    # ٢٩/١٢ ٢٠:١١ (main): «Jaccard ١.٠ والبوابة بترجّع False — ده مش بوابة ضيقة، ده البوابة
    # بتتجاهل أقوى إشارة عندها». التطابق شبه التام (≥ ٠٫٨) = نفس الحدث، وما بيسألش عن اسم نادر:
    # شرط الاسم النادر اتحط للعناوين اللي مش متطابقة عشان يفرّق بين حدثين شبه بعض.
    # الترتيب: القاعدة الأقوى تتحكم الأول، والأضعف تشتغل في المساحة اللي بعدها.
    if jac >= 0.8:
        return True
    if jac < 0.3:
        return False
    if not any(_DF.get(t, 0) <= EVENT_DF_LIMIT for t in sh):
        return False
    return jac >= EVENT_JACCARD or len(sh) >= 3


_DF = {}


def set_df(corpus_titles):
    """Document frequency of headline tokens across everything we have seen."""
    global _DF
    _DF = {}
    for t in corpus_titles or []:
        for w in entity_sig(t or ""):
            _DF[w] = _DF.get(w, 0) + 1


def _ts_any(v):
    """Timestamp from either an RFC822 feed date or an ISO editorial date."""
    v = (v or "").strip()
    if not v:
        return None
    try:
        return email.utils.parsedate_to_datetime(v).timestamp()
    except Exception:
        pass
    try:
        return dt.datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


EVENT_WORDS = set("""
وفاة رحيل جنازة دفن تشييع حريق انفجار زلزال هجوم اشتباك مقتل مصرع اصابة
اصابات اطلاق ايقاف الغاء تعليق استقالة تعيين انتخاب قرار حكم توقيع اتفاق
اتفاقية صفقة استحواذ اندماج ارتفاع انخفاض تراجع هبوط قفزة تدشين
افتتاح اغلاق تحقيق اعتقال محاكمة تسريب اختراق ثغرة تحديث اصدار
تحذير ازمة احتجاج اضراب فيضان جفاف موجة اعصار سيول كشف اكتشاف رصد
""".split())


def dup_pair(a, b, da=None, db=None, days=EVENT_MAX_DAYS):
    """Same story already published, said in different words - the strong case.
    Four shared tokens (a name, an action, an object) inside a few days is the
    same event. Two or three shared tokens are only a SIGNAL: the same person is
    not the same event, so those get flagged, never dropped."""
    sh = (a or set()) & (b or set())
    if len(sh) < 3:
        return False
    rare = [t for t in sh if _DF.get(t, 0) <= EVENT_DF_LIMIT]
    if not rare:
        return False
    latin = any(re.match(r"^[A-Za-z][A-Za-z0-9\-\.]{2,}$", t) for t in rare)
    if len(sh) < 4 and not latin:
        return False
    # the same person is not the same event: the shared set must carry an event
    if not (sh & EVENT_WORDS):
        return False
    ta, tb = _ts_any(da), _ts_any(db)
    if ta is not None and tb is not None and abs(ta - tb) > days * 86400:
        return False
    return True


def dup_signal(a, b, da=None, db=None, days=EVENT_MAX_DAYS):
    """Weaker evidence of a repeat: shown next to the candidate, never enough to
    drop it on its own."""
    sh = (a or set()) & (b or set())
    if len(sh) < 2:
        return None
    if not any(_DF.get(t, 0) <= EVENT_DF_LIMIT for t in sh):
        return None
    ta, tb = _ts_any(da), _ts_any(db)
    if ta is not None and tb is not None and abs(ta - tb) > days * 86400:
        return None
    return sorted(sh)


def cluster_sources_v2(sources):
    """Largest group of sources that describe one event. A pile of six sources
    that splits into three events is not six sources."""
    srcs = list(sources or [])
    if len(srcs) < 2:
        return srcs, len(srcs)
    groups = []
    for s in srcs:
        for g in groups:
            if any(same_event_pair(s, o) for o in g):
                g.append(s)
                break
        else:
            groups.append([s])

    def doms(items):
        return len({x.get("domain") or eTLD1(x.get("url")) for x in items})

    best = max(groups, key=lambda g: (doms(g), len(g)))
    if doms(best) >= 2 and len(best) >= 2:
        return best, len(groups)
    return [], len(groups)


AR_SCRIPT_RE = re.compile(r"[\u0600-\u06FF]")

# 2026-12-28 (main، 08:08): التغطية الأجنبية بقت تأكيد إضافي، بشرط إنها هي نفسها
# تتشارك اسمًا نادرًا (مدينة/شخص) حاطّاه في عنوانها وفي مسار رابطها. القايمتين دول
# هما اللي بيمنعوا كلمة عامة إنها تعدّي كأنها اسم: أسماء بلاد وقارات، وأسماء شائعة
# في أخبار الحوادث بأكتر من لغة. سبب القاعدة: حادثة ليفركوزن ٢٨/١٢ — «vermissten»
# (مفقودين) موجودة في عنوانين وفي سلَغ واحد منهم، وهي مش دليل على أي حدث بعينه.
FOREIGN_GENERIC = set("""
germany deutschland allemagne germania niemcy niemiec german europe europa european
china chinese japan japanese israel israeli america american usa states france
frankreich francia frankrig britain britain england british london russia russian
ukraine ukrainian egypt egyptian saudi arabia qatar turkey turkish india pakistan
italy italia spain espana canada australia world news report update live
""".split())
FOREIGN_NEWS_NOUN = set("""
hauseinsturz einsturz eingestuerzt eingestürzt wohnhaus mehrfamilienhaus gebaeude
feuerwehr polizei rettung rettungskraefte rettungskräfte vermisst vermisste
vermissten vermisster verletzte verletzten tote toten opfer explosion brand
eumitürzt evakuierung evakuierungen liveblog liveticker nacht morgen stunden
traegt stuerzt zahl steigt sucht menschen personen wohnung wohnungen stadt stadtteil
building house collapse collapsed fire brigade police rescue missing people person
persons injured dead victims blast explosion street city district night morning
immeuble effondre effondrement pompiers police disparus recherche personnes
""".split())
FOREIGN_WINDOW_HOURS = 24


def is_arabic_source(s):
    """مصدر عنوانه عربي؟ العنوان هو اللي بينتشر، فده اللي بنقيسه."""
    return bool(AR_SCRIPT_RE.search((s.get("title") or "")))


def src_ts(s):
    """وقت نشر المصدر من أي شكل عندنا: RFC822 من الفيد أو ISO من السجل."""
    return _pub_ts(s) or _ts_any(s.get("published_at"))


def foreign_confirm_group(arabic, foreign):
    """المصادر الأجنبية اللي بتأكد نفس الحدث — أو [] لو مفيش تأكيد.

    الشرط: توكن واحد نادر يتشاركه مصدرين أجنبيين على الأقل من نطاقين مختلفين،
    وموجود في عنوان كل واحد منهم وفي مسار رابطه (الاسم اللي المحرر نفسه حطّه في
    اللينك، مش كلمة من المتن)، ومش اسم بلد ولا كلمة حادثة عامة، وكلهم في نافذة
    ٢٤ ساعة مع المصدر العربي. غياب أي شرط = مفيش تأكيد، والسجل يتمنع زي الأول.
    """
    if not arabic or len(foreign) < 2:
        return []
    for cand in foreign:
        sig = entity_sig(cand.get("title") or "")
        for tok in sorted(sig, key=len, reverse=True):
            if len(tok) < 5 or tok in FOREIGN_GENERIC or tok in FOREIGN_NEWS_NOUN:
                continue
            group = [cand] + [o for o in foreign
                              if o is not cand and tok in entity_sig(o.get("title") or "")]
            if len({eTLD1(x.get("url")) for x in group}) < 2:
                continue
            # الاسم لازم يكون في مسار رابط كل مصدر في المجموعة، مش في عنوانه بس
            slugs = [urllib.parse.unquote(x.get("url") or "").lower() for x in group]
            if not all(tok in slug for slug in slugs):
                continue
            ts = [t for t in (src_ts(x) for x in (list(arabic) + group)) if t is not None]
            if len(ts) >= 2 and (max(ts) - min(ts)) > FOREIGN_WINDOW_HOURS * 3600:
                continue
            return group
    return []


def same_event_v3_ok(title, sources, n_expected=None):
    """v3: عنوان المصدر مقابل عنوان المصدر بعد تطبيع عربي (ملف مستقل في tools/)."""
    try:
        from tools.same_event_v3 import same_event_ok_v3
    except ImportError:
        import same_event_v3 as _m
        same_event_ok_v3 = _m.same_event_ok_v3
    return same_event_ok_v3(title, sources, n_expected)


def same_event_ok(title, sources, n_expected=None):
    """Gate helper: the sources must describe ONE event, not just exist, at any
    source count. Two outlets writing about the same topic a month apart are two
    events and zero sources.

    2026-12-28 (main): التغطية مش لازم تكون بنفس اللغة. لو المصادر نفسها ما
    اتقاطعتش (مصدر عربي + مصادر أجنبية)، التأكيد بيجي من المجموعة الأجنبية
    المتقاطعة (foreign_confirm_group). وجود مصدر عربي شرط منفصل في بوابة السجل
    (`no_arabic_source`)، فسجل بمصادر أجنبية بس بيترفض هناك."""
    srcs = sources or []
    if len(srcs) < 2:
        return False
    ar = [s for s in srcs if is_arabic_source(s)]
    fo = [s for s in srcs if not is_arabic_source(s)]
    if ar and fo:
        # مجموعة مختلطة اللغات: العربي مش هيقاطع الأجنبي في التوكنات، فالمسار القديم
        # هيفشل دايمًا. لو الجانب العربي لوحده فيه نطاقين على نفس الحدث، ده كفاية؛
        # وإلا التأكيد لازم يجي من المجموعة الأجنبية المتقاطعة (اسم نادر، مش كلمة عامة).
        if len({eTLD1(x.get("url")) for x in ar}) >= 2:
            keep, _ = cluster_sources_v2(ar)
            if len({eTLD1(x.get("url")) for x in keep}) >= 2:
                return True
        return bool(foreign_confirm_group(ar, fo))
    keep, _ = cluster_sources_v2(srcs)
    return len({eTLD1(x.get("url")) for x in keep}) >= 2


def record_sources_ok(sources):
    """بوابة المصادر للسجل كله: مصدر عربي إلزامي + تأكيد على نفس الحدث.
    دي اللي بتتفش في selftest، عشان الحالتين يتقاسوا مع بعض مش كل واحدة لوحدها."""
    srcs = sources or []
    if not any(is_arabic_source(s) for s in srcs):
        return False
    return same_event_ok("", srcs)


# 2026-12-28 (main، 08:08): حالة الاختبار دي من الحادثة اللي كشفت البوابة: انهيار
# مبنى في ليفركوزن ٢٨ ديسمبر ٢٠٢٦. العناوين والروابط حقيقية زي ما نزلت. الهدف إن
# أي تعديل جاي في same_event يعدّي من هنا قبل ما يعدّي على الدنيا.
SAME_EVENT_CASES = [
    ("ليفركوزن: عربي + بر24 + rp-online (اسم المدينة في العنوان والرابط)", [
        {"title": "11 مفقودا بانهيار مبنى سكني في ألمانيا",
         "url": "https://aawsat.com/node/5357593", "published_at": "2026-12-28"},
        {"title": "Hauseinsturz in Leverkusen: Feuerwehr spricht von elf Vermissten",
         "url": "https://www.br.de/nachrichten/deutschland-welt/hauseinsturz-in-leverkusen-feuerwehr-spricht-von-elf-vermissten,Vf4WIUT",
         "published_at": "2026-12-28"},
        {"title": "Liveblog: Wohnhaus in Leverkusen eingestürzt – elf Vermisste",
         "url": "https://rp-online.de/nrw/staedte/leverkusen/liveblog-wohnhaus-in-leverkusen-eingestuerzt-elf-vermisste_aid-160658973",
         "published_at": "2026-12-28"},
    ], True),
    ("نفس الحادثة بدون اسم المدينة (WELT + WEB.DE): توكن مشترك عام زي vermissten", [
        {"title": "11 مفقودا بانهيار مبنى سكني في ألمانيا",
         "url": "https://aawsat.com/node/5357593", "published_at": "2026-12-28"},
        {"title": "Hauseinsturz: Feuerwehr geht von elf Vermissten aus",
         "url": "https://www.welt.de/newsticker/dpa_nt/infoline_nt/eilmeldungen/article6b31f299a11b8fcd3184b432/hauseinsturz-feuerwehr-geht-von-elf-vermissten-aus.html",
         "published_at": "2026-12-28"},
        {"title": "Wohnhaus stürzt mitten in der Nacht ein – Zahl der Vermissten steigt",
         "url": "https://web.de/magazine/panorama/unfaelle-ungluecke/wohnhaus-stuerzt-mitten-nacht-vermisste-43091166",
         "published_at": "2026-12-28"},
    ], False),
    ("مصادر أجنبية بس من غير أي مصدر عربي", [
        {"title": "Hauseinsturz in Leverkusen: Feuerwehr spricht von elf Vermissten",
         "url": "https://www.br.de/nachrichten/deutschland-welt/hauseinsturz-in-leverkusen-feuerwehr-spricht-von-elf-vermissten,Vf4WIUT",
         "published_at": "2026-12-28"},
        {"title": "Liveblog: Wohnhaus in Leverkusen eingestürzt – elf Vermisste",
         "url": "https://rp-online.de/nrw/staedte/leverkusen/liveblog-wohnhaus-in-leverkusen-eingestuerzt-elf-vermisste_aid-160658973",
         "published_at": "2026-12-28"},
    ], False),
    ("مصدر عربي واحد لوحده", [
        {"title": "11 مفقودا بانهيار مبنى سكني في ألمانيا",
         "url": "https://aawsat.com/node/5357593", "published_at": "2026-12-28"},
    ], False),
    ("مصدرين عربيين على نفس الحدث (المسار القديم لازم يفضل شغّال)", [
        {"title": "فنلندا تؤكد إسقاط صاروخ كروز روسي يحمل متفجرات",
         "url": "https://www.skynewsarabia.com/world/1914039-x", "published_at": "2026-12-28"},
        {"title": "فنلندا تؤكد أن جسما أسقطه سلاح الجو كان صاروخ كروز روسيا",
         "url": "https://mrqb.news/e/4YfdyLCy", "published_at": "2026-12-28"},
    ], True),
    ("مصدرين أجنبيين بيتشاركوا اسم البلد بس", [
        {"title": "11 مفقودا بانهيار مبنى سكني في ألمانيا",
         "url": "https://aawsat.com/node/5357593", "published_at": "2026-12-28"},
        {"title": "Deutschland: Feuerwehr sucht nach Vermissten",
         "url": "https://example-news.de/deutschland/feuerwehr-sucht-nach-vermissten",
         "published_at": "2026-12-28"},
        {"title": "Deutschland: Wohnhaus in der Nacht eingestürzt",
         "url": "https://example-zwei.de/deutschland/wohnhaus-in-der-nacht-eingestuerzt",
         "published_at": "2026-12-28"},
    ], False),
    ("نفس مصادر ليفركوزن بس بينها ٥ أيام (بره نافذة ٢٤ ساعة)", [
        {"title": "11 مفقودا بانهيار مبنى سكني في ألمانيا",
         "url": "https://aawsat.com/node/5357593", "published_at": "2026-12-28"},
        {"title": "Hauseinsturz in Leverkusen: Feuerwehr spricht von elf Vermissten",
         "url": "https://www.br.de/nachrichten/deutschland-welt/hauseinsturz-in-leverkusen-feuerwehr-spricht-von-elf-vermissten,Vf4WIUT",
         "published_at": "2026-12-23"},
        {"title": "Liveblog: Wohnhaus in Leverkusen eingestürzt – elf Vermisste",
         "url": "https://rp-online.de/nrw/staedte/leverkusen/liveblog-wohnhaus-in-leverkusen-eingestuerzt-elf-vermisste_aid-160658973",
         "published_at": "2026-12-28"},
    ], False),
]


SAME_EVENT_CASES += [
    # ٢٩/١٢ ٢٢:٠٨ — القاعدة التالتة (إصدار إحصائي + رقم أساسي)
    ("نفس الإصدار ونفس الرقم، عناوين مختلفة (CAPMAS 40.2%)", [
        {"title": "الغذاء يلتهم 40% من إنفاق الأسرة المصرية والصحة والتعليم تحت الضغط",
         "url": "https://www.vetogate.com/5796763", "published_at": "2026-12-22T15:06:17+02:00",
         "release": "بحث الدخل والإنفاق والاستهلاك 2023/2024"},
        {"title": "الفقر يرتفع والغذاء يلتهم 40% من دخل الأسر",
         "url": "https://www.almasryalyoum.com/news/details/4446489", "published_at": "2026-12-23T18:58:18+02:00",
         "release": "بحث الدخل والإنفاق والاستهلاك 2023/2024"},
    ], True),
    ("نفس الرقم من إصدارين مختلفين → مرفوض", [
        {"title": "الغذاء 40.2% من إنفاق الأسرة في 2023/2024",
         "url": "https://www.vetogate.com/5796763", "published_at": "2026-12-22T15:06:17+02:00",
         "release": "بحث الدخل والإنفاق والاستهلاك 2023/2024"},
        {"title": "موازنة 2024/2025: الغذاء يستحوذ على 40.2% من إنفاق الأسر",
         "url": "https://www.banker.news/170196", "published_at": "2026-12-23T22:00:00+02:00",
         "release": "موازنة الأسرة المصرية 2024/2025"},
    ], False),
    ("نفس الإصدار ورقمين مختلفين → مرفوض", [
        {"title": "الغذاء 40.2% من إنفاق الأسرة",
         "url": "https://www.vetogate.com/5796763", "published_at": "2026-12-22T15:06:17+02:00",
         "release": "بحث الدخل والإنفاق والاستهلاك 2023/2024"},
        {"title": "الفقر 36.6% والغذاء يلتهم 40% من دخل الأسر",
         "url": "https://www.almasryalyoum.com/news/details/4446489", "published_at": "2026-12-23T18:58:18+02:00",
         "release": "بحث الدخل والإنفاق والاستهلاك 2023/2024"},
    ], False),
    ("مصدر واحد بس بنفس الإصدار → مرفوض", [
        {"title": "الطعام والشراب 40.2% من إنفاق الأسرة",
         "url": "https://www.vetogate.com/5796763", "published_at": "2026-12-22T15:06:17+02:00",
         "release": "بحث الدخل والإنفاق والاستهلاك 2023/2024"},
    ], False),
]


def selftest_same_event(verbose=True):
    """بيشغّل حالات ليفركوزن وغيرها على البوابة. بيرجع عدد الحالات الفاشلة."""
    fails = 0
    for name, srcs, expected in SAME_EVENT_CASES:
        got = record_sources_ok(srcs)
        ok = (got == expected)
        if not ok:
            fails += 1
        if verbose:
            print("  %s %s → %s (المتوقع %s)" % ("✓" if ok else "✗", name, got, expected))
    return fails


AR_WD = ["الاثنين","الثلاثاء","الأربعاء","الخميس","الجمعة","السبت","الأحد"]
AR_MONTH = {1:"يناير",2:"فبراير",3:"مارس",4:"أبريل",5:"مايو",6:"يونيو",7:"يوليو",
            8:"أغسطس",9:"سبتمبر",10:"أكتوبر",11:"نوفمبر",12:"ديسمبر"}

def ar_day(day_iso):
    try:
        d = dt.date.fromisoformat(day_iso)
    except Exception:
        return day_iso
    return "%s %d %s %d" % (AR_WD[d.weekday()], d.day, AR_MONTH[d.month], d.year)

def ar_count(n, one, few, many):
    if n == 1:
        return one
    if 2 <= n <= 10:
        return "%d %s" % (n, few)
    return "%d %s" % (n, many)

UI = {
    "ar": {"numbers": "الأرقام", "angle": "زاوية «%s»", "context": "الخلفية", "sources": "المصادر",
           "langs_nav": "نفس الخبر بلغات تانية:", "sources_one": "مصدر واحد", "sources_few": "مصادر",
           "sources_many": "مصدرًا", "byline": "بتوقيت القاهرة"},
    "en": {"numbers": "The numbers", "angle": "Our angle", "context": "Background", "sources": "Sources",
           "langs_nav": "This story in other languages:", "sources_one": "1 source", "sources_few": "sources",
           "sources_many": "sources", "byline": "Cairo time"},
    "tr": {"numbers": "Rakamlar", "angle": "Bizim açımız", "context": "Arka plan", "sources": "Kaynaklar",
           "langs_nav": "Bu haber diğer dillerde:", "sources_one": "1 kaynak", "sources_few": "kaynak",
           "sources_many": "kaynak", "byline": "Kahire saati"},
    "de": {"numbers": "Die Zahlen", "angle": "Unser Blickwinkel", "context": "Hintergrund", "sources": "Quellen",
           "langs_nav": "Diese Geschichte in anderen Sprachen:", "sources_one": "1 Quelle", "sources_few": "Quellen",
           "sources_many": "Quellen", "byline": "Kairoer Zeit"},
    "es": {"numbers": "Los datos", "angle": "Nuestro ángulo", "context": "Contexto", "sources": "Fuentes",
           "langs_nav": "Esta historia en otros idiomas:", "sources_one": "1 fuente", "sources_few": "fuentes",
           "sources_many": "fuentes", "byline": "hora de El Cairo"},
    "fr": {"numbers": "Les chiffres", "angle": "Notre angle", "context": "Contexte", "sources": "Sources",
           "langs_nav": "Cette histoire dans d'autres langues :", "sources_one": "1 source", "sources_few": "sources",
           "sources_many": "sources", "byline": "heure du Caire"},
}

FIELD_EN = {"ai": "AI", "money": "Business", "science": "Science", "space": "Space", "history": "History",
            "health": "Health", "education": "Education", "entertainment": "Entertainment", "mystery": "Mystery",
            "home": "Home", "cars": "Cars", "engineering": "Engineering", "kids": "Kids",
            "politics": "World", "tech": "Tech", "sport": "Sport", "culture": "Culture"}

MONTHS = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "tr": ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"],
    "de": ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"],
    "es": ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"],
    "fr": ["janv", "févr", "mars", "avr", "mai", "juin", "juil", "août", "sept", "oct", "nov", "déc"],
}


def local_date(iso, code):
    try:
        d = dt.datetime.fromisoformat((iso or "").replace("Z", "+00:00"))
    except Exception:
        return iso or ""
    if code == "ar":
        return "%d %s %d" % (d.day, AR_MONTH[d.month], d.year)
    return "%d %s %d" % (d.day, MONTHS.get(code, MONTHS["en"])[d.month - 1], d.year)


def local_time(iso):
    try:
        return dt.datetime.fromisoformat((iso or "").replace("Z", "+00:00")).strftime("%H:%M")
    except Exception:
        return ""


def esc(x):
    return html.escape(x or "", quote=True)


def fetch(url, timeout=25, headers=None):
    h = {"User-Agent": "Mozilla/5.0 (compatible; ala-ras-kol-daqiqa/1.0)"}
    if headers:
        h.update(headers)
    # 2026-12-28 (main 19:22): نطاقات بتشحن روابط عربية خام في المسار بترجع 400 (DW).
    # بنرمّز المسار بس، و% الموجودة أصلًا ما تتلمسش.
    try:
        _p = urllib.parse.urlsplit(url)
        if _p.path and not _p.path.isascii():
            url = urllib.parse.urlunsplit((_p.scheme, _p.netloc,
                                           urllib.parse.quote(_p.path, safe="/%"),
                                           _p.query, _p.fragment))
    except Exception:
        pass
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def strip_tags(s):
    s = re.sub(r"<script.*?</script>", " ", s or "", flags=re.S | re.I)
    s = re.sub(r"<style.*?</style>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


# ------------------------------------------------------------- image gate

IMAGE_CHECK = {}          # url -> {ok, status, ct, why, at}
IMAGE_CACHE_PATH = os.path.join(HERE, "data", "image-cache.json")
IMAGE_TTL_HOURS = 12

IMG_MAGIC = [
    (b"\xff\xd8\xff", "jpeg"),
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"GIF87a", "gif"),
    (b"GIF89a", "gif"),
    (b"BM", "bmp"),
]


def _image_kind(head, ctype):
    """What the bytes actually are. A 200 that returns HTML is not an image."""
    for magic, kind in IMG_MAGIC:
        if head.startswith(magic):
            return kind
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    if head[4:8] == b"ftyp" and b"avif" in head[8:20]:
        return "avif"
    if head[4:8] == b"ftyp" and (b"heic" in head[8:20] or b"heix" in head[8:20]):
        return "heic"
    if "svg" in (ctype or "") and (b"<svg" in head or b"<?xml" in head):
        return "svg"
    return None


def check_image(url, timeout=8):
    """One ranged GET: does this URL return a real image right now?"""
    out = {"ok": False, "status": 0, "ct": "", "why": ""}
    if not url:
        out["why"] = "no_url"
        return out
    # 2026-12-27 (main): a card path with Arabic characters is a valid URL on the web; a
    # checker that cannot fetch it is wrong, not the URL. Encode the non-ASCII part before asking.
    # ENCODE_NON_ASCII
    if "://" in url and any(ord(ch) > 127 for ch in url):
        _scheme, _rest = url.split("://", 1)
        _host, _, _path = _rest.partition("/")
        url = _scheme + "://" + _host + "/" + urllib.parse.quote(_path)
    # NEW: صورة محلية جوّا الموقع (img/<slug>-1200.webp) — بنفحص الملف نفسه
    if "://" not in url:
        p = os.path.join(HERE, OUTDIR, url.lstrip("/"))
        if not os.path.exists(p):
            return {"ok": False, "status": 404, "ct": "", "why": "missing_file"}
        head = open(p, "rb").read(32)
        kind = _image_kind(head, "")
        if kind:
            return {"ok": True, "status": 200, "ct": kind, "why": ""}
        return {"ok": False, "status": 200, "ct": "", "why": "not_an_image"}
    ua = ("ala-ras-kol-daqiqa-image-check/1.0 "
          "(+https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/)")
    last = None
    for attempt in (1, 2):
        req = urllib.request.Request(url, headers={
            "User-Agent": ua,
            "Accept": "image/avif,image/webp,image/*,*/*;q=0.8",
            "Range": "bytes=0-2047",
        })
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                out["status"] = r.status
                out["ct"] = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                head = r.read(2048)
            last = None
            break
        except urllib.error.HTTPError as e:
            out["status"] = e.code
            out["ct"] = (e.headers.get("Content-Type") or "").split(";")[0].strip().lower() if e.headers else ""
            out["why"] = "http_%s" % e.code
            last = e
            if e.code in (429, 500, 502, 503, 504) and attempt == 1:
                time.sleep(3)          # rate limiting is not a dead image: ask once more
                continue
            return out
        except Exception as e:
            out["why"] = type(e).__name__
            last = e
            if attempt == 1:
                time.sleep(2)
                continue
            return out
    if last is not None:
        return out
    kind = _image_kind(head, out["ct"])
    if not kind:
        out["why"] = "not_an_image(%s)" % (out["ct"] or "no_content_type")
        return out
    if out["ct"] and not out["ct"].startswith("image/"):
        out["why"] = "content_type_%s" % out["ct"]
        return out
    out["ok"] = True
    out["why"] = kind
    return out


def check_images(urls, workers=4):
    """Check every image URL once, honouring a short cache. Returns IMAGE_CHECK."""
    now = time.time()
    cache = {}
    if os.path.exists(IMAGE_CACHE_PATH):
        try:
            cache = json.load(open(IMAGE_CACHE_PATH, encoding="utf-8"))
        except Exception:
            cache = {}
    todo = []
    for u in urls:
        if not u:
            continue
        c = cache.get(u) or {}
        fresh = (now - (c.get("at") or 0)) < IMAGE_TTL_HOURS * 3600
        if c.get("ok") and fresh:
            IMAGE_CHECK[u] = c
        elif u not in todo:
            todo.append(u)
    if todo:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(check_image, u): u for u in todo}
            for f in concurrent.futures.as_completed(futs):
                u = futs[f]
                try:
                    res = f.result()
                except Exception as e:      # never let one bad URL kill the build
                    res = {"ok": False, "status": 0, "ct": "", "why": type(e).__name__}
                res["at"] = now
                IMAGE_CHECK[u] = res
                cache[u] = res
    try:
        os.makedirs(os.path.dirname(IMAGE_CACHE_PATH), exist_ok=True)
        json.dump(cache, open(IMAGE_CACHE_PATH, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, sort_keys=True)
    except Exception:
        pass
    return IMAGE_CHECK


# ---------------------------------------------------------------- feed + gate

def load_feed(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def dedupe_ledger(feed):
    """Titles the engine says are already published on the estate."""
    out = set()
    td = feed.get("title_dedupe") or {}
    for ex in td.get("examples") or []:
        if isinstance(ex, dict):
            for k in ("hash", "title_hash", "title"):
                if ex.get(k):
                    out.add(str(ex[k]))
    return out


def candidates(feed):
    """The feed's own rows, with the checks the engine already made kept intact."""
    rows = []
    for it in feed.get("items") or []:
        verdict = ((it.get("dupcheck") or {}).get("verdict") or "").upper()
        rows.append({
            "item": it,
            "title": it.get("title") or "",
            "title_ar": it.get("title_ar") or it.get("title") or "",
            "title_ar_source": it.get("title_ar_source") or "",
            "field": it.get("field") or "news",
            "score": it.get("score"),
            "verdict": verdict,
            "slug_engine": it.get("slug") or "",
            "source_url": it.get("source_url") or "",
            "source_url_kind": it.get("source_url_kind") or "",
            "languages": it.get("languages") or [],
            "wiki_subject": it.get("wiki_subject") or "",
            "title_original": it.get("title_original") or "",
            "story_instances": it.get("story_instances") or [],
            "review": it.get("review_before_writing") or {},
        })
    return rows


def ar_title_ok(row, editorial_title=None):
    """Check 1: a real Arabic headline, not a machine transliteration."""
    if editorial_title:
        return True, "editorial"
    src = row["title_ar_source"]
    if src == "source":
        return True, "source"
    return False, "machine_translation" if "machine" in src else "missing"


AR_STOP_SHORT = set("""في من على إلى عن مع بعد قبل بين حتى أن إن لا ما هو هي التي الذي هذا هذه ذلك تلك
وقد وكان كانت لكن أو ثم كما منذ خلال حول دون غير بين أي كل بعض نحو ضد لدى عند""".split())


def short_query(title, n=4):
    """كلمات مفتاحية للبحث بدل العنوان الكامل (main ٢٩/١٢ ١٥:٠٤).

    البحث بالعنوان كامل بيرجع نتيجة أو اتنين لأن كل نطاق بيكتب العنوان بصيغة مختلفة،
    والعنصر بيتستبعد بـ«مصدر مقروء واحد» وهو عنده ٢٠ نطاق. الكلمات المفتاحية بترجع
    نفس الحدث من نطاقات أكتر — والشرط بعدها ما اتغيّرش: نطاقين مقروءين على الأقل.
    """
    ws = [w for w in (title or "").replace("|", " ").replace("—", " ").split()
          if w not in AR_STOP_SHORT and len(w) > 2]
    return " ".join(ws[:n])


def bing_news(query, lang, count=12):
    setlang, cc = BING_LOCALE.get(lang, ("en", "us"))
    q = urllib.parse.quote(query)
    url = ("https://www.bing.com/news/search?q=%s&format=RSS&setlang=%s&cc=%s&count=%d"
           % (q, setlang, cc, count))
    try:
        xml = fetch(url, timeout=20)
    except Exception as e:
        return [], "fetch_error:%s" % type(e).__name__
    items = re.findall(r"<item>(.*?)</item>", xml, re.S)
    out = []
    for raw in items:
        t = re.search(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", raw, re.S)
        l = re.search(r"<link>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</link>", raw, re.S)
        d = re.search(r"<pubDate>(.*?)</pubDate>", raw, re.S)
        if not (t and l):
            continue
        link = html.unescape(l.group(1).strip())
        m = re.search(r"[?&]url=([^&]+)", link)
        if m:
            link = urllib.parse.unquote(m.group(1))
        if not link.startswith("http") or "bing.com" in link:
            continue
        out.append({
            "title": html.unescape(strip_tags(t.group(1))),
            "url": link,
            "published": (d.group(1).strip() if d else ""),
            "lang": lang,
        })
    return out, None


DF = {}

def load_df(feed_path):
    """Document frequency over the engine's own headline pool: a word half the pool uses is not evidence."""
    global DF
    cand = os.path.join(os.path.dirname(os.path.abspath(feed_path)), "rss-latest.json")
    if not os.path.exists(cand):
        return
    try:
        rows = json.load(open(cand, encoding="utf-8"))
    except Exception:
        return
    df = {}
    for r in rows:
        for w in set(norm_words(r.get("title") or "", r.get("lang") or "ar")):
            df[w] = df.get(w, 0) + 1
    DF = df


def pick_sources(headlines, subject_words, lang, min_overlap=1, limit=6):
    """Independent outlets covering the same event in one language."""
    seen = set()
    picked = []
    for h in headlines:
        dom = eTLD1(h["url"])
        if not dom or dom in seen or dom in AGGREGATORS:
            continue
        words = set(norm_words(h["title"], lang))
        shared = words & subject_words
        overlap = len(shared)
        if overlap < min_overlap:
            continue
        distinctive = [w for w in shared if DF.get(w, 99) <= 5]
        if DF and not distinctive:
            continue
        seen.add(dom)
        picked.append({
            "outlet": dom,
            "domain": dom,
            "url": h["url"],
            "title": h["title"],
            "published": h.get("published", ""),
            "lang": lang,
            "overlap": overlap,
        })
        if len(picked) >= limit:
            break
    return picked



# Original Arabic outlets with working RSS, measured 24 Dec 2026
# (data/publishers.md). They widen the pool beyond Bing News, which misses
# outlets that do not index well and cannot see their freshest items.
RSS_FEEDS = [
    "https://madamasr.com/feed",
    "https://almodon.com/rss",
    "https://raseef22.net/feed",
    "https://attaqa.net/feed",
    "https://manshoor.com/feed",
]
RSS_POOL_TTL_MIN = 30


def rss_pool(lang="ar"):
    """Headlines from the RSS feeds, cached for half an hour. Same shape as
    bing_news() so pick_sources() can mix them without knowing the difference."""
    fp = os.path.join(HERE, "data", "rss-pool.json")
    now = _now_local()
    cached = None
    if os.path.exists(fp):
        try:
            cached = json.load(open(fp, encoding="utf-8"))
        except Exception:
            cached = None
    if cached:
        try:
            age = (now - dt.datetime.fromisoformat(cached["at"])).total_seconds() / 60.0
            if age <= RSS_POOL_TTL_MIN:
                return cached.get("items") or []
        except Exception:
            pass
    items = []
    for u in RSS_FEEDS:
        try:
            xml = fetch(u, timeout=20)
        except Exception:
            continue
        for raw in re.findall(r"<item[ >](.*?)</item>", xml, re.S):
            t = re.search(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", raw, re.S)
            l = re.search(r"<link>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</link>", raw, re.S)
            d = re.search(r"<pubDate>(.*?)</pubDate>", raw, re.S)
            if not (t and l):
                continue
            items.append({
                "title": html.unescape(strip_tags(t.group(1))),
                "url": html.unescape(l.group(1).strip()),
                "published": (d.group(1).strip() if d else ""),
                "lang": lang,
            })
    try:
        json.dump({"at": now.isoformat(timespec="seconds"), "items": items},
                  open(fp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception:
        pass
    return items


def discover(row, feed_langs):
    """Per-language source discovery, live. Two independent outlets or the language does not publish."""
    ar_q = row["title_ar"]
    result = {}
    for code, _, _ in LANGS:
        if code == "ar":
            query = ar_q
            subject = set(norm_words(ar_q, "ar"))
            headlines, err = bing_news(query, "ar")
            # the feed pool is fresher than the search index for some outlets
            picked = pick_sources((headlines or []) + rss_pool("ar"), subject, "ar", min_overlap=2)
            # the engine's own lead article is a source too
            if row["source_url"] and "news.google.com" not in row["source_url"]:
                dom = eTLD1(row["source_url"])
                if dom and all(p["domain"] != dom for p in picked):
                    picked.insert(0, {"outlet": dom, "domain": dom, "url": row["source_url"],
                                      "title": row["title"], "published": "", "lang": "ar", "overlap": 9})
        else:
            query = ""
            for inst in (row["story_instances"] or []):
                il = (inst.get("language") or "")
                if il.lower().startswith(code):
                    query = inst.get("title") or ""
                    break
            if not query and code == "en":
                query = row["title_original"] or ""
            if not query:
                result[code] = {"query": "", "sources": [], "error": "no_query"}
                continue
            headlines, err = bing_news(query, code)
            subject = set(norm_words(query, code))
            picked = pick_sources(headlines, subject, code, min_overlap=1)
        result[code] = {
            "query": query,
            "sources": picked,
            "error": err,
            "headlines_seen": len(headlines) if code in ("ar",) or True else 0,
        }
    return result


FRESH_HOURS = 6
FRESH_MIN_SCORE = 30   # fresh but weak is still not publishable


def load_seen():
    fp = os.path.join(HERE, "data", "seen.json")
    if os.path.exists(fp):
        try:
            return json.load(open(fp, encoding="utf-8"))
        except Exception:
            pass
    return {"urls": {}}


def save_seen(d):
    fp = os.path.join(HERE, "data", "seen.json")
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    json.dump(d, open(fp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def _now_local():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=2)))


def freshness(srcs, seen):
    """(is_new, source_is_fresh, oldest_hours).

    is_new: a cited URL we had never seen, or first saw inside FRESH_HOURS.
    source_is_fresh: a cited page was PUBLISHED inside FRESH_HOURS - the outlet
    itself says the story is current, not merely hot.
    """
    now = _now_local()
    oldest = None
    is_new = False
    src_fresh = False
    for s in srcs:
        u = s.get("url") or ""
        if not u:
            continue
        first = seen["urls"].get(u)
        if first is None:
            seen["urls"][u] = now.isoformat(timespec="seconds")
            is_new = True
            age = 0.0
        else:
            try:
                age = (now - dt.datetime.fromisoformat(first)).total_seconds() / 3600.0
            except Exception:
                age = 0.0
            if age <= FRESH_HOURS:
                is_new = True
        oldest = age if oldest is None else max(oldest, age)
        ts = _ts_any(s.get("published"))
        if ts is not None and (now.timestamp() - ts) <= FRESH_HOURS * 3600:
            src_fresh = True
    return is_new, src_fresh, oldest


def story_age_hours(r):
    """Age of the story in hours, from the source's own date first.

    24 Dec: this used to read only standing/history first_seen_age_hours, and a null there meant
    "not fresh" - which penalised the newest story in the feed. The feed now carries published_at
    (the outlet's own date) and story_first_seen (first sighting anywhere), so the age is a fact
    about the story rather than about our bookkeeping. None still means the newest thing we have,
    never the stalest.
    """
    it = r.get("item") or {}
    now = _now_local()
    for k in ("published_at", "first_public_at", "story_first_seen"):
        v = it.get(k)
        if not v:
            continue
        try:
            t = dt.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
            if t.tzinfo is None:
                t = t.replace(tzinfo=dt.timezone.utc)
            return max(0.0, (now - t).total_seconds() / 3600.0)
        except Exception:
            pass
    st = it.get("standing") or {}
    a = st.get("first_seen_age_hours")
    if a is None:
        a = (it.get("history") or {}).get("first_seen_age_hours")
    return a


def select_rows(candidates, cap):
    """One ordering for the whole feed: score, freshness, reach and rank together.

    24 Dec, the third time this bit: the queue was built by putting every row whose first_seen age
    was inside FRESH_HOURS in front of everything else, then filling what was left by score. With
    twelve such rows the fourteen slots were gone before a single old-but-strong story was looked
    at: a rank-4 story with five outlets lost to a rank-45 story with one, and the same happened
    twice in one evening (the chips/China bill at rank 4 with five outlets, the Bank of Japan story
    at rank 18 with twenty-four, the cyber warning at rank 2 with thirteen).

    A flag that splits the feed in two is not a ranking. This is one number that carries the facts
    the split was trying to protect, with the weights named so they can be argued with: score is
    the spine (0-100), freshness adds at most 18, reach at most 10, rank at most 6. Nothing here
    drops a story; it only decides the order.
    """
    def key(r):
        it = r.get("item") or {}
        score = float(r.get("score") or 0)
        age = story_age_hours(r)
        if age is None:
            fresh = 1.0                       # never seen before: the newest thing we have
        elif age <= FRESH_HOURS:
            fresh = 1.0 - (age / float(FRESH_HOURS)) * 0.5    # 1.00 .. 0.50
        elif age <= 24:
            fresh = 0.35
        elif age <= 72:
            fresh = 0.15
        else:
            fresh = 0.0
        outlets = it.get("outlet_count")
        if outlets is None:
            outlets = len(it.get("outlets") or [])
        reach = min(int(outlets or 0), 8) / 8.0
        rank = it.get("rank")
        try:
            rank_bonus = max(0.0, (25.0 - float(rank)) / 25.0) if rank else 0.0
        except Exception:
            rank_bonus = 0.0
        composite = score + 18.0 * fresh + 10.0 * reach + 6.0 * rank_bonus
        return (composite, score)

    return sorted(candidates, key=key, reverse=True)[:cap]


def cmd_sources(args):
    feed = load_feed(args.feed)
    load_df(args.feed)
    seen = load_seen()
    stats_novelty = {"fresh": 0}
    rows = candidates(feed)
    ledger = dedupe_ledger(feed)
    mine = {}
    p = os.path.join(HERE, "data", "published.json")
    if os.path.exists(p):
        mine = json.load(open(p, encoding="utf-8"))
    published_hashes = {v.get("title_hash") for v in (mine.get("rows") or {}).values()}

    stats = {
        "feed_generated_at": feed.get("generated_at"),
        "candidates_in": len(rows),
        "candidates_seen_by_engine": (feed.get("run") or {}).get("candidates_seen"),
        "dropped": {},
        "queue": [],
    }
    def drop(reason):
        stats["dropped"][reason] = stats["dropped"].get(reason, 0) + 1

    pub_titles, pub_sigs = [], []
    for r in load_editorial():
        b = (r.get("langs") or {}).get("ar") or {}
        t = ((b.get("title") or "") + " " + (b.get("dek") or "")).strip()
        if t:
            pub_titles.append(t)
            pub_sigs.append((r.get("slug"), entity_sig(t), r.get("published_at")))
    df = df_map([r["title_ar"] for r in rows] + pub_titles)
    # ٢٩/١٢ ٢٠:١١ (main): الكوربس بتاع الـDF كان كل عناوين الفيد (٤٤٨٧)، فكل كلمة خبرية بتبقى
    # «شائعة» وشرط الاسم النادر بيبقى مستحيل في أي خبر كبير. السؤال «الكلمة نادرة في موقعنا»
    # مش «نادرة في الدنيا» — فالكوربس = عناوين الموقع المنشورة.
    set_df(pub_titles)
    n_titles = len(rows) + len(pub_titles)
    queue_sigs = []
    stats["same_event_hits"] = []

    _cap = int(os.environ.get("RASDAQ_MAX_ITEMS", "14"))
    rows = select_rows(rows, _cap)
    _fresh_now = len([r for r in rows if story_age_hours(r) is not None
                      and story_age_hours(r) <= FRESH_HOURS])
    stats["fresh_candidates"] = _fresh_now
    stats["fresh_in_queue"] = _fresh_now
    stats["selection"] = "composite: score + 18*fresh + 10*reach + 6*rank"
    for row in rows:
        ok, why = ar_title_ok(row)
        if row["verdict"] == "TAKEN":
            drop("already_on_estate")
            continue
        if title_hash(row["title_ar"]) in ledger:
            drop("engine_ledger")
            continue
        if title_hash(row["title_ar"]) in published_hashes:
            drop("our_ledger")
            continue
        sig = entity_sig(row["title_ar"])
        hit = next((s for s, ps, pd in pub_sigs
                    if dup_pair(sig, ps, row.get("published"), pd)), None)
        if hit:
            drop("duplicate_of_estate_event")
            stats["same_event_hits"].append({"slug": row.get("slug_engine"), "same_event_as": hit})
            continue
        qhit = next((s for s, qs in queue_sigs if same_event(sig, qs, df, n_titles)), None)
        if qhit:
            drop("queue_duplicate_event")
            continue
        queue_sigs.append((row.get("slug_engine") or row.get("slug") or row["title_ar"][:40], sig))
        if args.only and args.only not in row["title_ar"]:
            continue
        found = discover(row, row["languages"])
        # six sources for three events is zero sources: keep the largest coherent
        # cluster, and if it is not at least half of them the story does not publish
        for code, _, _ in LANGS:
            srcs = (found.get(code) or {}).get("sources") or []
            if len(srcs) < 4:
                continue
            qtitle = (row["title_ar"] if code == "ar"
                      else ((found.get(code) or {}).get("query") or row["title"]))
            keep, ncl = cluster_sources(qtitle, srcs, df, n_titles)
            if len({x.get("domain") for x in keep}) < 2:
                found[code]["sources"] = []
                found[code]["split_events"] = ncl
            else:
                found[code]["sources"] = keep
                if len(keep) < len(srcs):
                    found[code]["dropped_other_events"] = len(srcs) - len(keep)
        if (found.get("ar") or {}).get("split_events") and not (found["ar"].get("sources")):
            drop("sources_split_events")
            continue
        ar_sources = found.get("ar", {}).get("sources") or []
        langs_ok = [code for code, _, _ in LANGS
                    if len({s["domain"] for s in (found.get(code, {}).get("sources") or [])}) >= 2]
        if "ar" not in langs_ok:
            # ٢٩/١٢ (main ١٥:٠٤): نعيد البحث بكلمات مفتاحية أقصر قبل الاستبعاد.
            # السبب المقاس: العنوان الكامل بيرجع ١-٢ نتيجة، فالخبر اللي عنده ٢٣ نطاق
            # كان بيتستبعد بـ«مصدر مقروء واحد». الشرط ما اتغيّرش: نطاقين مقروءين.
            _q2 = short_query(row.get("title_ar") or row.get("title") or "")
            _cur = (found.get("ar") or {}).get("query") or ""
            if _q2 and _q2 != _cur:
                try:
                    _extra = pick_sources(bing_news(_q2, "ar")[0],
                                          set(norm_words(_q2, "ar")), "ar", min_overlap=1)
                except Exception:
                    _extra = []
                _seen = {(x.get("domain"), x.get("url")) for x in (found.get("ar", {}).get("sources") or [])}
                _merged = list(found.get("ar", {}).get("sources") or [])
                for x in _extra:
                    k = (x.get("domain"), x.get("url"))
                    if k not in _seen:
                        _seen.add(k)
                        _merged.append(x)
                found.setdefault("ar", {})["sources"] = _merged
                if len({x.get("domain") for x in _merged if x.get("domain")}) >= 2:
                    langs_ok.append("ar")
        if "ar" not in langs_ok:
            drop("ar_sources_below_two")
            continue
        stats["queue"].append({
            "needs_editorial_title": (not ok),
            "title": row["title"],
            "title_ar": row["title_ar"],
            "title_ar_source": row["title_ar_source"],
            "field": row["field"],
            "score": row["score"],
            "verdict": row["verdict"],
            "wiki_subject": row["wiki_subject"],
            "slug": slugify(row["slug_engine"] or row["title_ar"]),
            "title_hash": title_hash(row["title_ar"]),
            "languages": {c: {"query": found.get(c, {}).get("query", ""),
                              "sources": found.get(c, {}).get("sources") or []}
                          for c, _, _ in LANGS},
            "languages_ok": langs_ok,
        })
        _it = stats["queue"][-1]
        _srcs = ((_it.get("languages") or {}).get("ar") or {}).get("sources") or []
        _keep, _groups = cluster_sources_v2(_srcs)
        _it["event_ok"] = len({eTLD1(x.get("url")) for x in _keep}) >= 2
        _it["event_kept"] = len(_keep)
        _it["event_groups"] = _groups
        _dup, _sig_hits = None, []
        for _s in _srcs:
            _ss = entity_sig(_s.get("title") or "")
            for _sl, _ps, _pd in pub_sigs:
                _sh = _ss & _ps
                _latin = [t for t in _sh if re.match(r"^[A-Za-z][A-Za-z0-9\-\.]{2,}$", t)]
                _da, _db = _ts_any(_s.get("published")), _ts_any(_pd)
                _close = not (_da and _db and abs(_da - _db) > EVENT_MAX_DAYS * 86400)
                if _latin and len(_sh) >= 2 and _close:
                    _dup = _sl
                    break
                _sig = dup_signal(_ss, _ps, _s.get("published"), _pd)
                if _sig:
                    _sig_hits.append({"same_as": _sl, "shared": _sig})
            if _dup:
                break
        if _dup:
            stats["queue"].pop()
            drop("duplicate_of_estate_event")
            stats["same_event_hits"].append({"slug": _it.get("slug"), "same_event_as": _dup})
            continue
        if _sig_hits:
            _it["possible_duplicate"] = _sig_hits[:2]
        _is_new, _src_fresh, _oldest = freshness(_srcs, seen)
        _it["fresh"] = bool(_src_fresh)
        _it["first_seen_hours"] = None if _oldest is None else round(_oldest, 1)
        if not _is_new and not _src_fresh:
            stats["queue"].pop()
            drop("stale_repeat")
            continue
        if _src_fresh:
            stats_novelty["fresh"] += 1

    # ---- demand + watchlist topics: same gate, different entry point
    demand_rows = []
    for row in (feed.get("demand_signals") or {}).get("rows") or []:
        demand_rows.append({"title": row.get("title") or "", "title_ar": row.get("title_ar") or row.get("title") or "",
                            "field": row.get("field") or "news", "score": row.get("score"),
                            "source_url": row.get("source_url") or "", "why": "demand_signals",
                            "evidence": {"reason": row.get("reason"), "standing": row.get("standing_basis")}})
    for row in feed.get("watchlist") or []:
        demand_rows.append({"title": row.get("title") or "", "title_ar": row.get("title_ar") or "",
                            "field": row.get("field") or "news", "score": row.get("score"),
                            "source_url": row.get("source_url") or "", "why": "watchlist",
                            "evidence": {"languages": row.get("languages"),
                                         "components": {k: (v or {}).get("score") for k, v in (row.get("components") or {}).items()}}})
    stats["demand_in"] = len(demand_rows)
    stats["demand_passed"] = 0
    seen_hashes = {q["title_hash"] for q in stats["queue"]}
    for row in demand_rows:
        q_ar = row["title_ar"] if len(norm_words(row["title_ar"], "ar")) >= 3 else ""
        if not q_ar:
            drop("demand_no_arabic_query")
            continue
        if title_hash(q_ar) in seen_hashes:
            drop("demand_duplicate_of_item")
            continue
        dsig = entity_sig(row["title_ar"])
        if (any(same_event(dsig, ps, df, n_titles) for _, ps, _ in pub_sigs)
                or any(same_event(dsig, qs, df, n_titles) for _, qs in queue_sigs)):
            drop("demand_duplicate_event")
            continue
        found = {"ar": {"query": q_ar, "sources": pick_sources(bing_news(q_ar, "ar")[0], set(norm_words(q_ar, "ar")), "ar", min_overlap=2)}}
        if len({s["domain"] for s in found["ar"]["sources"]}) < 2:
            # نفس إصلاح المسار الأساسي (main ٢٩/١٢ ١٥:٠٤): بحث بكلمات أقصر قبل الاستبعاد.
            _q2d = short_query(row.get("title_ar") or row.get("title") or "")
            if _q2d and _q2d != q_ar:
                try:
                    _ex = pick_sources(bing_news(_q2d, "ar")[0], set(norm_words(_q2d, "ar")), "ar", min_overlap=1)
                except Exception:
                    _ex = []
                _seen2 = {(x.get("domain"), x.get("url")) for x in found["ar"]["sources"]}
                for x in _ex:
                    k = (x.get("domain"), x.get("url"))
                    if k not in _seen2:
                        _seen2.add(k)
                        found["ar"]["sources"].append(x)
        if len({s["domain"] for s in found["ar"]["sources"]}) < 2:
            drop("demand_ar_sources_below_two")
            continue
        _dsrcs = found["ar"]["sources"]
        if len(_dsrcs) < 4:
            _dsrcs_keep = _dsrcs
        _keep, _ncl = (cluster_sources(q_ar, _dsrcs, df, n_titles) if len(_dsrcs) >= 4
                       else (_dsrcs_keep, 1))
        if len({x["domain"] for x in _keep}) < 2:
            drop("demand_sources_split_events")
            continue
        found["ar"]["sources"] = _keep
        queue_sigs.append((row["title_ar"][:40], dsig))
        stats["demand_passed"] += 1
        seen_hashes.add(title_hash(q_ar))
        stats["queue"].append({
            "kind": "demand",
            "needs_editorial_title": False,
            "title": row["title"], "title_ar": row["title_ar"], "title_ar_source": "source",
            "field": row["field"], "score": row["score"], "verdict": "CLEAR",
            "slug": slugify(row["title_ar"]), "title_hash": title_hash(row["title_ar"]),
            "demand_evidence": row["evidence"], "demand_source": row["why"],
            "languages": {"ar": found["ar"], "en": {"query": "", "sources": []},
                          "tr": {"query": "", "sources": []}, "de": {"query": "", "sources": []},
                          "es": {"query": "", "sources": []}, "fr": {"query": "", "sources": []}},
            "languages_ok": ["ar"],
        })
        _it = stats["queue"][-1]
        _srcs = ((_it.get("languages") or {}).get("ar") or {}).get("sources") or []
        _keep, _groups = cluster_sources_v2(_srcs)
        _it["event_ok"] = len({eTLD1(x.get("url")) for x in _keep}) >= 2
        _it["event_kept"] = len(_keep)
        _it["event_groups"] = _groups
        _dup, _sig_hits = None, []
        for _s in _srcs:
            _ss = entity_sig(_s.get("title") or "")
            for _sl, _ps, _pd in pub_sigs:
                _sh = _ss & _ps
                _latin = [t for t in _sh if re.match(r"^[A-Za-z][A-Za-z0-9\-\.]{2,}$", t)]
                _da, _db = _ts_any(_s.get("published")), _ts_any(_pd)
                _close = not (_da and _db and abs(_da - _db) > EVENT_MAX_DAYS * 86400)
                if _latin and len(_sh) >= 2 and _close:
                    _dup = _sl
                    break
                _sig = dup_signal(_ss, _ps, _s.get("published"), _pd)
                if _sig:
                    _sig_hits.append({"same_as": _sl, "shared": _sig})
            if _dup:
                break
        if _sig_hits:
            _it["possible_duplicate"] = _sig_hits[:2]
        _is_new, _src_fresh, _oldest = freshness(_srcs, seen)
        _it["fresh"] = bool(_src_fresh)
        _it["first_seen_hours"] = None if _oldest is None else round(_oldest, 1)
        if not _is_new and not _src_fresh:
            stats["queue"].pop()
            stats["demand_passed"] -= 1
            drop("demand_stale_repeat")
            continue
        if _src_fresh:
            stats_novelty["fresh"] += 1
        if _dup:
            stats["queue"].pop()
            stats["demand_passed"] -= 1
            drop("demand_duplicate_event")
            stats["same_event_hits"].append({"slug": _it.get("slug"), "same_event_as": _dup})
            continue

    stats["passed_ar"] = len(stats["queue"])
    stats["passed_langs"] = {}
    for q in stats["queue"]:
        for c in q["languages_ok"]:
            stats["passed_langs"][c] = stats["passed_langs"].get(c, 0) + 1
    save_seen(seen)
    nov_path = os.path.join(HERE, "data", "novelty.json")
    nov = {"cycles": []}
    if os.path.exists(nov_path):
        try:
            nov = json.load(open(nov_path, encoding="utf-8"))
        except Exception:
            pass
    nov.setdefault("cycles", []).append({
        "at": _now_local().isoformat(timespec="seconds"),
        "feed_generated_at": stats.get("feed_generated_at"),
        "queue": len(stats["queue"]),
        "fresh_items": stats_novelty["fresh"],
        "seen_urls_total": len(seen["urls"]),
    })
    nov["cycles"] = nov["cycles"][-500:]
    json.dump(nov, open(nov_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    out = os.path.join(HERE, "data", "queue.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in stats.items() if k != "queue"}, ensure_ascii=False, indent=1))
    for q in stats["queue"]:
        print("-", q["score"], q["field"], q["languages_ok"], q["title_ar"][:70])


# ---------------------------------------------------------------- rendering

def load_editorial():
    recs = []
    d = os.path.join(HERE, "editorial")
    if not os.path.isdir(d):
        return recs
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".json"):
            continue
        with open(os.path.join(d, fn), encoding="utf-8") as f:
            rec = json.load(f)
        # 2026-12-25: ملف واحد ممكن يشيل قايمة سجلات (editorial/_legacy-*.json) — استرجاع
        # الصفحات القديمة بقى كوميت واحد بدل ١٤.
        if isinstance(rec, list):
            for one in rec:
                if isinstance(one, dict) and not str(one.get("kind") or "").startswith(("example", "hub")):
                    recs.append(one)
            continue
        # files kept as shape examples for a human to copy are never built
        if str(rec.get("kind") or "").startswith(("example", "hub")):
            continue
        recs.append(rec)
    return recs


QUOTE_AUDIT = {}
# 2026-12-29 05:50 (main): الصف الكامل لكل سجل، مش الحالة بس — عشان السبب والمصدر يطلعوا
# في data/gate-failures.json بدل «فشل» بلا اسم.
QUOTE_AUDIT_ROWS = {}
BODY_UNREADABLE = {}

# A single-story page earns its own URL only if it carries real reporting.
# Below this many characters of body text the story belongs in a daily roundup.
DEPTH_FLOOR = 1000

PUBLISHED_TITLES = []  # (slug, published_at, token set) of records already out


def _toks(t):
    t = re.sub(r"[«»\"'’‘“”\[\](){}<>.,،؛;:!?؟…ـ\-–—/\\|*_]+", " ", t or "")
    return {w for w in t.split() if len(w) > 2}


def duplicate_of(rec, title):
    """Slug of an earlier-published page whose Arabic title is the same story."""
    mine = _toks(title)
    if not mine:
        return None
    for slug, when, toks in PUBLISHED_TITLES:
        if slug == rec.get("slug"):
            continue
        if (rec.get("published_at") or "") <= (when or ""):
            continue
        inter = mine & toks
        if not inter:
            continue
        j = len(inter) / len(mine | toks)
        if j >= 0.6:
            return slug
    return None

# Two domains, one newsroom: these count as a single source, not two.
PUBLISHER = {
    "ajnet.me": "aljazeera.net",
    "aljazeera.com": "aljazeera.net",
    "bbc.co.uk": "bbc.com",
    "english.ahram.org.eg": "ahram.org.eg",
    "gate.ahram.org.eg": "ahram.org.eg",
    "pulse.mubasher.info": "mubasher.info",
}


def publisher(url):
    d = eTLD1(url or "")
    return PUBLISHER.get(d, d)


def quotecheck_timed_out():
    """دليل المهلة اللي quotecheck كتبه، لو لسه طازة (أقل من ساعتين).

    الملف كاتبه واحد: `quotecheck._deadline_hit`. gen.py بيقراه للتنبيه ولـstatus.json.
    """
    p = os.path.join(HERE, "data", "quotecheck-timedout.json")
    try:
        d = json.load(open(p, encoding="utf-8"))
        mtime = os.path.getmtime(p)
    except (OSError, ValueError):
        return None
    if time.time() - mtime > 7200:
        return None
    return d


def load_quote_audit(run=False):
    """Verbatim-quote audit: {slug,lang -> status}. Run the checker when asked."""
    global QUOTE_AUDIT
    if run:
        # الفحص اللي بيجري في بيئة مش بتعرف تفتح الصفحات بيرجّع unverified_fetch لكل حاجة،
        # وكان بيكتب فوق فحص متحقّق وينشر «28 إخفاق» في صفحة الأرقام. الحكم المتحقّق اللي
        # اتخزن قبل كده بيفضل، والإخفاق الحقيقي بس هو اللي بيغلب.
        try:
            import quotecheck
            _qt0 = time.monotonic()
            rows = quotecheck.check_all()
            # ٣٠/١٢ ٠٣:٤٥ (main): `stage quote-audit 0.00s` مع `--quotecheck` مش طبيعي. بنسجّل
            # اللي رجع فعلاً: صفوف، ووقت، وهل ضرب المهلة — عشان يبان في status.json مش في لوج مش مقروء.
            _QUOTE_INFO.update({"ran": True, "seconds": round(time.monotonic() - _qt0, 2),
                                "rows_returned": len(rows or [])})
        except Exception as e:
            # 2026-12-29 (main): فحص ما اشتغلش ≠ مفيش مشاكل. البناء كان بيكمّل بملف قديم
            # والبوابة بتقرا أحكام عمرها ساعات. لما الفحص مطلوب، فشله بيفشّل البناء.
            print("::error title=ala-ras-kol-daqiqa::quotecheck لم يشتغل: %s" % e)
            raise RuntimeError("quotecheck failed: %s" % e)
        if not rows:
            # ٣٠/١٢ ٠١:١٥ (main): فحص قطعته المهلة قبل أول حكم ≠ فحص ما اشتغلش. الأول
            # بيتسجل تنبيه والبناء بيكمل بالفحص المخزّن؛ التاني بيفشّل البناء زي ما هو.
            _QUOTE_INFO.update({"ran": True, "timed_out": True, "rows_returned": 0})
            if quotecheck_timed_out():
                print("::warning title=ala-ras-kol-daqiqa::quotecheck عدّى المهلة قبل أول حكم — "
                      "البناء بيكمل بالفحص المخزّن، والملف ما بيتكتبش")
                rows = json.load(open(os.path.join(HERE, "data", "quote-audit.json"),
                                      encoding="utf-8")) if os.path.exists(
                    os.path.join(HERE, "data", "quote-audit.json")) else []
            else:
                print("::error title=ala-ras-kol-daqiqa::quotecheck رجع صفر صف")
                raise RuntimeError("quotecheck returned no rows")
        # ٢٩/١٢ ٢٢:٣٣ (main): ختم التشغيل بقى بيتكتب جوّه `quotecheck._write_audit` مع ملف
        # الفحص في نفس الكتابة. الكتابة اللي كانت هنا كانت كاتب تاني لنفس الملف — اتنين
        # بيكتبوا ملف واحد يعني الاتنين يقدروا يخلّوا الختم يسبق الصفوف، وهو اللي خلّانا
        # نشوف audit اتغيّر وran واقف على ١٨:٤٩Z. الباب واحد: check_all.
        prev = {}
        pp = os.path.join(HERE, "data", "quote-audit.json")
        if os.path.exists(pp):
            try:
                for r in json.load(open(pp, encoding="utf-8")):
                    prev[(r.get("slug"), r.get("lang"), r.get("kind") or "quote")] = r.get("status")
            except Exception:  # noqa: BLE001
                prev = {}
        kept = 0
        for r in rows:
            k = (r.get("slug"), r.get("lang"), r.get("kind") or "quote")
            if prev.get(k) in ("verbatim", "verbatim_evidence", "verbatim_manual", "translated_skip") \
                    and r.get("status") == "unverified_fetch":
                r["status"] = prev[k]
                r["kept_from_previous_run"] = True
                kept += 1
        if kept:
            print("quote audit: %d حكم متحقّق محفوظ من تشغيل سابق (البيئة دي مش بتفتح الصفحات)" % kept)
        # ٢٩/١٢ ١٩:٤٥ (main): الكتابة دي اتشالت — كانت **تكرار** مش كتابة موازية.
        # `quotecheck.check_all()` بينده هنا في نفس العملية (فوق بـ~١٥ سطر)، وهو بيكتب الملف
        # المحروس بنفسه (الدمج + رفض صفر متن جوّه الدالة). السطر اللي كان هنا كان بيكتب
        # `rows` خام على القرص من غير أي حارس، وبـ`open(pp,"w")` اللي بيقصّ الملف لصفر قبل
        # ما يكتب — فأي قارئ في النص بيشوف ملف فاضي (حصل ١٩:٢٤: البناء قرا فحص فاضي وحجب
        # ١٨٨ صفحة، والملف نفسه رجع سليم بعدها). القرص ملك check_all، والكتابة عنده بقت ذرية.
    else:
        rows = []
        p = os.path.join(HERE, "data", "quote-audit.json")
        if os.path.exists(p):
            rows = json.load(open(p, encoding="utf-8"))
    QUOTE_AUDIT = {(r["slug"], r["lang"], r.get("kind") or "quote"): r["status"] for r in rows}
    QUOTE_AUDIT_ROWS.clear()
    for r in rows:
        QUOTE_AUDIT_ROWS[(r.get("slug"), r.get("lang"), r.get("kind") or "quote")] = r
    return QUOTE_AUDIT


_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _flat_digits(t):
    return (t or "").translate(_AR_DIGITS)


def update_ok(rec):
    """UPDATE (main، ٢٦/١٢): حدث متدحرج يتغطى بتحديث لو جاب رقم جديد مش موجود في تغطيتنا السابقة.

    الشروط الخمسة: (١) الصفحة القديمة موجودة وبنفس الحدث، (٢) رقم/واقعة جديدة متحققة من مصدر
    موجود في سجلاتنا ومش موجود في السجل القديم ولا اقتباساته، (٣) الرقم في العنوان والليد،
    (٤) السجل بيسمّي الصفحة القديمة، (٥) الصفحة الجديدة بتعلن إنها تحديث (الرندر بيعملها).
    أي شرط ناقص = مفيش UPDATE، والباقي BLOCK زي ما هو.
    """
    ar = (rec.get("langs") or {}).get("ar") or {}
    u = ar.get("update_of") or rec.get("update_of") or {}
    if not isinstance(u, dict):
        return None, "update_bad_shape"
    old_slug = (u.get("slug") or "").strip()
    num = _flat_digits((u.get("new_number") or "").strip())
    if not old_slug or not num:
        return None, "update_missing_slug_or_number"
    old_path = os.path.join(HERE, "editorial", old_slug + ".json")
    if not os.path.exists(old_path):
        return None, "update_target_missing:%s" % old_slug
    try:
        old = json.load(open(old_path, encoding="utf-8"))
    except Exception:
        return None, "update_target_unreadable:%s" % old_slug
    old_txt = _flat_digits(json.dumps(old, ensure_ascii=False))
    if num in old_txt:
        return None, "update_number_not_new:%s" % num
    title = _flat_digits(ar.get("title") or "")
    dek = _flat_digits(ar.get("dek") or "")
    if num not in title:
        return None, "update_number_not_in_title:%s" % num
    if num not in dek:
        return None, "update_number_not_in_dek:%s" % num
    srcs = {((s.get("url") or "").split("?")[0]).rstrip("/") for s in (ar.get("sources") or [])}
    vurl = ((u.get("verified_url") or "").split("?")[0]).rstrip("/")
    if not vurl or vurl not in srcs:
        return None, "update_number_source_not_in_record"
    u = dict(u)
    u["new_number"] = num
    u["old_title"] = (((old.get("langs") or {}).get("ar") or {}).get("title") or old_slug)
    return u, "ok"


PLATE_STATS = {"generated": 0, "reused": 0, "failed": 0}


def _ensure_local_plate(rec):
    """2026-12-29 (A-03): a record whose local image file is missing can never publish.

    check_image() looks for the file on disk (gen.py:738) and _localize_image() downloads only
    an http src (gen.py:2977), so every record that arrives as JSON alone is rejected
    image_unreachable:404:missing_file. The build draws the plate itself with the repo's own
    tools/story_card.py, and only a failed draw rejects the record.
    """
    img = rec.get("image") or {}
    src = img.get("src") or ""
    if not src or src.startswith("http"):
        return True
    if os.path.exists(os.path.join(HERE, OUTDIR, src.lstrip("/"))):
        PLATE_STATS["reused"] += 1
        return True
    try:
        import importlib.util
        _spec = importlib.util.spec_from_file_location(
            "story_card", os.path.join(HERE, "tools", "story_card.py"))
        _sc = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(_sc)
        _bin = _sc.chrome()
        if not _bin:
            print("[plate] no chrome — %s" % (rec.get("slug") or ""))
            PLATE_STATS["failed"] += 1
            return False
        ok = bool(_sc.build(rec, os.path.join(HERE, OUTDIR) or HERE, _bin))
        print("[plate] %s -> %s" % (rec.get("slug") or "", "drawn" if ok else "failed"))
        PLATE_STATS["generated" if ok else "failed"] += 1
        return ok
    except Exception as _e:  # noqa: BLE001
        print("[plate] %s: %s" % (rec.get("slug") or "", str(_e)[:90]))
        PLATE_STATS["failed"] += 1
        return False


def gate_record(rec, queue):
    """Every reason a record may not publish, per language. Empty list = publishable."""
    problems = []
    slug = rec.get("slug") or ""
    if not slug:
        return ["no_slug"], {}
    if not _ensure_local_plate(rec):
        return ["image_unreachable:404:missing_file"], {}
    q = next((x for x in (queue.get("queue") or []) if x["slug"] == slug
              or x["title_hash"] == rec.get("title_hash")), None)
    langs_out = {}
    if not rec.get("image") or not rec["image"].get("license"):
        problems.append("no_licensed_image")
    else:
        src = (rec["image"] or {}).get("src") or ""
        chk = IMAGE_CHECK.get(src)
        if chk is None:
            chk = check_image(src)
            IMAGE_CHECK[src] = chk
        if not chk.get("ok"):
            problems.append("image_unreachable:%s:%s" % (chk.get("status") or 0,
                                                         chk.get("why") or "?"))
    for code, body in (rec.get("langs") or {}).items():
        bad = []
        if not body.get("title"):
            bad.append("no_title")
        if len(norm_words(body.get("title") or "", code)) < 3:
            bad.append("title_too_short")
        srcs = body.get("sources") or []
        pubs = {publisher(s.get("url")) for s in srcs}
        # 2026-12-28 (main، 08:08): مفيش خبر من غير مصدر عربي — شرط منفصل عن
        # عدّ المصادر وعن same_event. سجل مصادره أجنبية بس بيترفض هنا حتى لو
        # التأكيد الأجنبي عدّى.
        # ٢٩/١٢ (main ١٦:٠٦): «مفيش مصدر عربي» حقيقة في الخبر مش مانع للنشر.
        # خبر زي كوسبي مش موجود بالعربي = سبق مش عيب. الشرط: مصدرين مقروءين بأي لغة
        # + سطر في المتن يقول إن التغطية العربية ما تناولتش الخبر (الحقيقة تتقال مش تتخفي).
        if not any(is_arabic_source(s) for s in srcs):
            _body_txt = " ".join(body.get("body") or [])
            _disclosed = bool(re.search(r"لم يصدر تعليق عربي|التغطية العربية لم تتناول|"
                                        r"لم تتناول التغطية العربية|لم تنشر تغطية عربية", _body_txt))
            if not (_disclosed and len(pubs) >= 2):
                bad.append("single_accessible_source" if len(pubs) < 2 else "no_arabic_source")
        # 2026-12-27 (main): an official statement carried by two outlets is normal newsroom
        # sourcing, and refusing it would block most Egyptian news. What the gate refuses is the
        # same statement dressed as independent verification. So two outlets count when the record
        # discloses that they carry the same statement, and a record that claims independence while
        # its own context says otherwise fails.
        ctx = " ".join(body.get("context") or [])
        disclosed_same = bool(re.search(r"نفس البيان|بيان رسمي|بيان واحد|نفس التصريح|نفس الخبر الرسمي|"
                                        r"منسوب لنفس|بياكد نفس البيان", ctx))
        claims_independent = bool(re.search(r"مصدرين مستقل|مصدران مستقل|تأكيد مستقل|تأكيدًا مستقل|"
                                            r"مستقلين|مستقلان", ctx))
        if len(pubs) < 2 and not (len(srcs) >= 2 and disclosed_same):
            bad.append("sources_below_two")
        if len(srcs) >= 2 and disclosed_same and claims_independent:
            bad.append("claims_independence_but_same_statement")
        # ٢٩/١٢ (main ١٦:٠٦): سجل بمصادر أجنبية وعنوان عربي — مقارنة العنوان العربي
        # بنصوص إنجليزية بترجع صفر دايمًا. لو السجل معاه title_en بنقارن بيه.
        _te = body.get("title_en") or ""
        # ٣٠/١٢ ٠٢:٣٤ (main): مسطرة «نفس الحدث» المكتوبة (الفاعل · الفعل · المكان · الزمن)
        # بقت مسار تاني جنب القديم، مش بديل: v2 بيقارن توكنات من الروابط (والعربية
        # percent-encoded فبتفشل)، وv3 بيقارن عناوين المصادر بعد تطبيع عربي.
        # اللي كان بيعدّي بيفضل يعدّي، واللي عدّى بالتعريف بيدخل من v3.
        _se_ok = len(srcs) < 2 or same_event_ok(body.get("title") or "", srcs)
        if not _se_ok:
            try:
                _se_ok = same_event_v3_ok(body.get("title") or "", srcs)
            except Exception as _e:  # noqa: BLE001
                print("::warning::same_event_v3 مش اشتغلت: %s" % type(_e).__name__)
        if not _se_ok and _te and not any(is_arabic_source(x) for x in srcs):
            _se_ok = same_event_ok(_te, srcs)
        if not _se_ok:
            bad.append("sources_not_same_event")
        if q:
            def _u(u):
                return urllib.parse.unquote((u or "").split("?")[0]).rstrip("/")
            verified = {_u(s.get("url")) for s in ((q["languages"].get(code) or {}).get("sources") or [])}
            if verified and not any(_u(s.get("url")) in verified for s in srcs):
                bad.append("sources_not_verified")
        angle = body.get("angle") or ""
        if len(angle) < 120:
            bad.append("no_own_angle")
        bchars = sum(len(x or "") for x in (body.get("body") or []))
        if bchars < DEPTH_FLOOR:
            bad.append("below_depth_floor:%d" % bchars)
        _q = body.get("quote") or {}
        # main, 2026-12-26 23:32: a quote is required only when a source actually carries one. A
        # gate that forces a quotation gets one invented, and an invented quote is the one mistake
        # nobody can walk back. A piece whose sources carry no direct statement says so in one line.
        if not _q.get("url"):
            _said = any(("اقتباس" in x or "تصريح" in x) and
                        ("مفيش" in x or "لا يوجد" in x or "من غير" in x)
                        for x in (body.get("body") or []))
            if not _said:
                bad.append("no_quote_link")
        if _q.get("text") and (not _q.get("lead") or not _q.get("meaning")):
            bad.append("quote_no_context")
        if code == "ar":
            dup = duplicate_of(rec, body.get("title") or "")
            if dup:
                bad.append("duplicate_of_published:" + dup)
        # ٣٠/١٢ ٠٢:١٠ (main): «الصفحة اتقرأت والجملة مش فيها» ≠ «الصفحة ما اتقرأتش كاملة».
        # الأول بيحجب (الاقتباس مش حقيقي)، والتاني بيطلب إعادة قراءة وما بيشيلش الصفحة.
        # الاتنين كانوا بيدّوا quote_not_verbatim، فقراءة قارئ مقتطعة شالت صفحتين
        # اقتباسهم موجود حرفيًا في الصفحة الكاملة.
        if QUOTE_AUDIT.get((slug, code, "quote")) == "NOT_FOUND":
            bad.append("quote_not_verbatim")
        elif QUOTE_AUDIT.get((slug, code, "quote")) == "unverified_fetch":
            bad.append("quote_unverified")
        # 2026-12-29 01:28 (main): «مقارناش» كان بيتحسب «نظيف». مصدر ما اتفتحش = مفيش فحص،
        # والجزء المقروء مش دليل إن المتن كله نظيف. الاتنين بيعدّوا من البوابة قبل كده،
        # فسبع مقالات على اللايف بمتن منقول ١٢–٢٥ كلمة والبوابة قالت سليمة.
        _bstat = QUOTE_AUDIT.get((slug, code, "body"))
        # 2026-12-29 05:50 (main): تلات حالات، مش حالتين.
        #   مفيش صف خالص      = مفيش حكم              → يتحجب (body_no_judgment)
        #   BODY_OVERLAP      = دليل إيجابي على نقل   → يتحجب (body_copied_from_source)
        #   partial/unchecked = المصدر مش بيتفتح     → ينشر، ويتعدّ، ويتسجل بالمصدر وسببه
        # «مش عارف» ≠ «وحش»: حجب صفحة لأن موقع تاني بيرجّع 403 تعطيل مش حماية، والغياب
        # (صف مش موجود) حاجة تانية خالص — ده اللي يتحجب.
        # ٢٩/١٢ (main ١٦:٠٦): سجل بلا مصدر عربي (مسموح بالشرط الجديد) مش بيتقارن
        # متنُه بأي مصدر عربي، فمفيش صف body خالص. الغياب هنا معناه «مفيش مصدر عربي نقارن بيه»
        # مش «مفيش فحص» — وده بالظبط حالة body_unchecked اللي بتنشر وتتسجّل.
        if _bstat is None and not any(is_arabic_source(x) for x in srcs):
            _bstat = "body_unchecked"
        # ٢٩/١٢ ١٩:٠٠ (main): قايمة بيضا مش سودا. القاعدة الدائمة: أي حالة جديدة تدخل
        # `_bstat` بتتحجب **تلقائيًا** لحد ما حد يضيفها هنا بقرار — القايمة البيضا هي
        # الافتراضي، مش الاستثناء. ده اللي منع التكرار ٨ مرات النهاردة. قبل كده كان بيتحجب على حالتين بس
        # (مفيش حكم / BODY_OVERLAP)، وأي حالة تانية — زي صفوف الـ`timeout` السبعة اللي
        # حلت محل ١٨٧ صف متن — كانت بتعدّي **نضيفة**. الحالة المجهولة مش نظافة.
        _BODY_JUDGED = ("body_clean", "body_clean_stored", "body_partial", "body_unchecked")
        if _bstat is None:
            bad.append("body_no_judgment")
        elif _bstat == "BODY_OVERLAP":
            bad.append("body_copied_from_source")
        # 2026-12-30 20:50 (main): مصدره محجوب ومعندوش بديل عربي مقروء تاني = يستنى.
        elif _bstat == "body_blocked_no_alternative":
            bad.append("body_blocked_source_no_alternative")
        elif _bstat not in _BODY_JUDGED:
            bad.append("body_status_unknown:" + str(_bstat))
        elif _bstat in ("body_partial", "body_unchecked"):
            _row = QUOTE_AUDIT_ROWS.get((slug, code, "body")) or {}
            _errs = _row.get("fetch_errors") or {}
            BODY_UNREADABLE[(slug, code)] = {
                "status": _bstat,
                "url": next(iter(_errs), "") or (_row.get("found_in") or ""),
                "reason": next(iter(_errs.values()), "") or "",
                "declared": _row.get("sources_declared"),
                "fetched": _row.get("sources_fetched"),
            }
        tr = body.get("translation_of") or {}
        if (body.get("quote") or {}).get("translated") and not tr.get("url"):
            bad.append("translation_not_declared")
        if tr.get("url") and tr["url"] not in {s.get("url") for s in srcs}:
            bad.append("translation_source_not_cited")
        if code != "ar" and body.get("translated_from_ar") is True:
            bad.append("translated_not_written")
        langs_out[code] = bad
    # UPDATE (main، ٢٦/١٢): رقم جديد على حدث اتغطى قبل كده بيفكّ sources_not_same_event لوحده،
    # وبشرط إن الرقم مش موجود في السجل القديم وفي العنوان والليد ومصدره من مصادر السجل.
    if "sources_not_same_event" in (langs_out.get("ar") or []):
        _up, _why = update_ok(rec)
        if _up:
            langs_out["ar"] = [x for x in langs_out["ar"] if x != "sources_not_same_event"]
            rec["_update"] = _up
        else:
            rec["_update_blocked"] = _why
    publishable = [c for c, bad in langs_out.items() if not bad]
    if "ar" not in publishable:
        # 2026-12-29 02:01 (main): الملصق العام كان بيغطي على السبب الحقيقي. سجل مرفوض
        # بـbody_copied_from_source كان بيطلع no_arabic_page، فسجلين اتصنّفوا غلط.
        # الملصق العام بيتحط بس لما مفيش أسباب لغوية خالص.
        if not (langs_out.get("ar") or []):
            problems.append("no_arabic_page")
    return problems, langs_out


def page_url(slug, lang):
    return BASE + "/" + slug + "/" if lang == "ar" else BASE + "/" + slug + "/" + lang + "/"


def render_jsonld(rec, body, lang, alt_urls):
    url = page_url(rec["slug"], lang)
    ld = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": body["title"][:110],
        "description": body.get("dek") or "",
        "inLanguage": lang,
        "datePublished": rec.get("first_published_at") or rec.get("published_at"),
        "dateModified": rec.get("published_at"),
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "isAccessibleForFree": True,
        "publisher": {"@type": "Organization", "name": BRAND, "url": BASE + "/"},
        "author": {"@type": "Organization", "name": BRAND, "url": BASE + "/"},
        "isBasedOn": [s.get("url") for s in (body.get("sources") or []) if s.get("url")],
    }
    if body.get("event_at"):
        ld["about"] = {"@type": "Thing", "name": body.get("about") or body["title"]}
    if body.get("quote"):
        q = body["quote"]
        ld["citation"] = {"@type": "CreativeWork", "name": q.get("outlet") or "", "url": q.get("url")}
    if rec.get("image"):
        ld["image"] = [rec["image"]["src"]]
    return json.dumps(ld, ensure_ascii=False)


def ar_clock(hhmm):
    """«18:10» → «٦:١٠ م» — توقيت القاهرة زي ما هو مكتوب في السجل، للعرض بس."""
    try:
        h, m = [int(x) for x in str(hhmm).split(":")[:2]]
    except Exception:
        return str(hhmm)
    return "%d:%02d %s" % (h % 12 or 12, m, "ص" if h < 12 else "م")


def render_updates_block(ups, code):
    """بلوك «تحديثات» فوق المتن (أمر main، ٢٨/١٢ ١٨:١٢).

    الأحدث فوق، كل تحديث بسطر واحد + وقته + مصدره. البلوك ما بياخدش أكتر من
    ٤ سطور قبل لينك «اقرأ التفاصيل»، والأقدم بيتلم في <details> تحته.
    """
    if not ups:
        return ""
    ar = code == "ar"
    head = "تحديثات" if ar else "Updates"
    more = "تحديثات أقدم" if ar else "Older updates"
    link = "اقرأ التفاصيل" if ar else "Read the full story"

    def _li(u):
        src = u.get("source") or ""
        return ('<li><time>%s</time> <b>%s</b> %s%s</li>\n' % (
            esc(ar_clock(u.get("at") or "")), esc(u.get("line") or ""), esc(u.get("text") or ""),
            (' <span class="usrc">%s</span>' % esc(src)) if src else ""))

    shown = "".join(_li(u) for u in ups[:4])
    rest = "".join(_li(u) for u in ups[4:])
    extra = ('<details class="umore"><summary>%s</summary><ul>%s</ul></details>\n' % (esc(more), rest)
             if rest else "")
    return ('<section class="updates"><h2>%s</h2><ul>%s</ul>%s'
            '<a class="umorelink" href="#story">%s</a></section>\n' % (esc(head), shown, extra, esc(link)))


def render_page(rec, code, all_langs, feed_stamp):
    body = rec["langs"][code]
    rtl = LANG_DIR[code] == "rtl"
    url = page_url(rec["slug"], code)
    others = [c for c in all_langs if c != code]
    alts = "".join(
        '<link rel="alternate" hreflang="%s" href="%s">\n' % (c, page_url(rec["slug"], c))
        for c in all_langs
    ) + '<link rel="alternate" hreflang="x-default" href="%s">\n' % page_url(rec["slug"], "ar")

    icon, field_ar = FIELDS.get(rec.get("field"), ("📰", "خبر"))
    ui = UI.get(code, UI["en"])
    field_label = field_ar if code == "ar" else FIELD_EN.get(rec.get("field"), "News")
    when = "%s · %s %s" % (local_date(rec.get("published_at"), code),
                            local_time(rec.get("published_at")), ui["byline"])
    img = rec.get("image") or {}
    vid = rec.get("video") or {}

    parts = []
    parts.append("""<!DOCTYPE html>
<html lang="%(lang)s" dir="%(dir)s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s · %(brand)s</title>
<meta name="description" content="%(dek)s">
<link rel="canonical" href="%(url)s">
%(alts)s<meta property="og:type" content="article">
<meta property="og:title" content="%(title)s">
<meta property="og:description" content="%(dek)s">
<meta property="og:url" content="%(url)s">
<meta property="og:site_name" content="%(brand)s">
<meta property="og:locale" content="%(lang)s">
%(ogimage)s<meta name="twitter:card" content="summary_large_image">
<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="stylesheet" href="../style.css">
<script type="application/ld+json">%(ld)s</script>
</head>
<body>
<header class="top"><div class="wrap">
  <a class="brand" href="../">%(brand)s</a>
  <span class="stamp">%(field)s · %(when)s</span>
</div></header>
<main class="wrap article">
""" % {
        "lang": code, "dir": "rtl" if rtl else "ltr",
        "title": esc(body["title"]), "brand": BRAND,
        "dek": esc(body.get("dek") or ""), "url": url, "alts": alts,
        "ogimage": ('<meta property="og:image" content="%s">\n' % esc(img.get("src"))) if img.get("src") else "",
        "ld": render_jsonld(rec, body, code, all_langs),
        "field": "%s %s" % (icon, field_label),
        "when": esc(when),
    })

    if vid.get("id"):
        parts.append("""  <figure class="video">
    <iframe src="https://www.youtube-nocookie.com/embed/%(id)s" title="%(t)s" loading="lazy"
      allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>
    <figcaption>%(cap)s <a href="%(churl)s" rel="noopener">%(chname)s</a></figcaption>
  </figure>
""" % {"id": esc(vid["id"]), "t": esc(body["title"]), "churl": esc(vid.get("channel_url") or ""),
       "chname": esc(vid.get("channel") or ""),
       "cap": esc(vid.get("caption") or "فيديو من قناتنا على يوتيوب عن الموضوع نفسه:")})

    parts.append('  <h1>%s</h1>\n' % esc(body["title"]))
    if body.get("dek"):
        parts.append('  <p class="dek">%s</p>\n' % esc(body["dek"]))
    n_src_page = len({eTLD1(s.get("url") or "") for s in body.get("sources") or []})
    if code == "ar":
        src_label = ar_count(n_src_page, ui["sources_one"], ui["sources_few"], ui["sources_many"])
    else:
        src_label = ui["sources_one"] if n_src_page == 1 else ("%d %s" % (n_src_page, ui["sources_many"]))
    parts.append('  <p class="meta">%s · <span class="srccount">%s</span></p>\n'
                 % (esc(when), esc(src_label)))

    # 2026-12-29 (main): علامة «المصدر الأساسي مش متاح للقراءة» لازم تبان للقارئ،
    # مش في ملف الفحص بس. الشرط اللي طلبه: صف المتن في quote-audit.json عليه
    # unverified (مصدر واحد على الأقل من المُعلَن ما اتفتحش).
    # سطر واحد صغير تحت العنوان بنفس نمط .meta — مش بانر ومش صندوق تحذير.
    # ٢٩/١٢ ٢٠:٤٤ (main): «المصدر الأساسي» كانت ممكن تكون غلط — البيانات بتقول «واحد من
    # المُعلَن ما اتفتحش»، مش بالضرورة الأساسي. الدقة أهم من الوضوح لما الوضوح بيكذب.
    _unread = {"ar": "مصدر من المصادر المعلنة مش متاح للقراءة من هنا.",
               "en": "One of the declared sources could not be read from here."}
    # ٢٩/١٢ ٢٠:٣٥: الشرط بقى على العدّادين مش على حقل `unverified` — الحقل ده لسه
    # مش موجود في ملف الفحص (٠ صف فيه المفتاح، اتأكدت بالعدّ)، لأنه بيتكتب في الدورة
    # الجاية بس. العدّادين موجودين النهاردة، والمعنى واحد بالحرف:
    # unverified = bool(declared) and len(texts) < len(declared)  ==  fetched < declared
    # ٢٩/١٢ ٢٠:٤٢: `slug` مش موجود في سكوب render_page — المتغير اسمه rec["slug"].
    # الـdiff الأصلي كان بيرمي NameError على كل صفحة، يعني البناء كله كان بيقع.
    _brow = QUOTE_AUDIT_ROWS.get((rec.get("slug"), code, "body")) or {}
    _decl, _fetch = int(_brow.get("sources_declared") or 0), int(_brow.get("sources_fetched") or 0)
    if _decl and _fetch < _decl:
        parts.append('  <p class="meta">%s</p>\n' % esc(_unread.get(code, _unread["en"])))

    tr = body.get("translation_of") or {}
    if tr.get("url"):
        tr_txt = ("الصفحة دي مكتوبة بالعربي من تقرير %s بالإنجليزية — الأصل: "
                  % esc(tr.get("outlet") or "")) if code == "ar" else \
                 ("This page is written from the %s report in its original language — source: "
                  % esc(tr.get("outlet") or ""))
        parts.append('  <p class="meta transnote">%s<a href="%s" rel="nofollow noopener">%s</a></p>\n'
                     % (tr_txt, esc(tr["url"]), esc(tr.get("outlet") or tr["url"])))

    def _photo_block():
        if not img.get("src"):
            return ""
        img_alt = (img.get("alt_i18n") or {}).get(code) or img.get("alt") or ""
        img_credit = (img.get("credit_i18n") or {}).get(code) or img.get("credit") or ""
        cap = ("%(credit)s · <a href=\"%(page)s\" rel=\"noopener nofollow\" target=\"_blank\">المصدر</a>"
               if TEMPLATE == "new" else
               "%(alt)s — %(credit)s · <a href=\"%(page)s\" rel=\"noopener nofollow\" target=\"_blank\">%(license)s</a>")
        return ("""  <figure class="photo">
    <img src="%(src)s" alt="%(alt)s" loading="lazy">
    <figcaption>""" + cap + """</figcaption>
  </figure>
""") % {"src": esc(img["src"]), "alt": esc(img_alt), "credit": esc(img_credit),
       "page": esc(img.get("source_page") or img.get("src")), "license": esc(img.get("license") or "")}

    if TEMPLATE == "new":
        parts.append(_photo_block())

    _ups = body.get("updates") or []
    if _ups:
        parts.append(render_updates_block(_ups, code))
    for _i, para in enumerate(body.get("body") or []):
        parts.append("  <p%s>%s</p>\n" % (' id="story"' if _i == 0 else "", esc(para)))
        if _i == 1:
            parts.append(article_ad())
    if TEMPLATE != "new":
        parts.append(_photo_block())

    if body.get("numbers"):
        parts.append('  <div class="numbers"><h2>%s</h2><table>\n' % esc(ui["numbers"]))
        for n in body["numbers"]:
            parts.append("    <tr><th>%s</th><td>%s</td></tr>\n" % (esc(n.get("label")), esc(n.get("value"))))
        parts.append("  </table></div>\n")

    q = body.get("quote") or {}
    if q.get("text"):
        if q.get("lead"):
            parts.append('  <p class="qlead">%s</p>\n' % esc(q["lead"]))
        parts.append("""  <blockquote class="quote">
    <p>«%(t)s»</p>
    <footer>%(who)s — <a href="%(url)s" rel="noopener nofollow" target="_blank">%(outlet)s</a></footer>
  </blockquote>
""" % {"t": esc(q["text"]), "who": esc(q.get("speaker") or ""), "url": esc(q.get("url")),
       "outlet": esc(q.get("outlet") or "")})
        if q.get("meaning"):
            parts.append('  <p class="qmean">%s</p>\n' % esc(q["meaning"]))

    if body.get("angle"):
        angle_head = (ui["angle"] % BRAND) if code == "ar" else ui["angle"]
        parts.append('  <section class="angle"><h2>%s</h2><p>%s</p></section>\n'
                     % (esc(angle_head), esc(body["angle"])))

    if body.get("context"):
        parts.append('  <section class="context"><h2>%s</h2>' % esc(ui["context"]))
        for para in body["context"]:
            parts.append("<p>%s</p>" % esc(para))
        parts.append("</section>\n")

    parts.append(ART_AD_SCRIPT)
    parts.append('  <section class="sources"><h2>%s</h2><ul>\n' % esc(ui["sources"]))
    for s in body.get("sources") or []:
        parts.append('    <li><a href="%s" rel="noopener nofollow" target="_blank">%s</a> <span class="dim">%s</span></li>\n'
                     % (esc(s.get("url")), esc(s.get("title") or s.get("outlet") or ""), esc(s.get("outlet") or "")))
    parts.append("  </ul></section>\n")

    if others:
        parts.append('  <nav class="langs"><span>%s</span> ' % esc(ui["langs_nav"]))
        def _alt_href(c):
            return "../" if c == "ar" else "../%s/" % c
        parts.append(" · ".join('<a href="%s" hreflang="%s" lang="%s">%s</a>'
                                % (_alt_href(c), c, c, LANG_NAMES[c]) for c in others))
        parts.append("</nav>\n")

    parts.append("""</main>
<footer class="bottom"><div class="wrap">
  <p>%(foot)s</p>
  <p><a href="%(home)s">%(home_label)s</a> · <a href="%(about)s">%(about_label)s</a> · <a href="%(author)s">%(author_label)s</a> · <a href="/properties/">فهرس المواقع</a></p>
</div></footer>

<script src="/i18n.js" defer></script>
<script src="/ow-rand.js" defer></script>

<div class="blog-links" style="margin:26px 0 0;padding:16px 18px;border:1px solid rgba(255,255,255,.14);border-radius:14px;text-align:center;font-size:15px;line-height:1.9">   <span style="opacity:.75">المدونة:</span>   <a href="https://ala-ras-kol-daqiqa.blogspot.com/" rel="noopener">المدونة</a> · <a href="https://ala-ras-kol-daqiqa.blogspot.com/p/blog-page.html" rel="noopener">عن المدونة</a> · <a href="https://ala-ras-kol-daqiqa.blogspot.com/p/blog-page_25.html" rel="noopener">اتصل بنا</a> </div> 
</body></html>
""" % {"brand": BRAND,
       "foot": ("صفحة لكل خبر مهم، مكتوبة بالعربي أول، بمصادرها وزاويتنا." if code == "ar" else
                "Every story gets a page: Arabic first, then the languages that clear the same gate."),
       "home": "../" if code == "ar" else "../../",
       "home_label": "الصفحة الرئيسية" if code == "ar" else "Front page",
       "about": "../about.html" if code == "ar" else "../../about.html",
       # ٢٩/١٢: صفحة المحرر المسؤول كانت يتيمة — about.html مش في الخريطة، فكل لينكاتها
       # ما بتتحسبش. الربط من فوتر المقال (وهو في الخريطة) بيخليها موصولة من كل صفحة.
       "author": "../author/mohamed-salah/" if code == "ar" else "../../author/mohamed-salah/",
       "author_label": "المحرر المسؤول" if code == "ar" else "Responsible editor",
       "about_label": "عن الموقع" if code == "ar" else "About"})
    return "".join(parts)


ROUNDUP_KIND = "roundup"


def gate_roundup(rec, verified_urls):
    """A daily roundup publishes only if every entry is sourced and the page holds up."""
    problems = []
    items = rec.get("items") or []
    if not items:
        problems.append("roundup_empty")
    ar = (rec.get("langs") or {}).get("ar") or {}
    if not ar.get("title") or len(norm_words(ar.get("title") or "")) < 3:
        problems.append("no_title")
    img = rec.get("image") or {}
    if not img.get("license"):
        problems.append("no_licensed_image")
    else:
        src = img.get("src") or ""
        chk = IMAGE_CHECK.get(src) or check_image(src)
        IMAGE_CHECK[src] = chk
        if not chk.get("ok"):
            problems.append("image_unreachable:%s:%s" % (chk.get("status") or 0,
                                                         chk.get("why") or "?"))
    pubs = set()
    total = 0
    for i, it in enumerate(items):
        tag = it.get("slug") or ("item%d" % (i + 1))
        if len(norm_words(it.get("title") or "")) < 3:
            problems.append("item_title_too_short:" + tag)
        line = it.get("line") or ""
        total += len(line)
        if len(line) < 80:
            problems.append("item_line_too_short:" + tag)
        # a story that already has its own page must not be repeated here: the
        # roundup is the rescue bucket for stories with no page, not a second URL
        # for the same story.
        tt = _toks(it.get("title") or "")
        if tt and any(slug != rec.get("slug") and toks == tt
                      for (slug, _at, toks) in PUBLISHED_TITLES):
            problems.append("item_already_published:" + tag)
        u = urllib.parse.unquote((it.get("source_url") or "").split("?")[0]).rstrip("/")
        if not u:
            problems.append("item_no_source:" + tag)
        elif verified_urls and u not in verified_urls:
            problems.append("item_source_not_verified:" + tag)
        pubs.add(publisher(it.get("source_url") or ""))
    pubs.discard("")
    if len(items) >= 2 and len(pubs) < 2:
        problems.append("sources_below_two")
    if total < 240:
        problems.append("roundup_too_thin:%d" % total)
    if duplicate_of(rec, ar.get("title") or ""):
        problems.append("duplicate_of_published")
    return problems


def render_roundup(rec, feed_stamp):
    """One page a day: short stories that did not earn a URL of their own."""
    ar = rec["langs"]["ar"]
    url = BASE + "/" + rec["slug"] + "/"
    img = rec.get("image") or {}
    q = ar.get("quote") or {}
    items = rec.get("items") or []
    out = ["""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s · %(brand)s</title>
<meta name="description" content="%(dek)s">
<link rel="canonical" href="%(url)s">
<meta property="og:type" content="article">
<meta property="og:title" content="%(title)s">
<meta property="og:description" content="%(dek)s">
<meta property="og:url" content="%(url)s">
<meta property="og:site_name" content="%(brand)s">
<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="stylesheet" href="../style.css">
</head>
<body>
<header class="top"><div class="wrap">
  <a class="brand" href="../">%(brand)s</a>
  <span class="stamp">🗂️ راوند أب · %(when)s</span>
</div></header>
<main class="wrap article">
  <h1>%(title)s</h1>
  <p class="dek">%(dek)s</p>
  <p class="meta">%(when)s · <span class="srccount">%(srclabel)s</span></p>
""" % {"title": esc(ar.get("title") or ""), "brand": BRAND, "url": url,
       "dek": esc(ar.get("dek") or ""), "when": esc(local_date(rec.get("published_at"), "ar")),
       "srclabel": ar_count(len({publisher(i.get("source_url") or "") for i in items} - {""}),
                            "مصدر واحد", "مصادر", "مصدرًا")}]

    if img.get("src"):
        out.append("""  <figure class="photo">
    <img src="%(src)s" alt="%(alt)s" loading="lazy" width="880">
    <figcaption><a href="%(page)s" rel="noopener nofollow" target="_blank">%(outlet)s</a> — صورة الناشر</figcaption>
  </figure>
""" % {"src": esc(img["src"]), "alt": esc(img.get("alt") or ""),
       "page": esc(img.get("source_page") or ""),
       "outlet": esc((img.get("credit") or "").split("—")[0].strip())})

    for it in items:
        out.append("""  <section class="ritem">
    <h2><a href="%(u)s" rel="noopener nofollow" target="_blank">%(t)s</a></h2>
    <p>%(line)s</p>
    <p class="rmsg"><span class="dim">المصدر:</span> <a href="%(u)s" rel="noopener nofollow" target="_blank">%(outlet)s</a></p>
  </section>
""" % {"u": esc(it.get("source_url") or ""), "t": esc(it.get("title") or ""),
       "line": esc(it.get("line") or ""), "outlet": esc(it.get("outlet") or publisher(it.get("source_url") or ""))})

    if q.get("text"):
        out.append("""  <blockquote class="quote">
    <p>%(text)s</p>
    <footer>%(speaker)s — <a href="%(u)s" rel="noopener nofollow" target="_blank">%(outlet)s</a></footer>
  </blockquote>
  <p class="qlead">%(lead)s</p>
  <p class="qmean">%(meaning)s</p>
""" % {"text": esc(q.get("text") or ""), "speaker": esc(q.get("speaker") or ""),
       "u": esc(q.get("url") or ""), "outlet": esc(q.get("outlet") or ""),
       "lead": esc(q.get("lead") or ""), "meaning": esc(q.get("meaning") or "")})

    out.append('  <section class="sources"><h2>المصادر</h2><ul>\n')
    for src in (ar.get("sources") or []):
        out.append('    <li><a href="%s" rel="noopener nofollow" target="_blank">%s</a> <span class="dim">%s</span></li>\n'
                   % (esc(src.get("url") or ""), esc(src.get("title") or ""), esc(src.get("outlet") or "")))
    out.append("""  </ul></section>
  <p class="back"><a href="../">→ كل الصفحات</a></p>
</main>
<footer class="bottom"><div class="wrap">
  <p>%(brand)s · راوند أب يومي: القصص اللي عدّت البوابة لكن مش كفاية لصفحة لوحدها.</p>
</div></footer>

<script src="/i18n.js" defer></script>
<script src="/ow-rand.js" defer></script>

<div class="blog-links" style="margin:26px 0 0;padding:16px 18px;border:1px solid rgba(255,255,255,.14);border-radius:14px;text-align:center;font-size:15px;line-height:1.9">   <span style="opacity:.75">المدونة:</span>   <a href="https://ala-ras-kol-daqiqa.blogspot.com/" rel="noopener">المدونة</a> · <a href="https://ala-ras-kol-daqiqa.blogspot.com/p/blog-page.html" rel="noopener">عن المدونة</a> · <a href="https://ala-ras-kol-daqiqa.blogspot.com/p/blog-page_25.html" rel="noopener">اتصل بنا</a> </div> 
</body></html>
""" % {"brand": BRAND, "author_url": BASE + "/author/mohamed-salah/"})
    return "".join(out)


def image_kind(url):
    """photo or graphic? A company logo on a flat background is a weak lead image:
    it has almost no edges and very few colours. Cached in data/image-kinds.json."""
    if not url:
        return None
    p = os.path.join(HERE, "data", "image-kinds.json")
    try:
        cache = json.load(open(p, encoding="utf-8"))
    except Exception:
        cache = {}
    if url in cache:
        return cache[url]
    kind = None
    try:
        from PIL import Image
        import io
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; ala-ras-kol-daqiqa/1.0)"})
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read()
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        im.thumbnail((200, 200))
        w, h = im.size
        px = list(im.getdata())
        n = float(len(px) or 1)
        uniq = len({(a // 24, b // 24, c // 24) for a, b, c in px})
        g = list(im.convert("L").getdata())
        edges = 0
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                i = y * w + x
                if abs(g[i] - g[i - 1]) > 28 or abs(g[i] - g[i - w]) > 28:
                    edges += 1
        kind = "photo" if (edges / n >= 0.06 and uniq >= 60) else "graphic"
    except Exception:
        kind = None
    if kind:
        cache[url] = kind
        try:
            json.dump(cache, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception:
            pass
    return kind


DEMO_AD = os.environ.get("RASDAQ_DEMO_AD") == "1"

AD_SCRIPT = """<script>
(function(){
  var lead=document.querySelector('.lead'); if(!lead) return;
  var slot=lead.querySelector('.adslot'); if(!slot) return;
  var unit=slot.querySelector('.adunit');
  var forced=/[?&]noad=1/.test(location.search);
  function drop(){
    if(slot.parentNode) slot.parentNode.removeChild(slot);
    lead.classList.add('noad');
  }
  function hasFill(){ return unit && unit.children.length>0; }
  function tallEnough(){ return unit && unit.offsetHeight>=60; }
  function first(){
    if(forced || !hasFill()){ drop(); return; }
    setTimeout(second,5200);
  }
  function second(){
    if(forced || !hasFill() || !tallEnough()) drop();
  }
  function start(){ setTimeout(first,1200); }
  if(document.readyState==='complete') start();
  else window.addEventListener('load',start);
})();
</script>
"""


AD_KEY = "8447dd9fe112fc63f9d6cfebd56a6566"   # 2026-12-25: مفتاح Adsterra اتشال من الدومين بقرار main   # Adsterra 160x600 (unit 32971039) — the KEY, 32 hex
AD_W, AD_H = 160, 600


def ad_slot():
    """One vertical unit beside the lead story on wide screens: Adsterra 160x600,
    labelled, banner (never a popup). It removes itself from the page when the
    unit does not render, so no empty box is left behind."""
    # Adsterra off since 2026-12-25 (overlay "System Warning Detected" on 3/5 mobile loads at 390px;
    # Adsterra spans 34 sites, so one Safe Browsing warning stops them all), confirmed by main 2026-12-26.
    # Monetag stays. No agent re-adds Adsterra without a new decision from the owner.

    return ''


ART_AD_KEY = "8447dd9fe112fc63f9d6cfebd56a6566"   # 2026-12-25: مفتاح Adsterra اتشال   # Adsterra 300x250 (unit 32725961) — the KEY, 32 hex


ART_AD_SCRIPT = """<script>
(function(){
  var box=document.querySelector('.ad-inline'); if(!box) return;
  var unit=box.querySelector('.adunit');
  function hide(){ if(box.parentNode) box.parentNode.removeChild(box); }
  function check(){
    if(!unit || unit.children.length===0 || unit.offsetHeight<40){ hide(); return; }
    setTimeout(function(){ if(!unit || unit.offsetHeight<40) hide(); }, 3000);
  }
  if(document.readyState==='complete') setTimeout(check,1200);
  else window.addEventListener('load',function(){ setTimeout(check,1200); });
})();
</script>
"""


def _check_ad_key(key, label):
    """An Adsterra key is 32 hex characters. A short number is a unit id and
    silently renders nothing, so refuse to build with one."""
    if not re.fullmatch(r"[0-9a-f]{32}", key or ""):
        raise SystemExit("AD KEY INVALID (%s): %r is not 32 hex chars - that is a unit id, not a key" % (label, key))
    return key


def article_ad():
    """One banner inside the article, after the second paragraph. Labelled, never
    above the headline and never inside a paragraph, and it hides itself when the
    unit does not render so the reader never sees an empty box."""
    # Adsterra off since 2026-12-25 (overlay "System Warning Detected" on 3/5 mobile loads at 390px;
    # Adsterra spans 34 sites, so one Safe Browsing warning stops them all), confirmed by main 2026-12-26.
    # Monetag stays. No agent re-adds Adsterra without a new decision from the owner.

    return ''


def css_version():
    try:
        with open(os.path.join(HERE, "style.css"), "rb") as f:
            return hashlib.sha1(f.read()).hexdigest()[:8]
    except Exception:
        return "1"


def load_scores():
    """slug -> trend score recorded when the story was published."""
    p = os.path.join(HERE, "data", "scores.json")
    try:
        with open(p, encoding="utf-8") as f:
            raw = json.load(f)
    except Exception:
        return {}
    out = {}
    for slug, v in (raw or {}).items():
        if isinstance(v, dict) and v.get("score") is not None:
            out[slug] = float(v["score"])
        elif isinstance(v, (int, float)):
            out[slug] = float(v)
    return out


def render_board(recs, feed_stamp, stats):
    """The front page: sections by field, newest first, time and source count on every item."""
    by_day = {}
    for rec in recs:
        day = (rec.get("published_at") or "")[:10]
        by_day.setdefault(day, []).append(rec)
    days = sorted(by_day.keys(), reverse=True)

    out = ["""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(brand)s — آخر الأخبار المشروحة بالعربي</title>
<meta name="description" content="كل خبر مهم، في صفحة واحدة: الحدث بالعربي، مصادره، اقتباس من ناشره، وخلفية وزاوية تحليلية. النشر آلي بعد بوابة جودة.">
<link rel="canonical" href="%(base)s/">
<link rel="alternate" type="application/rss+xml" title="%(brand)s" href="feed.xml">
<link rel="stylesheet" href="style.css?v=%(cssv)s">
<script type="application/ld+json">{"@context":"https://schema.org","@type":"WebSite","name":"%(brand)s","url":"%(base)s/","inLanguage":"ar"}</script>
</head>
<body>
<header class="top"><div class="wrap">
  <a class="brand" href="./">%(brand)s</a>
  <span class="stamp">آخر فيد من المحرّك %(stamp)s</span>
</div></header>
<main class="wrap">
  <p class="intro">صفحة لكل حدث يستاهل، مش لكل خبر. كل صفحة بتمر ببوابة: عنوان عربي حقيقي، مصدرين مستقلين على الأقل، مفيش تغطية سابقة عندنا، وزاوية مكتوبة عندنا. اللي ما يعدّيش البوابة ما ينشرش.</p>
""" % {"brand": BRAND, "base": BASE, "stamp": esc(feed_stamp), "cssv": css_version()}]

    if stats:
        out.append('  <p class="gatestats">آخر دورة: %s مرشح في الفيد، %s عدّوا بوابة اللغة العربية، %s جديدة.</p>\n'
                   % (esc(str(stats.get("candidates_in"))), esc(str(stats.get("passed_ar"))),
                      ar_count(int(stats.get("published_now") or 0), "صفحة واحدة", "صفحات", "صفحة")))

    if TEMPLATE == "old":
        for day in days[:7]:
            out.append('  <h2 class="day">%s</h2>\n' % esc(ar_day(day)))
            for rec in sorted(by_day[day], key=lambda r: r.get("published_at") or "", reverse=True):
                body = rec["langs"]["ar"]
                icon, field_ar = FIELDS.get(rec.get("field"), ("📰", "خبر"))
                n_src = len({eTLD1(s.get("url") or "") for s in body.get("sources") or []})
                t = (rec.get("published_at") or "")[11:16]
                langs = [c for c in (rec.get("langs") or {})]
                out.append("""  <article class="card">
    <a class="cardlink" href="%(slug)s/">
    <h3>%(title)s</h3>
    <p class="sum">%(dek)s</p>
    <p class="meta"><span class="field">%(icon)s %(field)s</span> · <time datetime="%(iso)s">%(time)s</time> · <span class="srccount">%(srclabel)s</span>%(langs)s</p>
    </a>
  </article>
""" % {"slug": esc(rec["slug"]), "title": esc(body["title"]), "dek": esc(body.get("dek") or ""),
       "icon": icon, "field": field_ar, "time": esc(t), "iso": esc(rec.get("published_at") or ""),
       "srclabel": ar_count(n_src, "مصدر واحد", "مصادر", "مصدرًا"),
       "langs": (" · " + "، ".join(LANG_NAMES[c] for c in langs if c != "ar")) if len(langs) > 1 else ""})
    lead_done = True
    if TEMPLATE == "new":
        # The front page is a trend board, not an archive: highest score first,
        # whatever day it went out. Pages with no recorded score (older than the
        # engine snapshots we can still read) fall in below, newest first.
        scores = load_scores()
        def _key(r):
            sc = scores.get(r.get("slug"))
            return (1 if sc is not None else 0, sc if sc is not None else 0,
                    r.get("published_at") or "")
        ordered = sorted(recs, key=_key, reverse=True)

        def _card(rec, lead=False):
            body = rec["langs"]["ar"]
            icon, field_ar = FIELDS.get(rec.get("field"), ("📰", "خبر"))
            n_src = len({eTLD1(s.get("url") or "") for s in body.get("sources") or []})
            t = (rec.get("published_at") or "")[11:16]
            langs = [c for c in (rec.get("langs") or {})]
            img = rec.get("image") or {}
            sc = scores.get(rec.get("slug"))
            trend = (' · <span class="trend">ترند %s</span>' % esc("%.1f" % sc)) if sc is not None else ""
            meta = ('<time datetime="%s">%s</time> · <span class="srccount">%s</span>%s%s'
                    % (esc(rec.get("published_at") or ""), esc(t),
                       ar_count(n_src, "مصدر واحد", "مصادر", "مصدرًا"),
                       (" · " + "، ".join(LANG_NAMES[c] for c in langs if c != "ar")) if len(langs) > 1 else "",
                       trend))
            if lead:
                return """  <article class="lead">
    <div>
      <p class="kicker">%(field)s</p>
      <a href="%(slug)s/"><h2>%(title)s</h2></a>
      <p class="sum">%(dek)s</p>
      <p class="meta">%(meta)s</p>
    </div>
%(ad)s%(fig)s  </article>
""" % {"slug": esc(rec["slug"]), "title": esc(body["title"]), "dek": esc(body.get("dek") or ""),
       "field": esc(field_ar), "meta": meta,
       "ad": ad_slot(),
       "fig": ('    <figure><a href="%s/"><img src="%s" alt="%s" loading="lazy"></a>'
               '<figcaption>%s</figcaption></figure>\n'
               % (esc(rec["slug"]), esc(img.get("src") or ""), esc(img.get("alt") or ""),
                  esc(img.get("credit") or ""))) if img.get("src") else ""}
            return """  <article class="card">
    <a href="%(slug)s/">
%(thumb)s    <h3>%(title)s</h3>
    <p class="sum">%(dek)s</p>
    <p class="meta"><span class="field">%(field)s</span> · %(meta)s</p>
    </a>
  </article>
""" % {"slug": esc(rec["slug"]), "title": esc(body["title"]), "dek": esc(body.get("dek") or ""),
       "field": esc(field_ar), "meta": meta,
       "thumb": ('    <figure class="thumb"><img src="%s" alt="%s" loading="lazy"></figure>\n'
                 % (esc(img.get("src") or ""), esc(img.get("alt") or ""))) if img.get("src") else ""}

        # a trend board only shows stories whose trend number we actually have;
        # pages published before the engine kept a snapshot have no score and do
        # not belong in a list that claims to be ordered by trend
        scored = [r for r in ordered if scores.get(r.get("slug")) is not None]
        lead = next((r for r in scored
                     if image_kind((r.get("image") or {}).get("src")) == "photo"), None)
        if lead is None and scored:
            lead = scored[0]
        if lead is not None:
            out.append(_card(lead, lead=True))
        out.append('  <div class="cards">\n')
        for rec in scored:
            if rec is lead:
                continue
            out.append(_card(rec))
        out.append('  </div>\n')
        out.append(AD_SCRIPT)

    out.append("""</main>
<footer class="bottom"><div class="wrap">
  <p>%(brand)s · صفحات عربية أول، ومترجمة بلغات قنواتنا لما الخبر يستاهل. كل خبر مربوط بمصادره.</p>
  <p><a href="about.html">عن الموقع وقواعد النشر</a> · <a href="feed.xml">RSS</a> · <a href="sitemap.xml">خريطة الموقع</a> · <a href="%(author_url)s">المحرر المسؤول</a> · <a href="https://ala-ras-kol-daqiqa.blogspot.com/" rel="noopener">المدونة</a></p>
</div></footer>

<script src="/i18n.js" defer></script>
<script src="/ow-rand.js" defer></script>

<div class="blog-links" style="margin:26px 0 0;padding:16px 18px;border:1px solid rgba(255,255,255,.14);border-radius:14px;text-align:center;font-size:15px;line-height:1.9">   <span style="opacity:.75">المدونة:</span>   <a href="https://ala-ras-kol-daqiqa.blogspot.com/" rel="noopener">المدونة</a> · <a href="https://ala-ras-kol-daqiqa.blogspot.com/p/blog-page.html" rel="noopener">عن المدونة</a> · <a href="https://ala-ras-kol-daqiqa.blogspot.com/p/blog-page_25.html" rel="noopener">اتصل بنا</a> </div> 
</body></html>
""" % {"brand": BRAND, "author_url": BASE + "/author/mohamed-salah/"})
    return "".join(out)


def render_about(recs, stats):
    return """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>عن «%(brand)s» — قواعد النشر</title>
<meta name="description" content="قواعد النشر في «%(brand)s»: بوابة الجودة، المصادر، الاقتباس، الصور المرخّصة، والزاوية الخاصة.">
<link rel="canonical" href="%(base)s/about.html">
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="top"><div class="wrap"><a class="brand" href="./">%(brand)s</a></div></header>
<main class="wrap article">
<h1>عن «%(brand)s»</h1>
<p>«%(brand)s» موقع أخبار يشتغل من فيد محرّك الترندات اللي عندنا: المحرّك يشوف آلاف المرشحين كل دورة، ويفلتر، ويدمج نفس الخبر بلغتين في صف واحد، ويمنع تكرار العناوين. الموقع مش بيعيد أي من ده. الموقع بيعمل الحاجة اللي بعد كده: يقرر إذا كان الخبر يستاهل صفحة، ويكتبها.</p>
<h2>البوابة: امتى ينشر خبر؟</h2>
<ol>
<li><strong>عنوان عربي حقيقي.</strong> مفيش ترجمة آلية لعنوان أجنبي تتنشر كعنوان. لو مفيش عنوان عربي من مصدر عربي، المحرر بيكتبه.</li>
<li><strong>مصدرين مستقلين على الأقل</strong> على نفس الحدث، بلينكات، وبنطاقين مختلفين. بلغة الصفحة نفسها.</li>
<li><strong>مش متغطّي عندنا قبل كده:</strong> بنقارن بسجل المحرّك وبسجلنا.</li>
<li><strong>زاوية مكتوبة عندنا:</strong> تحليل أو ربط أو معنى للقارئ العربي، مش موجود في المصدر. مفيش زاوية = مفيش صفحة.</li>
<li><strong>اقتباس قصير منسوب</strong> لناشره، بلينك للمصدر — <strong>لما المصدر يكون فيه اقتباس</strong>. لو المصادر مبتقولش تصريحًا مباشرًا من شخص مسمّى، الصفحة بتقول ده في سطر صريح بدل ما يُخترع اقتباس.</li>
<li><strong>صور بترخيص:</strong> صورة بترخيص حر (ويكيميديا كومنز أو زيها) بنسبة وترخيص. لو مفيش صورة مرخّصة للحدث، بنولّد صورة ونكتب عليها إنها مولّدة وليست صورة الحدث. صور الناشرين ما بتستخدمش، ومفيش صورة مسحوبة من موقع تاني.</li>
</ol>
<h2>الفيديو</h2>
<p>لو عندنا فيديو على الموضوع في إحدى قنواتنا على يوتيوب، بيتحط في أول الصفحة مع لينك القناة. لو مفيش، بنستخدم تضمين رسمي من الناشر لو متاح، ومش بنعيد رفع فيديو حد.</p>
<h2>اللغات</h2>
<p>العربي الأول دايمًا. الصفحات بلغات تانية (إنجليزي، تركي، ألماني، إسباني، فرنسي) بتتنشر لما الخبر يعدّي نفس البوابة في اللغة دي: مصدرين مستقلين بينشروا باللغة دي، وزاوية مكتوبة للقارئ بتاعها مش ترجمة. لو لغة ما عدّتش، الخبر بيفضل عربي بس، وده مش نقص.</p>
<h2>الشفافية</h2>
<p>الاختيار والتجميع والكتابة آلية: مكتب تحرير بيشتغل بقواعد مكتوبة، ومفيش إنسان بيراجع كل صفحة قبل نشرها. اللي بيقف في الطريق بوابات آلية: الاقتباس لازم يكون موجود نصًا في مصدره، والصورة لازم تكون بترخيص حر أو مولّدة ومكتوب عليها إنها مولّدة، والصفحة لازم تعدّي فحص الطول والبنية. بعد النشر بيتعمل فحص تاني على الصفحة المخدومة نفسها. القرار التحريري بيتاخد بالقواعد دي وبيتسجل في سجل الخبر، وصاحب الموقع هو اللي بيضع القواعد وبيستقبل التصحيحات ويوقف أي صفحة.</p>
<p class="dim">إحصائيات آخر دورة: %(cand)s مرشح في الفيد، %(passed)s عدّوا بوابة العربي.</p>
</main>
<footer class="bottom"><div class="wrap"><p><a href="./">الصفحة الرئيسية</a></p></div></footer>

<script src="/i18n.js" defer></script>
<script src="/ow-rand.js" defer></script>

<div class="blog-links" style="margin:26px 0 0;padding:16px 18px;border:1px solid rgba(255,255,255,.14);border-radius:14px;text-align:center;font-size:15px;line-height:1.9">   <span style="opacity:.75">المدونة:</span>   <a href="https://ala-ras-kol-daqiqa.blogspot.com/" rel="noopener">المدونة</a> · <a href="https://ala-ras-kol-daqiqa.blogspot.com/p/blog-page.html" rel="noopener">عن المدونة</a> · <a href="https://ala-ras-kol-daqiqa.blogspot.com/p/blog-page_25.html" rel="noopener">اتصل بنا</a> </div> 
</body></html>
""" % {"brand": BRAND, "base": BASE,
       "cand": esc(str((stats or {}).get("candidates_in"))),
       "passed": esc(str((stats or {}).get("passed_ar")))}


def render_feed(recs):
    items = []
    for rec in recs[:30]:
        body = rec["langs"]["ar"]
        items.append("""  <item>
    <title>%s</title>
    <link>%s</link>
    <guid>%s</guid>
    <pubDate>%s</pubDate>
    <description>%s</description>
  </item>""" % (esc(body["title"]), page_url(rec["slug"], "ar"), page_url(rec["slug"], "ar"),
                email_date(rec.get("published_at")), esc(body.get("dek") or "")))
    return """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <title>%s</title><link>%s/</link><language>ar</language>
  <description>كل خبر مهم في صفحة: الحدث، مصادره، اقتباس، خلفية، وزاوية.</description>
%s
</channel></rss>
""" % (esc(BRAND), BASE, "\n".join(items))


def email_date(iso):
    try:
        d = dt.datetime.fromisoformat((iso or "").replace("Z", "+00:00"))
        return d.strftime("%a, %d %b %Y %H:%M:%S %z")
    except Exception:
        return ""


STATIC_PAGES = ("about.html", "contact.html", "privacy.html", "terms.html",
                "share-cards.html", "all/")


def _seo_pages_cfg():
    """إعدادات seo.json لكل صفحة، بالمسار النسبي.

    build_seo.py هو اللي بيطبّق الـrobots والـcanonical، والخريطة بتقرا نفس الملف عشان
    المولّدين ما يختلفوش على نفس الصفحة (main، ٣٠/١٢ ٠٢:٠٥).
    """
    try:
        with open(os.path.join(HERE, "tools", "seo.json"), encoding="utf-8") as fh:
            return ((json.load(fh) or {}).get("pages") or {})
    except (OSError, ValueError):
        return {}


def render_sitemap(recs):
    # الصفحات الثابتة لازم تكون في الخريطة: gate_sitemap بيعتبر أي صفحة بتتدفع
    # ومش في خريطة الموقع حاجز، وكانت ٥ صفحات بتوقف كل دفع.
    urls = ["%s/" % BASE] + ["%s%s" % (BASE, p) for p in STATIC_PAGES]
    for rec in recs:
        for code in (rec.get("langs") or {}):
            urls.append(page_url(rec["slug"], code))
    body = "".join(
        "  <url><loc>%s</loc>%s</url>\n" % (
            esc(u),
            ("<lastmod>%s</lastmod>" % (recs[0].get("published_at") or "")[:10]) if False else "")
        for u in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s</urlset>\n' % body)


def build_search_index(site_dir):
    """فهرس البحث — من الصفحات المبنية نفسها، مش من السجلات.

    ٣٠/١٢ (وكيل ١٣٨، معتمد من main): أي صفحة في الفهرس لازم تكون موجودة فعلًا على القرص،
    فالقياس والكتابة من نفس الشجرة. الفهرس بيتكتب في نفس خطوة sitemap.xml عشان ما ينساش.
    """
    import html as _html
    items = []
    for _root, _dirs, _files in os.walk(site_dir):
        if "index.html" not in _files:
            continue
        _rel = os.path.relpath(_root, site_dir)
        if _rel == ".":
            _url = "/"
        else:
            _parts = _rel.split(os.sep)
            if _parts[0] in ("search", "en", "trends", "sections", "qism", "all", "blogger"):
                continue
            _url = "/" + "/".join(_parts) + "/"
        try:
            _h = open(os.path.join(_root, "index.html"), encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        _t = re.search(r"<title[^>]*>(.*?)</title>", _h, re.S | re.I)
        _m = re.search(r"<main[^>]*>(.*?)</main>", _h, re.S | re.I)
        _txt = re.sub(r"<[^>]+>", " ", (_m.group(1) if _m else ""))
        _txt = re.sub(r"\s+", " ", _html.unescape(_txt)).strip()[:220]
        items.append({
            "u": _url,
            "t": _html.unescape(_t.group(1)).strip()[:120] if _t else "",
            "x": _txt,
        })
    return {"generated": _now_local().strftime("%Y-%m-%dT%H:%M"), "n": len(items), "items": items}


SEARCH_PAGE = """<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,follow">
<title>بحث · %(brand)s</title>
<style>body{font-family:system-ui,sans-serif;max-width:720px;margin:2rem auto;padding:0 1rem;line-height:1.7}
input{width:100%%;font-size:1.1rem;padding:.7rem;border:1px solid #bbb;border-radius:8px}
li{margin:.6rem 0}a{text-decoration:none}.x{color:#555;font-size:.9rem;display:block}
#s{color:#666;font-size:.9rem;margin:.6rem 0}</style></head><body>
<h1>بحث في الموقع</h1>
<input id="q" type="search" placeholder="اكتب كلمة…" autocomplete="off" autofocus>
<p id="s">الفهرس بيتحمّل أول ما تكتب.</p>
<ol id="r"></ol>
<p><a href="../">رجوع للرئيسية</a></p>
<script>
var IDX=null,LOADING=false;
function load(cb){
  if(IDX) return cb();
  if(LOADING) return;
  LOADING=true;
  fetch('../search-index.json').then(function(r){return r.json()}).then(function(d){
    IDX=d.items||[];document.getElementById('s').textContent='الفهرس: '+IDX.length+' صفحة';cb();
  }).catch(function(){document.getElementById('s').textContent='الفهرس ما اتحمّلش';});
}
function run(){
  var q=document.getElementById('q').value.trim();
  var out=document.getElementById('r');out.innerHTML='';
  if(q.length<2){return;}
  load(function(){
    var hits=IDX.filter(function(it){
      return (it.t+' '+it.x).toLowerCase().indexOf(q.toLowerCase())>=0;
    }).slice(0,20);
    document.getElementById('s').textContent=hits.length+' نتيجة';
    hits.forEach(function(it){
      var li=document.createElement('li');
      li.innerHTML='<a href="..'+it.u+'">'+it.t+'</a><span class="x">'+it.x.slice(0,120)+'</span>';
      out.appendChild(li);
    });
  });
}
var qi=document.getElementById('q');
qi.addEventListener('focus',function(){load(function(){});});
qi.addEventListener('input',run);
</script></body></html>
"""


def write_search(site_dir):
    """فهرس + صفحة بحث. الفهرس كسول: الصفحة بتقراه عند أول تركيز/كتابة، مش مع التحميل."""
    try:
        idx = build_search_index(site_dir)
        with open(os.path.join(site_dir, "search-index.json"), "w", encoding="utf-8") as _f:
            json.dump(idx, _f, ensure_ascii=False, separators=(",", ":"))
        _sd = os.path.join(site_dir, "search")
        os.makedirs(_sd, exist_ok=True)
        with open(os.path.join(_sd, "index.html"), "w", encoding="utf-8") as _f:
            _f.write(SEARCH_PAGE % {"brand": BRAND})
        print("search: فهرس %d صفحة · صفحة /search/" % idx["n"])
    except Exception as _se:  # noqa: BLE001
        print("::warning::search ما اتبناش: %s" % _se)


def inject_search_links(site_dir):
    """لينك البحث في كل صفحة HTML مبنيّة — بيتنادى آخر البناء.

    قبل كده كان جوه write_search، ففاتته ١٧ صفحة: الصفحات المسطّحة (all-pages.html
    وcredits.html وغيرها، لأن اللوب كان بيبص على index.html بس) والصفحات اللي
    بتتكتب بعده (كروت trends/ وshare-cards). اللف على كل .html آخر البناء بيغطيهم.
    """
    _n = 0
    for _root, _dirs, _files in os.walk(site_dir):
        for _f in _files:
            if not _f.endswith(".html"):
                continue
            _p = os.path.join(_root, _f)
            _rel = os.path.relpath(_p, site_dir)
            _depth = len(_rel.split(os.sep)) - 1
            try:
                _h = open(_p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            if 'class="searchlink"' in _h:
                continue
            _link = '<a class="searchlink" href="%ssearch/">بحث</a>' % ("../" * _depth)
            if "</header>" in _h:
                _nh = _h.replace("</header>", _link + "</header>", 1)
            elif "</body>" in _h:
                # صفحات مالهاش header (كروت trends/ وفهارس مسطّحة): اللينك قبل </body>
                _nh = _h.replace("</body>", _link + "</body>", 1)
            else:
                continue
            if _nh != _h:
                open(_p, "w", encoding="utf-8").write(_nh)
                _n += 1
    print("search-links: لينك في %d صفحة" % _n)
    return _n


# ---- «اقرأ كمان»: قاعدة لكل صفحة بلا لينك داخلي لمقال -------------------------
# 2026-12-30 (وكيل ١٣٨): ٨ كروت trends/ كانت dead-end — الزائر بيوصلها من الفيد
# ومالوش أي طريق لمقال حقيقي على الموقع. القاعدة: أي صفحة محتوى مفهرسة (مش صفحة
# سحب/تصحيح noindex) مالهاش ولا لينك داخلي لمقال موجود، تاخد بلوك «اقرأ كمان»
# بـ٣ مقالات موجودة، مختارة بتقاطع الكلمات مع عنوان الصفحة (نفس الموضوع).
_RA_IDF = {}
_RA_DF = {}
_RA_IDF_MAX = 5.0
_RA_MIN_SCORE = 4.0   # ≈ كلمة مشتركة نادرة واحدة على ٢٠٥ مقالات
_RA_INCLUDE_CARDS = True    # كروت trends/ — لينك بالـslug المطابق بس، من غير أي مطابقة كلمات
_RA_STOP = set((
    "من على في إلى عن مع هذا هذه ذلك تلك الذي التي الذين بعد قبل بين حيث كما لكن أو ثم قد كل "
    "بعض غير عند حتى منذ خلال دون ضد نحو حول بسبب وهو وهي ولا ما لا إن أن كان كانت يكون تكون "
    "هناك هنا الآن أيضا فقط أي عندما بينما عليه عليها إليه إليها منه منها له لها التى الذى الى "
    "او ايضا اكثر اقل جدا سوف تم لم لن هل كيف ماذا متى اين"
).split())


def _ra_words(text):
    t = (text or "").lower()
    for _a, _b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه"), ("ؤ", "و"), ("ئ", "ي")):
        t = t.replace(_a, _b)
    t = re.sub(r"[\u064B-\u0652\u0640]", "", t)
    return {w for w in re.findall(r"[\u0600-\u06FFA-Za-z0-9]{4,}", t) if w not in _RA_STOP}


def _ra_title(html):
    m = re.search(r"<title>([^<]*)</title>", html)
    t = (m.group(1) if m else "").split(" · ")[0].strip()
    m2 = re.search(r'<meta name="description" content="([^"]*)"', html)
    return t, (m2.group(1) if m2 else "")


def _ra_section(html):
    """القسم من الـcrumbs بس — أول لينك qism/ في الصفحة بيبقى منيو الهيدر (دايمًا tech)."""
    m = re.search(r'<p class="crumbs">(.*?)</p>', html, re.S)
    if not m:
        return ""
    m2 = re.search(r'href="\.\./qism/([^/"]+)/', m.group(1))
    return m2.group(1) if m2 else ""


def _ra_pages(site_dir):
    """(slug, rel_dir, html) لكل صفحة مقال على المستوى الأول — بدون صفحات noindex."""
    out = []
    skip = {"trends", "qism", "all", "search", "go", "en", "sections", "img", "data",
            "editorial", "editorial-retracted"}
    try:
        names = sorted(os.listdir(site_dir))
    except OSError:
        return out
    for n in names:
        d = os.path.join(site_dir, n)
        f = os.path.join(d, "index.html")
        if not os.path.isdir(d) or n in skip or not os.path.isfile(f):
            continue
        try:
            h = open(f, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        if "noindex" in h:
            continue
        out.append((n, n, h))
    return out


def _ra_internal_articles(html, rel_dir, articles):
    found = set()
    for href in re.findall(r'href="([^"]+)"', html):
        h = href.split("#")[0].split("?")[0]
        if not h or h.startswith(("http", "mailto:", "tel:", "//", "javascript:")):
            continue
        p = posixpath.normpath(posixpath.join(rel_dir, h))
        seg = p.split("/")[0]
        if seg in articles:
            found.add(seg)
    return found


def ensure_read_also(site_dir):
    """بلوك «اقرأ كمان» لأي صفحة محتوى مفهرسة بلا لينك داخلي لمقال."""
    arts = _ra_pages(site_dir)
    if not arts:
        return 0
    articles = {a[0] for a in arts}
    meta = {}
    for slug, rel, h in arts:
        t, d = _ra_title(h)
        meta[slug] = (_ra_words(t + " " + d), t, _ra_section(h))
    cards = []
    tdir = os.path.join(site_dir, "trends")
    if os.path.isdir(tdir):
        for n in sorted(os.listdir(tdir)):
            f = os.path.join(tdir, n, "index.html")
            if not os.path.isfile(f):
                continue
            try:
                h = open(f, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            if "noindex" in h:
                continue
            cards.append((n, os.path.join("trends", n), h))
    global _RA_IDF, _RA_IDF_MAX
    _N = max(1, len(meta))
    _df = {}
    for _w in meta.values():
        for _x in _w[0]:
            _df[_x] = _df.get(_x, 0) + 1
    global _RA_DF
    _RA_DF = _df
    _RA_IDF = {x: round(math.log(_N / c), 3) for x, c in _df.items()}
    _RA_IDF_MAX = round(math.log(_N / 1.0), 3)
    targets = [(slug, rel, h, True) for slug, rel, h in arts]
    if _RA_INCLUDE_CARDS:
        # كروت trends/ مستنية قرار main (عمق ولا noindex) — متتلمسش قبل القرار.
        targets += [(slug, rel, h, False) for slug, rel, h in cards]
    done = 0
    for slug, rel, html, _is_article in targets:
        if 'http-equiv="refresh"' in html:
            # صفحة redirect فورية لمقال موجود: مش dead-end، الزائر مش واقف.
            continue
        if _ra_internal_articles(html, rel, articles) - {slug}:
            continue
        if not _is_article:
            # كارت trends/<slug>: لينك بس لو فيه مقال بنفس الـslug بالظبط (<slug>/index.html).
            # ممنوع أي مطابقة بالكلمات أو بالعنوان (main، ٢٠:٥٠) — ده اللي جاب خبر كييف في صفحة رياضة.
            _art = os.path.join(site_dir, slug, "index.html")
            if not os.path.isfile(_art):
                continue
            try:
                _ah = open(_art, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            _at = _ra_title(_ah)[0] or slug
            _up = "../" * len(rel.split(os.sep))
            _blk = ('<section class="read-also" style="margin:26px 0 0;padding:16px 18px;'
                    'border:1px solid rgba(255,255,255,.14);border-radius:14px;font-size:15px;line-height:1.9">'
                    '<h2 style="font-size:17px;margin:0 0 8px">اقرأ التفاصيل</h2>'
                    '<ul style="margin:0;padding-inline-start:20px"><li><a href="%s%s/">%s</a></li></ul></section>'
                    % (_up, slug, _at.replace("<", "&lt;")))
            _np = os.path.join(site_dir, rel, "index.html")
            if "</main>" in html:
                open(_np, "w", encoding="utf-8").write(html.replace("</main>", _blk + "</main>", 1))
            elif "</body>" in html:
                open(_np, "w", encoding="utf-8").write(html.replace("</body>", _blk + "</body>", 1))
            else:
                continue
            done += 1
            continue
        title, dek = _ra_title(html)
        words = _ra_words(title + " " + dek)
        sec = _ra_section(html)
        scored = []
        scored_all = []
        for cslug, (cwords, ctitle, csec) in meta.items():
            if cslug == slug:
                continue
            shared = words & cwords
            # الشرط: كلمة نادرة واحدة (≤٥ صفحات) أو كلمتين مش مشهورتين (≤٤٠ صفحة).
            # كلمة زي «مصر» أو «القاهرة» موجودة في نص الموقع فمش دليل موضوع.
            # نفس القسم بس: التصنيف التحريري هو أوثق إشارة موضوعية موجودة.
            # جوه القسم، الترتيب بتقاطع الكلمات (والكلمات النادرة وزنها أعلى).
            if not (sec and csec == sec):
                continue
            w = sum(_RA_IDF.get(x, _RA_IDF_MAX) for x in shared)
            scored_all.append((round(w, 3), cslug, ctitle))
            scored.append((round(w, 3), cslug, ctitle))
        scored.sort(key=lambda x: (-x[0], x[1]))
        # صفحات trend-<x> ليها كارت trends/<x> — اللينك بيه هو الصح (main، ٢٠:٣٢).
        _twin = ""
        if slug.startswith("trend-") and os.path.isdir(
                os.path.join(site_dir, "trends", slug[len("trend-"):])):
            _twin = "trends/" + slug[len("trend-"):]
        pick = scored[:3 - (1 if _twin else 0)]
        if not pick:
            continue
        depth = len(rel.split(os.sep))
        up = "../" * depth
        items = ""
        if _twin:
            _th = open(os.path.join(site_dir, _twin, "index.html"), encoding="utf-8", errors="replace").read()
            _tt = _ra_title(_th)[0] or _twin
            items += '<li><a href="%s%s/">%s</a></li>' % (up, _twin, _tt.replace("<", "&lt;"))
        items += "".join(
            '<li><a href="%s%s/">%s</a></li>' % (up, x[1], (x[2] or x[1]).replace("<", "&lt;"))
            for x in pick)
        blk = ('<section class="read-also" style="margin:26px 0 0;padding:16px 18px;'
               'border:1px solid rgba(255,255,255,.14);border-radius:14px;font-size:15px;line-height:1.9">'
               '<h2 style="font-size:17px;margin:0 0 8px">اقرأ كمان</h2>'
               '<ul style="margin:0;padding-inline-start:20px">' + items + '</ul></section>')
        if "</main>" in html:
            new = html.replace("</main>", blk + "</main>", 1)
        elif "</body>" in html:
            new = html.replace("</body>", blk + "</body>", 1)
        else:
            continue
        open(os.path.join(site_dir, rel, "index.html"), "w", encoding="utf-8").write(new)
        done += 1
    print("read-also: بلوك في %d صفحة" % done)
    return done


TEMPLATE = "old"    # "new" = the newspaper template; "old" until it is approved live
COMMENTS_ON = False  # include التعليقات (#227) — بيتفتح بس لما حساب Cloudflare يبقى موجود
OUTDIR = ""          # set by --outdir: where the built pages go (the served tree)
PREVIEW = False      # set by --preview: noindex every page (staging only, never live)


def write(path, text):
    # كان هنا حارس «preview»: أي بناء بـ--outdir بيحوّل كل صفحة لـnoindex,nofollow.
    # الحارس ده اتحط لما --outdir كان معناه «معاينة». لما البناء بقى بيكتب في الشجرة
    # المخدومة بـ--outdir، الحارس بقى بيطفي الموقع كله من جوجل: 53 صفحة noindex.
    # اتشال. الـnoindex بقى بيتحط بس لما حد يطلبه بالاسم: --preview.
    if PREVIEW:
        text = text.replace('<meta name="robots" content="index,follow,max-image-preview:large">',
                            '<meta name="robots" content="noindex,nofollow">')
        text = text.replace('<meta name="robots" content="index,follow">',
                            '<meta name="robots" content="noindex,nofollow">')
        if "<meta name=\"robots\"" not in text:
            text = text.replace("</title>", "</title>\n<meta name=\"robots\" content=\"noindex,nofollow\">", 1)
    full = os.path.join(HERE, OUTDIR, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    # 2026-12-30 (A-119, main 13:12): a file whose bytes have not changed is not rewritten.
    # The build rewrote every page and the sitemap on every cycle, so a 484 KB sitemap.xml was
    # replaced dozens of times an hour - 493 commits on 30/12 and 16 "Deploy to GitHub Pages" runs
    # in the last 100. Measured: 21 requests over 3.5 min all answered 200, so the file is served;
    # the write window is the one moment it can be caught mid-write. An unchanged file keeps its
    # bytes, its mtime and its commit.
    try:
        with open(full, encoding="utf-8") as _f:
            if _f.read() == text:
                return
    except OSError:
        pass
    with open(full, "w", encoding="utf-8") as f:
        f.write(text)


def prune_stale(site_dir, known, langs_by_slug, rejected_slugs=None):
    # 2026-12-25: القاعدة القديمة «مجلد مش في السجلات = تصميم قديم → يتشال» مسحت ١٤ صفحة
    # حقيقية (68964582, 10:45:35Z) أول ما البناء حوّل مصدره لـeditorial/: مالهاش سجل.
    # القاعدة الجديدة: متمسحش صفحة إلا لو البوابة رفضتها صريح (اسمها في rejected_slugs).
    """بيمسح صفحات مش من التصميم الحالي، من غير ما يلمس أي مقال معروف.

    القاعدة: مجلد مش في السجلات ولا في الليدجر = صفحة تصميم قديم → بيتشال.
    ومجلد مقال معروف: بيتشال منه أي مجلد لغة مش موجود في langs بتاعته
    (زي <slug>/en/ اللي بيفضل من البناء القديم).
    """
    keep = {"qism", "tools", "data", "editorial", "img", "fonts", "share", "docs",
            "screenshots", "preview", "assets", "author"}
    removed = []
    kept = []
    if not os.path.isdir(site_dir):
        return removed
    for name in sorted(os.listdir(site_dir)):
        full = os.path.join(site_dir, name)
        if not os.path.isdir(full) or name in keep or name.startswith("."):
            continue
        if name in known:
            langs = langs_by_slug.get(name, {"ar"})
            for sub in sorted(os.listdir(full)):
                sp = os.path.join(full, sub)
                if sub in langs or not os.path.isdir(sp):
                    continue
                idx = os.path.join(sp, "index.html")
                if os.path.exists(idx):
                    os.remove(idx)
                    removed.append(f"{name}/{sub}/index.html")
                try:
                    if not os.listdir(sp):
                        os.rmdir(sp)
                except OSError:
                    pass
            continue
        if rejected_slugs is not None and name not in rejected_slugs:
            kept.append(name)
            continue
        idx = os.path.join(full, "index.html")
        if os.path.exists(idx):
            os.remove(idx)
            removed.append(name + "/index.html")
        for sub in sorted(os.listdir(full)):
            sp = os.path.join(full, sub)
            if os.path.isdir(sp) and os.path.exists(os.path.join(sp, "index.html")):
                os.remove(os.path.join(sp, "index.html"))
                removed.append(f"{name}/{sub}/index.html")
        try:
            if not os.listdir(full):
                os.rmdir(full)
        except OSError:
            pass
    for r in removed:
        print("[prune] removed stale page: " + r)
    for k in kept:
        print("[prune] kept page with no editorial record: " + k)
    return removed


def _have(mod):
    try:
        __import__(mod)
        return True
    except Exception:  # noqa: BLE001
        return False


def _ensure_deps():
    """الحاجات الاختيارية اللي الطبقات محتاجاها. بنحاول نركّبها، ولو فشلنا بنكمّل من غيرها."""
    need = []
    if not _have("bs4"):
        need.append("beautifulsoup4")
    if not _have("PIL"):
        need.append("pillow")
    if not need:
        return True
    for args in (["--break-system-packages"], []):
        cmd = [sys.executable, "-m", "pip", "install", "--quiet"] + args + need
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0:
            print("[layers] installed: %s" % ", ".join(need))
            return True
    print("[layers] ! could not install %s — layers that need them will be skipped"
          % ", ".join(need))
    return False


def run_layers(site_dir, publishing_slugs=None):
    """طبقات المشاركة والسيو والفحص والبصمة — جوّا نفس الأمر.

    ليه هنا مش في الـworkflow: الأكشن بيعمل كوميت لكل اللي gen.py بيكتبه. لو الطبقات
    اشتغلت بعده في خطوة تانية، أو ما اشتغلتش، الكوميت بيطلع صفحات من غير share
    ومن غير head السيو. فبتشتغل هنا، وأي فشل فيها بيوقّف الأمر بكود خطأ.

    الحاجات الاختيارية (beautifulsoup4 للكروت، pillow للصور): بنحاول نركّبها، ولو
    مش موجودة الطبقة اللي محتاجاها بتتخطى بتحذير واضح بدل ما توقف النشر كله.
    """
    _ensure_deps()
    tools = os.path.join(HERE, "tools")
    py = sys.executable
    base = BASE + "/"
    stamp = os.path.join(HERE, ".seo-stamp.json")
    steps = [
        ("brand", ["bash", os.path.join(tools, "make_brand.sh"), site_dir], None),
        ("panel", [py, os.path.join(tools, "make_fallback.py"), "--site", site_dir], "PIL"),
        ("share", [py, os.path.join(tools, "build_share.py"), "--site", site_dir,
                   "--site-url", base], "bs4"),
        ("seo", [py, os.path.join(tools, "build_seo.py"), "--site", site_dir, "--base-url", base,
                 "--compose", "--strict", "--stamp", stamp], None),
        ("check", [py, os.path.join(tools, "check_seo.py"), "--site", site_dir, "--base-url", base], None),
        ("stamp", [py, os.path.join(tools, "verify_stamp.py"), "--site", site_dir, "--stamp", stamp], None),
    ]
    # 26/12 (main): البوابات اللي بتقيس صفحات تانية على الموقع ما توقفش النشر — بتسجّل تحذير
    # وبتكمّل. اللي يوقف النشر هو مشكلة في الصفحة اللي بتتنشر دلوقتي (أو مشكلة عامة مش مرتبطة بصفحة).
    _publishing = {str(x).strip() for x in (publishing_slugs or []) if str(x).strip()}
    for name, cmd, needs in steps:
        if not os.path.exists(cmd[1]):
            print("[layers:%s] skipped — %s not present" % (name, cmd[1]))
            continue
        if needs and not _have(needs):
            print("[layers:%s] skipped — %s not available on this runner" % (name, needs))
            continue
        r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
        tail = "\n".join((r.stdout or "").strip().splitlines()[-8:])
        ok = r.returncode == 0
        _waived = 0
        if not ok and name in ("check", "seo") and _publishing:
            bad_lines = [ln.strip() for ln in (r.stdout or "").splitlines() if ln.strip().startswith("✗")]
            def _path_of(ln):
                return ln.lstrip("✗ ").split(":")[0].strip().lstrip("/")
            mine = [ln for ln in bad_lines
                    if any(_path_of(ln) == sl + "/index.html" or _path_of(ln).startswith(sl + "/")
                           for sl in _publishing)]
            if bad_lines and not mine:
                print("[layers:%s] WARN — %d مشكلة على صفحات مش بتتنشر في الدورة دي، مش هتوقف النشر:\n%s"
                      % (name, len(bad_lines), "\n".join(bad_lines[:8])))
                _waived = len(bad_lines)
                ok = True
            elif mine:
                print("[layers:%s] FAILED — مشكلة في صفحة بتتنشر دلوقتي:\n%s" % (name, "\n".join(mine[:8])))
        # 2026-12-30 (main، بند ٤٥): السطر ده كان بيقول "ok" لمرحلة رجعت rc=1 واتحاوزت.
        # التحاوز بيفضل (مش هنوقف النشر على عنوان طويل)، بس السطر لازم يقول الحقيقة:
        # rc الحقيقي وعدد المشاكل. الفرق بين "تحاوزنا" و"نجحنا" هو كل الفرق.
        if ok and r.returncode != 0:
            print("[layers:%s] ok-with-warnings (rc=%d, %d مشاكل على صفحات مش بتتنشر في الدورة دي)\n%s"
                  % (name, r.returncode, _waived, tail))
        else:
            print("[layers:%s] %s\n%s" % (name, "ok" if ok else "FAILED", tail))
        if not ok:
            sys.exit("layer %s failed — not publishing" % name)


# ------------------------------------------------------- trend engine -> editorial
# 2026-12-27 (main): the engine writes data/trends/articles.json; the build used to need a
# separate dispatch to turn those into editorial records, so a stopped chain looked like a
# quiet day. The merge now happens inside the build, which the property workflow already
# runs: one chain, no hand dispatch.
TREND_SOURCE_MARK = "trends.articles"

def merge_trend_editorial(feed_path):
    """articles.json -> editorial/<slug>.json. Idempotent; never touches a record a human wrote."""
    tdir = os.path.dirname(os.path.abspath(feed_path or "")) or os.path.join(HERE, "data", "trends")
    ap = os.path.join(tdir, "articles.json")
    if not os.path.exists(ap):
        print("trend merge: no articles.json next to the feed (%s)" % ap)
        return 0
    try:
        with open(ap, encoding="utf-8") as f:
            blob = json.load(f)
    except Exception as e:
        print("trend merge: articles.json unreadable (%s) — skipped" % type(e).__name__)
        return 0
    arts = blob.get("articles") if isinstance(blob, dict) else blob
    if not isinstance(arts, list):
        print("trend merge: articles.json has no article list — skipped")
        return 0
    d = os.path.join(HERE, "editorial")
    if not os.path.isdir(d):
        return 0
    wrote = 0
    for rec in arts:
        if not isinstance(rec, dict) or not rec.get("slug"):
            continue
        slug = str(rec["slug"])
        if "/" in slug or slug.startswith("."):
            print("trend merge: refused a slug with a path in it: %r" % slug)
            continue
        out = dict(rec)
        out["_source"] = TREND_SOURCE_MARK
        p = os.path.join(d, slug + ".json")
        if os.path.exists(p):
            try:
                with open(p, encoding="utf-8") as f:
                    old = json.load(f)
            except Exception:
                old = None
            if not (isinstance(old, dict) and str(old.get("_source") or "").startswith(TREND_SOURCE_MARK)):
                continue                      # a human wrote this one: leave it alone
            if old == out:
                continue                      # nothing changed: no churn in the commit
        with open(p, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
            f.write("\n")
        wrote += 1
    print("trend merge: %d of %d records written to editorial/" % (wrote, len(arts)))
    return wrote

SKIPPED_TREND = []


def _reject(rec, problems, langs, rejected):
    """سجل مرفوض: سجلنا بيفشل بصلابة، وسجل الترند بيتخطى ويتسجل.

    main، ٢٨/١٢ ١٥:١٧: وكيل تاني ما يقدرش يوقف موقعنا بملف ناقص كتبه هو. سجل من مصدر
    الرادار (`_source: trends.articles`) لو الباني رفضه، بيتكتب في
    data/skipped-trend-records.json بالسبب وبيتخطى، وخطوة ٧ ما بتوقفش بسببه. سجلاتنا
    إحنا بتفضل تفشل زي ما هي، لأن الرفض على شغلنا إشارة مش عقبة.
    """
    src = str((rec or {}).get("_source") or "")
    # 2026-12-29 (main): سجل بيترفض من غير سبب = محدش يقدر يصلحه. الستة اللي وقفوا الليلة
    # اتكتبوا بـproblems فاضية والسبب كان في langs.ar وضاع. ممنوع رفض بلا سبب.
    if not (problems or any(v for v in (langs or {}).values())):
        print("::error title=ala-ras-kol-daqiqa::رفض بلا سبب: %s" % ((rec or {}).get("slug") or "?"))
        problems = ["reject_without_reason"]
    row = {"slug": (rec or {}).get("slug"), "problems": problems,
           "langs": langs, "source": src,
           "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    # سجلات الرادار مش كلها بتحمل `_source` (اللي بيكتبها محرّك الترندس مباشرة بيحط
    # الاسم في السلاج بس)، فالماركر الاتنين: الوسم لو موجود، والبريفكس `trend-` لو لأ.
    _is_trend = src.startswith(TREND_SOURCE_MARK) or str((rec or {}).get("slug") or "").startswith("trend-")
    if _is_trend:
        SKIPPED_TREND.append(row)
        print("  ~ سجل ترند اتخطى (ملك وكيل الترندس): %s — %s"
              % (row["slug"], ", ".join(problems or [])))
        return
    rejected.append(row)


# ٣٠/١٢ ٠٣:٢٦ (main): وقت البناء كان رقم واحد من الـAPI (الدورة ٩:٥٢–١٧:٢٨، والخطوة ١١ لوحدها
# ٧:٠٧–١٠:٣٣) — إجمالي من غير تفصيل. من غير تفصيل بالمرحلة، أي قرار عن مهلة الـ٢٠ دقيقة تخمين.
# كل مرحلة بتقفل اللي قبلها وبتطبع ثوانيها في اللوج، وبتتكتب في data/build-stages.json،
# و`gen.py status` بينشرها كـ`stage_seconds` عشان تتقارن من غير ما حد يفتح لوج.
_BUILD_STAGES = []
_BUILD_STAGE_T0 = [None, None]          # [monotonic, name]


def stage(name):
    """Close the running stage and open `name`. Prints the closed one's seconds."""
    now = time.monotonic()
    if _BUILD_STAGE_T0[0] is not None:
        secs = round(now - _BUILD_STAGE_T0[0], 2)
        _BUILD_STAGES.append({"name": _BUILD_STAGE_T0[1], "seconds": secs})
        print("stage %-22s %8.2fs" % (_BUILD_STAGE_T0[1], secs), flush=True)
    _BUILD_STAGE_T0[0], _BUILD_STAGE_T0[1] = now, name


def stage_dump():
    """Write the measured stages where status can read them. Total = the sum of the parts."""
    rows = list(_BUILD_STAGES)
    total = round(sum(r["seconds"] for r in rows), 2)
    out = {"updated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "total_seconds": total, "stages": rows, "quote_audit": _QUOTE_INFO}
    try:
        _p = os.path.join(HERE, "data", "build-stages.json")
        os.makedirs(os.path.dirname(_p), exist_ok=True)
        with open(_p, "w", encoding="utf-8") as _fh:
            json.dump(out, _fh, ensure_ascii=False, indent=1)
    except OSError as _e:
        print("build-stages not written:", _e)
    print("build stages: total %.1fs | %s" % (total, ", ".join(
        "%s=%.1fs" % (r["name"], r["seconds"]) for r in rows)), flush=True)
    # ٣٠/١٢ ٠٤:٢١ (main): `state` بقى `degraded` كل دورة وسببه كود مش بيانات. `cmd_status` بيقرا
    # data/quotecheck-validated.json وبيحاول يكتبه، لكنه بيكتبه بس لو `_QUOTE_INFO["ran"]` —
    # والعلم ده ما بيتحطّش غير في عملية البناء. يعني الملف عمره ما بيتكتب، فحكم «الفحص قديم»
    # ما بيتشالش أبدًا. الحقيقة معروفة هنا في البناء، فبنكتب الختم هنا.
    if _QUOTE_INFO.get("ran") and not _QUOTE_INFO.get("timed_out"):
        try:
            _vp = os.path.join(HERE, "data", "quotecheck-validated.json")
            os.makedirs(os.path.dirname(_vp), exist_ok=True)
            with open(_vp, "w", encoding="utf-8") as _vf:
                json.dump({"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                           "rows_returned": _QUOTE_INFO.get("rows_returned"),
                           "seconds": _QUOTE_INFO.get("seconds"),
                           "written_by": "build"}, _vf, ensure_ascii=False)
        except OSError as _e:
            print("quotecheck-validated not written:", _e)


# ٣٠/١٢ ٠٣:٤٥ (main): الخطوة ١١ بتقيس 7:31 والأمرين اللي جواها اتقاسوا ٢.٩ ثانية. يعني الوقت
# بره بايثون أو في حاجة بايثون مش شايفها. العدّادات دي بتجاوب على السؤالين: عمر العملية كله،
# وكل نداء خارجي (subprocess) بوقته، وحجم اللي بنطبعه — لأن لوج ضخم بيتحوّل لوقت رفع على الـrunner.
_PROC_T0 = [None]
_SUBPROC = []
_STDOUT_BYTES = [0]
_QUOTE_INFO = {}
_orig_run = subprocess.run
_orig_check_output = subprocess.check_output
_orig_call = subprocess.call


def _subproc_log(args, secs, rc=None):
    _SUBPROC.append({"cmd": str(args)[:140], "seconds": round(secs, 2), "rc": rc})


def _timed_run(*a, **kw):
    _t0 = time.monotonic()
    try:
        r = _orig_run(*a, **kw)
        _subproc_log(a[0] if a else kw.get("args"), time.monotonic() - _t0,
                     getattr(r, "returncode", None))
        return r
    except BaseException:
        _subproc_log(a[0] if a else kw.get("args"), time.monotonic() - _t0, "raised")
        raise


def _timed_check_output(*a, **kw):
    _t0 = time.monotonic()
    try:
        r = _orig_check_output(*a, **kw)
        _subproc_log(a[0] if a else kw.get("args"), time.monotonic() - _t0, 0)
        return r
    except BaseException:
        _subproc_log(a[0] if a else kw.get("args"), time.monotonic() - _t0, "raised")
        raise


def _timed_call(*a, **kw):
    _t0 = time.monotonic()
    try:
        rc = _orig_call(*a, **kw)
        _subproc_log(a[0] if a else kw.get("args"), time.monotonic() - _t0, rc)
        return rc
    except BaseException:
        _subproc_log(a[0] if a else kw.get("args"), time.monotonic() - _t0, "raised")
        raise


subprocess.run = _timed_run
subprocess.check_output = _timed_check_output
subprocess.call = _timed_call


class _CountingWriter(object):
    """Counts what we print: a huge log is uploaded by the runner and that time shows up as step time."""

    def __init__(self, w):
        self._w = w

    def write(self, s):
        try:
            _STDOUT_BYTES[0] += len(s)
        except Exception:  # noqa: BLE001
            pass
        return self._w.write(s)

    def __getattr__(self, k):
        return getattr(self._w, k)


def proc_report():
    """Process wall time, every subprocess call, and how much we printed."""
    if _PROC_T0[0] is None:
        return
    total = round(time.monotonic() - _PROC_T0[0], 2)
    sub_total = round(sum(r["seconds"] for r in _SUBPROC), 2)
    print("process: total %.2fs | subprocess %d calls %.2fs | printed %d bytes (%.1f KB)"
          % (total, len(_SUBPROC), sub_total, _STDOUT_BYTES[0], _STDOUT_BYTES[0] / 1024.0),
          flush=True)
    for r in _SUBPROC:
        print("  subprocess %7.2fs rc=%-6s %s" % (r["seconds"], str(r["rc"]), r["cmd"]), flush=True)


def _stage_seconds():
    """Per-stage seconds from the last build, for status.json."""
    try:
        _d = json.load(open(os.path.join(HERE, "data", "build-stages.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {str(r.get("name")): r.get("seconds") for r in (_d.get("stages") or []) if r.get("name")}


def cmd_build(args):
    global OUTDIR, TEMPLATE, PREVIEW
    OUTDIR = getattr(args, "outdir", "") or ""
    PREVIEW = bool(getattr(args, "preview", False))
    TEMPLATE = getattr(args, "template", "old") or "old"
    # فحص الاقتباس ما بيتشغّلش جوه البناء: البناء بيقرا الملف اللي الدورة كتبته في بيئة
    # بتعرف تفتح المصادر. تشغيله هنا كان بيمسح الأحكام المتحقّقة ويكتب مكانها
    # unverified_fetch، لأن الـrunner بياخد 403 من مواقع كتير.
    stage("quote-audit")
    if not getattr(args, "no_quotecheck", False):
        aud = load_quote_audit(run=bool(getattr(args, "quotecheck", False)))
        if aud:
            bad = [k for k, v in aud.items() if v == "NOT_FOUND"]
            print("quote audit: %d checked, %d not verbatim%s"
                  % (len(aud), len(bad), (" -> " + ", ".join(
                      "/".join(map(str, k)) if isinstance(k, (tuple, list)) else str(k)
                      for k in bad)) if bad else ""))
    else:
        load_quote_audit(run=False)
    stage("feed+editorial")
    feed = load_feed(args.feed)
    queue = {}
    qp = os.path.join(HERE, "data", "queue.json")
    if os.path.exists(qp):
        queue = json.load(open(qp, encoding="utf-8"))
    merge_trend_editorial(getattr(args, "feed", ""))
    all_recs = load_editorial()
    # 2026-12-26: صفحة ما ينفعش تقول إنها اتنشرت بعد ما نزلت. أي وقت نشر في المستقبل
    # بيتقص لوقت البناء الفعلي، والقص بيتطبع بدل ما يعدّي ساكت.
    _bnow = _now_local()
    _clamped = []
    for _r in all_recs:
        _pa = _r.get("published_at") or ""
        if not _pa:
            continue
        try:
            _d = dt.datetime.fromisoformat(_pa.replace("Z", "+00:00"))
        except Exception:
            continue
        if _d.tzinfo is None:
            _d = _d.replace(tzinfo=dt.timezone(dt.timedelta(hours=2)))
        if _d > _bnow:
            _new = _bnow.replace(second=0, microsecond=0).isoformat()
            _clamped.append((_r.get("slug") or "?", _pa, _new))
            _r["published_at"] = _new
    if _clamped:
        print("published_at clamped to build time: %d" % len(_clamped))
        for _s2, _o2, _n2 in _clamped:
            print("  %s: %s -> %s" % (_s2, _o2, _n2))
    roundups = [r for r in all_recs if r.get("kind") == ROUNDUP_KIND]
    recs = [r for r in all_recs if r.get("kind") != ROUNDUP_KIND]
    # ٢٩/١٢ ٢٠:١١ (main): الكوربس بتاع الـDF كان كل عناوين الفيد (آلاف)، فكل كلمة خبرية
    # بتبقى «شائعة» وشرط الاسم النادر بيبقى مستحيل في أي خبر كبير. القاعدة بتسأل «الكلمة نادرة
    # في موقعنا» مش «نادرة في الدنيا» — فالكوربس = عنوان عربي واحد لكل سجل عندنا.
    _corpus = []
    for _r in all_recs:
        _t = (((_r.get("langs") or {}).get("ar") or {}).get("title") or "").strip()
        if _t:
            _corpus.append(_t)
    set_df(_corpus)
    # 2026-12-29 02:02 (main): الفحص كان بيقيس img/<slug>-1200.webp قبل ما _localize_image
    # تولّده، فبيرجّع 404 ويترفض السجل (cuba وputin). الفحص هنا للروابط الخارجية بس؛
    # الصورة المحلية دليلها إن _localize_image كتبتها على القرص.
    stage("gates")
    check_images([((r.get("image") or {}).get("src") or "") for r in all_recs
                  if str(((r.get("image") or {}).get("src") or "")).startswith("http")])
    bad_img = [u for u, c in IMAGE_CHECK.items() if not c.get("ok")]
    print("plates: generated=%d reused=%d failed=%d"
          % (PLATE_STATS["generated"], PLATE_STATS["reused"], PLATE_STATS["failed"]))
    print("image check: %d checked, %d failing%s"
          % (len(IMAGE_CHECK), len(bad_img),
             (" -> " + "; ".join("%s [%s %s]" % (u, IMAGE_CHECK[u].get("status"),
                                                 IMAGE_CHECK[u].get("why"))
                                 for u in bad_img)) if bad_img else ""))
    PUBLISHED_TITLES[:] = [(r.get("slug"), r.get("published_at"),
                            _toks((r.get("langs", {}).get("ar") or {}).get("title") or ""))
                           for r in recs]
    ledger = {}
    try:
        ledger = (json.load(open(os.path.join(HERE, "data", "published.json"),
                                 encoding="utf-8")) or {}).get("rows") or {}
    except Exception:
        ledger = {}
    # صفحة موجودة على الشجرة = صفحة حيّة. سجل النشر (published.json) بتاع المحرّك القديم،
    # والسجلات اللي بيكتبها المحرّك بتاعنا مش فيه، فكانت بتتحسب جديدة وترجع تتفحص بقواعد
    # جديدة وتسقط — وده اللي كان بيخلّي العدد 16 والصفحات 28.
    for _rec in recs:
        _slug = _rec.get("slug") or ""
        if _slug and _slug not in ledger and os.path.isdir(os.path.join(HERE, OUTDIR, _slug)):
            ledger[_slug] = {"slug": _slug, "published_at": _rec.get("published_at")}
    published = []
    rejected = []
    image_warnings = []
    for rec in recs:
        problems, langs = gate_record(rec, queue)
        rec["_langs_ok"] = [c for c, bad in langs.items() if not bad]
        # صفحة موجودة على الشجرة = صفحة بتتخدم للقارئ. البوّابة بتحكم الصفحات الجديدة،
        # مش بتسيب صفحة حيّة بقوالب قديمة. اللي فشل بيتسجّل تحذير وبيفضل في قايمة الشغل.
        if (problems or not rec["_langs_ok"]) and os.path.isdir(
                os.path.join(HERE, OUTDIR, rec.get("slug") or "")):
            # الصفحة الحيّة اللي فشلت في بوّابة بتتسجل «فاشلة» مش «تحذير»، وبتظهر في
            # data/gate-failures.json — عشان الجملة اللي في about.html تبقى صحيحة.
            image_warnings.append({"slug": rec.get("slug"),
                                   "problem": "live_page_below_gate:" + ",".join(
                                       [x.split(":")[0] for x in problems]
                                       + [x.split(":")[0] for bad in langs.values() for x in bad]),
                                   "url": (rec.get("image") or {}).get("src") or ""})
            if "ar" in (rec.get("langs") or {}):
                rec["_langs_ok"] = ["ar"]
                published.append(rec)
                continue
        # 2026-12-29 05:50 (main): السجل اللي مصدره ما اتفتحش بيتنشر، بس بيبان بالاسم
        # في data/gate-failures.json مع الرابط وسبب الفشل — مش «نضيف» ومش مخفي.
        for _c in (rec.get("langs") or {}):
            _u = BODY_UNREADABLE.get((rec.get("slug"), _c))
            if _u:
                image_warnings.append({"slug": rec.get("slug"),
                                       "problem": "body_source_unreachable:" + _u["status"],
                                       "url": _u["url"], "reason": _u["reason"],
                                       "sources_fetched": _u["fetched"],
                                       "sources_declared": _u["declared"]})
        if problems or not rec["_langs_ok"]:
            # A live page keeps its URL. A rotted image or a body shorter than the
            # floor is reported loudly, but unpublishing a live page is worse than
            # fixing it later: the gate blocks NEW pages, it never retracts an old
            # one. Everything else still rejects.
            # 2026-12-29 05:50 (main): الصفحة الحيّة اللي مالهاش حكم متن بتفضل مخدومة ومعلنة
            # في الخريطة. البوابة بتحجب الجديد، ومش بتسحب عنوان قديم — السحب هنا كان هيسيب
            # ١٦٩ عنوان من sitemap.xml بسبب ملف فحص مقصوص (الرقم بيتقاس، وميتظبطش بإخفاء حاجة).
            KEEP_LIVE = ("image_unreachable", "below_depth_floor", "sources_not_same_event",
                         "body_no_judgment")
            live_bad = ([x for x in problems if x.startswith(KEEP_LIVE)]
                        + [x for bad in langs.values() for x in bad if x.startswith(KEEP_LIVE)])
            if live_bad and rec.get("slug") in ledger:
                seen = set()
                for x in live_bad:
                    tag = x.split(":")[0]
                    if tag in seen:
                        continue
                    seen.add(tag)
                    image_warnings.append({"slug": rec.get("slug"), "problem": x,
                                           "url": (rec.get("image") or {}).get("src") or ""})
                problems = [x for x in problems if not x.startswith(KEEP_LIVE)]
                langs = {c: [x for x in bad if not x.startswith(KEEP_LIVE)]
                         for c, bad in langs.items()}
                rec["_langs_ok"] = [c for c, bad in langs.items() if not bad]
                if "ar" in rec["_langs_ok"]:
                    problems = [x for x in problems if x != "no_arabic_page"]
                if not problems and rec["_langs_ok"]:
                    rec["langs"] = {c: rec["langs"][c] for c in rec["_langs_ok"]}
                    published.append(rec)
                    continue
            _reject(rec, problems, {k: v for k, v in langs.items() if v}, rejected)
            continue
        rec["langs"] = {c: rec["langs"][c] for c in rec["_langs_ok"]}
        published.append(rec)

    # daily roundups: only the stories that cleared every other gate but were too
    # thin for a page of their own
    verified_urls = set()
    for src_rows in [((q.get("languages") or {}).get("ar") or {}).get("sources") or []
                     for q in (queue.get("queue") or [])]:
        for srow in src_rows:
            verified_urls.add(urllib.parse.unquote((srow.get("url") or "").split("?")[0]).rstrip("/"))
    for r in all_recs:
        for srow in (((r.get("langs") or {}).get("ar") or {}).get("sources") or []):
            verified_urls.add(urllib.parse.unquote((srow.get("url") or "").split("?")[0]).rstrip("/"))
    verified_urls.discard("")
    for rec in roundups:
        problems = gate_roundup(rec, verified_urls)
        if problems:
            _reject(rec, problems, {}, rejected)
            continue
        published.append(rec)

    published.sort(key=lambda r: r.get("published_at") or "", reverse=True)

    # ------------------------------------------------------------------
    # الرسم: المحرك الجديد بيرسم المقال والرئيسية والأقسام والبحث والـfeed.
    # اللغات غير العربية بتفضل على الرسّام القديم لحد ما تتنقل.
    stage("images")
    site_dir = os.path.join(HERE, OUTDIR)
    # 2026-12-25: صفحة من غير صورة محلية = مفيش img/og = طبقة seo بتفشل وبتوقف نشر الموقع
    # كله. الحارس بيعزل الصفحة المخالفة ويكمّل، مش يوقف النشر. اتقاس: ١٢ سجل مسترجع
    # وقّفوا البناء تمامًا (24c2b9c9) لحد ما اتشالوا.
    _imgdir = os.path.join(site_dir, "img")

    def _localize_image(rec):
        """2026-12-25: صورة الخبر تتنزّل على سيرفرنا قبل النشر.

        السبب مش تجميلي: og بيتولد من img/<slug>-1200.webp المحلية، وصورة على سيرفر
        حد تاني بتتكسر وبتغيّر تحت رجلينا وبتأخّر الصفحة. اللي مش قابل للتنزيل
        بيرجع False، والصفحة بتتعزل في السطر اللي بعديه بدل ما توقف النشر كله.
        """
        slug = rec.get("slug") or ""
        if any(os.path.exists(os.path.join(_imgdir, "%s-%s.webp" % (slug, w)))
               for w in (1200, 800, 400)):
            return True
        src = ((rec.get("image") or {}).get("src") or "").replace("&amp;", "&")
        if not src.startswith("http"):
            return False
        try:
            req = urllib.request.Request(src, headers={
                "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                               "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
                "Referer": BASE + "/"})
            raw = urllib.request.urlopen(req, timeout=25).read()
        except Exception as e:  # noqa: BLE001
            print("[image] download failed for %s: %s" % (slug, str(e)[:80]))
            return False
        if len(raw) < 5000:
            print("[image] too small for %s: %d bytes" % (slug, len(raw)))
            return False
        dst = os.path.join(_imgdir, slug + "-1200.webp")
        try:
            from PIL import Image
            import io
            im = Image.open(io.BytesIO(raw)).convert("RGB")
            if im.size[0] > 1200:
                im = im.resize((1200, int(im.size[1] * 1200 / im.size[0])), Image.LANCZOS)
            im.save(dst, "WEBP", quality=82, method=4)
            # 26/12 (main): النسخ التلاتة بتتعمل هنا، قبل النشر مش بعده. الصفحة كانت بتتنشر بـsrcset
            # بيطلب ٤٠٠ و٨٠٠ مش موجودين، والـworkflow كان بيعملهم في خطوة تالية — فالصفحة عاشت دقيقتين
            # بصور ٤٠٤. الصورة ما تتنشرش غير لما نسخها كلها تبقى على القرص.
            for _w in (800, 400):
                _d = os.path.join(_imgdir, "%s-%d.webp" % (slug, _w))
                if not os.path.exists(_d):
                    _h = int(im.size[1] * _w / im.size[0])
                    im.resize((_w, _h), Image.LANCZOS).save(_d, "WEBP", quality=82)
        except Exception:
            with open(dst, "wb") as f:
                f.write(raw)
        rec.setdefault("image", {})
        rec["image"]["src"] = "img/" + slug + "-1200.webp"
        # 2026-12-29: الملف بقى على القرص — الفحص اللي جرى قبل التوليد بيبقى قديم، فبنسجّل
        # النتيجة الصح مكانه عشان البوابة ما ترفضش سجل صورته موجودة.
        IMAGE_CHECK[rec["image"]["src"]] = {"ok": True, "status": 200, "ct": "image/webp",
                                            "why": "localized", "at": None}
        print("[image] localized %s (%d bytes)" % (slug, len(raw)))
        return True

    _kept_pub = []
    for _r in published:
        _s = _r.get("slug") or ""
        _has = _localize_image(_r)
        if _has:
            _kept_pub.append(_r)
        else:
            print("[isolate] no local share image, page not published: " + _s)
            _reject(_r, ["no_local_share_image"], {}, rejected)
    published = _kept_pub
    try:
        import render_new
    except Exception as e:  # noqa: BLE001
        print("render_new unavailable (%s) — falling back to the old renderer" % e)
        render_new = None

    stage("sections")
    # 2026-12-28 18:38/18:48: data_page is rendered inside write_pages, so the section map must
    # exist before that call. It also has to cover three kinds of page the record list alone misses:
    # the four daily service pages (their own generator, section in daily-services.json), the English
    # editions under en/<slug>/, and records whose section name is not a canonical key (economy, ai).
    # Anything still unknown is printed - a value nobody can place must be visible, not absorbed.
    _SEC_KEYS = {'tech', 'money', 'science', 'world', 'egypt', 'culture', 'sport', 'faith', 'build'}
    _SEC_ALIAS = {"economy": "money", "business": "money", "ai": "tech", "technology": "tech",
                  "space": "science", "health": "science", "religion": "faith",
                  # 2026-12-28 21:38 (قرار main): «طقس» مش قسم (صفحة واحدة مش هتعمل hub)،
                  # والصفحة خبر عن حدث بيضرب ناس في مكان → عالم.
                  "weather": "world"}
    # 2026-12-28 21:30: أقسام الموقع بتتكتب بالعربي في السجلات (اقتصاد · مصر · رياضة …)،
    # والمطابقة كانت إنجليزي بس، فكل صف بقسم عربي كان بيتشال من الخريطة في كل بناء
    # (سجل 19:24:01: weather×1, اقتصاد×1, رياضة×1, مصر×2). الأسماء دي من SECTIONS نفسها.
    _SEC_AR = {"عالم": "world", "تقنية": "tech", "اقتصاد": "money", "علوم": "science",
               "مصر": "egypt", "ثقافة": "culture", "رياضة": "sport", "أديان": "faith"}
    try:
        _sec_map = {rec["slug"]: (rec.get("field") or rec.get("section") or "")
                    for rec in published if rec.get("slug")}
        try:
            _ds = json.load(open(os.path.join(HERE, "data", "daily-services.json"), encoding="utf-8"))
            for _row in _ds.get("pages") or []:
                if _row.get("slug") and _row.get("section"):
                    _sec_map.setdefault(_row["slug"], _row["section"])
        except (OSError, ValueError):
            pass
        for _rec in published:
            _s = (_rec.get("slug") or "").strip()
            if _s and "en" in (_rec.get("langs") or {}):
                _sec_map.setdefault("en/" + _s, _rec.get("field") or _rec.get("section") or "")
        _unknown = {}
        for _slug, _sec in list(_sec_map.items()):
            _s = str(_sec or "").strip()
            _k = (_s.lower() if _s.lower() in _SEC_KEYS
                  else _SEC_ALIAS.get(_s.lower(), "")
                  or _SEC_AR.get(_s, ""))
            if not _k:
                _unknown[_s] = _unknown.get(_s, 0) + 1
                continue                      # الصف بيفضل في _sec_map زي ما هو
            _sec_map[_slug] = _k
        if _unknown:
            print("page-sections: أقسام مش معروفة (اتحفظت زي ما هي): %s"
                  % ", ".join("%s×%d" % (k or "فاضي", v) for k, v in sorted(_unknown.items())))
            for _slug, _sec in sorted(_sec_map.items()):
                if str(_sec or "").strip() not in _SEC_AR and str(_sec or "").strip().lower() not in _SEC_KEYS:
                    print("page-sections: قسم مش معروف للصفحة %s = %r" % (_slug, _sec))
        _en_dir = os.path.join(site_dir, "en")
        if os.path.isdir(_en_dir):
            for _n in sorted(os.listdir(_en_dir)):
                if (os.path.exists(os.path.join(_en_dir, _n, "index.html"))
                        and ("en/" + _n) not in _sec_map and _n in _sec_map):
                    _sec_map["en/" + _n] = _sec_map[_n]
        _p = os.path.join(HERE, "data", "page-sections.json")
        os.makedirs(os.path.dirname(_p), exist_ok=True)
        with open(_p, "w", encoding="utf-8") as _fh:
            json.dump({"updated_at": dt.datetime.now().isoformat(timespec="seconds"),
                       "count": len(_sec_map), "sections": _sec_map},
                      _fh, ensure_ascii=False, indent=1, sort_keys=True)
        print("page-sections: %d صفحة مصنّفة" % len(_sec_map))
    except Exception as _e:  # noqa: BLE001
        print("page-sections: اتخطى (%s)" % _e)
    # 2026-12-30 (A-119, coordination#1751): datePublished is the day the story first went up, and
    # the page moved it on every rebuild. render_jsonld() reads rec["first_published_at"] - a field
    # nothing ever set - so it fell back to published_at, which the cycle rewrites. Measured on the
    # served section: 8 of 213 pages carry two or more different datePublished values in git history
    # (marmoush: 09:05 -> 09:10 -> 09:15), and 11 pages carry none at all.
    # The earliest date any source can prove wins: the ledger, the date already on the page, the
    # record's own first_published_at, and only then published_at. A date is never dropped.
    _led_p = os.path.join(HERE, "data", "published.json")
    try:
        _led_rows = (json.load(open(_led_p, encoding="utf-8")) or {}).get("rows") or {}
    except Exception:
        _led_rows = {}
    _pinned = 0
    for rec in published:
        _slug = rec.get("slug")
        _cands = [rec.get("first_published_at"),
                  (_led_rows.get(_slug) or {}).get("first_published")]
        _pp = os.path.join(site_dir, _slug, "index.html")
        if os.path.isfile(_pp):
            try:
                _m = re.search(r'"datePublished"\s*:\s*"([^"]+)"',
                               open(_pp, encoding="utf-8", errors="ignore").read())
                if _m:
                    _cands.append(_m.group(1))
            except OSError:
                pass
        _cands = [c for c in _cands if c]
        if not _cands and rec.get("published_at"):
            _cands = [rec["published_at"]]
        if _cands:
            rec["first_published_at"] = min(_cands)
            _pinned += 1
    print("first_published: %d صفحة اتثبّت لها تاريخ أول نشر" % _pinned)
    stage("render")
    if render_new is not None:
        render_new.write_pages(
            published, site_dir, write,
            roundup_writer=lambda rec: write(
                rec["slug"] + "/index.html", render_roundup(rec, feed.get("generated_at"))),
        )
        subprocess.run([sys.executable, os.path.join(HERE, "tools", "merge_duplicate_cards.py")], check=False)
        for rec in published:
            if rec.get("kind") == ROUNDUP_KIND:
                continue
            for code in [c for c, _, _ in LANGS if c in rec["langs"] and c != "ar"]:
                html_text = render_page(rec, code, [c for c, _, _ in LANGS if c in rec["langs"]],
                                        feed.get("generated_at"))
                html_text = html_text.replace('href="../style.css"', 'href="../../style.css"')
                write(rec["slug"] + "/" + code + "/index.html", html_text)
    else:
        for rec in published:
            if rec.get("kind") == ROUNDUP_KIND:
                write(rec["slug"] + "/index.html", render_roundup(rec, feed.get("generated_at")))
                continue
            all_langs = [c for c, _, _ in LANGS if c in rec["langs"]]
            for code in all_langs:
                depth = "../" if code == "ar" else "../../"
                html_text = render_page(rec, code, all_langs, feed.get("generated_at"))
                html_text = html_text.replace('href="../style.css"', 'href="%sstyle.css"' % depth)
                path = (rec["slug"] + "/index.html") if code == "ar" else (rec["slug"] + "/" + code + "/index.html")
                write(path, html_text)

    stage("update-log")
    # UPDATE log (main، ٢٦/١٢): كل تحديث لحدث متدحرج بيتسجل بالرقم الجديد ومصدره — عشان يبقى
    # مقروء بعدين ليه الصفحة دي اتنشرت وهي بتغطي حدث قديم.
    _upd_rows = []
    _upd_path = os.path.join(HERE, "data", "update-log.jsonl")
    _seen = set()
    if os.path.exists(_upd_path):
        try:
            for _line in open(_upd_path, encoding="utf-8"):
                if _line.strip():
                    _seen.add(json.loads(_line).get("slug"))
        except Exception:
            pass
    for _rec in published:
        _u = _rec.get("_update") or {}
        if not _u or _rec.get("slug") in _seen:
            continue
        _upd_rows.append({"at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                          "slug": _rec["slug"], "update_of": _u.get("slug"),
                          "new_number": _u.get("new_number"), "verified_url": _u.get("verified_url")})
    if _upd_rows:
        with open(_upd_path, "a", encoding="utf-8") as _fh:
            for _row in _upd_rows:
                _fh.write(json.dumps(_row, ensure_ascii=False) + "\n")
        print("update pages: %d تحديث لصفحة سابقة" % len(_upd_rows))

    stage("home+docs")
    stats = {
        "candidates_in": queue.get("candidates_in"),
        "passed_ar": queue.get("passed_ar"),
        "published_now": len(published),
    }
    stamp = ""
    if feed.get("generated_at"):
        try:
            utc = dt.datetime.fromisoformat(feed["generated_at"].replace("Z", "+00:00"))
            cairo = utc.astimezone(dt.timezone(dt.timedelta(hours=2)))
            stamp = "%s · %s" % (local_date(cairo.isoformat(), "ar"), cairo.strftime("%H:%M"))
        except Exception:
            stamp = feed["generated_at"].replace("T", " ").replace("Z", " UTC")
    _ledger = {}
    try:
        _ledger = (json.load(open(os.path.join(HERE, "data", "published.json"),
                                  encoding="utf-8")) or {}).get("rows") or {}
    except Exception:
        _ledger = {}
    _known = {r.get("slug") for r in all_recs} | set(_ledger)
    _langs = {r.get("slug"): set((r.get("langs") or {}).keys()) for r in all_recs}
    _rejected_slugs = {r.get("slug") for r in rejected if r.get("slug")}
    prune_stale(site_dir, _known, _langs, _rejected_slugs)

    write("index.html", (render_new.home_html(published, site_dir, stamp)
                          if render_new is not None else render_board(published, stamp, stats)))
    write("about.html", render_about(published, stats))
    # الصفحات النصية (الخصوصية وغيرها) بتترسم على تصميم الموقع، من src/pages/*.json
    # المسار ده كان HERE/../src/pages، وده كان صح لما gen.py كان في جذر الموقع.
    # بعد ما المصدر اتنقل لـala-ras-build/ بقى غلط، والصفحات اتخطّت في كل بناء من غير
    # ما حد ياخد باله: الشجرة فضلت شايلة نسخة قديمة من الخصوصية بتقول عن الإعلانات
    # حاجة مش حقيقية. المسار بيتظبط، والغياب بقى بيوقف البناء مش بيتخطى بصمت.
    import render_design as _RD
    _pdir = os.path.join(HERE, "src", "pages")
    if not os.path.isdir(_pdir):
        _pdir = os.path.join(HERE, "..", "src", "pages")
    if not os.path.isdir(_pdir):
        raise SystemExit("doc pages: مجلد الصفحات النصية مش موجود (%s)" % _pdir)
    _npages = 0
    for _fn in sorted(os.listdir(_pdir)):
        if _fn.endswith(".json"):
            _pg = json.load(open(os.path.join(_pdir, _fn), encoding="utf-8"))
            write(_pg["slug"], _RD.doc_page(_pg, site_dir,
                                            {r.get("section") for r in published}))
            _npages += 1
    print("doc pages: %d صفحة" % _npages)
    try:
        import render_design as _RDa
        print("ads: %d مساحة إعلان مرسومة (ADS_ON=%s)"
              % (_RDa.ad_slots(), "on" if _RDa.ADS_ON else "off"))
    except Exception as _e:
        print("ads: تعذّر عدّ مساحات الإعلان:", _e)
    # 2026-12-28 19:32 (coordination#1493, main): الخلاصة تخص الشغل الإخباري. مقالات الترند
    # منتج وكيل الترند وليها صفحاتها؛ إعلانها هنا خلّى الخلاصة واجهة تانية لخط إنتاج حد تاني.
    # الفلتر على الخلاصة بس — `published` و`all_recs` ما يتلمسوش، وإلا صفحات الترند توقف
    # عن البناء. (اتطبق ١٩:١٤ واتمسح لما الملف اتكتب من نسخة أقدم — ده إعادة تطبيق.)
    # 2026-12-28 20:55 (main 19:48، باتش ١٩-س): الترند يرجع للخلاصة بسقف ٣٠٪.
    # الخلاصة كانت بتشيل كل الترند، والترند منتج حقيقي للقراء. السقف على اللي بيظهر فعلاً:
    # ٩ من ٣٠. لو الفيد قل عن ٣٠، السقف بيتحسب على اللي ظهر مش على ٣٠ ثابت.
    stage("feed")
    _feed_all = sorted(published,
                       key=lambda r: str(r.get('published') or r.get('published_at') or ''),
                       reverse=True)
    _is_trend = lambda r: str(r.get('slug') or r.get('id') or '').startswith('trend-')
    _feed_recs, _ntrend = [], 0
    for _r in _feed_all:
        if len(_feed_recs) >= 30:
            break
        if _is_trend(_r):
            if _ntrend >= 9:          # 30% of 30 items
                continue
            _ntrend += 1
        _feed_recs.append(_r)
    print("feed: %d items, %d trend (cap 30%%)" % (len(_feed_recs), _ntrend))
    write("feed.xml", render_feed(_feed_recs))
    # ٣٠/١٢ ٠٢:٠٥ (main): صفحة robots بتاعها noindex مش بتتعلن في خريطة القسم كمان،
    # مش في الرئيسية بس. الصفحة اللي إشارتها index,follow وهي متشالة من خريطة = تعارض.
    stage("sitemap")
    _seo_map = _seo_pages_cfg()
    _noindex_slugs = {_rel[:-len("index.html")].strip("/") for _rel, _cfg in _seo_map.items()
                      if isinstance(_cfg, dict)
                      and str(_cfg.get("robots", "")).startswith("noindex")}
    _map_recs = [r for r in published if str(r.get("slug") or "") not in _noindex_slugs]
    if len(_map_recs) != len(published):
        print("sitemap: %d صفحة noindex اتشالت من خريطة القسم" % (len(published) - len(_map_recs)))
    write("sitemap.xml", render_sitemap(_map_recs))
    # الطبقات (براند/كارت/سيو/فحص/بصمة) كانت بتشتغل بس لما --outdir ما يتحددش.
    # الأكشن بيبعت --outdir في كل بناء، فمعناه إن السيو والخريطة والبوابات ما اشتغلوش
    # في الأكشن ولا مرة: الخريطة كانت بترجع لنسخة gen.py (الرئيسية + المقالات بس)
    # والبوابات كانت بتشتغل عندي محليًا بس. الشرط بقى على «بناء حقيقي» مش على العلم.
    stage("layers")
    if OUTDIR and not PREVIEW:
        run_layers(os.path.join(HERE, OUTDIR), [r.get("slug") for r in published])
    # main 2026-12-29 08:11: hub links go in LAST, after every layer has finished rewriting the
    # pages - a layer that rewrites a page would drop a block inserted before it.
    stage("hub-links")
    if OUTDIR and not PREVIEW:
        try:
            hub_apply(os.path.join(HERE, OUTDIR), os.path.join(HERE, "..", "data", "hubs"))
        except Exception as _hub_e:
            print("[hub] links not injected: %s" % _hub_e)

    stage("search")
    if OUTDIR and not PREVIEW:
        write_search(os.path.join(HERE, OUTDIR))

    stage("guards")
    # حارس البوبندر: main منعه في 24 ديسمبر 2026. الفحص على المخرَج نفسه مش على نيّة الكود،
    # لأن اللي حصل إنه رجع في كوميت من وكيل تاني بعد ما اتشال، والحارس نفسه اتشال في 8657d3e.
    # لو أي صفحة مبنيّة فيها دومين البوبندر، البناء بيوقع بكود خطأ: مفيش نشر ومفيش تقرير «تم».
    if OUTDIR and not PREVIEW:
        _pd = os.path.join(HERE, OUTDIR)
        _bad, _n = [], 0
        for _root, _dirs, _files in os.walk(_pd):
            for _f in _files:
                if not (_f.endswith(".html") or _f.endswith(".js")):
                    continue
                _n += 1
                _fp = os.path.join(_root, _f)
                try:
                    if "abscloud.org" in open(_fp, encoding="utf-8", errors="ignore").read():
                        _bad.append(os.path.relpath(_fp, _pd))
                except OSError:
                    continue
        print("popunder guard: %d ملف فيها دومين البوبندر من %d ملف html/js" % (len(_bad), _n))
        if _bad:
            for _b in sorted(_bad)[:10]:
                print("   ", _b)
            raise SystemExit("بناء مرفوض: البوبندر ممنوع بقرار main (24 ديسمبر) — شيله من render_design.py")

    # بوابة المشاركة (2026-12-25، main): شريط المشاركة كان في الماركب على ١٢٦ صفحة ومن وراه ولا حاجة.
    # أي صفحة فيها [data-share] ومن غير ala-share.js على نفس الصفحة = زر ميت للقارئ. البناء يرفض.
    _sh_bad = []
    _sh_n = 0
    for _root, _dirs, _files in os.walk(site_dir):
        for _f in _files:
            if not _f.endswith(".html"):
                continue
            _fp = os.path.join(_root, _f)
            try:
                _h = open(_fp, encoding="utf-8", errors="ignore").read()
            except OSError:
                continue
            if "data-share" not in _h:
                continue
            _sh_n += 1
            if "ala-share.js" not in _h:
                _sh_bad.append(os.path.relpath(_fp, site_dir))
    print("share guard: %d صفحة فيها شريط مشاركة، %d منها من غير سكربت" % (_sh_n, len(_sh_bad)))
    if _sh_bad:
        for _b in sorted(_sh_bad)[:10]:
            print("   ", _b)
        raise SystemExit("بناء مرفوض: شريط مشاركة من غير ala-share.js — أزرار ميتة للقارئ.")

    # كروت المشاركة: img/share/<slug>.jpg (١٠٨٠×١٣٥٠) و<slug>-1200x630.jpg. الشيت بيعرضها، ولو
    # مش موجودة المعاينة والتحميل بيرجّعوا 404 — نفس عائلة الصندوق الفاضي. الخطوة بتتخطى بصوت عالي
    # لو Pillow مش موجودة على الـrunner، والكروت المكومتة بتفضل شغالة.
    stage("share-cards")
    _mk = os.path.join(HERE, "tools", "make-share-cards.py")
    # كروت المشاركة مسح كامل: بيتشغّل في البناء الكامل بس (ALA_FULL_BUILD=1).
    # في البناء الساعي كان بيعمل subprocess بمهلة ٩٠٠ ثانية وبيعلّق الدورة كلها.
    if os.path.exists(_mk) and os.environ.get("ALA_FULL_BUILD") == "1":
        try:
            import subprocess as _sp
            _r = _sp.run([sys.executable, _mk, "--site", site_dir, "--out", os.path.join(site_dir, "img", "share")],
                         capture_output=True, text=True, timeout=300)
            _tail = [x for x in (_r.stdout or "").strip().split("\n") if x][-1:] or [""]
            print("share cards: %s" % (_tail[0][:120] if _r.returncode == 0 else
                                       "FAILED rc=%d %s" % (_r.returncode, (_r.stderr or "")[-160:])))
        except Exception as _e:  # noqa: BLE001
            print("share cards: تعذّر التوليد —", str(_e)[:120])

    # بوابة «مصدر واحد لكل صفحة» (2026-12-25، التحسين اليومي): صفحة نصية ليها مصدرين = تعديل على
    # واحد منهم بيعدّي أخضر وما بيوصلش للقارئ (حصل مع terms.html: src/pages/terms.html.json كان ميت
    # وbuild_seo --compose بيغطي عليه في نفس البناء). البوابة بتقارن عناوين الصفحة المخدومة بعناوين
    # مصدرها، وأي اختلاف بيوقف البناء.
    _src_bad = []
    _src_n = 0
    _docdir = os.path.join(HERE, "src", "pages")
    if os.path.isdir(_docdir):
        for _fn in sorted(os.listdir(_docdir)):
            if not _fn.endswith(".json"):
                continue
            try:
                _pg = json.load(open(os.path.join(_docdir, _fn), encoding="utf-8"))
            except Exception:
                continue
            _slug = _pg.get("slug") or ""
            _heads = [x.get("h") for x in (_pg.get("sections") or []) if x.get("h")]
            _fp = os.path.join(site_dir, _slug)
            if not _slug or not _heads or not os.path.exists(_fp):
                continue
            _src_n += 1
            _h = open(_fp, encoding="utf-8", errors="ignore").read()
            _missing = [x for x in _heads if ("<h2>" + x + "</h2>") not in _h]
            if _missing:
                _src_bad.append("%s (مصدر %s): ناقص %d عنوان" % (_slug, _fn, len(_missing)))
    _pjson = os.path.join(HERE, "tools", "pages_src", "pages.json")
    if os.path.exists(_pjson):
        try:
            _pgs = json.load(open(_pjson, encoding="utf-8"))
        except Exception:
            _pgs = []
        for _e in (_pgs if isinstance(_pgs, list) else []):
            _body = _e.get("body") or ""
            _path = _e.get("path") or ""
            _bp = os.path.join(HERE, "tools", "pages_src", _body)
            _fp = os.path.join(site_dir, _path)
            if not _body or not os.path.exists(_bp) or not os.path.exists(_fp):
                continue
            _btxt = open(_bp, encoding="utf-8", errors="ignore").read()
            _bheads = re.findall(r"<h2[^>]*>(.*?)</h2>", _btxt, re.S)
            _bheads = [re.sub(r"<[^>]+>", "", x).strip() for x in _bheads]
            _bheads = [x for x in _bheads if x]
            if not _bheads:
                continue
            _src_n += 1
            _h = open(_fp, encoding="utf-8", errors="ignore").read()
            _missing = [x for x in _bheads if x not in _h]
            if _missing:
                _src_bad.append("%s (مصدر tools/pages_src/%s): ناقص %d عنوان" % (_path, _body, len(_missing)))
    print("doc source guard: %d صفحة نصية مقارنة بمصدرها، %d مختلفة" % (_src_n, len(_src_bad)))
    if _src_bad:
        for _b in _src_bad[:10]:
            print("   ", _b)
        raise SystemExit("بناء مرفوض: صفحة نصية مخدومة مش مطابقة لمصدرها — يا إما المصدر اتعدل "
                         "والصفحة بتتبني من مكان تاني، يا إما فيه مصدرين لنفس الصفحة.")

    # credits.html من المصدر الكامل (2026-12-26، main على #309): الصفحة كانت ١٤ سطر والموقع
    # فيه ٦٢ صورة بترخيص حر — يعني مصورين اسمهم مش على الصفحة. بتتولّد من img/credits.json كل بناء،
    # ومفيش تعديل باليد عليها.
    try:
        _cr = json.load(open(os.path.join(site_dir, "img", "credits.json"), encoding="utf-8"))
    except Exception:
        _cr = {}
    _rows = []
    for _slug, _v in sorted((_cr or {}).items()):
        _lic = (_v.get("license") or "").strip()
        # اللوحات المصممة داخل التحرير مش صور مرخّصة: بتتعدّ في سطر منفصل، مش في جدول المصورين.
        if (not _lic or "داخلي" in _lic or "لوحة" in _lic
                or "لوحة" in (_v.get("credit") or "") or _v.get("fallback")):
            continue
        _rows.append((_slug, (_v.get("artist") or "").strip() or "غير مذكور", _lic,
                      _v.get("page") or "", (_v.get("credit") or "").strip()))
    # أصناف الصور بتتقاس من الصفحات المخدومة نفسها (نفس طريقة gate_credits)، مش من حقل الترخيص في
    # credits.json: الصفحة كانت بتقول ٥٥ مرخّصة و١١ لوحة، والقياس من الصفحات ٤٧ · ٢٨ · ١٥. الرقم
    # اللي القارئ بيشوفه هو اللي بيتحسب.
    _cls = {"licensed": 0, "plate": 0, "gen": 0}
    _not_licensed = set()
    for _root, _dirs, _files in os.walk(site_dir):
        if "index.html" not in _files:
            continue
        _rel = os.path.relpath(_root, site_dir).replace(os.sep, "/")
        if _rel != "." and "/" in _rel:
            continue
        if _rel in ("img", "fonts", "tools", "docs", "share"):
            continue
        try:
            _h = open(os.path.join(_root, "index.html"), encoding="utf-8").read()
        except OSError:
            continue
        _m = re.search(r'<span class="credit([^"]*)">(.*?)</span>', _h, re.S)
        if not _m:
            continue
        _attr, _txt = _m.group(1), re.sub(r"<[^>]+>", " ", _m.group(2))
        if "gen" in _attr.split() or "مولّدة" in _txt:
            _cls["gen"] += 1
            _not_licensed.add(_rel)
        elif "لوحة" in _txt:
            _cls["plate"] += 1
            _not_licensed.add(_rel)
        else:
            _cls["licensed"] += 1
    _cls_tot = sum(_cls.values())
    # نفس التصنيف بيتطبّق على جدول المصورين: الصفحة اللي كريدتها بتقول لوحة/مولّدة مش داخلة
    # في «المرخّصة»، وإلا الصفحة تقول ٤٧ في النص وتوري ٥٥ في الجدول.
    _registry_rows = len(_rows)
    if _cls_tot:
        _plates = _cls["plate"]
        _n_lic = _cls["licensed"]
        _n_gen = _cls["gen"]
    else:
        _plates = sum(1 for _v in (_cr or {}).values()
                      if _v.get("fallback") or "لوحة" in (_v.get("license") or "")
                      or "لوحة" in (_v.get("credit") or ""))
        _n_lic, _n_gen = len(_rows), 0
    if _rows:
        _by_artist = {}
        for _r in _rows:
            _by_artist.setdefault(_r[1], []).append(_r[0])
        _idx = "".join('<li><strong>%s</strong> — %d صورة</li>' % (esc(_a), len(_sl))
                       for _a, _sl in sorted(_by_artist.items(), key=lambda x: (-len(x[1]), x[0])))
        _trs = "".join(
            '<tr><td><a href="%s/">%s</a></td><td>%s</td><td>%s</td><td>%s</td></tr>'
            % (esc(_sl), esc(_sl), esc(_a), esc(_l),
               ('<a href="%s" rel="noopener nofollow">كومنز</a>' % esc(_u)) if _u else "—")
            for _sl, _a, _l, _u, _c in _rows)
        _html = """<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>مصادر الصور وحقوقها · %(brand)s</title>
<meta name="description" content="كل صورة على الموقع بترخيص حر أو تصميم داخلي: المصور، الترخيص، ورابط المصدر. %(n)d صورة من %(a)d مصور.">
<link rel="canonical" href="%(base)s/credits.html">
<link rel="stylesheet" href="style.css">
</head>
<body>
<main id="main"><div class="wrap">
<p class="crumbs"><a href="index.html">الرئيسية</a> <span class="sl">›</span> <span>مصادر الصور</span></p>
<header class="ahead"><span class="kick">حقوق</span><h1>مصادر الصور وحقوقها</h1>
<p class="dek" style="text-align:right">كل صورة على الموقع إما بترخيص حر (CC أو ملك عام) واسم صاحبها مكتوب، أو تصميم داخلي مكتوب عليه إنه تصميم. الجدول ده بيتولّد من سجل الصور في البناء، مش مكتوب باليد.</p></header>
<section class="artbody">
<p>الموقع فيه <strong>%(tot)d صورة</strong>: <strong>%(n)d مرخّصة</strong> بترخيص حر، <strong>%(pl)d لوحة تصميم داخلي</strong> مكتوب عليها إنها تصميم، و<strong>%(gen)d مولّدة</strong> مكتوب عليها إنها مولّدة. الأرقام دي متقاسة من الصفحات نفسها وقت البناء.</p>
<p>الجدول تحت بيسرد <strong>%(reg)d صورة</strong> من سجل الصور، وفيها <strong>%(a)d مصور</strong>. أي صورة مرخّصة على الصفحة ومش في السجل ناقصة بيانات مصور، والفرق بين الرقمين هو عددها.</p>
<h2>المصورون</h2>
<ul>%(idx)s</ul>
<h2>الجدول الكامل</h2>
<table class="credits"><thead><tr><th>الصفحة</th><th>المصور/المصدر</th><th>الترخيص</th><th>المصدر</th></tr></thead>
<tbody>%(trs)s</tbody></table>
<p><a href="about.html">قواعد النشر</a> · <a href="contact.html">تواصل مع التحرير</a></p>
</section>
<div class="blog-links" style="margin:26px 0 0;padding:16px 18px;border:1px solid rgba(255,255,255,.14);border-radius:14px;text-align:center;font-size:15px;line-height:1.9">   <span style="opacity:.75">المدونة:</span>   <a href="https://ala-ras-kol-daqiqa.blogspot.com/" rel="noopener">المدونة</a> · <a href="https://ala-ras-kol-daqiqa.blogspot.com/p/blog-page.html" rel="noopener">عن المدونة</a> · <a href="https://ala-ras-kol-daqiqa.blogspot.com/p/blog-page_25.html" rel="noopener">اتصل بنا</a> </div> 
</div></main>
<footer class="bottom"><div class="wrap"><p><a href="index.html">%(brand)s</a></p></div></footer>
</body></html>
""" % {"brand": BRAND, "base": BASE, "n": len(_rows), "a": len(_by_artist),
       "p": len({r[0] for r in _rows}), "idx": _idx, "trs": _trs, "pl": _plates,
       "n": _n_lic, "tot": _cls_tot or len(_rows), "gen": _n_gen, "reg": _registry_rows}
        open(os.path.join(site_dir, "credits.html"), "w", encoding="utf-8").write(_html)
        print("credits page: %d صورة · %d مصور · %d صفحة" % (len(_rows), len(_by_artist), len({r[0] for r in _rows})))

    # صفحات السحب (2026-12-26، main على #225): أي سجل في editorial-retracted/ بيتحوّل لصفحة تصحيح
    # واضحة: العنوان + سبب السحب + تاريخه، ومفيش متن المقال معروض كأنه تحقيق حي. noindex، ومش في الخريطة.
    # السبب: الحالة اللي كانت مخدومة كانت نص علامة — الهيد متصحح والمتن لسه زي ما هو.
    _ret_dir = os.path.join(HERE, "editorial-retracted")
    _ret_n = 0
    if os.path.isdir(_ret_dir):
        for _rf in sorted(os.listdir(_ret_dir)):
            if not _rf.endswith(".json"):
                continue
            try:
                _rd = json.load(open(os.path.join(_ret_dir, _rf), encoding="utf-8"))
            except Exception:
                continue
            if not isinstance(_rd, dict) or not _rd.get("slug"):
                continue
            _rs = _rd["slug"]
            _rar = (_rd.get("langs") or {}).get("ar") or {}
            _old = (_rar.get("title") or _rd.get("title") or "").strip()
            _why = (_rd.get("retraction_reason") or _rd.get("retracted_reason") or "").strip()
            _when = _rd.get("retracted_at") or _rd.get("published_at") or ""
            # ٢٩/١٢ ٢٢:١٤ (main): القالب كان بيكتب «سحب تحقيق» على كل سجل في editorial-retracted/،
            # فصفحة سعر ماكينة اتسحبت كانت بتتقدّم للقارئ كتحقيق اتسحب. النوع بقى من السجل
            # (`retracted_kind`)، والافتراضي «تحقيق» عشان سجلات التحقيق الحقيقية ما تتغيّرش.
            _rkind = (_rd.get("retracted_kind") or "تحقيق").strip() or "تحقيق"
            _out = os.path.join(site_dir, _rs, "index.html")
            os.makedirs(os.path.dirname(_out), exist_ok=True)
            _html = """<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>تصحيح: سحب %(kind)s · %(brand)s</title>
<meta name="description" content="صفحة اتصححت: التحقيق اللي كان منشور هنا اتسحب. السبب مكتوب في الصفحة.">
<meta name="robots" content="noindex,nofollow">
<link rel="canonical" href="%(base)s/%(slug)s/">
<link rel="stylesheet" href="../style.css">
</head>
<body>
<main id="main"><div class="wrap">
<p class="crumbs"><a href="../index.html">الرئيسية</a> <span class="sl">›</span> <span>تصحيح</span></p>
<header class="ahead">
<span class="kick">تصحيح</span>
<h1>سحب %(kind)s</h1>
<p class="dek" style="text-align:right;margin:10px 0 0">الصفحة دي كانت منشورة باسم: «%(old)s». اتسحبت، والمتن الأصلي مش معروض هنا.</p>
</header>
<section class="artbody">
<p><strong>السبب:</strong> %(why)s</p>
<p><strong>تاريخ السحب:</strong> %(when)s</p>
<p>السياسة اللي بنمشي عليها: أي تحقيق بيتسحب بيتسجل هنا بسبب مكتوب، والصفحة بتفضل على نفس الرابط عشان اللي وصله اللينك يعرف إنه اتسحب — مش يلاقي 404 من غير تفسير. <a href="../about.html">قواعد النشر</a></p>
</section>
<div class="blog-links" style="margin:26px 0 0;padding:16px 18px;border:1px solid rgba(255,255,255,.14);border-radius:14px;text-align:center;font-size:15px;line-height:1.9">   <span style="opacity:.75">المدونة:</span>   <a href="https://ala-ras-kol-daqiqa.blogspot.com/" rel="noopener">المدونة</a> · <a href="https://ala-ras-kol-daqiqa.blogspot.com/p/blog-page.html" rel="noopener">عن المدونة</a> · <a href="https://ala-ras-kol-daqiqa.blogspot.com/p/blog-page_25.html" rel="noopener">اتصل بنا</a> </div> 
</div></main>
<footer class="bottom"><div class="wrap"><p><a href="../index.html">%(brand)s</a> · <a href="../about.html">عن الموقع</a></p></div></footer>
</body></html>
""" % {"brand": BRAND, "base": BASE, "slug": _rs, "old": _old, "kind": _rkind,
       "why": _why or ("التحقيق اتسحب بعد مراجعة مصادره." if _rkind == "تحقيق"
                       else "الصفحة اتسحبت بعد مراجعة مصادرها."),
       "when": _when or "غير مسجل"}
            open(_out, "w", encoding="utf-8").write(_html)
            _ret_n += 1
    if _ret_n:
        print("retraction pages: %d صفحة تصحيح" % _ret_n)

    # include التعليقات (2026-12-26، main + #227): الودجت بيتحط من البناء، مش باليد.
    # المفتاح data-page = الـslug من مسار الصفحة (اسم فولدر المقال)، مش من شكل الرابط، عشان
    # /slug/ و /slug/index.html يبقوا نفس الثريد. COMMENTS_ON = False لحد ما حساب Cloudflare يبقى موجود.
    if COMMENTS_ON:
        _cm_n = _cm_bad = 0
        for _root, _dirs, _files in os.walk(site_dir):
            for _f in _files:
                if _f != "index.html":
                    continue
                _fp = os.path.join(_root, _f)
                _rel = os.path.relpath(_fp, site_dir).replace(os.sep, "/")
                _parts = _rel.split("/")
                _is_article = len(_parts) == 2 and _parts[0] not in (
                    "all", "qism", "author", "go", "en", "img", "tools", "properties")
                try:
                    _h = open(_fp, encoding="utf-8", errors="ignore").read()
                except OSError:
                    continue
                if "id=\"comments\"" in _h:
                    continue
                if not _is_article:
                    continue
                _slug = _parts[0]
                _inc = ('<div id="comments" data-page="%s"></div>\n'
                        '<script src="/comments.js" defer></script>\n' % _slug)
                if "</body>" not in _h:
                    _cm_bad += 1
                    continue
                open(_fp, "w", encoding="utf-8").write(_h.replace("</body>", _inc + "</body>", 1))
                _cm_n += 1
        print("comments include: %d صفحة اتعمّرت · %d صفحة من غير </body>" % (_cm_n, _cm_bad))
        if _cm_bad:
            raise SystemExit("بناء مرفوض: صفحة مقال من غير </body> عشان include التعليقات")

    # 2026-12-26 (main): بلوك الاشتراك اتشال من الـDOM بالكامل (زر href="#" كان بيوصل القارئ
    # لصفحة مكسورة)، فبوابة ow-subscribe اتشالت معاه — مفيش قالب تتعمّر منه ولا شرط يتفرض.
    print("subscribe block: removed from the DOM by main's order (no CTA until a channel is chosen)")

    # 2026-12-26 (main): 404.html بيترسم من tools/render.py (قالب تاني) فبيفضل بتاريخ بناء قديم —
    # صفحة بتقول «آخر تحديث 01:04» والموقع كله 06:25. البناء بيختمها بوقت البناء زي باقي الصفحات.
    _stamp = _now_local().strftime("%H:%M")
    try:
        _m404 = re.search(r"آخر تحديث\s*(\d\d:\d\d)",
                          open(os.path.join(site_dir, "index.html"), encoding="utf-8").read())
        if _m404:
            _stamp = _m404.group(1)
    except OSError:
        pass
    # ٣٠/١٢ ٢٠:٣٥ (وكيل ١٣٨ — main): الصفحة الرئيسية كانت الصفحة الوحيدة بلا ختم «آخر تحديث»
    # (404.html بياخده، والرئيسية لأ). موقع بيوعد «على رأس كل دقيقة» ومضيّع علامة الحداثة على
    # بابه = الزائر مش عارف إذا كان في جديد. بنختمها بنفس وقت البناء، مرة واحدة، وبلا تكرار.
    try:
        _p_home = os.path.join(site_dir, "index.html")
        if os.path.exists(_p_home):
            _h_home = open(_p_home, encoding="utf-8").read()
            _stamp_html = ('<p class="build-stamp" data-build-stamp="1">آخر تحديث %s</p>' % _stamp)
            if 'data-build-stamp="1"' not in _h_home:
                _h_home_new = re.sub(r"(</h1>)", r"\1" + _stamp_html, _h_home, count=1)
                if _h_home_new != _h_home:
                    open(_p_home, "w", encoding="utf-8").write(_h_home_new)
                    print("stamped index.html -> %s" % _stamp)
            else:
                _h_home_new = re.sub(r'(data-build-stamp="1">آخر تحديث )\d\d:\d\d', r"\g<1>" + _stamp, _h_home, count=1)
                if _h_home_new != _h_home:
                    open(_p_home, "w", encoding="utf-8").write(_h_home_new)
                    print("restamped index.html -> %s" % _stamp)
    except OSError as _hse:
        print("::warning::ختم الرئيسية ما اتكتبش: %s" % _hse)
    _p404 = os.path.join(site_dir, "404.html")
    if os.path.exists(_p404):
        _h404 = open(_p404, encoding="utf-8").read()
        _h404b = re.sub(r"(آخر تحديث\s*)\d\d:\d\d", r"\g<1>" + _stamp, _h404, count=1)
        if _h404b != _h404:
            open(_p404, "w", encoding="utf-8").write(_h404b)
            print("stamped 404.html -> %s" % _stamp)

    # بوابة المساحات الإعلانية (2026-12-25، main): صفحة فيها adslot من غير لودر AdSense على نفس
    # الصفحة = صندوق فاضي مكتوب عليه «إعلان» للقارئ. البناء يرفض، مش ينشر ويكتب تحذير.
    _ad_bad = []
    _ad_n = 0
    # اللودر لوحده مش كفاية: لازم كمان مسار خدمة (ADSENSE_SERVING_OK في render_design)، وإلا الصندوق
    # بيفضل فاضي حتى لو السكربت اتحمّل. البوابة بتسأل الاتنين، مش السكربت بس.
    try:
        import render_design as _RDad
        _AD_LIVE = bool(_RDad.adsense_live())
    except Exception:
        _AD_LIVE = False
    for _root, _dirs, _files in os.walk(site_dir):
        for _f in _files:
            if not _f.endswith(".html"):
                continue
            _fp = os.path.join(_root, _f)
            try:
                _h = open(_fp, encoding="utf-8", errors="ignore").read()
            except OSError:
                continue
            _ad_n += 1
            if 'class="adslot"' in _h and ("adsbygoogle.js" not in _h or not _AD_LIVE):
                _ad_bad.append(os.path.relpath(_fp, site_dir))
    print("adslot guard: %d صفحة فيها مساحة إعلان من غير لودر، من %d صفحة html" % (len(_ad_bad), _ad_n))
    if _ad_bad:
        for _b in sorted(_ad_bad)[:10]:
            print("   ", _b)
        raise SystemExit("بناء مرفوض: مساحة إعلان من غير لودر AdSense على نفس الصفحة — "
                         "صندوق فاضي للقارئ. شيل الوحدة أو حط اللودر ومسار الخدمة.")

    # our own ledger
    led = {"updated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "rows": {}}
    lp = os.path.join(HERE, "data", "published.json")
    if os.path.exists(lp):
        try:
            led = json.load(open(lp, encoding="utf-8"))
        except Exception:
            pass
    for rec in published:
        # 2026-12-30 (A-119, #1751): this line used to rewrite the ledger's first_published with the
        # current published_at on every build, so the one record of the original date moved with the
        # page. The ledger keeps the earliest date it has ever held.
        _prev = (led.get("rows") or {}).get(rec["slug"]) or {}
        _first = _prev.get("first_published") or rec.get("first_published_at") or rec.get("published_at")
        for _c in (rec.get("first_published_at"), rec.get("published_at")):
            if _c and _first and _c < _first:
                _first = _c
        led.setdefault("rows", {})[rec["slug"]] = {
            "title_hash": rec.get("title_hash") or title_hash(rec["langs"]["ar"]["title"]),
            "first_published": _first,
            "langs": sorted(rec["langs"].keys()),
        }
    os.makedirs(os.path.dirname(lp), exist_ok=True)
    with open(lp, "w", encoding="utf-8") as f:
        json.dump(led, f, ensure_ascii=False, indent=1)

    if image_warnings:
        print("image warnings (live pages kept): %s"
              % "; ".join("%s %s" % (w["slug"], w["problem"]) for w in image_warnings))
        try:
            json.dump(image_warnings, open(os.path.join(HERE, "data", "image-warnings.json"),
                                           "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            # فشل بوّابة على صفحة حيّة: ملف منفصل بيتقرا في الفحص اليومي، عشان الصفحة الفاشلة
            # ما تفضلش مخدومة كأنها عدّت.
            fails = [w for w in image_warnings if str(w.get("problem", "")).startswith(
                ("live_page_below_gate", "body_source_unreachable"))]
            json.dump({"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                       "failing_live_pages": fails},
                      open(os.path.join(HERE, "data", "gate-failures.json"), "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)
        except Exception:
            pass
    if SKIPPED_TREND:
        try:
            prev = []
            _p = os.path.join(HERE, "data", "skipped-trend-records.json")
            if os.path.exists(_p):
                prev = json.load(open(_p, encoding="utf-8"))
                if not isinstance(prev, list):
                    prev = []
            keep = {(x.get("slug"), x.get("at")) for x in prev if isinstance(x, dict)}
            for row in SKIPPED_TREND:
                if (row.get("slug"), row.get("at")) not in keep:
                    prev.append(row)
            json.dump(prev[-300:], open(_p, "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)
        except Exception as e:  # noqa: BLE001
            print("skipped-trend-records write failed: %s" % e)
    # 2026-12-29 01:25 (main): الحالة المخدومة لازم تقول كام سجل مرفوض. الحارس بيطبع العدد
    # وبس، و`gen.py status` مش شايفه. بنحفظ المرفوضين في data/rejected.json (آخر ٧ أيام)
    # عشان الحالة تقرا عدّاد حقيقي بدل ما تخمّن.
    stage("rejected-log")
    try:
        _rj = os.path.join(HERE, "data", "rejected.json")
        _now = dt.datetime.now(dt.timezone.utc)
        _cut = (_now - dt.timedelta(days=7)).date().isoformat()
        _rows = []
        if os.path.exists(_rj):
            try:
                _old = json.load(open(_rj, encoding="utf-8")).get("rows") or []
            except Exception:
                _old = []
            _rows = [r for r in _old
                     if str(r.get("at") or "")[:10] >= _cut and r.get("slug")]
        # 2026-12-29 (main): صف رفض بتاريخ النهاردة ومش في رفض البناء الحالي = المشكلة اتحلت
        # والسجل فضل. `iran` و`putin` و`pyramids` و`cuba-cuts` قعدوا في الملف يوهموا إنهم
        # لسه مرفوضين. بنشيل صفوف النهاردة اللي مش متكررة في البناء ده.
        _today = _now.date().isoformat()
        _cur = {_r.get("slug") for _r in rejected}
        _rows = [r for r in _rows
                 if not (str(r.get("at") or "")[:10] == _today and r.get("slug") not in _cur)]
        _seen = {(r.get("slug"), str(r.get("at") or "")[:10]) for r in _rows}
        for _r in rejected:
            _slug = _r.get("slug")
            if not _slug or (_slug, _now.date().isoformat()) in _seen:
                continue
            # 2026-12-29 (main): `langs_ar` بوليان بيمحي السبب — الستة اللي اتوقفوا الليلة
            # كانوا `body_no_judgment` في langs.ar ووصلوا للسجل كـ`true`. بنحفظ السبب نفسه
            # وبنسيب البوليان للتوافق مع حارس النشر.
            _rows.append({"slug": _slug, "problems": _r.get("problems") or [],
                          "langs": _r.get("langs") or {},
                          "langs_ar": bool((_r.get("langs") or {}).get("ar")),
                          "at": _now.isoformat(timespec="seconds")})
        os.makedirs(os.path.dirname(_rj), exist_ok=True)
        with open(_rj, "w", encoding="utf-8") as _fh:
            json.dump({"updated_at": _now.isoformat(timespec="seconds"), "rows": _rows},
                      _fh, ensure_ascii=False, indent=1)
    except Exception as _e:  # noqa: BLE001
        print("rejected.json not written:", _e)
    stage("search-links")
    if OUTDIR and not PREVIEW:
        try:
            inject_search_links(os.path.join(HERE, OUTDIR))
        except Exception as _sle:  # noqa: BLE001
            print("::warning::search-links ما اشتغلتش: %s" % _sle)

    stage("read-also")
    if OUTDIR and not PREVIEW:
        try:
            ensure_read_also(os.path.join(HERE, OUTDIR))
        except Exception as _rae:  # noqa: BLE001
            print("::warning::read-also ما اشتغلتش: %s" % _rae)

    stage("end")
    stage_dump()
    print(json.dumps({"published": [r["slug"] for r in published], "rejected": rejected,
                      "skipped_trend": [r["slug"] for r in SKIPPED_TREND],
                      "stats": stats}, ensure_ascii=False, indent=1))



def page_depth(rec):
    """How much page is actually there: body characters, quotes, sourced facts."""
    ar = (rec.get("langs") or {}).get("ar") or {}
    body = ar.get("body") or []
    body_chars = sum(len(x or "") for x in body)
    q = ar.get("quote") or {}
    srcs = ar.get("sources") or []
    outlets = {(x.get("outlet") or "").strip() for x in srcs if x.get("outlet")}
    ctx_chars = sum(len(x or "") for x in (ar.get("context") or []))
    num_chars = sum(len((n.get("label") or "")) + len((n.get("value") or ""))
                    for n in (ar.get("numbers") or []))
    page_chars = (body_chars + len(ar.get("dek") or "") + len(ar.get("angle") or "")
                  + ctx_chars + num_chars + len(q.get("text") or ""))
    return {
        "slug": rec.get("slug"),
        "published_at": rec.get("published_at"),
        "body_chars": body_chars,
        "page_chars": page_chars,
        "paragraphs": len(body),
        "dek_chars": len(ar.get("dek") or ""),
        "angle_chars": len(ar.get("angle") or ""),
        "quote_chars": len(q.get("text") or ""),
        "quotes": 1 if q.get("text") else 0,
        "sources": len(srcs),
        "outlets": len(outlets),
        "numbers": len(ar.get("numbers") or []),
    }


def depth_ledger(pages):
    """Per-page depth rows kept across cycles, newest last, so drift is visible."""
    lp = os.path.join(HERE, "data", "depth.json")
    rows = {}
    if os.path.exists(lp):
        try:
            rows = {r["slug"]: r for r in (json.load(open(lp, encoding="utf-8")).get("rows") or [])}
        except Exception:
            rows = {}
    for rec in pages:
        d = page_depth(rec)
        if d.get("slug"):
            rows[d["slug"]] = d
    out = sorted(rows.values(), key=lambda r: r.get("published_at") or "")
    # roundups are digests, not single-story pages: they stay out of the depth stats
    out = [r for r in out if not str(r.get("slug") or "").startswith("roundup-")]
    with open(lp, "w", encoding="utf-8") as f:
        json.dump({"updated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                   "rows": out}, f, ensure_ascii=False, indent=1)
    return out


def depth_summary(rows, today, live=None):
    # السجل بيحتفظ بسجلات صفحات اتشالت من الموقع، والعدد اللي بيتنشر لازم يطابق اللي بيتخدم.
    if live is not None:
        rows = [r for r in rows if r.get("slug") in live]
    vals = sorted(r["body_chars"] for r in rows if r.get("body_chars"))
    if not vals:
        return {"pages": 0}
    mid = vals[len(vals) // 2] if len(vals) % 2 else (vals[len(vals)//2 - 1] + vals[len(vals)//2]) // 2
    today_rows = [r for r in rows if (r.get("published_at") or "")[:10] == today]
    _bf = _below_floor_records(rows, DEPTH_FLOOR)
    return {
        "pages": len(vals),
        "depth_floor": DEPTH_FLOOR,
        # ١/١ ٠٨:١٤ (main): الرقم والاسم من نفس الدالة، مش اتنين تعريف. `vals` بتستثني
        # السجل اللي طوله ٠ (`if r.get("body_chars")`)، فكان العدّاد يقول ٢ والقايمة ٣.
        "below_floor": len(_bf),
        "below_floor_definition": ("سجل حيّ (له صفحة) مجموعه langs.ar.body أقل من depth_floor. "
                                   "السجل بمتن ٠ محسوب ومعلَّم empty_body."),
        "below_floor_records": _bf,
        "median_body_chars": mid,
        "median_page_chars": sorted(r.get("page_chars") or 0 for r in rows)[len(rows)//2],
        "min_body_chars": vals[0],
        "max_body_chars": vals[-1],
        "mean_body_chars": round(sum(vals) / len(vals)),
        "today": [{"slug": r["slug"], "body_chars": r["body_chars"],
                   "quotes": r["quotes"], "outlets": r["outlets"], "numbers": r["numbers"]}
                  for r in today_rows],
        "last_5": [{"slug": r["slug"], "at": r.get("published_at"), "body_chars": r["body_chars"]}
                   for r in rows[-5:]],
    }


def _shorten_commit(relpath, floor):
    """الكوميت اللي قصّر متن سجل منشور — من tools/depth_sweep.py، مصدر واحد للحساب."""
    try:
        tools_dir = os.path.join(HERE, "tools")
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        import depth_sweep                      # noqa: PLC0415
        return depth_sweep.shorten_commit(relpath, floor, cwd=os.path.dirname(HERE))
    except Exception as e:                       # noqa: BLE001
        return {"measured": False, "why": "depth_sweep مش متاح: %s" % str(e)[:80]}


def _below_floor_records(rows, floor):
    """أسماء السجلات الحيّة اللي متنها تحت الأرضية، مش العدّاد بس.

    ١/١ ٠٨:٠٦ (main): `below_floor` كان رقم بلا اسم، والرقم بلا اسم مش بيقول لمحمد
    أي صفحة يفتح. السجل اللي اتكتب فوق الأرضية واتعدّل بعدها بينزل متنًا وهو منشور
    ومفهرس ومحدش شايفه (إيران ١٠٢٩→٩٥٨ · جنينة الحيوانات ١٣٢٥→٦٨٨). فبقى مع الرقم:
    المسار والطول والكوميت اللي قصّ، بيتحسبوا وقت `status` اللي بيشتغل كل دورة —
    مش من workflow في .github/ مش بنملكه، ومش من cycle.py اللي مفيش حاجة بتناديه.
    """
    out = []
    for r in rows:
        n = r.get("body_chars") or 0
        if n >= floor:
            continue
        slug = r.get("slug") or ""
        path = "ala-ras-build/editorial/%s.json" % slug
        if not os.path.exists(os.path.join(HERE, "editorial", slug + ".json")):
            path = _find_record_path(slug) or path
        out.append({"slug": slug, "path": path, "body_chars": n,
                    "published_at": r.get("published_at"),
                    # ١/١ ٠٨:١٤ (main): سجل منشور بمتن ٠ أسوأ من سجل قصير — يتعلّم، ما يتخطّاش.
                    "empty_body": n == 0,
                    "shortened_by": _shorten_commit(path, floor)})
    out.sort(key=lambda x: x["body_chars"])
    return out


def _find_record_path(slug):
    """السجل مش دايمًا editorial/<slug>.json — ممكن يكون جوّه _legacy-*.json."""
    d = os.path.join(HERE, "editorial")
    try:
        names = sorted(os.listdir(d))
    except OSError:
        return None
    for fn in names:
        if not fn.endswith(".json") or not fn.startswith("_legacy"):
            continue
        try:
            recs = json.load(open(os.path.join(d, fn), encoding="utf-8"))
        except Exception:                        # noqa: BLE001
            continue
        for one in (recs if isinstance(recs, list) else []):
            if isinstance(one, dict) and one.get("slug") == slug:
                return "ala-ras-build/editorial/" + fn
    return None


# ── hub links ────────────────────────────────────────────────────────────────────────────────
# main, 2026-12-29 08:11 (coordination#1298): a topic hub earns its place only if every member
# page points up to it and the hub points to every member. Both directions come from ONE map file
# (data/hubs/<id>.json) and this injector, so they survive every rebuild. Editing the member pages
# by hand would be erased by the next build: they are build output, not written pages.
# Each member gets the up-link (one box, above the text) and its 3 nearest siblings by date.
_HUB_MARK = re.compile(r'(?s)<!--hub:([a-z0-9-]+)-->.*?<!--/hub:\1-->\n?')
_HUB_BOX = ('<a href="%s" style="display:block;border:1px solid #d8cfc0;border-radius:10px;'
            'padding:10px 14px;text-decoration:none;font-size:15px"><b>ملف:</b> %s — %d صفحة '
            'عن نفس التحوّل ›</a>')


def _hub_rel(target, page_dir):
    return os.path.relpath(target, page_dir).replace(os.sep, '/') + '/'


def _hub_block(hub, page_dir, site_dir, siblings):
    up = _hub_rel(os.path.join(site_dir, hub['url'].strip('/')), page_dir)
    out = ['<!--hub:%s-->' % hub['id'], '<p class="hubup" style="margin:0 0 18px">',
           _HUB_BOX % (up, hub['title'], len(hub['members'])), '</p>']
    if siblings:
        items = ''.join('<li style="margin:2px 0"><a href="%s">%s</a></li>'
                        % (_hub_rel(os.path.join(site_dir, s['url'].strip('/')), page_dir), s['title'])
                        for s in siblings)
        out.append('<div class="hubsib" style="margin:0 0 18px;font-size:14px">'
                   '<b>صفحات في نفس الملف</b><ul style="margin:6px 0 0;padding-inline-start:18px">'
                   + items + '</ul></div>')
    out.append('<!--/hub:%s-->' % hub['id'])
    return ''.join(out) + '\n'


def hub_apply(site_dir, hubs_dir):
    """Inject every hub's block into its member pages. Idempotent: the old block is removed first."""
    if not os.path.isdir(hubs_dir):
        return 0
    done = 0
    for name in sorted(os.listdir(hubs_dir)):
        if not name.endswith('.json'):
            continue
        with open(os.path.join(hubs_dir, name), encoding='utf-8') as fh:
            hub = json.load(fh)
        members = sorted(hub['members'], key=lambda m: (m.get('date') or '', m['url']))
        for i, m in enumerate(members):
            page = os.path.join(site_dir, m['url'].strip('/'), 'index.html')
            if not os.path.exists(page):
                print('[hub:%s] member page missing: %s' % (hub['id'], m['url']))
                continue
            with open(page, encoding='utf-8') as fh:
                text = fh.read()
            text = _HUB_MARK.sub('', text)
            order = sorted(range(len(members)), key=lambda j: (abs(j - i), j))
            block = _hub_block(hub, os.path.dirname(page), site_dir,
                               [members[j] for j in order if j != i][:3])
            if '<div class="prose">' in text:
                text = text.replace('<div class="prose">', '<div class="prose">' + block, 1)
            elif '</h1>' in text:
                text = text.replace('</h1>', '</h1>\n' + block, 1)
            else:
                print('[hub:%s] no anchor in %s' % (hub['id'], m['url']))
                continue
            with open(page, 'w', encoding='utf-8') as fh:
                fh.write(text)
            done += 1
        print('[hub:%s] %d member pages linked up' % (hub['id'], done))
    return done


def duplicate_pairs_live(root):
    """(عدد الأزواج الحيّة, الأزواج) — من tools/duplicate_pairs.py (نسخة main النهائية).

    الفلتر: الطرفين index,follow · مش بديلين بـhreflang متبادل · نفس اللغة.
    «مصدر مشترك واحد مش دليل تكرار» — صفحة سليمة ما تتضربش بسبب رابط واحد.

    ٣٠/١٢ ٠٣:٠٢ (main): الوركفلو بينفّذ `python3 ala-ras-build/gen.py status` من جذر الريبو،
    فـ`from tools.duplicate_pairs import …` بيرمي ImportError (مفيش `tools` في الـsys.path
    من الجذر)، و`import duplicate_pairs` كمان بيرمي — فالاستثناء اللي برّه بيحوّله **صفر**،
    والحقل في status.json بيقول `0` وهو ما قاسش حاجة. القياس على نفس الشجرة كان ٦.
    الإصلاح: تحميل الملف بمساره، و**ما نكتبش صفرًا مش مقيس** — بنرجّع None والحقل يبقى null.
    """
    import glob as _glob
    import importlib.util as _ilu
    _p = os.path.join(HERE, 'tools', 'duplicate_pairs.py')
    if not os.path.exists(_p):
        return None, {}
    try:
        _spec = _ilu.spec_from_file_location('duplicate_pairs', _p)
        _m = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_m)
    except Exception:  # noqa: BLE001
        return None, {}
    if not _glob.glob(os.path.join(root, '**', 'index.html'), recursive=True):
        return None, {}          # مسح صفر صفحات ≠ صفر تكرار
    return _m.duplicate_pairs_live(root)


def cmd_status(args):
    """Record the run, and say out loud when the system has stopped."""
    feed = load_feed(args.feed)
    now = dt.datetime.now(dt.timezone.utc)
    q = {}
    qp = os.path.join(HERE, "data", "queue.json")
    if os.path.exists(qp):
        q = json.load(open(qp, encoding="utf-8"))
    # 2026-12-29 01:28 (main): الفحص اللي ما اشتغلش يتكتب في الحالة كـskipped، مش يتساب صامت.
    body_checked = body_unchecked = body_partial = body_partial_recovered = 0
    # 2026-12-29 05:50 (main): عدّادات بتفصل «نضيف» عن «مش عارف» عن «مفيش حكم» — الرقم
    # اللي ما بيكذبش. body_overlap لوحده هو اللي بيوقف صفحة.
    quote_audit_body_rows = 0
    # 2026-12-30 07:00 (main): صفوف لسجلات مش موجودة في editorial/ — مش بتتشال من الملف
    # (الحذف بيروح في التاريخ) لكن ما بتتعدّش في العدّ الأساسي، وليها عدّاد لوحدها.
    orphan_rows = 0
    body_missing_judgment = 0
    body_overlap = 0
    # ٢٩/١٢ ١٩:٠٥ (main): «فيه حكم مش مفهوم» حاجة تانية خالص عن «مفيش حكم». عدّاد مستقل،
    # مش جوّه body_missing_judgment — لو خلطتهم، المرة الجاية مش هتعرف تميّز العطل ده من تاني.
    body_status_unknown = 0
    body_status_unknown_values = []
    body_overlap_slugs = []
    try:
        for _r in json.load(open(os.path.join(HERE, "data", "quote-audit.json"),
                                encoding="utf-8")):
            if (_r.get("kind") or "quote") != "body":
                continue
            if _r.get("orphan"):
                orphan_rows += 1
                continue
            quote_audit_body_rows += 1
            if _r.get("status") == "BODY_OVERLAP":
                body_overlap += 1
                if _r.get("slug") not in body_overlap_slugs:
                    body_overlap_slugs.append(_r.get("slug"))
            _s = _r.get("status")
            if _s == "body_clean":
                body_checked += 1
            elif _s == "body_unchecked":
                body_unchecked += 1
            elif _s == "body_partial":
                body_partial += 1
            elif _s not in ("body_clean", "body_clean_stored", "BODY_OVERLAP",
                            "body_partial", "body_unchecked"):
                # القايمة البيضا في البوابة؛ أي حالة برّاها بتتحجب. هنا بنعدّها بالاسم.
                body_status_unknown += 1
                if _s not in body_status_unknown_values:
                    body_status_unknown_values.append(_s)
            if _r.get("recovered"):
                body_partial_recovered += 1
    except (OSError, ValueError):
        pass
    # 2026-12-29 05:50 (main): كل سجل تحريري لازم يكون له حكم متن. اللي مالوش حكم بيتعدّ
    # هنا بالاسم — الرقم ده هو اللي بيبان في status.json بدل ما «قلة الصفوف» تبان «نضافة».
    try:
        _have = set()
        for _r in json.load(open(os.path.join(HERE, "data", "quote-audit.json"),
                                 encoding="utf-8")):
            if (_r.get("kind") or "quote") == "body":
                _have.add((_r.get("slug"), _r.get("lang")))
        for _rec in load_editorial():
            for _code in (_rec.get("langs") or {}):
                if (_rec.get("slug"), _code) not in _have:
                    body_missing_judgment += 1
    except (OSError, ValueError):
        pass
    # 2026-12-29 06:10 (main): الفحص ملف مشتق من السجلات. لو السجل اتغيّر والفحص ما اتغيّرش،
    # الفحص بيكدب — وكل رقم فوقه قديم. الفرق بيتقاس بالبصمة مش بالتاريخ: في CI كل الملفات
    # بتتكتب في نفس الثانية، فmtime بيقول «مفيش فرق» وهو فيه. البصمة = محتوى المتن + العنوان
    # لكل سجل، مربوطة ببصمة ملف الفحص نفسه؛ لو الفحص اتولد من جديد البصمة بتتحدث معاه.
    audit_stale = None
    audit_changed_records = 0
    records_since_audit = 0
    audit_shrunk_rows = 0
    # 2026-12-29 (main): البصمة بتقارن السجلات بالفحص. ده بيقارن الفحص بالوقت — فحص عمره
    # ساعات مش حكم على متن اتغيّر بعده.
    quotecheck_ran_at = None
    try:
        quotecheck_ran_at = (json.load(open(os.path.join(HERE, "data", "quotecheck-ran.json"),
                                            encoding="utf-8")) or {}).get("ran_at")
    except (OSError, ValueError):
        quotecheck_ran_at = None
    # ٣٠/١٢ ٠١:١٥ (main): فحص ناقص لازم يبان في status.json، مش في اللوج بس.
    _qc_td = quotecheck_timed_out()
    # ٣٠/١٢ ٠٢:١٢ (main): كل رقم في gate-failures.json لازم يبان مفسّر، مش مجموع غامض.
    # الخريطة بتعدّ الصفحات الواقفة لكل سبب (الجزء اللي قبل النقطتين).
    gate_failures_by_reason = {}
    try:
        _gf = json.load(open(os.path.join(HERE, "data", "gate-failures.json"), encoding="utf-8"))
        for _row in (_gf.get("failing_live_pages") or []):
            # «live_page_below_gate:a,b» غلاف حوالين الأسباب، مش سبب. بنفكّه ونعدّ اللي جواه.
            _probs = str(_row.get("problem") or "").replace("live_page_below_gate:", "")
            for _p in _probs.split(","):
                _reason = _p.split(":", 1)[0].strip()
                if _reason:
                    gate_failures_by_reason[_reason] = gate_failures_by_reason.get(_reason, 0) + 1
    except (OSError, ValueError):
        gate_failures_by_reason = {}
    # ٣٠/١٢ ٠٢:٤٣ (main): لينك ٤٠٤ في سجل منشور = مصدر معلن مش موجود. ده يتشال من السجل،
    # ومش زي المحجوب (٤٠٣/٤٢٩): المحجوب مصدره موجود، والميت مش موجود.
    dead_source_links = 0
    try:
        for _r in json.load(open(os.path.join(HERE, "data", "quote-audit.json"), encoding="utf-8")):
            for _u in (_r.get("unread_sources") or []):
                _rs = str(_u.get("reason") or "") + " " + str(_u.get("class") or "")
                if "http_404" in _rs or "http_410" in _rs:
                    dead_source_links += 1
    except (OSError, ValueError):
        dead_source_links = 0
    # ٣٠/١٢ ٠٢:٤٧ (main): أزواج الصفحات الحيّة اللي بتشترك في مصدر — تكرار حي بلا hreflang.
    # ٣٠/١٢ ٠٤:٣٨ (main): مصدرين للعدّادين بيقيسوا حاجة غلط.
    #   - `editorial-retracted/` = سجلات اتسحبت وصفحاتها بقت إشعار سحب. مش «صفحة بلا سجل»،
    #     ومصادرها مش دليل تكرار — الصفحة مش مقال حيّ.
    #   - صفحات الخدمات اليومية والأقسام (`daily-services.json` + `en` + `trends`) صفحات
    #     تنقّل عمرها ما كان لها سجل.
    _RETRACTED_SLUGS = set()
    _rd = os.path.join(HERE, "editorial-retracted")
    if os.path.isdir(_rd):
        try:
            _rd_names = sorted(_n for _n in os.listdir(_rd) if _n.endswith(".json"))
        except OSError:
            _rd_names = []
        for _n in _rd_names:
            _RETRACTED_SLUGS.add(_n[:-5])
            try:
                _j = json.load(open(os.path.join(_rd, _n), encoding="utf-8"))
            except (OSError, ValueError):
                continue
            for _r in (_j if isinstance(_j, list) else [_j]):
                if isinstance(_r, dict) and _r.get("slug"):
                    _RETRACTED_SLUGS.add(str(_r["slug"]))
    # 2026-12-30 22:12 (main): `search` صفحة أداة مش مقال، فمالهاش سجل تحريري — وكانت
    # بتتحسب «صفحة بلا سجل» كل دورة (pages_without_record = 1). بتتضاف للاستثناءات هنا،
    # مش في التقرير: الرقم لازم يبقى صفر من غير تفسير كل مرة.
    _HUB_SLUGS = {"en", "trends", "search"}
    # ٣٠/١٢ ٠٥:٥٠ (main): صفحات الـhub بتتولّد من مانيفستات في `data/hubs/*.json`
    # (مش `ala-ras-build/data/`). الاسم = اسم الملف أو `id`. صفحة الـhub مولَّدة من
    # مانيفستها، فمش «صفحة بلا سجل» — السجل بتاعها هو المانيفست.
    _hubs_dir = os.path.join(os.path.dirname(HERE), "data", "hubs")
    if os.path.isdir(_hubs_dir):
        try:
            for _n in sorted(os.listdir(_hubs_dir)):
                if not _n.endswith(".json"):
                    continue
                _HUB_SLUGS.add(_n[:-5])
                try:
                    _j = json.load(open(os.path.join(_hubs_dir, _n), encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                if isinstance(_j, dict):
                    for _k in ("slug", "id"):
                        if _j.get(_k):
                            _HUB_SLUGS.add(str(_j[_k]).strip("/").split("/")[-1])
        except OSError:
            pass
    try:
        _ds = json.load(open(os.path.join(HERE, "data", "daily-services.json"), encoding="utf-8"))
        for _p in (_ds.get("pages") or []):
            if isinstance(_p, dict) and _p.get("slug"):
                _HUB_SLUGS.add(str(_p["slug"]))
    except (OSError, ValueError):
        pass
    duplicate_pairs_excluded_retracted = 0
    duplicate_pairs_live_n, duplicate_pairs_live_list = None, {}
    _dp_choice = {"resolved": None, "index_html": 0, "candidates": [],
                  "outdir_arg": getattr(args, "outdir", "") or ""}
    try:
        # ٣٠/١٢ ٠٣:١٩ (main): _site_dir بيتحسب هنا — قبل كده كان بيتقرا قبل تعريفه فبيرمي
        # UnboundLocalError، والـexcept بيحوّلها None، فالرقم يفضل null وهو مش مقيس.
        # ٣٠/١٢ ٠٣:٢٣ (main): الوركفلو بينفّذ من جذر الريبو، و`--outdir ../ala-ras-kol-daqiqa`
        # بيتحسب من الـcwd → بره الريبو → صفر صفحات → null. المسار بيتحسب من HERE مش من الـcwd.
        # مقيس: `../ala-ras-kol-daqiqa` من الجذر = ٠ صفحات · `ala-ras-kol-daqiqa` = ٤٨٠ صفحة (٦ أزواج).
        import glob as _glob   # ٣٠/١٢ ٠٣:٤٦ (main): الـalias كان محلي في الدالة التانية -> NameError
        _dp_root = getattr(args, "outdir", "") or os.path.join("..", "ala-ras-kol-daqiqa")
        if not os.path.isabs(_dp_root):
            # ٣٠/١٢ ٠٣:٤٤ (main): الصيغتين مستخدمتين في الوركفلو — `../ala-ras-kol-daqiqa` (خطوة
            # البناء) و`ala-ras-kol-daqiqa` (خطوة الحارس) — والأولى نسبةً لـHERE والتانية لجذر
            # الريبو. وفيه مجلد شبح `ala-ras-build/ala-ras-kol-daqiqa` بصفر صفحات، فاختيار «أول
            # مجلد موجود» بيغلط. بنختار المرشح اللي فيه **أكتر index.html**، ومفيش صفحات = null.
            _best, _best_n = None, -1
            _dp_tried = []
            for _base in (HERE, os.path.dirname(HERE), os.getcwd()):
                _cand = os.path.normpath(os.path.join(_base, _dp_root))
                if not os.path.isdir(_cand):
                    _dp_tried.append({"path": _cand, "exists": False})
                    continue
                _n = len(_glob.glob(os.path.join(_cand, '**', 'index.html'), recursive=True))
                _dp_tried.append({"path": _cand, "exists": True, "index_html": _n})
                if _n > _best_n:
                    _best, _best_n = _cand, _n
            _dp_root = _best or os.path.normpath(os.path.join(HERE, _dp_root))
            # ٣٠/١٢ ٠٤:٠٥ (main): الرقم بلا شجرته مش رقم. البناء طلع ٥ والقياس المحلي ٢١
            # على نفس الكود — يعني المسار اللي اتحل في CI مش شجرة الموقع. بنكتب المسار
            # اللي اتحل وعدد index.html في كل مرشح، فالرقم يبان معاه على أنهي شجرة اتقاس.
            _dp_choice = {"resolved": _dp_root, "index_html": max(_best_n, 0),
                          "candidates": _dp_tried, "outdir_arg": getattr(args, "outdir", "") or ""}
        if _dp_choice.get("resolved") is None:
            # مسار مطلق (أو مرشح واحد): برضه بيتسجل مع عدد صفحاته، عشان الرقم يبان مع شجرته.
            _dp_choice = {"resolved": _dp_root,
                          "index_html": len(_glob.glob(os.path.join(_dp_root, '**', 'index.html'),
                                                       recursive=True)) if os.path.isdir(_dp_root) else 0,
                          "candidates": [{"path": _dp_root, "exists": os.path.isdir(_dp_root)}],
                          "outdir_arg": getattr(args, "outdir", "") or ""}
        duplicate_pairs_live_n, duplicate_pairs_live_list = duplicate_pairs_live(_dp_root)
        # ٣٠/١٢ ٠٤:٣٨ (main): صفحة سجلها مسحوب مش مقال حيّ — مصادرها ما تعملش زوج تكرار.
        if isinstance(duplicate_pairs_live_list, dict) and _RETRACTED_SLUGS:
            for _k in [k for k in duplicate_pairs_live_list
                       if any(str(x).strip('/').split('/')[-1] in _RETRACTED_SLUGS
                              for x in (k if isinstance(k, tuple) else (k,)))]:
                duplicate_pairs_live_list.pop(_k, None)
                duplicate_pairs_excluded_retracted += 1
            duplicate_pairs_live_n = len(duplicate_pairs_live_list)
        if duplicate_pairs_live_n is None:
            print("::warning::duplicate_pairs_live ما اتقاسش (ملف مش موجود أو صفر صفحات) — الحقل null مش 0")
    except Exception as _e:  # noqa: BLE001
        duplicate_pairs_live_n = None
        print("::warning::duplicate_pairs_live مش اشتغلت: %s" % type(_e).__name__)
    # ٣٠/١٢ ٠٤:١٢ (main): رقمين بمعنيين، مش رقم واحد بيتفسّر في الرسالة.
    # `duplicate_pairs_live` = كل زوج حيّ (الطرفين index,follow وبيشتركوا مصدر).
    # `duplicate_pairs_confirmed` = نفسه ناقص الأزواج اللي **اتأكد بالاسم** إنها حدثين
    # مختلفين مش تكرار. الإقصاء هنا في الكود، مش في الكلام على الشات.
    _DP_NOT_DUPLICATES = [
        (("unicef-gaza-387-children-ceasefire-winter", "wfp-yemen-malnutrition-generation"),
         "حدثين مختلفين: أطفال غزة (يونيسف) مقابل سوء التغذية في اليمن (WFP)"),
        (("trends/تعليق-الرحلات-الجوية-في-مطار-بيروت-صباح-الأحد-عقب-إغلاق-أنصا",
          "trends/مطار-بيروت-يستأنف-رحلاته-بعد-تعليق-أنصار-حزب-الله-قطع-الطرقا"),
         "حدثين مختلفين: تعليق الرحلات صباح الأحد مقابل استئنافها بعده"),
        (("nk-400m-ai-hacking", "trend-facestealer-400m-vs-6-3b"),
         "زاويتين: التانية بتفصل ٤٠٠ مليون عن ٦.٣ مليار"),
        (("fca-ai-agents-bank-data-warning", "uk-fca-ai-agents-bank-passwords"),
         "زاويتين: التانية فيها رقم ٣٢٪"),
        (("egypt-fertility-2-3", "trend-egypt-fertility-2-3-first-time"),
         "زاويتين: التانية فيها تفصيل ١.٤٦ شمال وصعيد"),
        (("israel-evacuation-warning-nabi-sheet-bekaa", "israeli-strikes-nabi-chit-bekaa-mosque-10km"),
         "إنذار إخلاء ≠ ضربات بعده"),
        (("tel-aviv-29-arrests-ayalon-netanyahu-supporters-eisenkot",
          "tel-aviv-protests-123-injured-eisenkot-netanyahu-camps"),
         "معتقلين ≠ إصابات"),
        (("fca-ai-agents-bank-data-warning",
          "trends/بريطانيا-تحذر-هل-تشارك-بيانات-مصرفية-مع-وكلاء-الذكاء-الاصطنا"),
         "خبر خام ≠ زاوية: fca-ai-agents-bank-data-warning 35٬303 · trends/بريطانيا-تحذر-هل-تشارك-بيانات-مصرفية-مع-وكلاء-الذكاء-الاصطنا 13٬671 — الخبر الأساسي مقابل تحليل بيانات البنوك (١ من ٨ مستعد يفوّض وكيل)، مش نسخة"),
        (("trends/بريطانيا-تحذر-هل-تشارك-بيانات-مصرفية-مع-وكلاء-الذكاء-الاصطنا",
          "uk-fca-ai-agents-bank-passwords"),
         "خبر خام ≠ زاوية: trends/بريطانيا-تحذر-هل-تشارك-بيانات-مصرفية-مع-وكلاء-الذكاء-الاصطنا 13٬671 · uk-fca-ai-agents-bank-passwords 37٬071 — الخبر الأساسي مقابل زاوية كلمات المرور و٣٢٪، مش نسخة"),
        (("trend-egypt-fertility-2-3-first-time",
          "trends/لأول-مرة-في-تاريخ-مصر-وزير-الصحة-يعلن-تراجع-معدل-الإنجاب-إلى"),
         "خبر خام ≠ زاوية: trend-egypt-fertility-2-3-first-time 43٬726 · trends/لأول-مرة-في-تاريخ-مصر-وزير-الصحة-يعلن-تراجع-معدل-الإنجاب-إلى 12٬338 — الخبر الأساسي مقابل تفصيل ١.٤٦ شمال وصعيد، مش نسخة"),
    ]
    duplicate_pairs_confirmed = None
    duplicate_pairs_excluded = []
    # ١/١ ٠٨:١٨ (main): استثناء على زوج مش حيّ = رقم بيقول «مستثنى» وهو مش موجود.
    # بنقيسه كل دورة ونسمّيه، ومش بنشيله لوحدنا — الشيل قرار، مش قياس.
    _dp_stale = []
    if duplicate_pairs_live_n is not None:
        _dp_keys = set()
        try:
            _dp_items = duplicate_pairs_live_list.items() if isinstance(duplicate_pairs_live_list, dict) \
                else duplicate_pairs_live_list
            for _k in _dp_items:
                _dp_keys.add(tuple(sorted(str(x) for x in (_k[0] if isinstance(_k, tuple) and
                                                           len(_k) == 2 and isinstance(_k[1], int) else _k))))
        except (TypeError, IndexError):
            _dp_keys = set()
        for _pair, _why in _DP_NOT_DUPLICATES:
            if tuple(sorted(_pair)) in _dp_keys:
                duplicate_pairs_excluded.append({"pair": list(_pair), "why": _why})
        # ٣٠/١٢ ٠٨:٥٧ (main): قاعدة نمط، مش مدخل في اللستة. `trends/<slug>` و`trend-<slug>`
        # بنفس السلَج = نفس الخبر بزاويتين بالتصميم (صفحة الخبر الخام + صفحة التحليل)،
        # مش نسخة. لستة استثناءات بتكبر كل يوم بتقيس اللي حطناه فيها مش الواقع — والقاعدة
        # دي بتخلّي الصفحة الجديدة من نفس النوع ما ترفعش العدّاد تاني.
        _dp_twins = 0
        for _k in sorted(_dp_keys):
            _a, _b = _k[0], _k[1]
            _twin = False
            for _x, _y in ((_a, _b), (_b, _a)):
                if str(_x).startswith("trends/"):
                    _s = str(_x)[len("trends/"):].strip("/")
                    if str(_y).strip("/") == "trend-" + _s:
                        _twin = True
                        break
            if not _twin:
                continue
            if any(set(_k) == set(str(x) for x in _e.get("pair") or []) for _e in duplicate_pairs_excluded):
                continue
            duplicate_pairs_excluded.append({
                "pair": list(_k),
                "why": "نمط: trends/<slug> مقابل trend-<slug> — خبر خام مقابل زاوية، مش نسخة"})
            _dp_twins += 1
        if _dp_twins:
            print("duplicate_pairs: %d زوج توأم (trends/ مقابل trend-) اتستثنى بالنمط" % _dp_twins)
        duplicate_pairs_confirmed = duplicate_pairs_live_n - len(duplicate_pairs_excluded)
        # ٣٠/١٢ ١٤:٢٠ (وكيل ١٣٨ — أمر main): الرقم الواحد بيخلط حاجتين مختلفتين:
        # تكرار **متعالج** (canonical الطرف التاني بيشاور على الأول) وتكرار **مفتوح**.
        # بنفصلهم بدل ما نخفي الـ٨ عشان نرضي شرط البوابة:
        #   duplicate_pairs_handled   = الأزواج اللي canonical واحد من طرفيها بيشاور على التاني
        #   duplicate_pairs_unhandled = الباقي — **ده اللي البوابة بتتحاسب عليه**
        # duplicate_pairs_confirmed بيفضل زي ما هو (live − excluded) للتوافق.
        duplicate_pairs_handled = 0
        duplicate_pairs_unhandled = None
        duplicate_pairs_handled_list = []
        try:
            _excl_keys = {tuple(sorted(str(_x) for _x in (_e.get("pair") or [])))
                          for _e in duplicate_pairs_excluded}
            _canon_cache = {}

            def _canon_target(_slug):
                """الـslug اللي canonical الصفحة بيشاور عليه، أو None."""
                if _slug in _canon_cache:
                    return _canon_cache[_slug]
                _tgt = None
                try:
                    _hp = os.path.join(_dp_root, str(_slug), "index.html")
                    _hh = open(_hp, encoding="utf-8", errors="replace").read()
                    _mt = re.search(r'<link[^>]*\brel=["\']canonical["\'][^>]*>', _hh, re.I)
                    if _mt:
                        _hm = re.search(r'href=["\']([^"\']+)["\']', _mt.group(0))
                        if _hm:
                            _u = urllib.parse.unquote(_hm.group(1)).rstrip("/")
                            _tgt = _u.split("/ala-ras-kol-daqiqa/")[-1].strip("/")
                except OSError:
                    _tgt = None
                _canon_cache[_slug] = _tgt
                return _tgt

            for _k in sorted(_dp_keys):
                if _k in _excl_keys:
                    continue
                _ca, _cb = _canon_target(_k[0]), _canon_target(_k[1])
                if _cb == str(_k[0]).strip("/") or _ca == str(_k[1]).strip("/"):
                    duplicate_pairs_handled += 1
                    duplicate_pairs_handled_list.append(
                        {"pair": [_k[0], _k[1]],
                         "why": "canonical الطرف التاني بيشاور على الأول — متعالج"})
            duplicate_pairs_unhandled = (len(_dp_keys) - len(duplicate_pairs_excluded)
                                         - duplicate_pairs_handled)
        except Exception as _dpe:  # noqa: BLE001
            print("::warning::duplicate_pairs handled/unhandled ما اتحسبوش: %s" % type(_dpe).__name__)
            duplicate_pairs_handled = 0
            duplicate_pairs_unhandled = duplicate_pairs_confirmed
        # ١/١ ٠٨:١٨ (main): كل استثناء يتأكد إنه لسه حيّ. اللي زوجه مش في الأزواج الحيّة
        # بيتسجل في excluded_stale — الرقم اللي كان بيعدّ استثناءات ميتة بقى يقول كده.
        _excl_now = {tuple(sorted(str(_x) for _x in (_e.get("pair") or [])))
                     for _e in duplicate_pairs_excluded}
        for _e in duplicate_pairs_excluded:
            _k = tuple(sorted(str(_x) for _x in (_e.get("pair") or [])))
            if _k not in _dp_keys:
                _dp_stale.append({"pair": list(_e.get("pair") or []),
                                  "why": str(_e.get("why") or "")[:160],
                                  "state": "الزوج مش حيّ — الاستثناء ميت"})
        if _dp_stale:
            print("duplicate_pairs: %d استثناء على زوج مش حيّ (excluded_stale)" % len(_dp_stale))
    # ٣٠/١٢ ٠٢:٣٧ (main): سجل موجود في مكانين. لو اتنين، أي تعديل في واحد بيضيع بصمت.
    # العدّ بالـslug: editorial/ (اللي load_editorial بيقراه) مقابل data/drafts/.
    records_in_two_places = []
    try:
        _ed = {str(r.get("slug") or "") for r in load_editorial()}
        _dr_dir = os.path.join(HERE, "data", "drafts")
        if os.path.isdir(_dr_dir):
            for _n in sorted(os.listdir(_dr_dir)):
                if not _n.endswith(".json"):
                    continue
                try:
                    _j = json.load(open(os.path.join(_dr_dir, _n), encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                _s = str((_j.get("slug") if isinstance(_j, dict) else "") or _n[:-5])
                if _s and _s in _ed:
                    records_in_two_places.append(_s)
    except OSError:
        records_in_two_places = []
    # ٣٠/١٢ ٠٢:٢٥ (main): مصدر محجوب (٤٠٣/٤٢٩) مش نقص في محتوى الصفحة — بيتسجل بعدد
    # منفصل عشان ما يتخلطش بأرقام الجودة.
    sources_blocked = 0
    sources_unmeasured = 0
    try:
        for _r in json.load(open(os.path.join(HERE, "data", "quote-audit.json"), encoding="utf-8")):
            for _u in (_r.get("unread_sources") or []):
                _rs = str(_u.get("reason") or "") + " " + str(_u.get("class") or "")
                # ٣٠/١٢ ٠٤:٤٠ (main): مهلة/فشل شبكة = `unmeasured`، مش محجوب ومش ميت.
                # الخلط بينهم هو اللي خلّى ٦٠٪ من «المحجوب» يفتح في إعادة القياس.
                if _u.get("class") == "unmeasured":
                    sources_unmeasured += 1
                    continue
                if "http_403" in _rs or "http_429" in _rs or "paywall" in _rs:
                    sources_blocked += 1
    except (OSError, ValueError):
        sources_blocked = 0
        sources_unmeasured = 0
    # ٣٠/١٢ ٠٢:١٢ (main): اقتباس حرفي اتأكد من صفحة أقصر من ٢٥٠٠ حرف — استثناء مكتوب
    # ومعدود. لو الرقم بيكبر يبقى السقف نفسه محتاج مراجعة.
    short_source_verified_pages = 0
    try:
        for _r in json.load(open(os.path.join(HERE, "data", "quote-audit.json"), encoding="utf-8")):
            if (_r.get("kind") or "quote") != "quote":
                continue
            if str(_r.get("status") or "").startswith("verbatim") and (_r.get("captured") or 0) < 2500:
                short_source_verified_pages += 1
    except (OSError, ValueError):
        short_source_verified_pages = 0
    # ٣٠/١٢ ٠٢:٠٥ (main): صفحة تقول index,follow وفي نفس الوقت canonical بيشاور على صفحة
    # تانية = صفحة بتكذب على محرك البحث. العدد لازم يبقى صفر، وأي رقم فوق الصفر معناه
    # تعارض بين الخريطة وإشارة الصفحة نفسها.
    canonical_mismatch_pages = []
    for _rel, _cfg in _seo_pages_cfg().items():
        if not isinstance(_cfg, dict):
            continue
        _can = _cfg.get("canonical")
        if not _can or str(_cfg.get("robots", "")).startswith("noindex"):
            continue
        _own = "/ala-ras-kol-daqiqa/" + _rel.replace("index.html", "").strip("/")
        _tgt = "/" + _can.split("msalah3003-blip.github.io", 1)[-1].strip("/")
        if _tgt.rstrip("/") != _own.rstrip("/"):
            canonical_mismatch_pages.append(_rel)
    try:
        _ap = os.path.join(HERE, "data", "quote-audit.json")
        _fp_path = os.path.join(HERE, "data", "audit-fingerprint.json")
        _a_hash = hashlib.sha1(open(_ap, "rb").read()).hexdigest() if os.path.exists(_ap) else ""
        # 2026-12-29 19:00 (main): عدد صفوف المتن في الملف دلوقتي، وعدد اللي المفروض يكون.
        _body_rows_now = 0
        _expected_pairs = 0
        try:
            for _r in json.load(open(_ap, encoding="utf-8")):
                if (_r.get("kind") or "quote") == "body":
                    _body_rows_now += 1
        except (OSError, ValueError):
            _body_rows_now = 0
        for _rec in load_editorial():
            _expected_pairs += len((_rec.get("langs") or {}))
        _bodies = {}
        for _rec in load_editorial():
            _ar = (_rec.get("langs") or {}).get("ar") or {}
            _bodies[_rec.get("slug")] = hashlib.sha1(
                ("\n".join(_ar.get("body") or []) + "\n" + (_ar.get("title") or "")
                 ).encode("utf-8")).hexdigest()
        _fp = {}
        if os.path.exists(_fp_path):
            _fp = json.load(open(_fp_path, encoding="utf-8")) or {}
        if not _fp.get("audit_sha1"):
            # أول مرة: مفيش بصمة، فمفيش دليل إن الفحص على المتن الحالي. بتتكتب وتعلن مرة واحدة.
            audit_stale = True
        elif _fp.get("audit_sha1") != _a_hash:
            audit_stale = False          # الفحص نفسه اتولد من جديد، فالبصمة بتتحدث عليه
        else:
            _old = _fp.get("bodies") or {}
            audit_changed_records = len([1 for _s, _h in _bodies.items() if _old.get(_s) != _h])
            # 2026-12-29 (main): البصمة بتقول «مفيش تعديل» ومش بتقول «فيه إضافة». الرقم ده
            # بيعد السجلات اللي دخلت بعد آخر فحص، عشان audit_stale = false متبقاش شهادة نضافة.
            records_since_audit = len([1 for _s in _bodies if _s not in _old])
            audit_stale = bool(audit_changed_records)
        # 2026-12-29 19:00 (main): الحكم النهائي بعدد الصفوف مش بالبصمة. البصمة بتتحدث مع أي
        # ملف جديد، فمش بتشوف ملف **أصغر**. اللي حصل: ١٨٧ صف متن بقوا ٧ (كلها timeout)،
        # والبصمة اتحدثت، وaudit_stale قال false والموقع قعد ٥ ساعات و٤٢ دقيقة واقف.
        # القاعدة: الملف أصغر من اللي قبله = stale، مهما كانت البصمة. وأقل من عدد السجلات = stale.
        _prev_rows = int(_fp.get("body_rows") or 0)
        if _prev_rows and _body_rows_now < _prev_rows:
            audit_stale = True
            audit_shrunk_rows = _prev_rows - _body_rows_now
        if _expected_pairs and _body_rows_now < _expected_pairs:
            audit_stale = True
        if audit_stale is False or not _fp.get("audit_sha1"):
            json.dump({"audit_sha1": _a_hash, "bodies": _bodies,
                       "body_rows": _body_rows_now,
                       "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")},
                      open(_fp_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except (OSError, ValueError):
        audit_stale = True
    # 2026-12-29 06:57 (main): البصمة بتقارن آخر تشغيل باللي قبله، فمش شايفة صف قديم لو الفحص
    # اتولد بعد تعديل السجل. الدليل المباشر إن الصف نفسه ما يطابقش السجل:
    #   - عدد المصادر المعلنة في الصف ≠ عددها في السجل، أو
    #   - المصدر اللي اتلقى فيه النص (found_in) مش من مصادر السجل الحالية.
    # ده اللي كشف apple: الصف بيقول ١٣ كلمة من almashhad.news، والسجل بقى مصدرين (arageek
    # وyoum7) والقياس الحقيقي ٠ — وaudit_stale كان بيقول false.
    if quotecheck_ran_at:
        try:
            # ٣٠/١٢ ٠٠:٣٧ (main): الختم ممكن يجي بلا offset (صيغة قديمة أو كاتب تاني)، والطرح
            # من now(timezone.utc) بيرمي TypeError مش ValueError — فكان بيعدّي ويكسر البناء.
            _qc_when = dt.datetime.fromisoformat(quotecheck_ran_at)
            if _qc_when.tzinfo is None:
                _qc_when = _qc_when.replace(tzinfo=dt.timezone.utc)
            _qc_age_h = (dt.datetime.now(dt.timezone.utc) - _qc_when).total_seconds() / 3600.0
            if _qc_age_h > 1:
                audit_stale = True
        except (ValueError, TypeError):
            audit_stale = True
    else:
        audit_stale = True
    # 2026-12-29 (main): كام كتابة على مسار مش ملك صاحبها النهاردة. الحارس بيسجّل ومش بيمنع،
    # فالرقم ده هو اللي بيقول إن الملكية محتاجة إعادة توزيع.
    gate_events_today = 0
    try:
        _gp = os.path.join(os.path.dirname(HERE), "gate-exits.jsonl")
        _gday = dt.datetime.now(dt.timezone.utc).date().isoformat()
        for _line in open(_gp, encoding="utf-8"):
            _line = _line.strip()
            if not _line:
                continue
            try:
                _e = json.loads(_line)
            except ValueError:
                continue
            if str(_e.get("at") or "")[:10] == _gday:
                gate_events_today += 1
    except OSError:
        gate_events_today = 0
    # ٣٠/١٢ ٠٩:٢٥ (main): `audit_mismatched_rows` كان بيخلط حاجتين: «مصادر السجل اتغيرت بعد
    # الأوديت» (إشارة إن الأوديت قديم) و«الاقتباس مش مطابق للمصدر» (عيب). الأربعة اللي طلعوا
    # الساعة ٠٩:٢٣ اتفحصوا بالمصدر الحقيقي: تلاتة منهم الاقتباس **حرفي** في المصدر
    # (anthropic ← cnbcarabia، supermoon ← science.nasa.gov، trump ← arabic.cnn)، والرابع
    # `brazil-nursing-home` اقتباسه **فاضي** (`no_quote`) مش متطابق غلط. فالفصل بقى:
    # - `audit_mismatched_rows`: الاقتباس مش متطابق فعلًا (`not_found`/`fetch_error`) أو
    #   الاقتباس اتلقى في مصدر **مش معلن** — دول اللي الهدف بتاعهم صفر.
    # - `audit_sources_changed_rows`: مصادر السجل اتغيرت بعد الأوديت — إشارة تحديث، مش عيب،
    #   وبتفضل تخلي `audit_stale` صادق.
    # - `quote_empty_rows`: سجل باقتباس فاضي — عيب محتوى، بيتعدّ لوحده عشان مايتلبسش بالتكرار.
    audit_mismatched_rows = 0
    audit_mismatched_slugs = []
    audit_sources_changed_rows = 0
    audit_sources_changed_slugs = []
    audit_matched_by_article_id_rows = 0
    audit_matched_by_article_id_slugs = []
    quote_empty_rows = 0
    quote_empty_slugs = []
    quote_intentional_rows = 0
    quote_intentional_slugs = []
    try:
        _rows = {}
        _qrow = {}
        for _r in json.load(open(os.path.join(HERE, "data", "quote-audit.json"),
                                 encoding="utf-8")):
            if (_r.get("kind") or "quote") == "body":
                _rows[(_r.get("slug"), _r.get("lang"))] = _r
            else:
                _qrow[(_r.get("slug"), _r.get("lang"))] = _r
        # ٣٠/١٢ ٠٩:٥٠ (main): `found_in` في الأوديت بيتكتب أحيانًا بـ« (evidence)» في آخره،
        # وده كان بيخلّي المقارنة تفشل لمجرد اللاحقة — ٢٣ من ٣١ «مصدر مش معلن» كانوا مصادر
        # **معلنة فعلًا**. فالمقارنة بقت على مفتاح نظيف للرابط (بدون scheme/www/query/شرطة
        # أخيرة)، واللاحقة بتتشال قبل المقارنة.
        def _src_key(_u):
            # ٣٠/١٢ ١٠:١٩: نفس الرابط بيتكتب مرتين بشكلين — مرة بـpercent-encoding ومرة
            # بحروف عربية خام (`%D8%AA` مقابل `ت`). فالمفتاح بيفكّ الـencoding قبل المقارنة،
            # وإلا السجل بيفضل «مصدر مش معلن» ومصدره معلن حرفيًا.
            _u = re.sub(r"\s*\((?:evidence|note)\)\s*$", "", str(_u or "")).strip()
            _u = _u.split("#", 1)[0].split("?", 1)[0]
            _u = _u.split("://", 1)[-1]
            _u = urllib.parse.unquote(_u).strip().lower()
            _u = _u[4:] if _u.startswith("www.") else _u
            return _u.rstrip("/")
        def _src_article_key(_u):
            # ٣٠/١٢ ١١:٥٥ (main, coordination#1727 sweep): نفس المقال بيتكتب بسبلين في المسار
            # (`…/لإنشاء-٦٨-مدرسة` مقابل `…/لإنشاء-نِ٨-مدرسة`)، والاتنين بيرجعوا ٢٠٠ بنفس
            # العنوان ونفس الجملة. المفتاح هنا (المضيف + أول مقطع رقمي من ٥ أرقام أو أكتر في
            # المسار) — بيمسك الحالة دي بس، ومش بيساوي أي رابطين غير كده. اللي بيتطابق كده
            # بيتعلن في عدّاد مستقل، مش بيتخفي.
            _u = re.sub(r"\s*\((?:evidence|note)\)\s*$", "", str(_u or "")).strip()
            _u = _u.split("#", 1)[0].split("?", 1)[0]
            _u = _u.split("://", 1)[-1]
            _u = urllib.parse.unquote(_u).strip().lower()
            _u = _u[4:] if _u.startswith("www.") else _u
            _parts = _u.rstrip("/").split("/")
            for _seg in _parts[1:]:
                if _seg.isdigit() and len(_seg) >= 5:
                    return _parts[0] + "/#" + _seg
            return ""
        _mism, _moved = [], []
        for _rec in load_editorial():
            _ar = (_rec.get("langs") or {}).get("ar") or {}
            _slug = _rec.get("slug")
            _qr = _qrow.get((_slug, "ar")) or {}
            _st = str(_qr.get("status") or "")
            _found = str(_qr.get("found_in") or "")
            # ٣٠/١٢ ٠٩:٥٣ (main): `no_quote: true` في السجل = **حالة سليمة معلَّمة**، مش عيب.
            # سجل مفيش فيه جملة تصلح اقتباس بيتعلّم صريح، والصفحة بتترندر من غير blockquote
            # عن قصد. اللي بيتحسب في `quote_empty_rows` هو اللي **لسه معلّق**: مفيش اقتباس
            # ومفيش تعليم. الاتنين بيتعلنوا بالاسم.
            if _st == "no_quote":
                # ٣٠/١٢ ١١:٥٩: `no_quote` لوحده مش بيفضل في السجل — السجل بيتكتب من المحرك
                # وبيرجع `quote: null` + `quote_removed` (سبب الإزالة) من غير الفلاج، وده اللي
                # رجّع `alexandria-ai-heritage-forum` للعدّاد الفاضي في بناء 09:53:14Z (١→٠→١).
                # فالحالتين بيتقروا إعلان صريح: الفلاج، أو سبب الإزالة المكتوب في السجل نفسه.
                if _ar.get("no_quote") or _ar.get("quote_removed"):
                    quote_intentional_rows += 1
                    quote_intentional_slugs.append(_slug)
                else:
                    quote_empty_rows += 1
                    quote_empty_slugs.append(_slug)
            _r = _rows.get((_slug, "ar"))
            if not _r:
                continue
            _decl = [x.get("url") for x in (_ar.get("sources") or []) if x.get("url")]
            # ٣٠/١٢ ١١:٣٩: الأوديت بيخزّن `found_in` مقطوع أحيانًا (maspero…%D8%A8%D8 بدل
            # الرابط الكامل)، فالمقارنة الحرفية بتفشل ومصدر معلن بيتقال عليه «مش معلن».
            # فالمطابقة بقت تسمح إن مفتاح يكون بادئة للتاني (بحد أدنى ٢٠ حرف عشان ما يبقاش
            # تطابق دومين فاضي).
            def _src_declared(_f, _decl):
                _k = _src_key(_f)
                if not _k:
                    return True
                for _d in _decl:
                    _dk = _src_key(_d)
                    if _k == _dk:
                        return True
                    if len(_k) >= 20 and len(_dk) >= 20 and (_dk.startswith(_k) or _k.startswith(_dk)):
                        return True
                return False
            if _found and not _src_declared(_found, _decl):
                _ak = _src_article_key(_found)
                if _ak and _ak in {_src_article_key(_d) for _d in _decl}:
                    audit_matched_by_article_id_rows += 1
                    audit_matched_by_article_id_slugs.append(_slug)
                else:
                    _mism.append({"slug": _slug, "why": "found_in_not_declared"})
                    continue
            # ٣٠/١٢ ٠٩:٤٩ (main): الحالتين دول سليمتين مش عيب — العدّاد يقيس العيب
            # مش الوضع الطبيعي: verbatim_evidence (اقتباس متحقق بالإثبات) و
            # translated_skip (ترجمة متخطية). بالتعريف القديم كانوا بيتحسبوا عدم تطابق
            # (٤٠ من ٤٣)، والهدف «صفر» ما كانش قابل للوصول.
            if _st and _st not in ("verbatim", "no_quote", "verbatim_evidence", "translated_skip"):
                _mism.append({"slug": _slug, "why": "quote_" + _st})
                continue
            if (_r.get("sources_declared") is not None
                    and int(_r.get("sources_declared") or 0) != len(_decl)):
                _moved.append({"slug": _slug, "why": "sources_changed"})
        audit_mismatched_rows = len(_mism)
        audit_mismatched_slugs = _mism
        audit_sources_changed_rows = len(_moved)
        audit_sources_changed_slugs = _moved
        if _moved and not audit_stale:
            audit_stale = True
    except (OSError, ValueError):
        pass
    # 2026-12-29: عدّاد المرفوضين من الملف اللي البناء بيكتبه — قياس، مش تقدير.
    rejected_total = rejected_today = 0
    try:
        _rj = json.load(open(os.path.join(HERE, "data", "rejected.json"), encoding="utf-8"))
        _rows = _rj.get("rows") or []
        rejected_total = len(_rows)
        _today = now.date().isoformat()
        rejected_today = sum(1 for _r in _rows if str(_r.get("at") or "").startswith(_today))
    except (OSError, ValueError):
        pass
    sp = os.path.join(HERE, "data", "status.json")
    prev = {}
    if os.path.exists(sp):
        try:
            prev = json.load(open(sp, encoding="utf-8"))
        except Exception:
            prev = {}

    feed_at = None
    feed_at_error = None
    if feed.get("generated_at"):
        try:
            feed_at = dt.datetime.fromisoformat(feed["generated_at"].replace("Z", "+00:00"))
        except Exception as _e:
            feed_at = None
            feed_at_error = "unparsable generated_at %r (%s)" % (feed.get("generated_at"), _e)
    else:
        feed_at_error = "missing generated_at in the feed"
    feed_age = round((now - feed_at).total_seconds() / 60.0) if feed_at else None
    # 2026-12-30 16:10 (main): الفيد بيتولد من غير بناء، فأي عمر متخزّن في status.json بيقدم
    # من نفسه والقارئ بياخده كأنه دلوقتي. المقيس 16:05: البناء 13:33Z قال ٦٣ دقيقة (صح وقتها)
    # والفيد الحقيقي كان ١٣ دقيقة. القرار (main): الرقم ده يتشال من الملف خالص — القارئ يحسب
    # من feed_generated_at. feed_age هنا بيتحسب للـstate بس، ومش بيتنشر.
    if feed_age is not None and prev.get("feed_generated_at") \
            and prev.get("feed_generated_at") != feed.get("generated_at"):
        print("status: الفيد اتولد من جديد بعد آخر بناء (%s -> %s) — العمر المنشور مش رقم مخزّن"
              % (prev.get("feed_generated_at"), feed.get("generated_at")))

    pages = load_editorial()
    # 2026-12-30 07:30 (main): سجلين بيتكلموا عن نفس الواقعة من نفس رابط المصدر = زوج محتمل
    # لنفس الخبر بسلاجين. مش بنغيّر الهوية هنا — بنقيس ونعلن، لأن تغيير الهوية بيلمس توليد
    # السلاج (1519 و1409) وupdate_ok (1772) والدفاتر والخريطة.
    # بيستخدم `pages` المحمّلة فوق، فمفيش قراءة زيادة. و`except Exception`: عدّاد قياس
    # ما ينفعش يوقّف البناء — عنصر مش dict أو مفتاح ناقص لازم يسيب العدّاد فاضي مش يرمي.
    # ٣٠/١٢ ٠٧:٤٠ (main): الرقم ده **إشارة مراجعة، مش حكم بالتكرار**. `same_source_pairs`
    # معناه «اتفرّج على الزوج»، والحكم (مكرر ولا زاوية تانية) بييجي من قراءة العناوين/المحتوى —
    # يوم ما اتعامل مع الرقم كأنه حكم كان هيحجب ٣ زوايا حقيقية ورقمين مختلفين لنفس المظاهرة.
    # ودليل إن المصدر المشترك مش دليل: `shorouknews.com/news/view.aspx` من غير رقم مقال طلّع
    # «زوج متطابق» لحدثين مختلفين. فالروابط المبتورة بتتفلتر هنا، واللي اتفلتر بيتعلن في
    # `same_source_urls_skipped` بدل ما يختفي، وأي استثناء بيتعلن في `same_source_error` —
    # عشان «صفر» يبقى مقيس مش مفقود.
    # ٣٠/١٢ ٠٧:٥٣ (main): النسخة الأولى من الفلتر (patch52) كانت **شديدة زيادة**: شالت ٦ مصادر
    # حقيقية من ٨ — `jawlah.co/70116` لقِصر الرابط، و`nature.com/.../index.html` و
    # `news.cn/.../c.html` لأن آخر مقطع اسم مستند، و`eremnews.com/.../zbdxmye` و
    # `nasa.gov/moon/supermoons` لآخر مقطع قصير. قاعدة الشكل/الطول غلط: بتخفي مصادر حقيقية
    # مش بتكشف المبتور. القاعدة الجديدة: نفلتر **صفحة عامة بلا أي معرّف** بس — دومين فاضي، أو
    # اسم مستند معروف ومفيش رقم في المسار كله، أو قسم من مقطع واحد قصير بلا رقم.
    _GENERIC_DOCS = (
        "view.aspx", "index.aspx", "index.html", "index.htm", "index.php",
        "default.aspx", "default.htm", "news.aspx", "article.aspx", "post.aspx",
    )

    def _usable_source_url(_raw, _u):
        """رابط مصدر ينفع نقارن بيه: مش صفحة عامة بلا معرّف مقال."""
        if "?" in _raw:  # المعرّف في الـquery — مش صفحة عامة
            return True
        _path = _u.split("://", 1)[-1]
        _path = _path.split("/", 1)[1] if "/" in _path else ""
        _path = _path.strip("/")
        if not _path:
            return False  # دومين فاضي — مش مقال
        _has_digit = any(ch.isdigit() for ch in _path)
        _last = _path.rsplit("/", 1)[-1].lower()
        if _last in _GENERIC_DOCS and not _has_digit:
            return False  # صفحة عامة بلا معرّف
        if _path.count("/") == 0 and not _has_digit and len(_path) < 12:
            return False  # قسم مش مقال، زي /news
        return True

    # ٣٠/١٢ ٠٨:١٠ (main): التجميع كان على الرابط **بعد شيل الـquery**، وده بيخلق زوج وهمي:
    # `shorouknews.com/news/view.aspx?cdate=23122026&id=dd148ff3-...` و
    # `...?cdate=22122026&id=276fb250-...` مقالين مختلفين، وبعد شيل الـquery بقوا نفس الرابط.
    # فالمفتاح بقى الرابط **كامل بالـquery** (المعرّف ساكن فيه)، مع تطبيع بسيط: شيل الـscheme
    # و`www.` وشرطة آخر المسار وترتيب البارامترات، وشيل بارامترات التتبّع بس.
    _TRACKING_PARAMS = ("utm_", "fbclid", "gclid", "mc_cid", "mc_eid", "ref=", "source=")

    def _source_key(_raw):
        """مفتاح مقارنة المصدر: الرابط كامل بالـquery، من غير بارامترات تتبّع."""
        _s = str(_raw or "").strip().split("#", 1)[0]
        if not _s:
            return ""
        _rest = _s.split("://", 1)[-1]
        _host, _, _tail = _rest.partition("/")
        _host = _host.lower()
        if _host.startswith("www."):
            _host = _host[4:]
        _path, _, _q = _tail.partition("?")
        _path = _path.strip("/")
        _parts = sorted(p for p in _q.split("&") if p and not p.lower().startswith(_TRACKING_PARAMS))
        _key = _host + ("/" + _path if _path else "")
        return _key + ("?" + "&".join(_parts) if _parts else "")

    same_source_pairs = []
    same_source_skipped = []
    same_source_error = None
    try:
        _by_key = {}
        for _rec in pages:
            _ar = ((_rec or {}).get("langs") or {}).get("ar") or {}
            for _s in (_ar.get("sources") or []):
                if not isinstance(_s, dict):
                    continue
                _raw = str(_s.get("url") or "")
                _u = _raw.split("?")[0].rstrip("/")
                if not _u:
                    continue
                if not _usable_source_url(_raw, _u):
                    same_source_skipped.append(_u)
                    continue
                _key = _source_key(_raw)
                if not _key:
                    continue
                _slot = _by_key.setdefault(_key, [_raw, set()])
                _slot[1].add(str((_rec or {}).get("slug") or ""))
        for _key, _slot in sorted(_by_key.items()):
            _sl = _slot[1]
            _sl.discard("")
            if len(_sl) > 1:
                same_source_pairs.append({"source": _slot[0], "slugs": sorted(_sl)})
    except Exception as _exc:  # noqa: BLE001
        same_source_pairs = []
        same_source_skipped = []
        same_source_error = repr(_exc)
    # ٣٠/١٢ ٠٢:٠٠ (main): `pages_total` كان بيعدّ **سجلات editorial**، فسجل مرفوض مالوش صفحة
    # كان بيتحسب صفحة. الدليل: `cuba-airspace-closed-faa-cuba-president-un-appeal` و
    # `pyramids-zamalek-nasser-maher-penalty-round-13` — ٤٠٤ على الموقع، وفي editorial،
    # وفيهم صفوف في rejected.json، ومحسوبين في pages_total. العدّ بقى على الصفحات اللي ليها
    # ملف فعليًا، والمرفوض بيتقال بالاسم في pages_without_page. الرقم اللي بيتقرا لازم يطابق
    # اللي على الموقع — «سجل بيتحسب صفحة ومفيش صفحة» ممنوع.
    # ٣٠/١٢ ٠٢:٠٥ (main): العدّ من السجلات وقف. `pages_total` = مجلدات الصفحات اللي فيها
    # index.html على القرص — القرص هو الحقيقة اللي بتتخدم. والفرق بين السجل والقرص بيتقال
    # بالاسم في الاتجاهين: `pages_without_page` (سجل بلا صفحة) و`pages_without_record`
    # (صفحة حيّة بلا سجل) — عشان أي فرق يبان في نفس الدورة مش بعد يومين.
    _site_dir = getattr(args, "outdir", "") or os.path.join(HERE, "..", "ala-ras-kol-daqiqa")
    _INFRA_DIRS = {"all", "audio", "author", "blogger", "fonts", "img", "qism", "share"}
    page_dirs = []
    if os.path.isdir(_site_dir):
        try:
            page_dirs = [e.name for e in os.scandir(_site_dir)
                         if e.is_dir() and os.path.exists(os.path.join(e.path, "index.html"))]
        except OSError:
            page_dirs = []
    _dirset = set(page_dirs)
    # 2026-12-30 (main): خريطة توأم الترند — trends/<x>/ ↔ trend-<x>. مصدر واحد:
    # التوائم المتطابقة + _DP_NOT_DUPLICATES (اللي فيه أزواج بأسماء مختلفة).
    # بتتكتب في data/trend-twins.json وbuild_seo بيقراها عشان الكارت يشاور على مقاله
    # بدل نفسه. مبنكتبش هدف مش موجود على القرص — canonical على 404 أسوأ من self.
    def _twin_resolve(_rel):
        if not _rel:
            return None
        if os.path.exists(os.path.join(_site_dir, _rel, "index.html")):
            return _rel
        _d, _, _n = _rel.partition("/")
        _base = os.path.join(_site_dir, _d) if _d else ""
        if _d and _n and os.path.isdir(_base):
            for _c in sorted(os.listdir(_base)):
                if _c.startswith(_n) and os.path.exists(os.path.join(_base, _c, "index.html")):
                    return _d + "/" + _c
        return None

    _twins = {}
    _tr = os.path.join(_site_dir, "trends")
    if os.path.isdir(_tr):
        for _e in sorted(os.scandir(_tr), key=lambda z: z.name):
            try:
                if not (_e.is_dir() and os.path.exists(os.path.join(_e.path, "index.html"))):
                    continue
            except OSError:
                continue
            if os.path.exists(os.path.join(_site_dir, "trend-" + _e.name, "index.html")):
                _twins["trends/" + _e.name] = "trend-" + _e.name
    for _pair, _why in _DP_NOT_DUPLICATES:
        for _a, _b in (_pair, tuple(reversed(_pair))):
            if not str(_a).startswith("trends/"):
                continue
            _ra, _rb = _twin_resolve(_a), _twin_resolve(_b)
            # الهدف لازم يكون مقال، مش كارت تاني — كارت بيشاور على كارت بيعمل دورة،
            # والأزواج اللي في القايمة دي متأكد إنها أحداث مختلفة فمينفعش يوحّدوا.
            if _ra and _rb and not _rb.startswith("trends/") and _ra not in _twins:
                _twins[_ra] = _rb
    # ٣٠/١٢ ١٤:٢٠ (وكيل ١٣٨ — أمر main): كارت trends/ بيشارك مصدر مع مقال ومش في قايمة
    # الاستثناءات = نسخة أرفع من نفس الخبر، مش زاوية. من غير المدخل ده بيفضل self-canonical
    # ويعدّي «تكرار مفتوح» في duplicate_pairs_unhandled (المقاس: زوج واحد النهاردة).
    try:
        _excl_keys_t = {tuple(sorted(str(_x) for _x in (_e.get("pair") or [])))
                        for _e in duplicate_pairs_excluded}
        for _k in sorted(_dp_keys):
            if _k in _excl_keys_t:
                continue
            for _a, _b in ((_k[0], _k[1]), (_k[1], _k[0])):
                if not str(_a).startswith("trends/") or str(_b).startswith("trends/"):
                    continue
                _ra, _rb = _twin_resolve(_a), _twin_resolve(_b)
                if _ra and _rb and not _rb.startswith("trends/") and _ra not in _twins:
                    _twins[_ra] = _rb
    except (NameError, TypeError):
        pass
    try:
        with open(os.path.join(HERE, "data", "trend-twins.json"), "w", encoding="utf-8") as _tfh:
            json.dump(_twins, _tfh, ensure_ascii=False, indent=1, sort_keys=True)
        print("trend-twins: %d كارت بيشاور على مقاله" % len(_twins))
    except OSError as _tfe:
        print("::warning::trend-twins ما اتكتبش: %s" % _tfe)
    # ٣٠/١٢ ٠٥:٣٠ (main): المتغيرين دول كانوا بيتحسبوا جوه `if _dirset:` وبيتقراوا في
    # status.json على مسار «مفيش موقع على القرص» — UnboundLocalError، والبناء كله وقع من
    # ٠٤:٣٨. معرّفين قبل أي فرع، والقيمة بتتغيّر جوه الفرع.
    _pwr_hubs = []
    _pwr_retracted = []
    if _dirset:
        pages_without_page = [r.get("slug") for r in pages
                              if str(r.get("slug") or "") not in _dirset]
        # ٣٠/١٢ ٠٢:٢١ (main): سجل موجود في editorial/ ومش في قايمة load_editorial (زي
        # roundup) ومفيش له صفحة — بيتعدّ بالاسم برضه. العدّاد اللي بيشوف قايمة واحدة
        # بس بيقول ٣ وفيه ٤.
        _seen = set(pages_without_page)
        for _f in sorted(os.path.join(HERE, "editorial", _n)
                         for _n in os.listdir(os.path.join(HERE, "editorial"))
                         if _n.endswith(".json")):
            try:
                _j = json.load(open(_f, encoding="utf-8"))
            except (OSError, ValueError):
                continue
            for _r in (_j if isinstance(_j, list) else [_j]):
                if not isinstance(_r, dict):
                    continue
                # 2026-12-30 (main): ملفات «شكل السجل» (kind يبدأ بـexample) مش محتوى —
                # `load_editorial` بيتخطاها من الأصل، بس اللوب ده بيقرا الملفات الخام فكان
                # بيعدّ `roundup-2026-12-23` سجل بلا صفحة وهو قالب. عدّاد بيكدب.
                if str(_r.get("kind") or "").startswith("example"):
                    continue
                _s = str(_r.get("slug") or "")
                if _s and _s not in _dirset and _s not in _seen:
                    _seen.add(_s)
                    pages_without_page.append(_s)
        _recset = {str(r.get("slug") or "") for r in pages}
        # ٣٠/١٢ ٠٤:٣٨ (main): «صفحة حيّة بلا سجل» لازم تعني كده بالظبط. صفحات التنقّل
        # (خدمات يومية/أقسام) والصفحات اللي سجلها مسحوب مش صفحات مقالات بلا سجل.
        _pwr_hubs = sorted(d for d in _dirset if d not in _recset and d in _HUB_SLUGS)
        _pwr_retracted = sorted(d for d in _dirset if d not in _recset and d in _RETRACTED_SLUGS)
        pages_without_record = sorted(d for d in _dirset
                                      if d not in _recset and d not in _INFRA_DIRS
                                      and d not in _HUB_SLUGS and d not in _RETRACTED_SLUGS)
        # ٣٠/١٢ ٠٢:١٨ (main): مجلدات البنية (img, fonts, share, qism, audio, all, author,
        # blogger) ليها index.html بس مش صفحات محتوى — ما بتتعدّش في pages_total،
        # عشان الرقم يبقى صفحات محتوى مش مجلدات.
        pages_total = len(_dirset - _INFRA_DIRS)
    else:
        # مفيش موقع على القرص: منقدرش نحكم على القرص، فبنعدّ السجلات ونقول إن العدّ ناقص.
        pages_without_page = []
        pages_without_record = []
        pages_total = len(pages)
    pages_live = [r for r in pages if r.get("slug") not in set(pages_without_page)]
    last_page = max([r.get("published_at") or "" for r in pages] or [""])
    last_page_dt = None
    if last_page:
        try:
            last_page_dt = dt.datetime.fromisoformat(last_page)
        except Exception:
            last_page_dt = None
    # 2026-12-30 02:00 (main): العدّاد كان بيقارن تاريخ UTC بتاريخ السجلات المختوم بتوقيت
    # القاهرة (+02:00)، فأي صفحة تنشر بعد ٢٢:٠٠Z بتقع من العدّاد: الحالة قالت ١٤ وفيه
    # صفحتين جداد مرخّمين ٢٠٢٦-١٢-٣٠ (depth.json: ٢ يوم ٣٠ و١٦ يوم ٢٩). العدّاد بقى على
    # تاريخ القاهرة، وبيعدّ كل سجل بتاريخه هو، والسجل اللي مالوش تاريخ بيتعدّ لوحده.
    _cairo = dt.timezone(dt.timedelta(hours=2))
    today = now.astimezone(_cairo).date().isoformat()
    pages_today = 0
    pages_undated = 0
    # 2026-12-30 16:35 (main): عدّاد الصفحات الرقيقة. التعريف مقصود إنه ضيّق:
    # كلمات متن المقال بس = فقرات langs.ar.body، واللي بتترندر في <div class="prose">.
    # مش بنعدّ الـdek ولا الاقتباس ولا السياق ولا المصادر ولا الأسايد ولا التذييل.
    # السبب مقيس 16:31 على ١٤ صفحة: المتن ٢٣١–٣٣٤ كلمة، و<p> جوه <article> ٣٥٨–٥٠٣،
    # والصفحة كلها ٩٩٨–١٣١٤. تلاتة أرقام مختلفة لنفس الصفحة، فالتعريف لازم يبقى واحد ومكتوب.
    _auto_canonical_pages = 0
    try:
        _ac = json.load(open(os.path.join(HERE, "data", "auto-canonical.json"), encoding="utf-8"))
        _auto_canonical_pages = sum(1 for r in (_ac.get("rows") or [])
                                    if (r.get("action") or "") == "auto")
    except (OSError, ValueError):
        _auto_canonical_pages = 0

    THIN_WORDS = 400
    thin_slugs = []
    thin_unmeasured = []
    # 2026-12-30 19:25 (main): الرقم كان بيقيس متن السجل (`langs.ar.body` = 167 كلمة) والقارئ
    # بيشوف 550 على الصفحة المخدومة — رقمين لنفس الصفحة بمقياسين. العدّ بقى على **نص الصفحة
    # المولّدة**: كلمات ما بين <main> و</main> (ولو مفيش <main>، <article>) بعد شيل الوسوم
    # والسكربتات. ده اللي القارئ بيقراه فعلًا، مش مصدر السجل.
    def _rendered_words(_slug):
        _p = os.path.join(_site_dir, str(_slug or ""), "index.html")
        try:
            _h = open(_p, encoding="utf-8").read()
        except OSError:
            return None
        _m = (re.search(r"<article[^>]*>(.*?)</article>", _h, re.S | re.I)
              or re.search(r"<main[^>]*>(.*?)</main>", _h, re.S | re.I))
        if not _m:
            return None
        _t = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", _m.group(1), flags=re.S | re.I)
        _t = re.sub(r"<[^>]+>", " ", _t)
        return len(_t.split())

    for _r in pages:
        _pa = _r.get("published_at") or ""
        if not _pa:
            pages_undated += 1
            continue
        try:
            _d = dt.datetime.fromisoformat(_pa)
            if _d.tzinfo is None:
                _d = _d.replace(tzinfo=_cairo)
            if _d.astimezone(_cairo).date().isoformat() == today:
                pages_today += 1
                _w = _rendered_words(_r.get("slug"))
                if _w is None:
                    thin_unmeasured.append(_r.get("slug"))
                elif _w < THIN_WORDS:
                    thin_slugs.append(_r.get("slug"))
        except ValueError:
            pages_undated += 1
    EXPECTED_INTERVAL = 90
    # 2026-12-30 16:01 (main): البوابة الجديدة بترفض الصفوف اللي مادتها النضيفة أقل من ٢٠٠
    # كلمة أو أقل من ٤ وقايع، فالتوقف المتوقع بقى أطول من دورتين. ٢٤٠ → ٤٨٠ **مؤقتًا** لحد
    # ما الكتابة بالموديل تشتغل؛ main بيرجّعها ٢٤٠ في اليوم اللي المفتاح يشتغل فيه.
    # SILENT_AFTER ما اتغيّرش عن قصد: عدّاه = عطل حقيقي، مش توقف متوقع.
    STALE_AFTER = 480          # temporary: 4 missed cycles while the gate refuses thin rows
    SILENT_AFTER = 300         # feed fresh, but nothing published for five hours

    # ٣٠/١٢ ٠٤:٠٠ (main): فحص كاش بيرجع صفر صفوف في صفر ثانية — ده كاش شغال، مش عطل.
    # الغلط إن الختم ما بيتجددش، فالنظام بيفتكر الفحص قديم وهو اتأكد دلوقتي حالًا. فاصلين:
    #   - last_validation: آخر مرة الفحص اشتغل وقَرر إن الكاش سليم — بيتجدد كل بناء.
    #   - last_full_check: آخر مرة الصفوف كلها اتحكمت من جديد — ده اللي ليه عمر حقيقي.
    # والحالة بتتحسب على الاتنين، عشان `degraded` تبقى معناها حاجة مش ضوضاء كل دورة.
    audit_age_seconds = None
    if quotecheck_ran_at:
        try:
            _w = dt.datetime.fromisoformat(quotecheck_ran_at)
            if _w.tzinfo is None:
                _w = _w.replace(tzinfo=dt.timezone.utc)
            audit_age_seconds = int((dt.datetime.now(dt.timezone.utc) - _w).total_seconds())
        except (ValueError, TypeError):
            audit_age_seconds = None
    # ٣٠/١٢ ٠٦:٥٩ (main): `quotecheck_seconds` كان بيتكتب من `_QUOTE_INFO` — وده بيتحط في عملية
    # البناء بس. `status` عملية تانية، فكان بيكتب `null` مع `not_requested` **والفحص شغال**
    # (٧.٧٢ ثانية في بناء 04:54:32Z). رقم بيوصف عملية تانية = مصدر أخطاء مش نقص تفاصيل.
    # الحقيقة في `data/build-stages.json` اللي البناء كتبه قبلنا بلحظات.
    _bs_qc = {}
    try:
        _bs = json.load(open(os.path.join(HERE, "data", "build-stages.json"), encoding="utf-8"))
        _bw = dt.datetime.fromisoformat(str(_bs.get("updated_at") or ""))
        if _bw.tzinfo is None:
            _bw = _bw.replace(tzinfo=dt.timezone.utc)
        if (dt.datetime.now(dt.timezone.utc) - _bw).total_seconds() <= 7200:
            _bs_qc = _bs.get("quote_audit") or {}
    except (OSError, ValueError, TypeError):
        _bs_qc = {}
    _qc_ran_in_build = bool(_bs_qc.get("ran")) and not _bs_qc.get("timed_out")
    # سبب تخطي الفحص: مش «الفحص ما اشتغلش» الغامضة — الطلب نفسه ما جاش، ولا المهلة قطعته.
    quotecheck_skipped_reason = None
    if _qc_ran_in_build:
        quotecheck_skipped_reason = None          # الفحص جرى في البناء — مفيش تخطي
    elif not _QUOTE_INFO.get("ran"):
        quotecheck_skipped_reason = "not_requested"
    elif _QUOTE_INFO.get("timed_out") or _bs_qc.get("timed_out"):
        quotecheck_skipped_reason = "deadline_hit"

    _QC_FULL_MAX_AGE_H = 24        # الكاش نفسه محتاج مراجعة كاملة كل يوم
    # «الفحص جرى وما ضربش المهلة» = الكاش اتأكد، حتى لو رجع صفر صفوف جديدة (كاش كامل).
    # صفر صفوف من غير مهلة بيفشّل البناء قبل هنا، فمفيش خطر إن صفر يعدّي كأنه تحقق.
    _qc_validated_now = bool(_QUOTE_INFO.get("ran")) and not _QUOTE_INFO.get("timed_out")
    audit_last_validation = None
    _vp = os.path.join(HERE, "data", "quotecheck-validated.json")
    if _qc_validated_now:
        audit_last_validation = now.isoformat(timespec="seconds")
        try:
            with open(_vp, "w", encoding="utf-8") as _vf:
                json.dump({"at": audit_last_validation,
                           "rows_returned": _QUOTE_INFO.get("rows_returned"),
                           "seconds": _QUOTE_INFO.get("seconds")}, _vf, ensure_ascii=False)
        except OSError:
            pass
    else:
        try:
            audit_last_validation = (json.load(open(_vp, encoding="utf-8")) or {}).get("at")
        except (OSError, ValueError):
            audit_last_validation = None
    # كاش اتأكد في البناء ده (أو في نفس الدورة قبله بلحظات — البناء وstatus عمليتين) ومافيش
    # صف اتغير = مش قديم، مهما كان عمر آخر فحص كامل.
    _val_age_s = None
    if audit_last_validation:
        try:
            _vw = dt.datetime.fromisoformat(audit_last_validation)
            if _vw.tzinfo is None:
                _vw = _vw.replace(tzinfo=dt.timezone.utc)
            _val_age_s = int((dt.datetime.now(dt.timezone.utc) - _vw).total_seconds())
        except (ValueError, TypeError):
            _val_age_s = None
    if audit_stale and (_qc_validated_now or (_val_age_s is not None and _val_age_s <= 1800)) \
            and not audit_changed_records:
        audit_stale = False
    # لكن الكاش نفسه ما ينفعش يفضل بلا مراجعة كاملة للأبد.
    if audit_age_seconds is None or audit_age_seconds > _QC_FULL_MAX_AGE_H * 3600:
        audit_stale = True

    # 2026-12-30 (main + وكيل ١١٦): feed_age عمر ملف الفيد، والملف بيتعاد توليده في كل بناء
    # حتى لو مفيش مقال جديد — المقيس: 12:21Z feed_age ٢١٢ وآخر مقال 09:15Z، وبعد بناءين
    # 13:22Z بقى feed_age ٥٢ وآخر مقال زي ما هو. فالرقم اللي يهم هو عمر آخر صفحة، والحدود
    # على الفاصل المتوقع: ok ≤ ١× · lagging ≤ ٢× · stale > ٢× · silent > SILENT_AFTER.
    content_age = ((now - last_page_dt).total_seconds() / 60.0) if last_page_dt else None
    state, reason = "ok", "الفيد جديد وفي صفحات بتتنشر"
    if feed_at is None:
        # 2026-12-30 16:29 (main): سقف بيقف بصمت أسوأ من سقف مش موجود — لو طابع الفيد مش مقروء
        # العمر بيبقى None وكل فروع التوقف تحت ما بتشتغلش، فالحالة كانت بتفضل ok وهي مش عارفة
        # حاجة. الحالة بقت unknown بسبب مكتوب بالحرف، مش ok ومش stale.
        state = "unknown"
        reason = "feed timestamp unreadable: %s" % (feed_at_error or "generated_at missing")
    elif feed_age is not None and feed_age > STALE_AFTER:
        state = "feed_stale"
        reason = "الفيد نفسه متوقف: آخر نسخة عمرها %d دقيقة" % feed_age
    elif not last_page_dt:
        state = "silent"
        reason = "مفيش أي صفحة منشورة"
    elif content_age > SILENT_AFTER:
        state = "silent"
        reason = "الفيد شغال بس مفيش صفحة اتولدت من %d دقيقة" % round(content_age)
    elif content_age > 2 * EXPECTED_INTERVAL:
        state = "stale"
        reason = ("مفيش صفحة جديدة من %d دقيقة مقابل فاصل متوقع %d — أكتر من الضعف"
                  % (round(content_age), EXPECTED_INTERVAL))
    elif content_age > EXPECTED_INTERVAL:
        state = "lagging"
        reason = ("مفيش صفحة جديدة من %d دقيقة مقابل فاصل متوقع %d"
                  % (round(content_age), EXPECTED_INTERVAL))

    if state == "ok" and audit_stale:
        state = "degraded"
        reason = ("فحص الاقتباسات قديم (%s) والبوابة بتحكم على أحكامه"
                  % (("%d دقيقة" % (audit_age_seconds // 60)) if audit_age_seconds is not None
                     else "عمره مجهول"))

    runs = (prev.get("runs") or [])[-49:]
    runs.append({"at": now.isoformat(timespec="seconds"),
                 "feed": feed.get("generated_at"),
                 "candidates_in": q.get("candidates_in"),
                 "passed_ar": q.get("passed_ar"),
                 # العدد ده مش "اللي اتنشر في الجولة" ومش "اللي ما كانش موجود قبلها":
                 # هو مجموع الصفحات المنشورة النهاردة كلها، بيتحسب من السجلات في كل بناء،
                 # فبيفضل زي ما هو لو الجولة ما ضافتش حاجة. الاسم بيقول كده.
                 "published_today": len([r for r in pages
                                         if (r.get("published_at") or "")[:10] == today]),
                 "pages_total": pages_total})
    story_pages = [r for r in pages if r.get("kind") != ROUNDUP_KIND]
    roundup_pages = [r for r in pages if r.get("kind") == ROUNDUP_KIND]
    depth_rows = depth_ledger(story_pages)
    live_slugs = {r.get("slug") for r in story_pages if r.get("slug")}
    # 2026-12-30 16:03 (main): أرقام بوابة الفلتر بتيجي من data/trends/gate.json اللي بيكتبه
    # فلتر trends-pages في **جذر الريبو** (مش جوه ala-ras-build). الملف مش بتاعي ومش بعدّله؛
    # بقروه هنا وبينزلوا في status.json عشان أي حد يشوف الحالة يعرف إن التوقف بسبب البوابة مش
    # عطل. و`generated_at: null` معناه رقم محلي مش رقم build — وده بيعلن نفسه في الحقل، مش
    # بيتقال إنه صفر. لو الملف مش موجود الحقل بيبقى null (مش مقروء).
    def _gate_counts():
        for _p in (os.path.join(os.path.dirname(HERE), "data", "trends", "gate.json"),
                   os.path.join(HERE, "data", "trends", "gate.json")):
            if not os.path.isfile(_p):
                continue
            try:
                with open(_p, encoding="utf-8") as _gf:
                    _g = json.load(_gf)
            except Exception as _e:
                return {"error": str(_e), "path": _p}
            _is_build = bool(_g.get("generated_at"))
            return {
                "eligible": _g.get("eligible"),
                "refused_clean_words": _g.get("refused_clean_words"),
                "refused_facts": _g.get("refused_facts"),
                "refused_fetch": _g.get("refused_fetch"),
                "refused_total": _g.get("refused_total"),
                "generated_at": _g.get("generated_at"),
                "is_build": _is_build,
                "measured_by": _g.get("measured_by"),
                "source": "data/trends/gate.json",
            }
        return None
    status = {
        "updated_at": now.isoformat(timespec="seconds"),
        "depth": depth_summary(depth_rows, today, live=live_slugs),
        "roundups": {
            "pages": len(roundup_pages),
            "items": sum(len(r.get("items") or []) for r in roundup_pages),
            "latest": [{"slug": r.get("slug"), "items": len(r.get("items") or []),
                        "at": r.get("published_at")} for r in roundup_pages[-1:]],
        },
        "feed_generated_at": feed.get("generated_at"),
        # 2026-12-30 16:10 (main): مفيش feed_age_minutes. أي رقم عمر متخزّن بيفقد معناه مع الوقت.
        "feed_age_measured_at": (now.isoformat(timespec="seconds") if feed_age is not None else None),
        "feed_age_hint": "العمر = دلوقتي − feed_generated_at، مش الرقم المخزّن",
        "expected_interval_minutes": EXPECTED_INTERVAL,
        "stale_after_minutes": STALE_AFTER,
        "silent_after_minutes": SILENT_AFTER,
        # ١/١ ٠٨:١٨ (main): «رقم مشتق بيبان دقيق وهو مش متأكد منه أسوأ من رقم ناقص».
        # كل عدّاد مشتق بيطلع هنا جنب العدّادين اللي اشتق منهم، مش لوحده.
        "derived": {
            "duplicate_pairs": {
                "unhandled": duplicate_pairs_unhandled,
                "live": duplicate_pairs_live_n,
                "excluded": len(duplicate_pairs_excluded),
                "handled": duplicate_pairs_handled,
                "formula": "unhandled = live − excluded − handled",
                "definition": ("live = أزواج حيّة (الطرفين index,follow وبيشتركوا مصدر) · "
                               "excluded = أزواج في قايمة _DP_NOT_DUPLICATES أو نمط trends/<slug> "
                               "مقابل trend-<slug> · handled = واحد من طرفيها canonical بيشاور على التاني"),
                "excluded_stale": _dp_stale,
                "excluded_stale_count": len(_dp_stale),
                "excluded_note": ("قايمة الاستثناءات مالهاش تواريخ للسجلات القديمة — تاريخها مش "
                                  "معروف ومش مخترع. أي استثناء جديد لازم يتسجل بتاريخه وسببه."),
                "measured_at": now.isoformat(timespec="seconds"),
            },
        },
        "gate": _gate_counts(),
        "last_page_at": last_page or None,
        "pages_total": pages_total,
        # 2026-12-30 (main): ستة عدّادات اتغيّر معناها النهاردة، وكل واحد فيهم ضيّع ساعة
        # على الأقل لأن الرقم كان في الملف وتعريفه في كوميت. التعريف بقى جنب الرقم،
        # ومكتوب من الكود مش من وصف حد. أي عدّاد جديد بتبني عليه قرار يتكتب هنا.
        "counters": {
            "pages_total": "مجلدات الصفحات على القرص اللي فيها index.html (مش عدد السجلات)",
            "pages_in_editorial": "سجلات load_editorial — بيستثني kind يبدأ بـexample أو hub",
            "pages_without_page": "سجل مالوش مجلد صفحة على القرص (بيستثني kind يبدأ بـexample)",
            "pages_without_record": "مجلد صفحة حيّة مالوش سجل — بيستثني صفحات الهَب والمسحوبة",
            "thin_pages": "صفحات النهاردة اللي نصها المخدوم أقل من ٤٠٠ كلمة. المقياس: كلمات ما بين <article> و</article> في ملف الصفحة المولّدة (أو <main> لو مفيش article) بعد شيل الوسوم والسكربتات — مش متن السجل. 30/12 19:25: تسلا كانت 167 كلمة في السجل و550 على الصفحة.",
            "thin_slugs": "أسماء صفحات النهاردة الرقيقة، بحد أقصى 20 (العدد الكامل في thin_pages).",
            "auto_canonical_pages": "صفحات اتحدد لها canonical تلقائيًا (تشابه عناوين >= 0.5 مع صفحة أحدث، من ala-ras-build/data/auto-canonical.json). التشابه 0.2-0.5 بلاغ مش تعديل، ومفيش مسح.",
            "feed_age_measured_at": "وقت قياس عمر الفيد = وقت البناء. مفيش عمر مخزّن: العمر الحقيقي = دلوقتي − feed_generated_at.",
            "quote_audit_body_rows": "صفوف kind=body في data/quote-audit.json من غير اللي عليها flag orphan",
            "orphan_rows": "صفوف kind=body في data/quote-audit.json اللي عليها flag orphan — منفصلة عن العدّ الأساسي، ومش بتتشال من الملف",
            "same_source_pairs": "عدد روابط المصدر المشتركة بين أكتر من سجل، بعد فلترة الروابط المبتورة — إشارة مراجعة مش حكم تكرار",
            "same_source_urls_skipped": "عدد الروابط المبتورة (بلا معرّف مقال) اللي اتفلترت قبل المقارنة — بتتعلن بدل ما تختفي",
            "same_source_error": "نص الاستثناء اللي وقع أثناء عدّ same_source_pairs، أو null — عشان الصفر يبقى مقيس مش مفقود",
            "body_missing_judgment": "صفوف متن من غير حكم مسجّل",
            "dead_source_links": "مداخل unread_sources في data/quote-audit.json المخزّن عليها http_404 أو http_410 — ده الملف المخزّن مش فحص HTTP حي؛ الرقم الحي بيتقاس من HTML الصفحات المخدومة",
            "duplicate_pairs_live": "أزواج صفحات حيّة بتشترك مصدر (الطرفين index,follow، مش بديلين بـhreflang، نفس اللغة) — null لما ما اتقاسش، مش صفر",
            "duplicate_pairs_excluded": "أزواج اتأكد إنها مش تكرار (قايمة الاستثناءات في gen.py) — طولها هو الرقم",
            "duplicate_pairs_confirmed": "duplicate_pairs_live − طول duplicate_pairs_excluded — الرقم اللي يتصرف عليه، وnull لما live ما اتقاسش",
            "duplicate_pairs_handled": "أزواج حيّة مش في قايمة الاستثناءات، وcanonical طرف منها بيشاور على التاني — متعالجة، مش تكرار مفتوح",
            "duplicate_pairs_unhandled": "duplicate_pairs_live − excluded − handled — التكرار المفتوح اللي البوابة بتتحاسب عليه",
        },
        "stage_seconds": _stage_seconds(),
        "pages_in_editorial": len(pages),
        "pages_without_page": pages_without_page,
        "pages_without_record": pages_without_record,
        "pages_without_record_excluded_hubs": _pwr_hubs,
        "pages_without_record_excluded_retracted": _pwr_retracted,
        "canonical_mismatch_pages": canonical_mismatch_pages,
        "gate_failures_by_reason": gate_failures_by_reason,
        "short_source_verified_pages": short_source_verified_pages,
        "sources_blocked": sources_blocked,
        "sources_unmeasured": sources_unmeasured,
        "dead_source_links": dead_source_links,
        "records_in_two_places": records_in_two_places,
        "duplicate_pairs_live": duplicate_pairs_live_n,
        "duplicate_pairs_live_root": _dp_choice,
        "duplicate_pairs_confirmed": duplicate_pairs_confirmed,
        "duplicate_pairs_handled": duplicate_pairs_handled,
        "duplicate_pairs_handled_list": duplicate_pairs_handled_list,
        "duplicate_pairs_unhandled": duplicate_pairs_unhandled,
        "duplicate_pairs_excluded": duplicate_pairs_excluded,
        "duplicate_pairs_excluded_retracted": duplicate_pairs_excluded_retracted,
        "pages_today": pages_today,
        # 2026-12-30 17:45 (main): كل تعديل تلقائي على صفحة منشورة بيتسجل بعدد.
        "auto_canonical_pages": _auto_canonical_pages,
        "thin_pages": len(thin_slugs),
        "thin_slugs": thin_slugs[:20],
        "thin_unmeasured": thin_unmeasured[:20],
        # 2026-12-30 19:25 (main): كل رقم جنبه مقياسه، عشان محدش يقارن رقمين بمقياسين.
        "measures": {
            "pages_total": "مجلدات فيها index.html على القرص (--outdir)، مش سجلات",
            "pages_today": "سجلات published_at بتاريخ القاهرة النهاردة اللي ليها صفحة على القرص",
            "thin_pages": "كلمات نص الصفحة المولّدة بين <article> و</article> (أو <main> لو مفيش article) بعد شيل الوسوم والسكربتات — الحد 400",
            "records_without_page": "سجلات في editorial/ مالها مجلد صفحة على القرص",
            "pages_without_record": "مجلدات صفحة حيّة مالهاش سجل في editorial/",
            "auto_canonical_pages": "صفوف auto-canonical.json اللي action=auto",
        },
        "records_without_page": len(pages_without_page),
        "pages_undated": pages_undated,
        "rejected_total": rejected_total,
        "body_checked": body_checked,
        "body_unchecked": body_unchecked,
        "body_partial": body_partial,
        "body_partial_recovered": body_partial_recovered,
        "plates": PLATE_STATS,
        "records_since_audit": records_since_audit,
        "quotecheck_ran_at": quotecheck_ran_at,
        "quotecheck_timed_out": bool(_qc_td),
        "quotecheck_deadline_s": (_qc_td or {}).get("deadline_s"),
        "quotecheck_judged_this_round": (_qc_td or {}).get("judged_this_round"),
        # ٣٠/١٢ ٠٣:٥٧ (main): الرقم اللي كان بيغيب. `quote-audit: 0.00s` مع `audit_stale: true`
        # و`state: ok` كانوا تلات قيم متناقضة وكلها مقروءة. دلوقتي: عمر الفحص بالثانية،
        # سبب التخطي صريح، واللي رجع من الفحص نفسه.
        "audit_age_seconds": audit_age_seconds,
        "audit_last_validation": audit_last_validation,
        "audit_validation_age_seconds": _val_age_s,
        "audit_validated_this_build": _qc_validated_now,
        "audit_full_check_max_age_h": _QC_FULL_MAX_AGE_H,
        "quotecheck_skipped_reason": quotecheck_skipped_reason,
        # القيمة من البناء (build-stages) لو الفحص جرى فيه، وإلا من العملية دي.
        # ملاحظة للمقياس: `quotecheck_rows_returned` = كل الصفوف (متن + اقتباس)،
        # و`quote_audit_body_rows` = صفوف المتن بس. ٣٩٤ ≠ ٢٠٠ ومش المفروض يساووه.
        "quotecheck_seconds": (_bs_qc.get("seconds") if _qc_ran_in_build
                               else _QUOTE_INFO.get("seconds")),
        "quotecheck_rows_returned": (_bs_qc.get("rows_returned") if _qc_ran_in_build
                                     else _QUOTE_INFO.get("rows_returned")),
        "gate_events_today": gate_events_today,
        "audit_stale": audit_stale,
        "audit_changed_records": audit_changed_records,
        "audit_mismatched_rows": audit_mismatched_rows,
        "audit_mismatched_slugs": audit_mismatched_slugs,
        "audit_sources_changed_rows": audit_sources_changed_rows,
        "audit_matched_by_article_id_rows": audit_matched_by_article_id_rows,
        "audit_matched_by_article_id_slugs": audit_matched_by_article_id_slugs,
        "audit_sources_changed_slugs": audit_sources_changed_slugs[:20],
        "quote_empty_rows": quote_empty_rows,
        "quote_empty_slugs": quote_empty_slugs[:20],
        "quote_intentional_rows": quote_intentional_rows,
        "quote_intentional_slugs": quote_intentional_slugs[:20],
        "audit_shrunk_rows": audit_shrunk_rows,
        "body_overlap": body_overlap,
        "body_overlap_slugs": body_overlap_slugs,
        "body_missing_judgment": body_missing_judgment,
        "body_status_unknown": body_status_unknown,
        "body_status_unknown_values": body_status_unknown_values,
        "quote_audit_body_rows": quote_audit_body_rows,
        "orphan_rows": orphan_rows,
        "same_source_pairs": len(same_source_pairs),
        "same_source_pair_list": same_source_pairs[:20],
        "same_source_urls_skipped": len(set(same_source_skipped)),
        "same_source_skipped_list": sorted(set(same_source_skipped))[:20],
        "same_source_error": same_source_error,
        "rejected_today": rejected_today,
        "state": state,
        "state_reason": reason,
        "runs": runs,
    }
    os.makedirs(os.path.dirname(sp), exist_ok=True)
    with open(sp, "w", encoding="utf-8") as f:
        json.dump(status, f, ensure_ascii=False, indent=1)
    # نفس الملف بيتكتب كمان في جذر الموقع: ده اللي بيخدم للقارئ على /status.json.
    # قبل كده كان بيفضل نسخة قديمة من يوم 22 ديسمبر، والملف اللي بيقول «ok» عن يوم قديم
    # أسوأ من مفيش ملف — دي الحاجة الوحيدة اللي قارئ مراقب بيثق فيها.
    # status.json حالة داخلية (الوكيل والمراقب بيقرواها)، مش صفحة — بتتكتب في شجرة المصدر
    # عشان ما تبقاش مخدومة على الموقع زي ما كانت.
    # 2026-12-29 01:25 (main): `pub` كان بيكتب نفس مسار `sp` — يعني الحالة ما كانتش
    # بتوصل الموقع خالص، و`status.json` بيرجع ٤٠٤. سطح المراقبة الوحيد اللي أي وكيل
    # يقدر يقراه من غير ما يفتح الريبو. بقت بتتكتب في جذر الموقع.
    pub = os.path.join(os.path.dirname(HERE), "ala-ras-kol-daqiqa", "status.json")
    try:
        os.makedirs(os.path.dirname(pub), exist_ok=True)
        with open(pub, "w", encoding="utf-8") as f:
            json.dump(status, f, ensure_ascii=False, indent=1)
    except Exception as e:
        print("published status.json not written:", e)
    print(json.dumps({k: v for k, v in status.items() if k != "runs"}, ensure_ascii=False, indent=1))
    if state != "ok":
        print("ALARM: %s — %s" % (state, reason))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["sources", "build", "all", "status", "selftest"])
    ap.add_argument("--feed", default=os.path.join(HERE, "..", "data", "trends", "latest.json"))
    ap.add_argument("--only", default="")
    ap.add_argument("--outdir", default="")
    ap.add_argument("--quotecheck", action="store_true",
                    help="شغّل فحص الاقتباس جوه البناء (الافتراضي: البناء بيقرا ملف الدورة)")
    ap.add_argument("--preview", action="store_true",
                    help="noindex كل صفحة — للمعاينة بس، ممنوع على الموقع الحقيقي")
    ap.add_argument("--template", default="old", choices=["old", "new"])
    args = ap.parse_args()
    _PROC_T0[0] = time.monotonic()
    sys.stdout = _CountingWriter(sys.stdout)
    print("process: start %s cmd=%s" % (dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                                        args.cmd), flush=True)
    try:
        _dispatch(args)
    finally:
        proc_report()
        try:
            sys.stdout = sys.stdout._w
        except Exception:  # noqa: BLE001
            pass


def _dispatch(args):
    if args.cmd in ("sources", "all"):
        cmd_sources(args)
    if args.cmd in ("build", "all"):
        cmd_build(args)
    if args.cmd in ("status", "all"):
        cmd_status(args)
    if args.cmd == "selftest":
        # 2026-12-28 (main): حالة اختبار بوابة «نفس الحدث» — ليفركوزن وغيرها.
        print("selftest: same_event")
        n = selftest_same_event()
        print("selftest: %d حالة فاشلة من %d" % (n, len(SAME_EVENT_CASES)))
        sys.exit(1 if n else 0)


if __name__ == "__main__":
    main()
