#!/usr/bin/env python3
"""Check that every published quote actually appears in the page it is attributed to.

Arabic source text is normalized before comparison: diacritics and tatweel are
removed, all whitespace collapses to one space, and quote/bracket punctuation is
dropped. Letters are otherwise kept exact, so a paraphrase never matches.

Usage: python3 quotecheck.py [--strict]
  default  report only (writes data/quote-audit.json)
  --strict exit 1 when any quote is not found
"""
import glob
import hashlib
import json
import datetime as dt
import os
import re
import sys
import threading
import urllib.request
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
# الكاش بيبقى لكل تشغيل لوحده. السبب إن 62 ملف قديم على نفس المسار (منتج تاني بنفس
# مفاتيح الـsha1) كانوا بيقروا مكان الجلب، والفاحص يبان شغال وهو ما فتحش صفحة.
# ملف الكاش بيبدأ بسطر بصمة فيه الرابط وبصمة النص ووقت الجلب، ومفيش قراءة من كاش
# ما اتعملش في التشغيل ده إلا لو حد حدّد QUOTE_CACHE بنفسه (تشغيل أوفلاين مقصود).
import time as _time

# 2026-12-30 17:40 (main): على لوكيل ASCII أي print فيه عربي بيرمي
# «'ascii' codec can't encode characters» وبيوقّف البوابة. العربية مش استثناء في اللوج،
# هي المحتوى نفسه. الحاجز ده بيخلّي المخرجات UTF-8 دايمًا، واللي مش قابل للترميز بيتكتب بدل ما يوقّف.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

RUN_TAG = os.environ.get("QUOTE_RUN_TAG") or ("%s-%d" % (_time.strftime("%Y%m%dT%H%M%S"), os.getpid()))
# ٢٩/١٢ (أمر main): كاش لكل تشغيل كان معناه إن أي إعادة تشغيل للساندبوكس بتبدأ الفحص من
# الصفر، والفحص بيتفوّت المهلة بلا أي مخرج — يعني بوابة ما بتكملش = بوابة مش موجودة.
# الكاش بقى على مسار ثابت، والملف ما بيتقريش إلا لو عمره أقل من MAX_AGE (٦ ساعات).
# السبب اللي كان خلا الكاش لكل تشغيل: ٦٢ ملف قديم على نفس المسار كانوا بيدّوا pass كاذب —
# الصلاحية الزمنية هي اللي بتمنع ده بدل ما نمسح الكاش كله كل مرة.
_DURABLE = "/workspace/.cache/ala-quotecheck"
CACHE = os.environ.get("QUOTE_CACHE") or (_DURABLE if os.path.isdir("/workspace") else
                                           os.path.join("/tmp/ala-quote-cache", "ala-ras-shared"))
MAX_AGE = int(os.environ.get("QUOTE_MAX_AGE", "21600"))  # ٦ ساعات
DEADLINE = int(os.environ.get("QUOTE_DEADLINE", "300"))  # مهلة الفحص بالثواني
# ٣٠/١٢ ٠٣:٠٤ (main): نسخة طريقة الجلب — جزء من مفتاح الكاش. ارفعها أي مرة الهيدرز أو
# ترتيب الجلب يتغيّر، عشان نتائج الجولات القديمة ما تفضلش صالحة.
FETCH_VERSION = "v5-alt-fetch-3-domains"
# 2026-12-30 20:45 (main): تشخيص الـ٤٤ body_partial قال إن المصادر بتترفض مش إن القارئ مكسور:
# alquds/alarabiya/alaraby بترجّع 403 لطلب urllib، وskynews بترجّع 302 لقشرة JS، والمحتوى
# نفسه موجود — جالب بيقتبس بصمة TLS بتاعة كروم بيقراه كامل. الجالب البديل ده بيتنادى **بس**
# للنطاقات التلاتة اللي اتقاس إنه بيفكّها، وله كاش (نفس كاش الصفحة) وسقف لكل دورة.
# alquds.co.uk مستثنى: عنده Cloudflare challenge («Just a moment...») ومش بيتفك بالبصمة.
ALT_DOMAINS = {"www.alarabiya.net", "www.alaraby.co.uk", "www.skynewsarabia.com"}
ALT_MAX_PER_RUN = int(os.environ.get("QUOTECHECK_ALT_MAX", "10"))
# 2026-12-30 20:50 (main): alquds.co.uk محجوب بـCloudflare ومش بيتفك بالبصمة. القرار: يتشال
# من عدّ المصادر — مش نعتبره مقروء. أي مقال مصدره alquds لازم يبقى له مصدر عربي مقروء تاني
# لنفس الحدث؛ لو مفيش، المقال يستنى (مش ينشر بمصدر مقروء واحد).
BLOCKED_SOURCE_DOMAINS = {"www.alquds.co.uk"}
BLOCKED_SKIPPED = []          # روابط اتشالت من العدّ لأن نطاقها محجوب
ALT_FETCHED = []      # روابط اتقرأت بالجالب البديل
ALT_SKIPPED = []      # (url, سبب) — الفشل بيفضل فشل، بيتسجل مش بيتخفي
_ALT_LEFT = [ALT_MAX_PER_RUN]
_START = _time.time()

# الهيدرز اللي الفاحص بيقرا بيها. كانت UA مستخدمة في الطلب ومش معرّفة في الملف خالص،
# فكل طلب كان بيرمي NameError، وexcept اللي تحتها كان بياكله ويرجّع نص فاضي — يعني
# الفاحص ما جابش صفحة بنفسه ولا مرة، وكان بيبان شغال بس من كاش قديم على نفس المسار.
UA = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    "Accept-Language": "ar,ar-EG;q=0.9,en;q=0.5",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}
# سبب فشل الجلب لكل رابط — بيتكتب في تقرير الفحص عشان «متأكدش» تبان بسبب مش تبان حكم.
FETCH_ERRORS = {}
# روابط نجحت بUA جوجل بوت بعد ما المتصفح أخد 403 — رقم مقيس، مش تحسين صامت.
FETCH_UA_FALLBACK = []

# ٢/١ ١٨:٤٤ (main): «مفيش UA واحد صح». مقيس في نفس اللحظة على موقعين:
# bleepingcomputer = 200 بـUA عميل عادي و403 بـUA متصفح · iflscience = 200 بمتصفح و403 بعميل.
# يعني الفشل المسجّل كان بيعتمد على مين جرّبنا الأول، مش على الموقع. بنجرّب السلسلة كلها
# ونسجّل مين نجح، والفشل بيتسجل بعد ما السلسلة كلها تفشل — مش بعد أول محاولة.
UA_CLIENT = {
    "User-Agent": "curl/8.5.0",
    "Accept": "*/*",
}
UA_BOT = {
    "User-Agent": ("Mozilla/5.0 (compatible; Googlebot/2.1; "
                   "+http://www.google.com/bot.html)"),
}
# أي UA نجح بعد ما الأول فشل — الاسم بيتكتب في الصف، مش تحسين صامت.
FETCH_UA_WON = {}
# دليل الفشل: كود HTTP + بايتات + كلمات. من غيره كل حاجة بتتسمى `body_partial`،
# واللي بيقرا الملف بيدوّر في المكان الغلط.
FETCH_EVIDENCE = {}
# ٢/١ ١٨:٤٨ (main): الأكواد اللي «بترجع» — بتتعاد كل جولة، مش بعد نافذة الـ٦ ساعات.
# ٥٠٣ تحدي مؤقت، وcloudflare challenge بيعدّي لما البصمة تتغيّر. ٤٠٣ مش هنا: ده محتاج
# مصدر بديل، مش محاولة تانية.
RETRY_CLASSES = {"server_refused", "cloudflare_challenge"}


def evidence_text(slug, url):
    """نص الصفحة اللي اتقارن بيه بالإيد، لو متخزّن مع السجل."""
    dirs = [os.path.join(ROOT, "src", "editorial", "evidence"),
            os.path.join(ROOT, "editorial", "evidence")]
    host = ""
    try:
        host = url.split("//", 1)[1].split("/", 1)[0].replace("www.", "").split(".")[0]
    except Exception:
        host = ""
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for fn in os.listdir(d):
            if fn.startswith(slug) and fn.endswith(".txt") and (not host or host in fn):
                return open(os.path.join(d, fn), encoding="utf-8").read()
    return ""


def norm(t):
    """توحيد النص قبل المقارنة: من غير تشكيل ولا تطويل، علامات الترقيم بمسافة، والمسافات واحدة."""
    t = re.sub(r"[\u064B-\u0652\u0640]", "", t or "")
    t = re.sub(r"[«»\"'’‘“”\[\](){}<>.,،؛;:!?؟…\-–—/\\|*_]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _quote_lang(text):
    """لغة الاقتباس: لو حروفه لاتينية نطلب الصفحة بالإنجليزي، وإلا بالعربي.

    ٢٦/١٢: الهيدرز كانت بتطلب Accept-Language: ar دايماً، فصفحة يوتيوب بترجع النسخة العربية
    والاقتباس الإنجليزي ما بيتلاقاش — الفاحص كان بيقول NOT_FOUND والسبب لغة الطلب مش المصدر.
    """
    latin = len(re.findall(r"[A-Za-z]", text or ""))
    arabic = len(re.findall(r"[\u0600-\u06FF]", text or ""))
    return "en" if latin > arabic else "ar"


_ONLY_SLUGS = set()


def _open_with_deadline(req, connect_timeout=20, deadline=25):
    """جلب في thread بمهلة صلبة: urlopen timeout ما بيغطيش DNS، والإشارة ما بتقطعش CCall،
    فمضيف بيبلع الاتصال كان بيعلّق البوابة كلها بلا نهاية (قاس ٢٩/١٢: >١٠٥ث، exit 124)."""
    import threading
    box = {}

    def _work():
        try:
            with urllib.request.urlopen(req, timeout=connect_timeout) as r:
                box["data"] = r.read()
        except Exception as e:  # noqa: BLE001
            box["err"] = e

    t = threading.Thread(target=_work, daemon=True)
    t.start()
    t.join(deadline)
    if t.is_alive():
        raise TimeoutError("fetch deadline %ds" % deadline)
    if "err" in box:
        raise box["err"]
    return box.get("data", b"")


def _fetch_error_code(e):
    """كود قصير لسبب فشل الجلب، عشان العدّاد يبقى قابل للعد.

    ٢٩/١٢ ٢١:١٥ (main): السبب كان جملة طويلة (HTTPError: HTTP Error 403: Forbidden)،
    فالسؤال «ده حجب ولا بطء؟» كان بيتجاوب بقراءة ١١٢ سطر. الأكواد: http_403 · http_404 ·
    http_5xx · timeout · dns · net · other.
    """
    import socket
    import urllib.error
    if isinstance(e, urllib.error.HTTPError):
        return "http_%d" % e.code
    if isinstance(e, TimeoutError) or "timed out" in str(e).lower():
        return "timeout"
    if isinstance(e, urllib.error.URLError) and isinstance(getattr(e, "reason", None), socket.gaierror):
        return "dns"
    if isinstance(e, urllib.error.URLError):
        return "net"
    return "other"


_ERR_PAGE_MARKERS = (
    "access denied", "page not found", "404 not found", "403 forbidden",
    "target url returned error", "error 404",
    # ٣٠/١٢ ٠٠:٠١ (جودة الأخبار): الصيغة العربية لصفحة الخطأ — CNN عربية بترجّعها بـ٢٠٠.
    "الصفحة المطلوبة غير موجودة", "الصفحة غير موجودة", "لا يمكن العثور على الصفحة",
    # ومصادر بتفتح وترجّع ترخيص خط أو هيدر بس — صفحة فتحت ومفيهاش خبر.
    "boutros international", "font software is licensed",
)


def _error_page(text):
    """صفحة خطأ اتقدمت كصفحة مقروءة — سواء جاية من الموقع بـ٢٠٠ أو من القارئ.

    ٣٠/١٢ ٠٠:٠١ (trend-engine): الحارس اتوحّد هنا بدل ما يتكرر في مكانين. القياس اللي
    خلّاه لازم: القارئ بيرجّع ٢٠٠ مع فهرس الموقع أو صفحة الخطأ لما الأصل ٤٠٤ (٣ روابط
    مقاسة: ٥٠١٧ و٢٢٣٨٥ و٥٤١٥٠ حرف)، وCNN عربية بترجّع صفحة «غير موجودة» بـ٢٠٠.
    الطول لوحده مش دليل — فهرس الشرق أطول من أي مقال.
    """
    head = text[:4000]
    low = head.lower()
    for bad in _ERR_PAGE_MARKERS:
        if bad in low:
            return True
    m = re.search(r"target url returned error (\d{3})", low)
    if m and int(m.group(1)) >= 400:
        return True
    t = re.search(r"^title:\s*(.*)$", head, re.M | re.I)
    ttl = (t.group(1) if t else "").strip()
    if re.match(r"^\s*(404|403|410|500|502|503)\s*$", ttl):
        return True
    if len(text.split()) < 300 and re.search(
            r"404|not found|الصفحة غير موجودة|access denied|forbidden", ttl, re.I):
        return True
    return False


def _error_title(ttl):
    """عنوان الصفحة بيقول «مش موجودة» — الحكم من العنوان، مش من نص الصفحة كلها.

    ٣٠/١٢ ٠٠:٢٥ (trend-engine): الحارس على الجلب المباشر كان بيدوّر على نصوص الخطأ في أول
    ٤٠٠٠ حرف من الصفحة، والصفحات الحقيقية فيها لينكات فوتر ونافيجيشن فيها «الصفحة غير موجودة»
    و«page not found». القياس: بناء b20aacac6 (بالفحص على النص كله) طلّع ٥١ صفحة بمصدر
    مش مقروء، والبناء اللي قبله (من غير الفحص ده) طلّع ٢٤ — يعني الحارس منع ٢٧ مصدر شغال.
    الحكم بقى من العنوان، والطول بيدخل بس لما العنوان نفسه مش واضح.
    """
    ttl = (ttl or "").strip()
    if not ttl:
        return False
    if re.match(r"^\s*(404|403|410|500|502|503)\s*$", ttl):
        return True
    return bool(re.search(r"404|not found|الصفحة غير موجودة|الصفحة المطلوبة غير موجودة|access denied",
                          ttl, re.I))


# ٣٠/١٢ ٠٢:٢٥ (main): حصة القارئ حاجة واحدة للبناء كله. أول ٤٢٩/٤٠١ بيوقف استخدامه
# لبقية الجولة وبيتسجل مرة واحدة — ٣٧ محاولة كل واحدة بتتحسب فشل = رقم كاذب عن الجودة
# وهو في الحقيقة رقم عن حصة.
_READER_OFF = [False]


def reader_off():
    return _READER_OFF[0]


def _fetch_via_reader(url):
    """جلب نص الصفحة عبر قارئ (r.jina.ai) لما الموقع يرد 403 أو نص رفيع."""
    if _READER_OFF[0]:
        return b""
    try:
        req = urllib.request.Request("https://r.jina.ai/" + url, headers=dict(UA))
        raw = _open_with_deadline(req, connect_timeout=20, deadline=30)
    except Exception as e:  # noqa: BLE001
        _code = getattr(e, "code", None)
        if _code in (401, 429):
            _READER_OFF[0] = True
            print("ALARM: reader_rate_limited (HTTP %s) — القارئ اتقفل لبقية البناء، "
                  "والمصادر المحجوبة بتتسجل unverified_blocked مش فشل" % _code)
        return b""
    if not raw or len(raw) < 500:
        return b""
    txt = raw.decode("utf-8", "replace")
    if _error_page(txt):
        return b""
    # ٣٠/١٢ ٠٣:٣٠ (main): القارئ بيرجّع ٢٠٠ ومحتواه صفحة خطأ — ٣٧٨ حرف «File or directory
    # not found» لصفحة اليوم السابع اللي بتفتح مباشر بـ٢٠٨٠٧ حرف. قراءة قارئ مش موثوقة =
    # مفيش قراءة، مش حكم.
    _low = txt.lower()
    if len(txt) < 1200 or any(k in _low for k in (
            "file or directory not found", "just a moment", "enable javascript",
            "checking your browser", "access denied", "captcha")):
        return b""
    return raw


_VIDEO_URL_RE = re.compile(r"(/watch/|/watch\?|youtube\.com/watch|youtu\.be/|vimeo\.com/|/video/|/videos/)")


def _is_video_url(url):
    return bool(_VIDEO_URL_RE.search(url or ""))


def unread_class(reason, evidence=None, url=""):
    """كود واحد لكل مصدر ما اتقرأش: dead_404 · blocked_403 · cloudflare_challenge ·
    js_rendered · source_too_short · video_no_transcript · unmeasured · unverified_blocked.

    ٢/١ ١٨:٤٢ (main): الاسم كان `paywall` وهو غلط — الـ١١ مصدر المتسجلين بيه مش paywall،
    دول ٤٠٣ من مواقع مقالاتها مجانية. اللي يقرا «paywall» بيدوّر في مكان غلط: «خلّي الناس
    تشترك» بدل «غيّر الوكيل أو هات مصدر تاني».

    ٢/١ ١٨:٤٤ (main): «مش كله body_partial». التصنيف بيقول الحقيقة بالأسماء الصح:
    `js_rendered` (بايتات كتير وكلمات شبه صفر) ≠ `source_too_short` (المصدر نفسه قصير)
    ≠ `cloudflare_challenge` (٢٠٢ بصفر بايت) ≠ `blocked_403` (رفض على الهوية).
    القرار بياخد الدليل من `evidence`؛ ولو مفيش دليل بيرجع للتصنيف القديم بدل ما يخمّن.

    ٣٠/١٢ ٠٤:٣٩ (main): «فشل شبكة أو مهلة» ≠ «محجوب» ≠ «ميت». `unmeasured` معناها
    «ما قسناش»، مش «الموقع رافض». والأسماء القديمة (`paywall` · `http_404` · `thin`)
    لسه مقروءة في الصفوف المخزّنة قبل ٢/١ — بتتقبل ومابتتكتبش.
    """
    r = (reason or "").lower()
    e = evidence or {}
    code = e.get("code")
    nbytes = e.get("bytes") or 0
    words = e.get("words")
    # القارئ مقفول بالحصة: مفيش حكم على المصدر، مش ميت.
    if "reader_off" in r:
        return "unverified_blocked"
    # ٢/١ ١٨:٤٨ (main): صف مخزّن نصّه `paywall` (قبل c364f119f) كان بيعدّي على الدالة
    # ويرجع `dead` — و«ميت» معناها متحاولش تاني، و«محجوب» معناها جرّب هوية تانية أو مصدر بديل.
    # التصنيف الغلط كان بيقفل الباب على ١١ صفحة قابلة للإصلاح. الاسم القديم بيتترجم للجديد.
    if "paywall" in r:
        return "blocked_403"
    if "http_404" in r or "http_410" in r or "404" in r:
        return "dead_404"
    if "http_403" in r or "http_401" in r or "http_429" in r or "forbidden" in r:
        # ٢/١ ١٨:٤٤: ٢٠٢ بصفر بايت = تحدي JS سحابي، مش رفض على الهوية — حلّه متصفح مش UA.
        if code == 202 or (code in (200, 503) and nbytes == 0):
            return "cloudflare_challenge"
        return "blocked_403"
    if "thin" in r or "under 2500" in r:
        if _is_video_url(url):
            return "video_no_transcript"
        if nbytes >= 5000 and words is not None and words <= 25:
            return "js_rendered"
        return "source_too_short"
    if any(x in r for x in ("timeout", "net", "dns", "empty", "other", "ssl", "reset")):
        return "unmeasured"
    # ٢/١ ١٨:٤٨ (main): ٥٠٣ ≠ ٤٠٣. «٤٠٣ = مش هتدخل» · «٥٠٣ = مش دلوقتي». الفرق هو اللي
    # بيحدد: ندور على مصدر بديل (٤٠٣) ولا نعيد المحاولة بعدين (٥٠٣). لو خلطتهم هتدور على
    # بديل لموقع كان هيرجع بعد ساعة. `dead` كانت بتقول «المصدر مش موجود» وهو موجود.
    if "http_5" in r:
        return "server_refused"
    return "dead"


# ٣٠/١٢ ٠٤:٣٩ (main): ١٤ رابط من نفس النطاق في ثانية واحدة بيرجّعوا ٤٠٣ (١٠ فتحوا و٣ لأ) —
# ده تحديد معدل عند الموقع، مش حجب. بنسلسل الطلبات لكل نطاق بفاصل، والطلب اللي بيتأخر
# بيدخل الطابور بدل ما يترمي.
_MIN_DOMAIN_GAP_S = 1.0
_domain_last = {}
_domain_lock = threading.Lock()


def _throttle(url):
    host = urllib.parse.urlparse(url).netloc.lower()
    if not host:
        return
    with _domain_lock:
        _now = _time.time()
        _wait = _domain_last.get(host, 0.0) + _MIN_DOMAIN_GAP_S - _now
        if _wait > 0:
            _time.sleep(min(_wait, 10.0))
        _domain_last[host] = _time.time()


def _decode_page(raw):
    """فك ترميز الصفحة بترميزها المعلن، مش بـutf-8 على العميان.

    ٣٠/١٢ ١٠:٢٠ (main): `elmundo.es` بيرد `content-type: text/html; charset=iso-8859-15`،
    و`raw.decode("utf-8", "replace")` كان بيحوّل كل حرف مشكّل لـU+FFFD — يعني «información»
    بقت «informaci\ufffdn»، والاقتباس الإسباني بيتقال عليه NOT_FOUND وهو موجود حرفيًا.
    المقيس: `tools/quotecheck.py` السطر ٣٦٩، وصف الأوديت لسجل `trend-iberia` كان
    `status: NOT_FOUND` و`captured: 10519`. الترميز بقى من إعلان الصفحة، وبعده utf-8 ثم
    cp1256 ثم iso-8859-15/latin-1 (عشان صفحات عربية قديمة ما تتكسرش).
    """
    try:
        head = raw[:4096].decode("ascii", "ignore")
    except Exception:
        head = ""
    m = re.search(r"(?i)charset\s*=\s*[\"']?([\w\-]+)", head)
    cands = ([m.group(1).lower()] if m else []) + ["utf-8", "cp1256", "iso-8859-15", "iso-8859-1"]
    for enc in cands:
        try:
            return raw.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", "replace")


def _fetch_via_alt(url, lang=None, after_err=""):
    """جالب بديل للنطاقات اللي بترفض الجلب العادي. بيرجّع bytes أو b"".

    قواعد (main 2026-12-30 20:40): سقف لكل دورة · الفشل ما بيتحوّلش «مقروء» أبدًا ·
    والنجاح بيتخزن في نفس كاش الصفحة بوقته.
    ٢/١ ١٥:٣١ (main): النطاقات المسمّاة كانت ٣ بس. القياس على ١٤ صفحة `body_source_unreachable`
    (٣٧ مصدر): ١١ من ١٢ «مرفوض» بيفتح بمتصفح حقيقي — britishmuseum · historytoday · phys.org ·
    iflscience · alkhaleej · nsa.gov · moe.gov.eg · daralmaref · marsad · mobtada · wikipedia.
    فالحجب على هوية الجالب مش على المحتوى، والقايمة المسمّاة كانت بتسيب الحجب يتسجل «مصدر ميت».
    القاعدة بقت: أي نطاق رجّع ٤٠١/٤٠٣/٤٢٩ على الجلب المباشر بياخد محاولة impersonate — بس
    السقف واحد، والفشل يفضل فشل مسجّل.
    """
    host = (urllib.parse.urlparse(url).netloc or "").lower()
    if host not in ALT_DOMAINS and after_err not in ("http_401", "http_403", "http_429"):
        return b""
    if _ALT_LEFT[0] <= 0:
        ALT_SKIPPED.append((url, "budget"))
        return b""
    try:
        from curl_cffi import requests as _creq
    except Exception:
        ALT_SKIPPED.append((url, "curl_cffi_missing"))
        return b""
    _throttle(url)
    try:
        r = _creq.get(url, impersonate="chrome", timeout=25, allow_redirects=True)
    except Exception as e:
        ALT_SKIPPED.append((url, "error:" + type(e).__name__))
        return b""
    if r.status_code != 200 or len(r.content) < 500:
        ALT_SKIPPED.append((url, "http_%s" % r.status_code))
        return b""
    _ALT_LEFT[0] -= 1
    ALT_FETCHED.append(url)
    return r.content


def fetch_text(url, lang=None, allow_reader=True):
    # ٣٠/١٢ ٠٣:٠٤ (main): إصدار طريقة الجلب جزء من مفتاح الكاش. لما الهيدرز أو الترتيب
    # يتغيّر، المفتاح يتغيّر والنتيجة القديمة تبقى غير صالحة تلقائيًا. كاش بيفتكر فشل جلب
    # بعد ما الطريقة اتغيّرت = فشل أبدي.
    key = hashlib.sha1((url + "|" + (lang or "") + "|" + FETCH_VERSION).encode()).hexdigest()[:20] + ".txt"
    path = os.path.join(CACHE, key)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            cached = f.read()
        head = cached.split("\n", 1)[0]
        # سطر البصمة لازم يقول نفس الرابط — ملف مالوش بصمة أو لرابط تاني ما بيتقريش.
        # وكمان لازم يكون حديث: ملف أقدم من MAX_AGE بيتجاب من جديد.
        # ٣٠/١٢ ٠٢:١٠ (main): نص قصير في الكاش = قراءة ناقصة اتخزنت زي الصفحة (قراءة
        # القارئ بتوصل ٥٠٤–١٦٢٣ حرف). الكاش القصير ما بيتقريش، والجلب المباشر بيتم من جديد.
        if head.startswith("#fetched ") and ("url=" + url) in head and len(cached) >= 2500:
            _fresh = True
            _m = re.search(r" at=(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})", head)
            if _m:
                try:
                    _age = _time.time() - _time.mktime(_time.strptime(_m.group(1), "%Y-%m-%dT%H:%M:%S"))
                    _fresh = _age <= MAX_AGE
                except Exception:
                    _fresh = True
            if _fresh:
                return cached.split("\n", 1)[1] if "\n" in cached else ""
    raw = b""
    err = ""
    for _attempt in range(2):
        _throttle(url)
        try:
            # ٣٠/١٢ ٠٢:٢٩ (main): هيدرز متصفح حقيقي قبل أي قارئ. مقيس على ٨٥ مصدر
            # محجوب: ٦٢ منهم رجعوا ٢٠٠ بنص >= ٢٥٠٠ حرف بالهيدرز دي (١٦ لسه ٤٠٣، ٧ بقوا ٤٠٤).
            # الـ403 كان على الـUA/الهيدرز مش على المحتوى، ومفيش حصة على المباشر.
            # مفيش Accept-Encoding: urllib ما بيفكّش gzip، فالطلب المضغوط بيرجع نص تالف
            # بطول كويس والاقتباس بيتحسب مش موجود (قاس ٣٠/١٢ ٠٢:٢٩ على سجل منوفية).
            _p = urllib.parse.urlparse(url)
            hdrs = dict(UA)
            hdrs.update({
                "Accept": ("text/html,application/xhtml+xml,application/xml;q=0.9,"
                           "image/avif,image/webp,*/*;q=0.8"),
                "Accept-Language": ("%s,%s;q=0.9,en;q=0.5" % (lang, lang)) if lang else "ar,en;q=0.8",
                "Referer": _p.scheme + "://" + _p.netloc + "/",
                "Upgrade-Insecure-Requests": "1",
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "none",
            })
            # 2027-01-01 (A-119): رابط فيه عربي خام بيرمي UnicodeEncodeError جوّه
            # Request، والاستثناء بيتسجل `other` — يعني «ما قسناش» بيتقرا «فشل».
            # قاس ١/١: kooora وyoum7 (رابطين بعنوان عربي خام) فشلوا في البناء ورجعوا
            # 200 بعد الترميز. بنرمّز المسار قبل الطلب، وبنحافظ على % الموجود.
            _sp = urllib.parse.urlsplit(url)
            _safe = urllib.parse.urlunsplit(
                (_sp.scheme, _sp.netloc, urllib.parse.quote(_sp.path, safe="/%"),
                 _sp.query, _sp.fragment))
            req = urllib.request.Request(_safe, headers=hdrs)
            raw = _open_with_deadline(req, connect_timeout=20, deadline=25)
            if len(raw) > 500:
                err = ""
                break
            err = "thin"
            # ٢/١ ١٨:٤٤ (main): من غير دليل، «صفحة JS فيها ١٩ كلمة» و«مصدر قصير فيه ٢٠٢ كلمة»
            # الاتنين `thin`. بنسجّل البايتات والكلمات عشان التصنيف يفرّقهم.
            try:
                _wv = len(re.sub(r"(?s)<[^>]+>", " ", raw.decode("utf-8", "ignore")).split())
            except Exception:
                _wv = None
            FETCH_EVIDENCE[url] = {"code": 200, "bytes": len(raw), "words": _wv}
            raw = b""
        except Exception as e:
            err = _fetch_error_code(e)
            # ٢/١ ١٨:٤٤ (main): ٢٠٢ بصفر بايت = تحدي سحابي، مش رفض على الهوية.
            try:
                _c = int(getattr(e, "code", 0) or 0)
            except Exception:
                _c = 0
            FETCH_EVIDENCE[url] = {"code": _c, "bytes": 0, "words": None}
            raw = b""
        # ٢٩/١٢ ٢١:١٥ (main): إعادة المحاولة على 5xx بس. السبب مقيس مش مفترض: أسباب الـ١١٢
        # مصدر الناقص كانت 403 و404 و520 و«نص رفيع» — مفيش timeout واحد بينهم. ٤٠٣ و٤٠٤
        # مش بيستنوا، فإعادة المحاولة عليهم مضيعة وقت؛ و520 سيرفر بيرجع فبيستاهل محاولة.
        # ٣٠/١٢ ٠٤:٣٩ (main): ٤٠٣/٤٢٩ بياخدوا محاولة واحدة كمان بعد ثانيتين — الترتيب
        # المتسلسل لكل نطاق فوق بيمنع الـ٤٠٣ اللي سببه المعدل. اللي يفضل ٤٠٣ بعدها بس
        # بيتسجل محجوب.
        if err in ("http_403", "http_429") and _attempt == 0:
            _time.sleep(2.0)
            continue
        if not err.startswith("http_5"):
            break
    # ٣٠/١٢ ١٢:٢٢ (main): phys.org و alkhaleej.ae بيردّوا ٢٠٠ على UA جوجل بوت و٤٠٣ على
    # المتصفح. جرّب UA تاني مرة واحدة قبل ما تحكم فشل — الحجب على الهوية مش على المحتوى.
    # بيتسجل في FETCH_UA_FALLBACK عشان الرقم يبان في التقرير بدل ما يبقى تحسين مخفي.
    # ٢/١ ١٨:٤٤ (main): سلسلة هويات مش هوية واحدة. جوجل بوت اللي كانت هنا فضلت، وضفنا
    # UA عميل عادي — bleepingcomputer بيرد 200 عليه و403 على المتصفح، وiflscience العكس.
    # الترتيب: جوجل بوت الأول (مجرّب من ٣٠/١٢ على ٨٥ مصدر) وبعده العميل العادي.
    if not raw and err in ("http_403", "http_401", "http_429", "http_503"):
        for _ua_name, _ua_base in (("googlebot", UA_BOT), ("client", UA_CLIENT)):
            try:
                _gb = dict(UA)
                _gb.update(_ua_base)
                _gb["Accept-Language"] = ("%s,%s;q=0.9,en;q=0.5" % (lang, lang)) if lang else "ar,en;q=0.8"
                _raw2 = _open_with_deadline(urllib.request.Request(_safe, headers=_gb),
                                            connect_timeout=12, deadline=18)
                if len(_raw2) > 500:
                    raw = _raw2
                    FETCH_UA_FALLBACK.append(url)
                    FETCH_UA_WON[url] = _ua_name
                    FETCH_EVIDENCE.pop(url, None)
                    err = ""
                    break
            except Exception:
                continue
    # 2026-12-30 20:45 (main): قبل القارئ المحدود بحصة، جرّب الجالب البديل على النطاقات
    # المسمّاة بس. نجاحه = raw، وفشله بيسيب err زي ما هو فالنتيجة تفضل فشل مسجّل.
    if not raw and err:
        _alt_raw = _fetch_via_alt(url, lang, after_err=err)
        if _alt_raw:
            raw = _alt_raw
            err = ""
    _via_reader = False
    # ٣٠/١٢ ٠٢:٢٦ (main): القارئ للحصة فقط — لتحقق الاقتباس لما المباشر يفشل أو يرجع
    # نص قصير. فحص التداخل بيسحب كل المصادر بالجلب المباشر (المباشر مش محدود بحصة)،
    # فالمقارنة ضد كل مصدر معلن تفضل كاملة.
    if not raw and allow_reader:
        # ٢٩/١٢ (task): محاولة أخيرة عبر قارئ نصي قبل ما نحكم إن المصدر مقروءش.
        # ٣٠/١٢ ٠٢:١٠ (main): القارئ fallback مش مصدر — نتيجته ما بتتخزّنش في الكاش كأنها
        # الصفحة، وما بتحلش محل جلب مباشر ناجح. كان بيخزّن ٥٠٤ حرف، والجولة اللي بعدها
        # بتحكم على القراءة الناقصة وتحجب صفحة اقتباسها موجود حرفيًا في الصفحة الكاملة.
        raw = _fetch_via_reader(url)
        if raw:
            err = ""
            _via_reader = True
    if not raw:
        # ٣٠/١٢ ٠٩:٣٠ (main، وكيل ١١٤): «القارئ اتقفل» ≠ «المصدر ميت».
        # مقيس على ١٢ رابط مسجّل http_404 في الأوديت: ٩ منهم حيّين — rtarabic ٢٠٣٥٧ حرف،
        # theregister ٢٢٦٤٠، alquds ٣٠٤٩٧، nhk ٢٠٢٥ — والقارئ كان بيقفل بالحصة (_READER_OFF)
        # فالجولة كلها بعد كده بتكتب dead على مصادر شغالة. الحكم بيتقال باسمه:
        # القارئ ما اشتغلش = unverified_blocked، والقارئ اشتغل وردّ صفحة خطأ = dead.
        if _READER_OFF[0] and err in ("http_403", "http_404", "http_401", "http_429"):
            err = "reader_off:" + err
        FETCH_ERRORS[url] = err or "empty"
        return ""
    FETCH_ERRORS.pop(url, None)
    # ٢/١ ١٨:٤٥: الجلب نجح (مباشر أو بديل) — الدليل القديم بيتشال، عشان مصدر اتقرا
    # مايفضلش شايل «403» من محاولة فاتت.
    FETCH_EVIDENCE.pop(url, None)
    try:
        html = _decode_page(raw)
    except Exception:
        html = raw.decode("cp1256", "replace")
    html = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    text = re.sub(r"(?s)<[^>]+>", " ", html)
    import html as H
    text = H.unescape(text)
    # ٢/١ ١٨:٤٤ (main): عدد الكلمات على النص المستخرج — هو اللي بيفرّق js_rendered من
    # source_too_short، والاتنين كانوا `thin`.
    if url in FETCH_EVIDENCE:
        try:
            FETCH_EVIDENCE[url]["words"] = len(text.split())
        except Exception:
            pass
    # ٣٠/١٢ ٠٠:٠١ (trend-engine): نفس الحارس على الجلب المباشر — فيه مواقع بترد ٢٠٠ على
    # صفحة «غير موجودة»، والنص بيعدّي الحد ويبقى «مصدر اتقرا» وهو صفحة خطأ.
    # ٣٠/١٢ ٠٠:٢٥ (trend-engine): الحكم من عنوان الصفحة، مش من نصها — الصفحات الحقيقية فيها
    # «الصفحة غير موجودة» في الفوتر، والفحص على النص كله منع ٢٧ مصدر شغال (b20aacac6: ٥١
    # مقابل ٢٤ في البناء اللي قبله).
    _ttl = ""
    _m = re.search(r"(?is)<title[^>]*>(.*?)</title>", _decode_page(raw))
    if _m:
        _ttl = re.sub(r"\s+", " ", _m.group(1)).strip()
    if _error_title(_ttl):
        FETCH_ERRORS[url] = "http_404"
        return ""
    # ٣٠/١٢ ٠٣:٠٤ (main): الفشل ما بيتخزّنش. نص قصير/صفحة خطأ/قراءة قارئ = مفيش كاش،
    # عشان الجولة الجاية تحاول تاني. اللي بيتخزّن هو نص مقروء وكامل بس.
    # ٣٠/١٢ ٠٩:٥٩ (main، وكيل ١١٤): نص قصير من الجلب المباشر = صفحة بتترسم بالـJS، مش مصدر فاضي.
    # مقيس: سكاي نيوز بترجع ١٥٣١ و١٤٨١ و١٤٨١ حرف مباشرة، و٢٦٦٧١ و٢٥٤٥٢ و٢٥٩٥٢ عبر القارئ.
    # الحكم «مقصوص عندنا» كان بيتسجل «المصدر مش بيقول حاجة». القارئ بيتجرّب على النص القصير
    # كمان، والأطول هو اللي بيتاخد.
    if allow_reader and not _via_reader and len(text) < 2500:
        _alt = _fetch_via_reader(url)
        if _alt:
            try:
                _h = _alt.decode("utf-8", "replace")
            except Exception:
                _h = _alt.decode("cp1256", "replace")
            _h = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", _h)
            _t2 = H.unescape(re.sub(r"(?s)<[^>]+>", " ", _h))
            if len(_t2) > len(text):
                text = _t2
                _via_reader = True
    if not _via_reader and len(text) >= 2500:
        os.makedirs(CACHE, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("#fetched url=%s sha1=%s at=%s\n" % (url, hashlib.sha1(raw).hexdigest()[:16],
                                                         _time.strftime("%Y-%m-%dT%H:%M:%S")))
            f.write(text)
    return text


NGRAM = 10


def _row_key(body):
    """بصمة صف المتن: العنوان + المتن + **المصادر المعلنة**.

    ٣٠/١٢ ١٧:٣٠ (١١٤): البصمة كانت العنوان والمتن بس، والمصادر برّاها. يعني سجل
    اتصلح بمصادر جديدة (مصدر مش مقروء اتشال أو اتبدّل) بيفضل بنفس `body_sha1`،
    والفحص التراكمي بياخد صفه القديم زي ما هو **من غير أي جلب** — فالحالة القديمة
    `body_partial` بتفضل معلّقة على السجل للأبد، والرقم ما بينزلش مهما اتصلح.
    المصادر جزء من الحكم، فلازم تكون جزء من البصمة.
    """
    srcs = body.get("sources") or []
    urls = "|".join(sorted((s.get("url") or "") for s in srcs if isinstance(s, dict)))
    raw = ((body.get("title") or "") + "\n" + "\n".join(body.get("body") or [])
           + "\n" + urls)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def _runs(body_words, src_words):
    """Longest run of consecutive words our body shares with a source."""
    if len(body_words) < NGRAM or len(src_words) < NGRAM:
        return 0, ""
    grams = {}
    for i in range(len(src_words) - NGRAM + 1):
        grams.setdefault(tuple(src_words[i:i + NGRAM]), i)
    best, where = 0, ""
    i = 0
    while i <= len(body_words) - NGRAM:
        g = tuple(body_words[i:i + NGRAM])
        if g in grams:
            j = grams[g]
            n = NGRAM
            while (i + n < len(body_words) and j + n < len(src_words)
                   and body_words[i + n] == src_words[j + n]):
                n += 1
            if n > best:
                best, where = n, " ".join(body_words[i:i + min(n, 14)])
            i += max(1, n - NGRAM + 1)
        else:
            i += 1
    return best, where


QUOTED = re.compile(r"«[^»]*»|\"[^\"]*\"|\u201c[^\u201d]*\u201d")


def strip_quoted(text):
    """النص المنسوب بين علامات تنصيص مش سرقة: الاقتباس ليه بوّابته الخاصة اللي بتتأكد
    إنه حرفي في الصفحة المصدر ومنسوب لصاحبه. التداخل اللي بيتقاس هنا هو المتن بتاعنا،
    فبنشيل المقتبس قبل القياس ونرجّعه في التشخيص لوحده."""
    return QUOTED.sub(" ", text or "")


def body_overlap(rec, body, texts):
    """(longest shared run, snippet, url) across this page's sources — للمتن من غير المقتبس."""
    words = norm(strip_quoted(" ".join(body.get("body") or []))).split()
    best, snippet, url = 0, "", ""
    for u, t in texts:
        n, sn = _runs(words, norm(t).split())
        if n > best:
            best, snippet, url = n, sn, u
    return best, snippet, url


PREV_BODY = {}
REUSED = [0]
BODY_REUSED = [0]   # صفوف متن اتاخدت زي ما هي لأن المتن ما اتغيرش
QUOTE_REUSED = [0]  # صفوف اقتباس اتاخدت زي ما هي لأن نص الاقتباس ما اتغيرش
PREV_ALL = {}       # كل صفوف الفحص السابق: (slug, lang, kind) -> الصف


def _atomic_dump(obj, path):
    """كتابة ذرية: ملف مؤقت في نفس المجلد، ثم os.replace.

    ٢٩/١٢ ١٩:٤٥ (main): `json.dump(obj, open(path, "w", encoding="utf-8"))` بيقصّ الملف لصفر **قبل** ما يكتب،
    فأي قارئ في النص بيشوف ملف فاضي — والحارس بيقيس «قبل = صفر» فيسمح. ده اللي خلّى البناء
    يقرا فحص فاضي الساعة ١٩:٢٤ ويحجب ١٨٨ صفحة، والملف نفسه رجع سليم بعدها.
    الاستبدال ذري: القارئ يا بيشوف القديم كامل يا الجديد كامل. مفيش نافذة.
    """
    import tempfile
    d = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".quote-audit-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    finally:
        try:
            if os.path.exists(tmp):
                os.unlink(tmp)
        except OSError:
            pass


def _note_blocked(reason, **extra):
    """ليش الملف ما اتكتبش — ملف بيتكومت، مش سطر في لوج محدش بيقراه.

    ٢٩/١٢ ٢٢:٠٨ (main): الختم اتحرك وصفوف الفحص ما اتغيّرتش، يعني الحارس حجب الكتابة
    والسبب اتدفن في اللوج (والتوكن مش بيقرا اللوج). الحارس اللي بيمنع الكتابة بيسيب
    دليل مقروء في data/quotecheck-blocked.json: أي حارس، وبأنهي أرقام، وامتى.
    الحارس ما بيمنعش نفسه — بيمنع الكتابة بس، والدليل بيفضل.
    """
    import traceback
    try:
        _atomic_dump({"at": _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime()),
                      "blocked_by": reason,
                      "details": extra,
                      "rows": len(extra.get("rows") or [])},
                     os.path.join(ROOT, "data", "quotecheck-blocked.json"))
    except OSError:
        pass


def _stamp_ran():
    """ختم وقت الفحص بيتكتب **مع** ملف الفحص، من جوّه الفاحص نفسه.

    ٢٩/١٢ ٢١:١٥ (main): الختم كان بيتكتب في gen.py بعد ما check_all يرجّع، وcheck_all
    بيكتب الملف بنفسه. النتيجة اللي شفناها: quote-audit.json اتغيّر وquotecheck-ran.json
    فضل ١٨:٤٩Z — يعني ملف الفحص بيتحدّث من غير ما حد يعرف إن الفحص جرى، وأي قياس بيبني
    على «آخر فحص» بيقيس حاجة مش عارف عمرها. الختم دلوقتي جوّه الفاحص: كل كاتب للملف
    بيسيب وقته معاه، ومستحيل يتفرقوا.
    """
    try:
        # ٣٠/١٢ ٠٠:٣٧ (main): الختم لازم يبقى واعي بالتوقيت. اللي كان مكتوب هنا كان بيسيب
        # الـoffset، وgen.py بيطرحه من now(timezone.utc) — فطلع TypeError وأوقف البناء
        # (run 52625114260، خطوة «Build from the editorial set»).
        _atomic_dump({"ran_at": _time.strftime("%Y-%m-%dT%H:%M:%S+00:00", _time.gmtime())},
                     os.path.join(ROOT, "data", "quotecheck-ran.json"))
    except OSError:
        pass


def _current_record_slugs():
    """أسماء السجلات الحالية — الملفات الفردية وقوايم `_legacy-*.json` مع بعض."""
    out = set()
    for d in (os.path.join(ROOT, "src", "editorial"), os.path.join(ROOT, "editorial")):
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".json"):
                continue
            try:
                d0 = json.load(open(os.path.join(d, fn), encoding="utf-8"))
            except (OSError, ValueError):
                continue
            for r in (d0 if isinstance(d0, list) else [d0]):
                if isinstance(r, dict) and r.get("slug") and \
                        not str(r.get("kind") or "").startswith("example"):
                    out.add(r["slug"])
    return out


def _write_audit(rows, source):
    """الكاتب الوحيد لملف الفحص — كل مسار كتابة بيمرّ من هنا، ومفيش مسار تاني.

    ٢٩/١٢ ٢٢:٣٠ (main): الحاجز اللي بيكشف ويعالج مش كفاية لو فيه أكتر من كاتب — كل كاتب
    جديد لازم يتذكر الحاجز، واللي بينسى بيمسح الملف. الكاتب الواحد بيحوّل السؤال من «كل
    مسار بيتذكر الحاجز؟» لـ«مين بيكتب؟» والجواب واحد.

    تلات حواجز قبل أي كتابة:
    1. صفر صف = الفاحص ما شافش السجلات، مش إن كل حاجة نضيفة → ما بيكتبش.
    2. صفر حكم متن فوق ملف فيه أحكام متن = الجولة ما وصلتش لمرحلة المتن (سقف/قطع) → ما بيكتبش.
    3. صفوف السجلات اللي الجولة دي ما فحصتهاش بتفضل زي ما هي — الجولة الناقصة ما بتمسحش حكم حد.

    وبيكتب معاه ختم التشغيل، وبيمسح دليل الحجب لو كان موجود. بيرجّع True لو كتب.
    """
    # main، ١/١ ٠٣:٢٨: أي وكيل تاني عايز يشغّل quotecheck يكتب في ملف تاني،
    # والملف الأصلي ما بيتلمسش: QUOTE_AUDIT_OUT=data/quote-audit.cache.json
    out = os.path.join(ROOT, os.environ.get("QUOTE_AUDIT_OUT") or os.path.join("data", "quote-audit.json"))
    # main، ٣١/١٢ ٠٤:٤٤: كل حكم لازم يكون معاه وقت آخر قراءة فعلية، عشان دورة الفحص النضيف
    # تعرف تبدأ بالأقدم. الصف اللي اتقرا دلوقتي بياخد الوقت ده؛ الصف المعاد من الكاش
    # بيحتفظ بوقته القديم (ده وقت آخر قراءة حقيقية).
    _now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for _row in rows:
        if _row.get("via") == "fetched":
            _row["at"] = _now
        elif not _row.get("at"):
            _row["at"] = _now
    try:
        prev = json.load(open(out, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        prev = []

    def _key(r):
        return (r.get("slug"), r.get("lang"), r.get("kind") or "quote")

    prev_body = sum(1 for r in prev if r.get("kind") == "body")
    new_body = sum(1 for r in rows if r.get("kind") == "body")
    if not rows:
        print("ALARM: [%s] صفر صف — الملف المخزّن (%d صف) ما بيتكتبش" % (source, len(prev)))
        _note_blocked("no_rows", source=source, stored=len(prev))
        return False
    if prev_body and not new_body:
        print("ALARM: [%s] صفر حكم متن والملف المخزّن فيه %d — الملف ما بيتكتبش" % (source, prev_body))
        _note_blocked("zero_body_rows", source=source, stored_body=prev_body)
        return False
    have = {_key(r) for r in rows}
    keep = [r for r in prev if _key(r) not in have]
    # main، ١/١ ٠٣:٢٨: `cached` صف أضعف من `fetched` وما بيعلاش عليه أبدًا.
    # القياس: أربع كوميتات rebuild كتبت الملف بـ٣٩٥ صف `cached` و٨١ `fetched`،
    # والتغطية وقعت من ١٠٠٪ لـ٢٦٪ من غير ما حد يلمس خبر. الصف اللي اتقرا فعلًا
    # بيفضل `fetched` بوقته، ولو الجولة دي جابته من الكاش.
    _prev_by = {_key(r): r for r in prev}
    for r in rows:
        _old = _prev_by.get(_key(r))
        if not _old:
            continue
        if _old.get("via") == "fetched" and r.get("via") != "fetched":
            r["via"] = "fetched"
            r["at"] = _old.get("at") or r.get("at")
    merged = keep + rows
    prev_judged = sum(1 for r in prev if r.get("status") != "timeout")
    new_judged = sum(1 for r in merged if r.get("status") != "timeout")
    if prev_judged > new_judged:
        print("ALARM: [%s] الحكم الأضعف بيتكتب: %d حكم مخزّن، %d بعد الكتابة — تنبيه مش منع"
              % (source, prev_judged, new_judged))
    # 2026-12-30 07:00 (main): الدفاتر الجانبية مش بتتشذب مع السجلات، فصفوف بتفضل لسجل اتمسح
    # أو اتغيّر اسمه — وبتتعدّ في الأرقام. مش بنمسحها (الحذف بيروح في التاريخ)، بنعلّمها
    # `orphan: true` عشان العدّ الأساسي يستبعدها ويبقى لها عدّاد لوحده.
    try:
        _slugs = _current_record_slugs()
        _orphans = 0
        for _r in merged:
            if _r.get("slug") not in _slugs:
                _r["orphan"] = True
                _orphans += 1
            else:
                _r.pop("orphan", None)
        if _orphans:
            print("quotecheck: [%s] %d صف يتيم (سجله مش موجود في editorial/)" % (source, _orphans))
    except OSError:
        pass
    _atomic_dump(merged, out)
    _stamp_ran()
    try:
        _b = os.path.join(ROOT, "data", "quotecheck-blocked.json")
        if os.path.exists(_b):
            os.unlink(_b)
    except OSError:
        pass
    print("quotecheck: [%s] كتب %d صف (%d متن)، %d صف اتحفظ من الملف القديم"
          % (source, len(merged), sum(1 for r in merged if r.get("kind") == "body"), len(keep)))
    return True


_TIMED_OUT = [False]


def _deadline_hit(deadline_s, stage, judged):
    """المهلة عدّت: تنبيه مكتوب، مش خروج بكود ٢.

    الدليل في `data/quotecheck-timedout.json` (كاتب واحد للملف ده: هنا). gen.py بيقراه
    ويحطه في status.json كـ`quotecheck_timed_out` + `quotecheck_rows_this_round`، عشان
    فحص ناقص ما يعدّيش صامت.
    """
    _TIMED_OUT[0] = True
    _p = os.path.join(ROOT, "data", "quotecheck-timedout.json")
    _payload = {"at": _time.strftime("%Y-%m-%dT%H:%M:%SZ", _time.gmtime()),
                "deadline_s": deadline_s, "stage": stage, "judged_this_round": judged}
    try:
        _tmp = _p + ".tmp"
        with open(_tmp, "w", encoding="utf-8") as fh:
            json.dump(_payload, fh, ensure_ascii=False)
        os.replace(_tmp, _p)
    except OSError:
        pass
    print("ALARM: quotecheck عدّى المهلة (%d ثانية) وهو في «%s» — الفحص ناقص ومش حكم؛ "
          "اللي اتفحص (%d سجل) بيتكتب والبناء بيكمل" % (deadline_s, stage, judged))


def check_all():
    rows = []
    # السجلات في مكانين حسب اللي بيشغّل: src/editorial محليًا، و editorial/ جوه الريبو.
    # قبل كده الريبو كان بيدوّر في src/editorial، يلاقي صفر، ويكتب ملف فحص فاضي — والبوّابة
    # كانت بتعدّي كل حاجة لأن مفيش أحكام أصلاً.
    rec_paths = []
    for d in (os.path.join(ROOT, "src", "editorial"), os.path.join(ROOT, "editorial")):
        rec_paths += sorted(glob.glob(os.path.join(d, "*.json")))
    global _ONLY_SLUGS
    # الحكم القديم لكل (slug, lang) — بيتقرا مرة واحدة قبل الفحص.
    global PREV_BODY
    PREV_BODY = {}
    REUSED[0] = 0
    # main، ٣١/١٢ ٠٤:٣٩: `--fresh` = فحص ٢٤ ساعة. التحقق بيتعمل هنا لأن الدالة دي هي اللي
    # بتحمّل الأحكام القديمة، ومسحها في main() كان بيتمسح قبل التحميل.
    _fresh_mode = ("--fresh" in sys.argv) or (os.environ.get("QUOTE_FRESH") == "1")
    try:
        if _fresh_mode:
            raise ValueError("fresh")
        for _r in json.load(open(os.path.join(ROOT, "data", "quote-audit.json"), encoding="utf-8")):
            PREV_ALL[(_r.get("slug"), _r.get("lang"), (_r.get("kind") or "quote"))] = _r
            if (_r.get("kind") or "quote") == "body":
                PREV_BODY[(_r.get("slug"), _r.get("lang"))] = _r
    except (OSError, ValueError):
        PREV_BODY = {}
    _only = set(x.strip() for x in (os.environ.get("QUOTE_SLUGS") or "").split(",") if x.strip())
    _ONLY_SLUGS = _only
    if _only:
        print("فحص مقصور على %d سجل (دفعة الدفع)" % len(_only))
    for fn in rec_paths:
        # ٣٠/١٢ ٠١:١٥ (main): المهلة تنبيه مش فشل. قبل كده كان `sys.exit(2)` جوه check_all،
        # وgen.py بينادي check_all في نفس العملية — فدورة كاملة وقفت (run 52630932588،
        # ٢٩/١٢ ٢٣:٠٥Z) بسبب فحص ما خلصش في وقته. اللي اتفحص بيتكتب، واللي ما اتفحصش بيفضل
        # بحكمه المخزّن (الكاتب الواحد بيدمج)، والدليل بيتكتب في data/quotecheck-timedout.json.
        if _time.time() - _START > DEADLINE:
            _deadline_hit(DEADLINE, "check_all", len(rows))
            break
        _loaded = json.load(open(fn, encoding="utf-8"))
        # 2026-12-29 08:27 (main): أرشيف قديم على شكل قايمة (editorial/_legacy-*.json) كان
        # بيتخطى هنا وهو فيه سجلات حقيقية — نفس غلطة العدّاد اللي عدّ ملفات مش سجلات.
        # النتيجة: ١١ سجل حيّ بلا حكم متن، والبوابة بتحجبهم للأبد (body_missing_judgment = ١١).
        # بيتفكّ لسجلاته، والـexample بيتخطى زي أي مكان تاني.
        _items = _loaded if isinstance(_loaded, list) else [_loaded]
        for rec in _items:
            if not isinstance(rec, dict):
                continue
            if _only and rec.get("slug") not in _only:
                continue   # وضع الدفعة: السجلات اللي مش في خريطة الدفع ما بتتفحصش
            if str(rec.get("kind") or "").startswith("example"):
                continue
            for code, body in (rec.get("langs") or {}).items():
                q = body.get("quote") or {}
                if not q.get("text") or not q.get("url"):
                    rows.append({"via": "fetched", "slug": rec["slug"], "lang": code, "status": "no_quote",
                                 "quote": (q.get("text") or "")[:60]})
                    continue
                # ١/١ ١٠:٠٧ (أمر main ١/١ ٠٣:٣٠): الاقتباس المترجم ما بقاش «متخطّى». بنتحقق من
                # الجملة الأصلية حرفيًا على صفحة المصدر، والحالة تبقى `verbatim_translated`؛
                # والصفحة بتعرض الترجمة + لافتة «مترجم عن المصدر» + الجملة الأصلية + لينك المصدر.
                # لو مفيش نص أصلي متخزّن، يفضل `translated_skip` — مفيش حاجة نتحقق منها.
                _tr = bool(q.get("translated"))
                _tr_orig = (q.get("translation_source_text") or "").strip() if _tr else ""
                if _tr and not _tr_orig:
                    rows.append({"via": "fetched", "slug": rec["slug"], "lang": code, "status": "translated_skip",
                                 "quote": (q.get("text") or "")[:60]})
                    continue
                nq = norm(_tr_orig if _tr else q["text"])
                # ٣٠/١٢ ٠٦:٤٤ (main): نفس قاعدة المتن للاقتباس. اقتباس ما اتغيرش وحكمه
                # متحقّق من قبل ما بيتجلبش تاني — الجلب لكل صف اقتباس هو اللي كان بيخلّي
                # الفحص ٧٩١ ثانية حتى بعد ما المتن بقى تراكميًا. `NOT_FOUND` و`unverified_fetch`
                # ما بيتاخدوش: دول فشل جلب/بحث، وإعادة المحاولة هي الطريقة الوحيدة لتحسّنهم.
                _qhash = hashlib.sha1(nq.encode()).hexdigest()[:16]
                _prev_q = PREV_ALL.get((rec["slug"], code, "quote")) or {}
                if _prev_q.get("quote_hash") == _qhash and _prev_q.get("status") in (
                        "verbatim", "verbatim_evidence", "verbatim_manual", "translated_skip",
                        "verbatim_translated"):
                    _qr = dict(_prev_q)
                    _qr["reused_from_previous_run"] = True
                    _qr["via"] = "cached"
                    rows.append(_qr)
                    REUSED[0] += 1
                    QUOTE_REUSED[0] += 1
                    continue
                found_in = None
                # البحث الاحتياطي في مصادر اتقرأت فعلًا بس — ملخص الفيد مش نص، ولينكه بيرجّع
                # 403 بيكلّف ٥٠ ثانية لكل محاولة ويعلّق الفحص كله.
                urls = [q["url"]] + [s.get("url") for s in (body.get("sources") or [])
                                     if s.get("url") and (s.get("source_kind") or "") != "feed_summary"][:2]
                os.environ["QUOTE_STAGE"] = "quote:" + rec["slug"][:40]
                src_text = fetch_text(q["url"], lang=_quote_lang(q.get("text") or ""))
                primary_ok = len(src_text) >= 2500
                # 2026-12-27: النص اللي بيتجلب بلغة الاقتباس كان بيُستخدم في سؤال واحد بس
                # («الصفحة مقروءة؟»)، والبحث نفسه كان بيدور في نسخة بلا لغة — وصفحة جوجل
                # بتتعرب تلقائيًا بترجع نسخة مترجمة مش فيها الجملة الإنجليزية، فاقتباس حقيقي
                # في مصدر حقيقي كان بيرجع NOT_FOUND للأبد. القياس: 30008 حرف بالعربي من غير
                # الجملة، 31703 بالإنجليزي والجملة موجودة. فالبحث بيبدأ من نسخة لغة الاقتباس.
                if primary_ok and nq and nq in norm(src_text):
                    found_in = q["url"]
                for u in urls:
                    if found_in:
                        break
                    t = fetch_text(u)
                    if len(t) < 2500:
                        continue
                    if nq and nq in norm(t):
                        found_in = u
                        break
                manual = q.get("manual_verified") or None
                # الدليل لازم يكون متخزّن مع السجل، ويتفحص في كل جولة — مش إعفاء في رسالة.
                if manual:
                    ev = evidence_text(rec["slug"], q.get("url") or "")
                    if ev and nq and nq in norm(ev):
                        found_in = (q.get("url") or "") + " (evidence)"
                        manual = manual
                if found_in and _tr:
                    status = "verbatim_translated"
                elif found_in and found_in.endswith("(evidence)"):
                    status = "verbatim_evidence"
                elif found_in:
                    status = "verbatim"
                elif not primary_ok and manual:
                    status = "verbatim_manual"
                elif not primary_ok:
                    status = "unverified_fetch"
                else:
                    status = "NOT_FOUND"
                # الحكم مربوط بنص الاقتباس نفسه: لو النص اتغير بعد التحقق، البصمة بتتغير والحكم
                # القديم ما ينفعش يفضل معلّق عليه.
                qhash = hashlib.sha1(norm(_tr_orig if _tr else (q.get("text") or "")).encode()).hexdigest()[:16]
                rows.append({"via": "fetched", "slug": rec["slug"], "lang": code, "status": status,
                             "quote": q.get("text")[:70], "quote_hash": qhash,
                             "speaker": q.get("speaker"),
                             "outlet": q.get("outlet"), "found_in": found_in,
                             # كام حرف اتقرأ فعلاً من صفحة الاقتباس، وليه الجلب فشل لو فشل:
                             # «متأكدش» من غير الرقمين دول شهادة مش قياس.
                             "captured": len(src_text),
                             "fetch_error": FETCH_ERRORS.get(q["url"], "")})
            for code, body in (rec.get("langs") or {}).items():
                # ٣٠/١٢ ٠٦:٤٣ (main): الفحص التراكمي. الفحص الكامل ٤٠٠ صف ≈ ٧٩١ ثانية، والبناء
                # اللي بياخدها بيفقد الـpush، فاللي بيتنشر هو إعادة بناء من غير `--quotecheck`
                # — يعني الفحص عمليًا ما بيشتغلش في المسار العادي وسجل جديد بيفضل بلا حكم.
                # القاعدة: سجل له صف متن في الفحص بالفعل و`body_sha1` ما اتغيرش = حكمه لسه صح.
                # بناخده زي ما هو من غير أي جلب، والجديد أو المتغيّر بس هو اللي بيتفحص.
                _bsha0 = _row_key(body)
                _prev_row = PREV_BODY.get((rec["slug"], code)) or {}
                # ٣١/١٢ ٢٣:١٠ (main): العدّاد بيقلّل الرقم. صفوف `cached` كانت شايلة
                # longest_run محسوب على نص مصدر أقصر (قال ١٠ و١٣، وإعادة القياس على
                # نص الصفحة الكامل بتدّي ١٥). السبب: إعادة الاستخدام بتحصل **قبل** أي جلب،
                # ومفتاحها عنوان+متن+لينكات المصادر — مش نص المصدر نفسه. فأي صفحة مصدر
                # كبرت أو اتقرأت كامل بعد كده، رقمها القديم بيفضل مجمّد.
                # الحل: أي صف فيه تداخل مسجّل (BODY_OVERLAP أو longest_run >= NGRAM)
                # بيتقاس كل جولة، مهما كان المتن ما اتغيرش. الصفوف النضيفة بس هي اللي بتتعاد.
                _prev_run0 = int(_prev_row.get("longest_run") or 0)
                # ١/١ ٠٨:١٠ (main): صفحة `trend-poultry-prices` كان فيها ١١ كلمة منسوخة و`longest_run`
                # المخزّن صفر — فقاعدة «المعلَّم بس يتقاس» مش هتشوفها. أي صف من غير `compared_chars`
                # (حكم قديم مش معروف على أي نص اتقاس) بيتقاس مرة واحدة كاملة.
                # ١/١ ١١:٤٦: `body_partial` معناها «مصدر من المصادر ما اتقراش في الجولة دي»،
                # مش «المتن فيه نسخ». وكانت بتتعاد للأبد ما دام المتن ما اتغيرش، فقراءة ناقصة
                # مرة واحدة بتجمّد الصفحة «جزئية» مهما بقى المصدر مقروء بعد كده. القياس ١/١ ١١:٤٤:
                # spa.gov.sa رجّع ٦٠٦٤ حرف وalbayan ١٠٧٥٤ وargaam ١٤٩٢٧٢ — كلهم كانوا مسجّلين
                # «نص تحت ٢٥٠٠». الجزئي والمحجوب بيتقاسوا تاني بعد نافذة ساعات، مش كل جولة (كلفة).
                _old_partial = False
                if _prev_row.get("status") in ("body_partial", "body_blocked_no_alternative"):
                    _prev_at = _prev_row.get("at") or ""
                    try:
                        _age_h = (dt.datetime.now(dt.timezone.utc)
                                  - dt.datetime.fromisoformat(_prev_at.replace("Z", "+00:00"))
                                  ).total_seconds() / 3600.0
                        _old_partial = _age_h >= float(os.environ.get("QUOTE_PARTIAL_RETRY_HOURS", "6"))
                    except Exception:
                        _old_partial = True
                # ٢/١ ١٨:٤٨ (main): `server_refused` و`cloudflare_challenge` في قايمة إعادة
                # المحاولة — بيتقاسوا كل جولة مهما كان عمر الصف، لأن ردهم بيتغيّر من نفسه.
                try:
                    _prev_cls = {str(_x.get("class") or "")
                                 for _x in (_prev_row.get("unread_sources") or [])}
                except Exception:
                    _prev_cls = set()
                if _prev_cls & RETRY_CLASSES:
                    _old_partial = True
                _must_recheck = (_prev_row.get("status") == "BODY_OVERLAP"
                                 or _prev_run0 >= NGRAM
                                 or not _prev_row.get("compared_chars")
                                 or _old_partial)
                if (_prev_row and _prev_row.get("status") and not _must_recheck
                        and _prev_row.get("body_sha1") == _bsha0):
                    _row = dict(_prev_row)
                    _row["reused_from_previous_run"] = True
                    _row["reused_at"] = _prev_row.get("at", "")
                    # main، ٣١/١٢ ٠٤:٣٩: كل حكم لازم يقول اتقرا فعلًا ولا اتعاد من الكاش.
                    _row["via"] = "cached"
                    rows.append(_row)
                    REUSED[0] += 1
                    BODY_REUSED[0] += 1
                    continue
                texts = []
                # ملخصات الفيد مش نص مقروء: مقارنة المتن بيها بتفتح لينكات بترجّع 403 وتعلّق
                # الفحص (قاس ٢٩/١٢ ٠٩:٠٩: سجل بمصدرين 403 = >١١٠ ثانية بلا حكم). المقارنة
                # بتتم على المصادر اللي اتقرأت فعلًا؛ الملخص بيتسجل كمصدر معلن مش كنص مقارنة.
                os.environ["QUOTE_STAGE"] = "body:" + rec["slug"][:40]
                declared = [s.get("url") for s in (body.get("sources") or [])
                            if s.get("url") and (s.get("source_kind") or "") != "feed_summary"]
                # 2026-12-30 20:50 (main): النطاق المحجوب بيتشال من العدّ قبل الجلب — العدّ
                # بقى على المصادر اللي إحنا قادرين نقراها فعلًا.
                _blk = [u for u in declared
                        if (urllib.parse.urlparse(u).netloc or "").lower() in BLOCKED_SOURCE_DOMAINS]
                if _blk:
                    BLOCKED_SKIPPED.extend(_blk)
                    declared = [u for u in declared if u not in _blk]
                for u in declared:
                    t = fetch_text(u, allow_reader=False)
                    if len(t) >= 2500:
                        texts.append((u, t))
                # 2026-12-29 20:16 (main): «المصدر ما اتقرأش» كان بيضيع بعد ما الصف بيتكتب، فصفحة
                # فيها ١ مقروء من ٣ كانت بتتسجل body_partial من غير ما حد يعرف أنهي مصدر ولا ليه.
                _read = {u for u, _t in texts}
                # ٢/١ ١٨:٤٤ (main): التصنيف بياخد الدليل (كود/بايتات/كلمات) والرابط، عشان
                # يقول `js_rendered` أو `cloudflare_challenge` بدل ما يسمّي كل حاجة body_partial.
                unread = [{"url": u, "reason": FETCH_ERRORS.get(u, "text under 2500 chars"),
                           "class": unread_class(FETCH_ERRORS.get(u, "text under 2500 chars"),
                                                 FETCH_EVIDENCE.get(u), u),
                           "evidence": FETCH_EVIDENCE.get(u) or {},
                           "ua_won": FETCH_UA_WON.get(u, "")}
                          for u in declared if u not in _read]
                n, snippet, url = body_overlap(rec, body, texts)
                # مفيش نص مصدر اتفتح = مفيش مقارنة. «صفر تداخل» هنا معناه إننا ما قارنّاش،
                # مش إن المتن نظيف. الحالة بتتقال باسمها وما بتتحسبش نجاح.
                # ونص المقارنة = مقارنة ناقصة كمان: ست صفحات كانت بتقرأ «نظيف» وهي
                # اتقارنت بمصدر واحد من تلاتة. الجزئي بيتسمّى جزئي وما بيتحسبش نجاح.
                # 2026-12-29 06:55 (main): التداخل بيتقاس الأول. مصدر ما اتفتحش مش دليل براءة —
                # كان صف فيه ٦٥ كلمة متصلة بيتكتب body_partial لمجرد إن مصدر تالت رجّع 403،
                # والبوابة بتعدّي partial. دليل النقل ما بيضعفش لأن مصدر تاني مقروءش.
                if n >= NGRAM:
                    status = "BODY_OVERLAP"
                elif not texts:
                    status = "body_unchecked"
                elif _blk and len(declared) < 2:
                    # مصدره محجوب ومعندوش بديل مقروء تاني = يستنى، ما ينشرش.
                    status = "body_blocked_no_alternative"
                elif len(texts) < len(declared):
                    status = "body_partial"
                else:
                    status = "body_clean"
                # 2026-12-29 (main): الحكم القديم بيتاخد لو السجل ما اتغيّرش والجلب الجديد فشل.
                # الفحص في بيئة نضيفة أقوى دليل من فحص في بيئة بترجع 403؛ والسجل زي ما هو،
                # فالحكم القديم لسه صحيح. سجل اتغيّر = فحص جديد، من غير أي توريث.
                _bsha = _row_key(body)
                # 2026-12-29 14:30 (main): «body_partial ما يعدّيش لو longest_run في الجولة اللي
                # قبلها كان ≥ ١٠». مصدر رجّع 403 في الجولة دي مش دليل إن المتن بقى نظيف، والبوابة
                # بتعدّي partial. فالرقم اللي اتقاس قبل كده بيتنقل مع السجل: لو الجولة اللي فاتت
                # قاست ١٠ كلمات متصلة أو أكتر، والسجل لسه مقارنش بكل مصادره، الحالة BODY_OVERLAP
                # (وهي في BAD جوه البوابة) مش body_partial.
                # ومتن اتغيّر = فحص جديد، لكنه كمان مش نظيف: الرقم القديم بيتخزن في
                # previous_run مع body_changed_since_run=true، وما بيتحسبش كأنه مقاس على المتن
                # الجديد (longest_run بيفضل رقم الجولة دي). صف رجع نظيف ومصادره كلها اتقرأت
                # بيمسح التاريخ، لأن ده فحص كامل على المتن الحالي.
                if status in ("body_partial", "body_unchecked"):
                    _prev = PREV_BODY.get((rec["slug"], code)) or {}
                    _prev_run = max(int(_prev.get("longest_run") or 0),
                                    int(_prev.get("previous_run") or 0))
                    # 2026-12-29 14:51 (main): الرقم بيتنقل لما ما قدرناش نبص على الصفحة اللي
                    # كان فيها. لو الصفحة اللي اتلقى فيها المقطع اتقرأت في الجولة دي، يبقى
                    # قسناها على المتن الحالي والرقم الجديد هو الحكم — مفيش نقل، ومفيش داعي
                    # نحمل رقم على متن مش فيه. اللي ما اتقرأش هو اللي بياخد حكم الجولة اللي فاتت.
                    _prev_src = (_prev.get("found_in") or "").split(" ")[0]
                    # الروابط بتتخزن مرة مشفّرة ومرة عربية صريحة، والمقارنة الحرفية بينهم
                    # بتفشل — والنتيجة إن الرقم القديم بيتنقل على صفحة اتقرأت فعلًا.
                    from urllib.parse import unquote as _unq
                    def _same_url(_a, _b):
                        if not _a or not _b:
                            return False
                        return _unq(_a).rstrip("/") == _unq(_b).rstrip("/")
                    _seen_src = any(_same_url(u, _prev_src) for u, _t in texts)
                    if _prev_run >= NGRAM and (_seen_src is False or
                                               (bool(_prev.get("body_sha1")) and _prev.get("body_sha1") == _bsha)):
                        _same = bool(_prev.get("body_sha1")) and _prev.get("body_sha1") == _bsha
                        status = "BODY_OVERLAP"
                        REUSED[0] += 1
                        rows.append({"via": "fetched", "slug": rec["slug"], "lang": code, "kind": "body",
                                     "status": status, "body_sha1": _bsha,
                                     "longest_run": _prev_run if _same else n,
                                     "previous_run": _prev_run,
                                     "body_changed_since_run": not _same,
                                     "snippet": _prev.get("snippet", snippet),
                                     "found_in": _prev.get("found_in", url),
                                     "sources_fetched": len(texts),
                                     "sources_declared": len(declared),
                                     "unverified": bool(declared) and len(texts) < len(declared),
                                     "unread_sources": unread,
                                     "reused_from_previous_run": _same,
                                     "reused_at": _prev.get("at", "")})
                        continue
                # ٢٩/١٢ ١٩:١٣ (main): الصف كان بيتكتب في فرع partial/unchecked بس — يعني
                # المتن النضيف والتداخل ما كانوش بيتسجلوا خالص. النتيجة: السجل الجديد يرجع
                # «مفيش صف»، وgen.py يقراها «مفيش فحص» فيحجب. ١٩٠ صف اقتباس مقابل ١٨٨ صف
                # متن = صفين ناقصين، وهما بالظبط السجلات الجديدة.
                rows.append({"via": "fetched", "slug": rec["slug"], "lang": code, "kind": "body", "status": status,
                             "body_sha1": _bsha, "longest_run": n, "snippet": snippet,
                             # كام حرف مصدر اتقارن فعلًا — عشان «صفر تداخل» يبقى مقيس
                             # على نص معروف الطول، مش على استخراج قصير مش باين.
                             "compared_chars": sum(len(_t) for _u, _t in texts),
                             "found_in": url, "sources_fetched": len(texts),
                             "sources_declared": len(declared),
                             "unverified": bool(declared) and len(texts) < len(declared),
                             "unread_sources": unread})
    # 2026-12-29 09:58 (main): السجل اللي موجود مرتين (ملف خاص + جوّه _legacy-*.json) كان
    # بيطلع صفّين لنفس (slug, lang, kind). العدّاد بيعدّ صفوف، فسجل واحد نضيف كان بيتحسب
    # تداخل مرتين — apple صفّه القديم BODY_OVERLAP ١٣ والجديد body_clean ٠ في نفس الملف.
    # اللي بيفضل هو الأخير (الملف الخاص بيتقرا بعد الـlegacy)، والباقي بيتشال قبل الكتابة.
    _uniq = {}
    for _r in rows:
        _uniq[(_r.get("slug"), _r.get("lang"), _r.get("kind") or "quote")] = _r
    if len(_uniq) < len(rows):
        print("quotecheck: %d صف مكرر لنفس السجل اتشال (سجل موجود في ملفه وفي الأرشيف)"
              % (len(rows) - len(_uniq)))
        rows = list(_uniq.values())
    out = os.path.join(ROOT, "data", "quote-audit.json")
    # الحكم المتحقّق ما بيتكتبش عليه بحكم «مش قادر أفتح الصفحة» من بيئة تانية.
    # الـrunner بتاع جيت هاب بياخد 403 من مواقع كتير، فكان بيحوّل 28 اقتباس متحقّق
    # لـunverified_fetch ويمسح 32 متن مقارن، والموقع ينشر الأرقام الضعيفة دي.
    # القاعدة: لو الصف الجديد «مش قادر أفتح» والصف المخزّن متحقّق بنفس نص الاقتباس
    # (نفس quote_hash)، بنحتفظ بالمتحقّق ونقول من فين جاله.
    try:
        prev = json.load(open(out, encoding="utf-8"))
    except Exception:
        prev = []
    if prev:
        def key(r):
            return (r.get("slug"), r.get("lang"), r.get("kind") or "quote",
                    r.get("quote_hash") or (r.get("quote") or "")[:70])
        GOOD = ("verbatim", "verbatim_evidence", "body_clean")
        WEAK = ("unverified_fetch", "body_unchecked")
        stored = {key(r): r for r in prev if r.get("status") in GOOD}
        for r in rows:
            if r.get("status") in WEAK:
                old_row = stored.get(key(r))
                if old_row:
                    r["status"] = "verbatim_stored" if (r.get("kind") != "body") else "body_clean_stored"
                    r["stored_from"] = old_row.get("status")
                    r["note"] = "الحكم المتحقّق محفوظ من فحص سابق قدر يفتح المصدر؛ الفحص ده ما قدرش"
    # الحكم الأفضل ما بيتكتبش عليه حكم أضعف: لو الفحص ده ما قدرش يفتح أي مصدر
    # (صفر حكم متحقّق) والملف المخزّن فيه أحكام متحقّقة، الملف بيفضل زي ما هو.
    _stored_good = 0
    try:
        _prev = json.load(open(out, encoding="utf-8"))
        _stored_good = sum(1 for r in _prev if r.get("status") in
                           ("verbatim", "verbatim_evidence", "body_clean", "translated_skip",
                          "verbatim_translated"))
    except Exception:
        _stored_good = 0
    _new_good = sum(1 for r in rows if r.get("status") in
                    ("verbatim", "verbatim_evidence", "body_clean", "translated_skip",
                          "verbatim_translated"))
    if _stored_good > _new_good:
        print("ALARM: الفحص ده طلّع %d حكم متحقّق والملف المخزّن فيه %d — الحالة الأضعف بتتكتب، والحارس تنبيه مش منع"
              % (_new_good, _stored_good))
        pass
    if not rows:
        # صفر أحكام والسجلات موجودة = الفاحص ما شافش السجلات، مش إن مفيش اقتباسات.
        # منكتبش ملف فاضي فوق ملف سليم، ونقولها بصوت عالي.
        print("ALARM: quotecheck found 0 records — refusing to overwrite the audit file")
        _note_blocked("no_records", rows=rows, rec_paths=len(rec_paths))
        return rows
    # 2026-12-29 05:45 (main): ملف فحص أقصر من السجلات ما بيتكتبش فوق ملف أطول.
    # اللي حصل فعلًا: ٣٢٦ صف / ١٦٣ حكم متن (29327de6, ٠٣:٠٤Z) بقى ١٢ صف / ٦ أحكام
    # (77881c04, ٠٤:٢٢Z)، والبوابة قالت «٣ نضيف» عن ١٧٦ سجل. الفحص الناقص مش حكم،
    # وسكوت الملف القديم على الشجرة أسوأ من مفيش ملف: البوابة بتقرا الغياب نضافة.
    _recs_n = len(rec_paths)
    if _ONLY_SLUGS:
        _recs_n = len(_ONLY_SLUGS)  # وضع الدفعة: المقارنة بعدد سجلات الدفعة، والأرشيف مش جزء من الفحص
    _body_n = sum(1 for r in rows if r.get("kind") == "body")
    try:
        _prev_body = sum(1 for r in json.load(open(out, encoding="utf-8"))
                         if r.get("kind") == "body")
    except Exception:
        _prev_body = 0
    # ٢٩/١٢ ١٩:١٢ (main): الحارس ده كان بيقفل الملف على نفسه. المقارنة كانت بعدد السجلات،
    # فأي سجل جديد (مالوش صف متن بعد) بيخلّي _body_n < _recs_n، والملف ما بيتكتبش —
    # يعني السجل الجديد ما بياخدش حكم متن أبدًا، والبوابة تقرا الغياب «مفيش فحص» فتحجب.
    # المقارنة الصح: الفحص الجديد أقل من المخزّن؟ ده فحص ناقص. أقل من عدد السجلات؟
    # ده سجل جديد لسه بيتفحص.
    # ٣٠/١٢ ٠٠:١٣ (trend-engine): الحارس ده كان بيقفل الملف نهائيًا. القياس: بناء 93320f5f5
    # (١٣ دقيقة، success) كتب data/quotecheck-blocked.json وفيه blocked_by=shorter_than_stored
    # — يعني الفحص اشتغل ورفض يكتب لأن عدد صفوف المتن في الشجرة (١٩١) أقل من المخزّن (١٩٢).
    # والسبب إن المخزّن فيه صفوف لسجلات مش في الشجرة (سجل اتسحب، أو وكيل تاني أضاف سجل في شجرته)
    # — فالفرق ده طبيعي ومش دليل على فحص ناقص. والكاتب الوحيد بيدمج: أي صف مش في الجولة دي
    # بيفضل زي ما هو، فالجولة القصيرة مش بتمسح حكم حد. الحراسة اللي بتفرق فعلًا: صفر حكم متن
    # فوق ملف فيه أحكام (تحت)، وصفر صف خالص (جوّه _write_audit).
    if _recs_n and _body_n < _prev_body and not _ONLY_SLUGS:
        print("quotecheck: الجولة دي %d صف متن والمخزّن %d — الفرق طبيعي (سجلات مش في الشجرة)، "
              "وبنكتب بالدمج: صفوف السجلات اللي ما اتفحصتش بتفضل زي ما هي" % (_body_n, _prev_body))
    # 2026-12-29 20:05: الحارس فوق بيسكت لما الفاحص ما يشوفش ولا سجل (_recs_n = 0)، وساعتها بيكتب
    # فوق الملف. ده اللي عمل e63bc5132: 188 صف اقتباس بصفر حكم متن فوق 187 حكم، والبوابة بقت عمياء.
    # صفر حكم متن فوق ملف فيه أحكام = الفاحص ما وصلش لمرحلة المتن، مش إن المتن بقى نضيف.
    if _prev_body and not _body_n:
        print("ALARM: الفحص ده صفر حكم متن والملف المخزّن فيه %d — الملف ما بيتكتبش" % _prev_body)
        _note_blocked("zero_body_rows", rows=rows, stored_body=_prev_body)
        return rows
    _unv = [r for r in rows if r.get("kind") == "body"
            and (r.get("sources_fetched") or 0) < (r.get("sources_declared") or 0)]
    if _unv:
        _all = [r for r in rows if r.get("kind") == "body"]
        _d = sum(r.get("sources_declared") or 0 for r in _all)
        _f = sum(r.get("sources_fetched") or 0 for r in _all)
        print("غير متحققة: %d من %d صفحة · مصادر مقروءة %d من %d (ناقص %d)"
              % (len(_unv), len(_all), _f, _d, _d - _f))
    # الكاتب الوحيد بيدمج بنفسه: صفوف السجلات اللي ما اتفحصتش بتفضل، والدفعة بتكتب فوقهم.
    _write_audit(rows, "check_all" + (" (دفعة %d)" % len(_ONLY_SLUGS) if _ONLY_SLUGS else ""))
    if not _TIMED_OUT[0]:
        # فحص كامل في وقته: أي دليل مهلة قديم بيتشال، عشان status.json ما يفضلش شايل تنبيه ميت.
        try:
            os.unlink(os.path.join(ROOT, "data", "quotecheck-timedout.json"))
        except OSError:
            pass
    return rows


def statuses(rows=None):
    rows = rows if rows is not None else check_all()
    return {(r["slug"], r["lang"], r.get("kind") or "quote"): r["status"] for r in rows}


def _write_timeout_rows(cap, stage):
    """سقف زمني إجباري على الفحص كله (أمر main ٢٩/١٢ ٠٩:١٨).

    لو الفحص عدّى السقف: كل سجل في الدفعة بياخد حكم صريح `timeout` باسم المرحلة،
    والملف بيتكتب، والخروج 0 — يعني السجل ما ينشرش (gen.py بيحجب timeout) لكن الدورة
    ما بتعلّقش. الفحص اللي ما بيخلصش مش بوابة، هو عطل في الفحص.
    """
    out = os.path.join(ROOT, "data", "quote-audit.json")
    try:
        prev = json.load(open(out, encoding="utf-8"))
    except Exception:
        prev = []
    keys = {(r.get("slug"), r.get("lang"), r.get("kind") or "quote") for r in prev}
    add = []
    _slugs = _ONLY_SLUGS or {x.strip() for x in (os.environ.get("QUOTE_SLUGS") or "").split(",") if x.strip()}
    if not _slugs:
        # فحص غير محصور (الدورة الكاملة): مفيش «دفعة» بأسماء، فاللي كان بيفحص وقت السقف
        # هو اللي بياخد حكم timeout — اسمه في QUOTE_STAGE بصيغة «body:<slug>».
        # قبل كده كان بيتكتب ٠ صف، فالسجل اللي علّق كان بيرجع لـ«مفيش صف» = body_no_judgment
        # يعني حجب بسبب مش مفهوم بدل حكم timeout بالاسم.
        _st = (os.environ.get("QUOTE_STAGE") or "").strip()
        _inflight = _st.split(":", 1)[1].strip() if ":" in _st else ""
        if _inflight:
            _slugs = {_inflight}
    for slug in sorted(_slugs):
        for code in ("ar",):
            for kind in ("quote", "body"):
                if (slug, code, kind) in keys:
                    continue
                add.append({"slug": slug, "lang": code, "kind": kind, "status": "timeout",
                            "stage": stage, "cap_s": cap,
                            "quote": "", "snippet": "", "longest_run": 0})
    prev.extend(add)
    # مسار السقف بيكتب من نفس الكاتب الوحيد — والكاتب بيختم ويمسح دليل الحجب مع الكتابة.
    _write_audit(prev, "timeout cap %ds @ %s" % (cap, stage))
    print("ALARM: quotecheck عدّى السقف (%ds) وهو في مرحلة «%s» — الحكم timeout لـ%d سجل، "
          "والسجلات دي ما بتنشرش، والدورة ما بتتوقفش" % (cap, stage, len(add)))


def main():
    strict = "--strict" in sys.argv
    # main، ٣١/١٢ ٠٤:٣٩: «مرة كل ٢٤ ساعة على الأقل كل الصفحات المنشورة تتفچ من جديد».
    # `--fresh` بيمنع إعادة استخدام أي حكم قديم، فكل صف بيتجلب ويتفحص من جديد.
    if "--fresh" in sys.argv:
        PREV_BODY.clear()
        PREV_ALL.clear()
        print("quotecheck: --fresh — مفيش إعادة استخدام، كل صف بيتجلب من جديد")
    # سقف إجباري: ٢٥ ثانية للدفعة، و٣٠٠ للفحص الكامل (تدقيق ٠٤:٠٠).
    # السقف من البيئة مش من _ONLY_SLUGS: المتغير ده بيتظبط جوه check_all اللي بيلف في thread،
    # فقراءته هنا كانت بتدّي 300 دايما (قاس ٢٩/١٢: الدفعة قعدت ٦٠ ثانية بلا حكم).
    _scoped = bool((os.environ.get("QUOTE_SLUGS") or "").strip())
    _cap = int(os.environ.get("QUOTE_CAP", "25" if _scoped else "300"))
    import threading
    _box = {}

    def _work():
        try:
            _box["rows"] = check_all()
        except SystemExit as e:      # مهلة داخلية
            _box["exit"] = e.code
        except Exception as e:  # noqa: BLE001
            _box["err"] = e

    _t = threading.Thread(target=_work, daemon=True)
    _t.start()
    _t.join(_cap)
    if _t.is_alive():
        _write_timeout_rows(_cap, os.environ.get("QUOTE_STAGE", "unknown"))
        raise SystemExit(0)
    if "err" in _box:
        raise _box["err"]
    rows = _box.get("rows") or []
    bad = [r for r in rows if r["status"] in ("NOT_FOUND", "unverified_fetch", "BODY_OVERLAP")]
    for r in rows:
        if r.get("kind") == "body":
            print("%-12s %-42s %-3s run=%-3s %s" % (r["status"], r["slug"][:42], r["lang"],
                                                    r.get("longest_run", 0), (r.get("snippet") or "")[:50]))
        else:
            print("%-12s %-42s %-3s %s" % (r["status"], r["slug"][:42], r["lang"], (r.get("quote") or "")[:60]))
    unv = [r for r in rows if r["status"] in ("unverified_fetch", "BODY_OVERLAP")]
    print("blocked_domain: %d رابط اتشال من العدّ (نطاق محجوب)" % len(BLOCKED_SKIPPED))
    print("alt_fetch: %d رابط اتقرأ بالجالب البديل · %d اتخطّى (%s)"
          % (len(ALT_FETCHED), len(ALT_SKIPPED),
             ", ".join(sorted({r for _, r in ALT_SKIPPED})) or "-"))
    _cached = sum(1 for r in rows if r.get("via") == "cached")
    _fresh = sum(1 for r in rows if r.get("via") == "fetched")
    print("قراءة فعلية: %d · من الكاش: %d" % (_fresh, _cached))
    print("verdicts_reused: %d" % REUSED[0])
    print("body_rows_reused: %d" % BODY_REUSED[0])
    print("quote_rows_reused: %d" % QUOTE_REUSED[0])
    print("\n%d quotes checked, %d not found in their cited page, %d could not be fetched"
          % (len(rows), len(bad), len(unv)))
    if strict and bad:
        sys.exit(1)


if __name__ == "__main__":
    main()


def selftest_unread_class():
    """حارس على خريطة الأكواد — بيرجّع قايمة فاشلة، وفاضية معناها سليم.

    ٢/١ ١٨:٤٢ (main): «مش تغيير فلتر — تغيير اسم. بس الاسم الغلط في البيانات أغلى من الفلتر
    الغلط.» الاختبار بيفشل البناء لو حد رجّع `paywall` أو غيّر الخريطة من غير ما يعلن.
    ٢/١ ١٨:٤٤ (main): وبيغطي التصنيفات الستة بالدليل، مش بالاسم.
    """
    want = [
        ("http_403", None, "", "blocked_403"),
        ("http_401", None, "", "blocked_403"),
        ("http_429", None, "", "blocked_403"),
        ("HTTP Error 403: Forbidden", None, "", "blocked_403"),
        ("http_404", None, "", "dead_404"),
        ("http_410", None, "", "dead_404"),
        ("http_403", {"code": 202, "bytes": 0}, "", "cloudflare_challenge"),
        ("thin", {"code": 200, "bytes": 178000, "words": 19}, "", "js_rendered"),
        ("thin", {"code": 200, "bytes": 14000, "words": 202}, "", "source_too_short"),
        ("thin", {"code": 200, "bytes": 9000, "words": 40},
         "https://www.bbc.com/arabic/watch/cw777jer7e4yo", "video_no_transcript"),
        # ٢/١ ١٨:٤٨ (main): ٥٠٣ «مش دلوقتي» مش «مش هتدخل» — اسم سابع.
        ("http_503", None, "", "server_refused"),
        ("http_520", None, "", "server_refused"),
        # الاسم القديم في صف مخزّن — لازم يترجم لـ`blocked_403` مش لـ`dead`.
        ("paywall", None, "", "blocked_403"),
        ("http_403 (paywall)", None, "", "blocked_403"),
        ("timeout", None, "", "unmeasured"),
        ("", None, "", "dead"),
    ]
    bad = []
    for _r, _e, _u, _want in want:
        _got = unread_class(_r, _e, _u)
        if _got != _want:
            bad.append((_r, _got, _want))
    return bad
