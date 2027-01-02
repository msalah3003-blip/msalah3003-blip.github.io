#!/usr/bin/env python3
"""Publish the engine's payload into data/trends/, or say why it will not.

One implementation, called by the workflow's publish step and again by the commit step after a rejected
push. Until 2026-12-13 the publish logic lived inline in the workflow, so the rebuild after a rejection
could not call it: it reset onto the hub head, which reverted data/trends/latest.json to the previous
payload, and then built the four artifacts from that copy. Run 49039708801 did exactly that at 23:45Z:
"published 2026-12-12T23:30:22Z with 45 items", rejected push, rebuild "payload generated_at=
2026-12-12T22:42:21Z", a green run, and a feed that did not move. The builder's own header already asked
for this shape: one implementation, so the rebuild runs the same code as the first attempt.

Exit codes, because the caller has to tell three outcomes apart:
  0   published
  78  nothing published, the hub already carries this payload or newer (fresh: warning + step summary)
  1   refused: the payload is stale past PAYLOAD_MAX_HOURS, has no items, or an engine state file is missing
"""
import json, os, shutil, sys, datetime, time

# 2027-01-01 (main): the page's own dateline decides when a story was published, because a source that
# republishes an old article under a new date makes the whole feed lie. The rule lives in redate.py; the
# publisher keeps working when the module is missing.
try:
    import redate as _redate
except Exception:                       # noqa: BLE001
    _redate = None

# 2027-01-01 (main): HERE was used at line 2472 and never defined, so the site registry was never read
# and page_url was never assembled - the error was printed as a note and swallowed. Defined once here.
HERE = os.path.dirname(os.path.abspath(__file__))
IMAGE_SEEN = {}                         # image url -> how many articles of this run carried it
REDATED = []                            # evidence lines for data/trends/redated.json

# 2026-12-30 17:40 (main): على لوكيل ASCII أي print فيه عربي بيرمي
# «'ascii' codec can't encode characters» وبيوقّف البوابة. العربية مش استثناء في اللوج،
# هي المحتوى نفسه. الحاجز ده بيخلّي المخرجات UTF-8 دايمًا، واللي مش قابل للترميز بيتكتب بدل ما يوقّف.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

src = ".engine/data/latest.json"
pub = "data/trends"
# The same limit trends-build.sh enforces on the payload (PAYLOAD_MAX_HOURS, default 6). Two numbers for
# one idea is how a stale payload passes one gate and fails another, so this reads the same variable.
MAX_HOURS = float(os.environ.get("PAYLOAD_MAX_HOURS") or 6)
os.makedirs(os.path.join(pub, "history"), exist_ok=True)
os.makedirs(os.path.join(pub, "state"), exist_ok=True)
payload = json.load(open(src))
new = payload["generated_at"]

def age_hours(ts):
    t = datetime.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=datetime.timezone.utc)
    return (datetime.datetime.now(datetime.timezone.utc) - t).total_seconds() / 3600.0

STATUS = os.path.join(pub, "status.json")
# The cadence has been measured at about ninety minutes (a push inside the thirty-minute window is held
# back, so the refresh lands on the next one). 120 minutes lets a single missed cycle pass and alarms on
# the second, which is the difference between "a quiet hour" and "the clock stopped".
MAX_EXPECTED_MINUTES = float(os.environ.get("MAX_EXPECTED_AGE_MINUTES") or 120)

def write_status(feed_stamp, published_now):
    """Write the one served file an outside check reads, and put the deadline in it.

    An age written at publish time is always zero, so what a reader needs is not the age but the moment
    after which the feed is late. The reader compares its own clock against next_expected_by and never
    subtracts two timestamps of unknown meaning.
    """
    t = datetime.datetime.fromisoformat(str(feed_stamp).replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=datetime.timezone.utc)
    prev = {}
    try:
        prev = json.load(open(STATUS))
    except Exception:
        prev = {}
    doc = {
        "schema": "trends.status/1",
        "feed_generated_at": feed_stamp,
        "published_at": (datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                         if published_now else prev.get("published_at")),
        "published_by_run": os.environ.get("GITHUB_RUN_ID") or prev.get("published_by_run"),
        "max_expected_age_minutes": MAX_EXPECTED_MINUTES,
        "next_expected_by": (t + datetime.timedelta(minutes=MAX_EXPECTED_MINUTES)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "note": ("feed_generated_at is when the engine produced the payload now being served. "
                 "next_expected_by is the deadline to check against: past it the feed has missed more "
                 "than one publishing cycle. The age is deliberately not stored, because an age written "
                 "at publish time is always zero and reads as healthy forever."),
    }
    with open(STATUS + ".tmp", "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    os.replace(STATUS + ".tmp", STATUS)
    print("status: feed_generated_at=%s next_expected_by=%s" % (feed_stamp, doc["next_expected_by"]))

old = None
if os.path.exists(os.path.join(pub, "latest.json")):
    try:
        old = json.load(open(os.path.join(pub, "latest.json"))).get("generated_at")
    except Exception:
        old = None
if old and old >= new:
    # Unchanged payload: no commit, no artifact. Whether that is a quiet hour or a dead engine is decided
    # by the payload's age, not by the equality alone: a fresh stamp on a payload the engine never
    # refreshed is exactly what a deadline fallback looks like, and it used to read as a green publish.
    age = age_hours(new)
    line = ("payload has not moved: hub already has %s and the engine emitted %s (payload age %.2f h)"
            % (old, new, age))
    if age > MAX_HOURS:
        print("::error::%s. That is past the %.0f-hour staleness limit the build enforces, so this is a "
              "possible dead engine, not a quiet hour: nothing new was produced and the feed is frozen."
              % (line, MAX_HOURS))
        sys.exit(1)
    print("::warning::%s. Nothing published; still inside the %.0f-hour limit." % (line, MAX_HOURS))
    write_status(old, False)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write("### No new payload, nothing published\n\n%s\n\nGreen on purpose: the payload is "
                    "%.2f h old, inside the %.0f-hour limit. The same skip with a payload older than "
                    "%.0f h is red here.\n" % (line, age, MAX_HOURS, MAX_HOURS))
    raise SystemExit(78)
# --- topic identity, source publication date, and a ledger that outlives the 46 -------------------
# Added 2026-12-24 for the site line. The feed carried history.first_seen, which is when THIS engine
# first saw a story, and nothing that said when the world published it: a source page can be an hour
# old while the story is a week old, and a reader that treats the first as the second calls a
# four-day-old story new. Both facts are written now, plus a stable id so one topic can be followed
# across runs and matched to the radar.
import hashlib, re, difflib, urllib.request, urllib.error, urllib.parse, email.utils
import html as html_mod
from concurrent.futures import ThreadPoolExecutor

NOW = datetime.datetime.now(datetime.timezone.utc)
FRESH_HOURS = float(os.environ.get("FEED_FRESH_HOURS") or 24)
DATE_RX = [
    re.compile(r'"datePublished"\s*:\s*"([^"]{6,40})"'),
    re.compile(r'property=["\']article:published_time["\'][^>]*content=["\']([^"\']{6,40})["\']'),
    re.compile(r'content=["\']([^"\']{6,40})["\'][^>]*property=["\']article:published_time["\']'),
    re.compile(r'<time[^>]+datetime=["\']([^"\']{6,40})["\']'),
]
URL_DATE_RX = re.compile(r'/(20\d\d)/(\d{1,2})/(\d{1,2})(?:[/?#]|$)')


def canon_url(u):
    u = str(u or "").strip()
    u = re.sub(r"^https?://", "", u, flags=re.I)
    u = re.sub(r"^www\.", "", u, flags=re.I)
    return u.split("#")[0].split("?")[0].rstrip("/").lower()


def topic_key(item):
    u = canon_url(item.get("source_url"))
    if u:
        return hashlib.sha1(u.encode("utf-8")).hexdigest()[:12]
    s = str(item.get("slug") or item.get("title") or "")
    return ("s" + hashlib.sha1(s.encode("utf-8")).hexdigest()[:11]) if s else None


def parse_dt(s):
    s = str(s or "").strip()
    if not s:
        return None
    try:
        t = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc)
    except Exception:
        pass
    try:
        t = email.utils.parsedate_to_datetime(s)
        return t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc)
    except Exception:
        return None


def iso(t):
    return t.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if t else None


def norm_title(s):
    """A title with its diacritics, tatweel and punctuation gone, for matching a page to a story."""
    t = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", str(s or ""))
    t = re.sub(r"[^\w\u0600-\u06FF]+", " ", t)
    return " ".join(t.split()).lower()


def site_index():
    """Which stories already have a page on the site, and what that page's address is.

    The feed's own `slug` is the Arabic headline slugged and the site's pages are named in English
    from the editorial record, so a consumer that builds a URL out of the feed slug gets a 404 - the
    site line hit exactly that on 25 Dec. This maps a page back to the story by the sources the
    record cites and by its title, so the feed can say whether a page exists and where it is.

    page_exists describes the site as it stood when this payload was published. The site rebuilds
    after the feed commits, so a story published this minute is a candidate here and a page on the
    next pass. A consumer that needs certainty still asks the page itself.
    """
    root = "ala-ras-kol-daqiqa"
    edir = os.path.join("ala-ras-build", "editorial")
    have = set()
    try:
        for n in os.listdir(root):
            if os.path.isfile(os.path.join(root, n, "index.html")):
                have.add(n)
    except Exception:
        have = set()
    by_url, by_title = {}, {}
    try:
        names = sorted(f for f in os.listdir(edir) if f.endswith(".json") and not f.startswith("_"))
    except Exception:
        names = []
    for fn in names:
        slug = fn[:-5]
        if slug not in have:
            continue
        try:
            rec = json.load(open(os.path.join(edir, fn), encoding="utf-8"))
        except Exception:
            continue
        for lang in (rec.get("langs") or {}).values():
            for s in ((lang or {}).get("sources") or []):
                u = canon_url((s or {}).get("url"))
                if u:
                    by_url.setdefault(u, slug)
            u = canon_url(((lang or {}).get("quote") or {}).get("url"))
            if u:
                by_url.setdefault(u, slug)
        for t in (rec.get("title"), ((rec.get("langs") or {}).get("ar") or {}).get("title")):
            k = norm_title(t)
            if k:
                by_title.setdefault(k, slug)
    return have, by_url, by_title


# 2026-12-30 (A-119, main 12:36): the feed called 23 rows publishable and trends-pages.py wrote a page
# for none of them - two definitions of one word, so the number the reader was given and the number the
# site could show disagreed. publishable now answers the builder's own question: can a page be written
# for this row right now? The gates are the builder's, in its order: two outlets (a single-source row
# stays queued, trends-pages.py line ~787), a quote or a brief to build a body from (line ~836), and no
# page already standing at the row's address (the idempotent slug skip). The builder's last gate - 200
# words on the rendered page - is measured on the page itself and cannot be answered here, so a row that
# passes these three can still be refused for length; page_gates says which gate refused it.
MIN_OUTLETS = 2


def page_gates(it):
    """The gates trends-pages.py applies before it writes a page, as three named answers."""
    brief = it.get("brief")
    return {
        "outlets": int(it.get("outlet_count") or 0) >= MIN_OUTLETS,
        "body": bool((it.get("quote") or "").strip()
                     or (brief.get("paragraphs") if isinstance(brief, dict) else brief)
                     # 2027-01-01 04:29 (main): برييف الوقايع (`facts`/`numbers`) مع نص متجاب
                     # من المصدر صفحة حقيقية — المولّد عنده مسارها (`fb`) ومحدش وصله لأن
                     # البوابة دي كانت بتقفل الصف قبلها. مقيس على فيد 02:15:05Z: ٦ صفوف
                     # body_words من ١٢٧ لـ١٢٧١ وبرييف وقايع، و`quote` فاضي → body=false.
                     or (isinstance(brief, dict)
                         and bool(brief.get("facts") or brief.get("numbers"))
                         and int(it.get("body_words") or 0) > 0)
                     # اقتباس اتشال لأنه مش عربي على عنوان عربي: المتن هييجي من الوقايع،
                     # فغياب الاقتباس مش غياب متن.
                     or it.get("quote_dropped") == "not-arabic"
                     # 2027-01-01 (main): صف اتشال اقتباسه لأنه off-topic عنده نص المصدر
                     # (body_words) ومفيش جملة تخص عنوانه. ينشر بلا اقتباس ويقول كده، بدل ما يقع.
                     # مقيس على فيد 05:00:15Z: صف السفر ٢٬١٧٧ كلمة و٣ مصادر واقف على البوابة دي لوحدها.
                     # ومفيش اختراع: الصفحة بتمشي بلا اقتباس و`quote_missing` بيقول السبب — واللي
                     # تحت ٢٠٠ كلمة لسه بيسقط، لأن الرقيق رقيق.
                     or (bool(it.get("quote_dropped")) and int(it.get("body_words") or 0) >= 200)),
        "no_page": not it.get("page_exists"),
    }


REROUTE_FALLBACK = "ala-ras-kol-daqiqa"
_SITE_ALIVE = {}


_CORPUS_ROWS = None


def _corpus_rows():
    global _CORPUS_ROWS
    if _CORPUS_ROWS is None:
        try:
            _CORPUS_ROWS = published_corpus()
        except Exception:  # noqa: BLE001
            _CORPUS_ROWS = []
    return _CORPUS_ROWS


def already_published(it):
    """The slug of a page on the site that already carries this story, or None.

    2027-01-01 15:32 (main): the reroute made a second page for a story that was already live -
    korea-2026-exports-68-percent-ai-chips-4th-exporter and trends/kwrya-aljnwbya-tsjl-... both
    answer 200, both self-canonical, and both cite the same euronews source. Two signals, strongest
    first: the same source URL already on a published page, then a title overlap at the duplicate
    threshold the rest of the pass already uses. The source match is what works across languages -
    the two titles above are the same story and share almost no words.
    """
    srcs = {norm_source(u) for u in ([it.get("source_url")] + list(it.get("source_urls") or [])) if u}
    t = it.get("title_ar") or it.get("title") or ""
    for r in _corpus_rows():
        if srcs and srcs & set(r.get("sources") or []):
            return r.get("slug")
        if t and title_overlap(t, r.get("title") or "") >= DUP_BLOCK_OVERLAP:
            return r.get("slug")
    return None


def site_alive(prop):
    """False when a property has no live site, so no row can be published there.

    2027-01-01 14:10 (main): measured at 12:09Z - mostaqbal-alalam, tarikh-hadarat and
    arabic-animal-world-ar answer 404 at /<property>/ and hold 0 index.html in main, while thughrat
    answers 200 with 2. A row routed to a dead property cannot be published there whatever its facts
    say. One HEAD per property per run, cached.
    """
    p = str(prop or "").strip()
    if not p:
        return False
    if p in _SITE_ALIVE:
        return _SITE_ALIVE[p]
    url = "https://msalah3003-blip.github.io/%s/" % urllib.parse.quote(p)
    alive = False
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        alive = urllib.request.urlopen(req, timeout=8).status == 200
    except Exception as exc:  # noqa: BLE001
        alive = getattr(exc, "code", None) == 200
    _SITE_ALIVE[p] = alive
    return alive


# 2027-01-02 10:10 (main): 249 و250 مش فرق في الجودة، هما نفس المقال. الحد نزل ٢٥٠ -> ٢٠٠،
# والصف اللي تحت الحد بيتعلّم `short` باسمه عشان يبان، بدل ما يختفي على رقم.
MIN_PUBLISH_WORDS = int(os.environ.get("MIN_PUBLISH_WORDS") or 200)


def publishable_verdict(it, gates=None):
    """2027-01-01 04:11 (main): شرط واحد للحقيقة.

    `publishable` كان بيتحسب في مكانين: مرة بالشرط الكامل (مع `site_status`)، ومرة في مسار
    عدّ المنافذ من `outlets` و`body` و`no_page` بس. فالصف كان بيقول `publishable: true` و
    `site_status: no_site` في نفس الوقت — مقيس على آخر ٤ لقطات ٣١ ديسمبر: ١٩ من ٣٠ صف.
    الاتنين بيقروا من هنا، فأي شرط جديد بيتكتب مرة واحدة.

    2027-01-01 16:16 (main): a row may not say `publishable: true` and carry a failed gate in the
    same breath. One gate blocks (body), everything else warns, and every decision taken here is
    written back onto the row - `page_gates` for the gates, `page_gates_warn` for the waived ones,
    `publishable_warn` for the row-level warnings, `publishable_reason` for a refusal.
    """
    # 2027-01-01 17:45 (١٢٣): حقل واحد بمعنيين. `publishable_reason` كان بياخد «ليه واقف»
    # و«ليه اترحّل» مع بعض، فصف مُرحّل قابل للنشر فضل شايل «site not live: X» من تقييم
    # سابق بعد ما route_to اتغيّر. بقى فيه `blocked_reason` (ليه مش بينشر) و`reroute_reason`
    # (ليه اترحّل). التقييم بيمسح القديم قبل ما يحكم، عشان حكم قديم ما يفضلش معلّق.
    it.pop("blocked_reason", None)
    it.pop("publishable_reason", None)
    it["blockers"] = []

    def _block(_why):
        """سبب المنع. `publishable_reason` بيفضل مرآة للتوافق مع اللي بيقراه."""
        it["blocked_reason"] = _why
        it["publishable_reason"] = _why
        it["blockers"] = [_why]

    _g = dict(gates if isinstance(gates, dict) else page_gates(it))
    _warns = []

    # outlets is a warning, not a gate: the one-source risk is already carried by single_source,
    # which turns why_not into single-source. Measured on 13:31:07Z: 2 publishable rows carried
    # page_gates.outlets false, and outlet diversity is not proof that the page is not real.
    # 2027-01-01 16:18 (main): a key that disappears is not a key that tells the truth - a reader
    # that looks for page_gates.outlets and finds nothing cannot tell "outlets fine" from "moved".
    # The value stays, in a field whose name says it is advisory and not a gate.
    _outlets_ok = _g.pop("outlets", True)
    it["page_gates_advisory"] = {"outlets": _outlets_ok}
    if _outlets_ok is False:
        _warns.append("outlets")
        it["page_gates_warn"] = "outlets"

    _words = int(it.get("body_words") or 0)
    _q = str(it.get("quote") or "").strip()

    # ٢/١ ١٠:٠٧ (main): تجميد البلوجر مايحجبش **الموقع**. الحجز فضل على الصف (`held`) عشان
    # البلوجر ياخده ٦ يناير، بس بقى **لافتة** مش بوابة: `site_hold_lifted` بتقول إن الصف بيتنشر
    # على الموقع وبيستنى على البلوجر. السبب اللي اتشال كان بيقول «192 body words» لصف محجوز،
    # فالقارئ كان هيصلّح الكلمات ويفتكر إن الصف هينشر — والحجب مرتين (هنا وفي `trends-pages.py`).
    # اتقاس ٢ يناير: ١٨ من ٢٤ صف محجوزين، والموقع بلا مقال جديد من ٢٦ ساعة، وسايتماب الأخبار
    # بينزل ٧٦ -> ٧١ في ساعة. البلوجر بياخد خبر قديم = مشكلة تحريرية؛ الموقع بيسكت = مشكلة وجود.
    _held = it.get("held") if isinstance(it.get("held"), dict) else {}
    if _held.get("rule") == "held_for_blog":
        it["site_hold_lifted"] = "held_for_blog until %s: the site publishes, the blog waits" % (
            _held.get("held_until") or "?")
        _warns.append("held_for_blog_site")

    # A page needs a body, not a headline and a route. Measured on 13:31:07Z: one publishable row
    # carried 91 body words.
    if _words < MIN_PUBLISH_WORDS:
        it["page_gates"] = _g
        # 2027-01-02 10:10 (main): a row under the floor says so by name, so a reader sees a short
        # row rather than a row that vanished for a number.
        it["short"] = True
        it["short_words"] = _words
        _block("short: %d body words (floor %d)" % (_words, MIN_PUBLISH_WORDS))
        return False

    # ٢/١ ٠٩:٣٢ (main): `MIN_QUOTE_WORDS = 800` اتشال — من هنا ومن سطر التعريف. كان حد **طول**
    # بيقوم بشغل «هل الخبر متحقق؟»، والبوابة اللي بتجاوب السؤال ده موجودة تحت بالاسم: منفذين
    # بروابط شغالة (`no_corroborating_link` و`insufficient_corroboration`). والحصيلة كانت معكوسة:
    # صف ٨٠٠ كلمة من مصدر واحد بيعدّي، وصف ٢٤٩ كلمة بمصدرين بيقع — الأول مش متحقق والتاني متحقق.
    # الاقتباس بقى لافتة على الصف (`no_quote` في `publishable_warn`)، والدليل بيتقاس بالمنافذ.
    if not _q:
        _warns.append("no_quote")
        if _g.get("body") is False:
            # the quote requirement also lived inside page_gates.body; with the 800-word rule gone
            # the row's proof is its working outlets, checked below, not a quotation.
            _g["body"] = True
            it["page_gates_amended"] = "no_quote_body_ok"

    it["page_gates"] = _g
    if _warns:
        it["publishable_warn"] = ",".join(_warns)

    _why = None
    # 2027-01-01 22:10 (main): publishable means "this row can go on the site right now, nothing is
    # holding it". Everything that holds it is named here, once, in the order it takes effect.
    # Measured on the 19:51:59Z feed: all 3 rows called publishable carried held.rule=held_for_blog
    # with held_until 2027-01-06 - held for the Blogger freeze and counted as ready at the same time.
    # 2027-01-02 03:15 (main): بوابة مستقلة باسمها. «صفر منافذ عندها رابط» مش مصدر واحد، ده
    # مفيش تقوية أصلًا - فبيتحجز هنا، و`single_source` يفضل لافتة زي قرار ٢٦ ديسمبر.
    if it.get("no_corroborating_link"):
        _why = it.get("no_corroborating_link_reason") or "no corroborating link"
    # 2027-01-02 03:45 (main): الموقع بيوعد بمصدرين مستقلين. صف بأقل من منفذين برابط شغال
    # بيتحجز باسمه، والسبب منفصل عن «صفر منافذ».
    elif it.get("insufficient_corroboration"):
        _why = it.get("insufficient_corroboration_reason") or "insufficient corroboration"
    # 2027-01-01 22:12 (main): single_source is a label, not a gate - the 26 Dec decision stands.
    # A one-source story with the label on the page is worth more than a story that never runs.
    elif it.get("why_not") != "ready":
        _why = "why_not=%s" % it.get("why_not")
    elif not str(it.get("route_to") or "").strip():
        _why = "no route"
    elif not site_alive(it.get("route_to")):
        _why = "site not live: %s" % it.get("route_to")
    elif it.get("site_status") in ("no_site", "daily_cap"):
        _why = "site_status=%s" % it.get("site_status")
    elif not (_g.get("body") and _g.get("no_page")):
        _why = "page_gates body=%s no_page=%s" % (_g.get("body"), _g.get("no_page"))
    if _why:
        _block(_why)
        return False
    return True


def page_date(url):
    """The source's own publication date, in the order the site line asked for."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (trends-publish)"})
        with urllib.request.urlopen(req, timeout=8) as r:
            html = r.read(400000).decode("utf-8", "replace")
    except Exception:
        html = ""
    for rx in DATE_RX:
        m = rx.search(html)
        if m:
            t = parse_dt(m.group(1))
            if t:
                return t, "page"
    m = URL_DATE_RX.search(url or "")
    if m:
        try:
            return datetime.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)),
                                     tzinfo=datetime.timezone.utc), "url"
        except Exception:
            pass
    return None, None


def radar_first_seen():
    """URL -> first_seen, from the radar's published snapshot. Never its registry: that is not ours."""
    m = {}
    try:
        snap = json.load(open("data/radar/latest.json", encoding="utf-8"))
    except Exception:
        return m
    for r in snap.get("all") or []:
        u, fs = canon_url(r.get("first_url")), r.get("first_seen")
        if u and fs and u not in m:
            m[u] = fs
    return m


# --- which stories are repeats of published work ------------------------------------------------
# 26 Dec, measured on the 18:09:46Z feed: 17 of 44 rows sat under verdict CHECK with a mean title
# overlap of 0.07 and a maximum of 0.11, comparing unrelated stories - a baby born in flight against a
# report on BBC bomb-making instructions. The engine's checker compares a story with a title the
# network has already PLANNED (dupcheck.match.where == "future"), so CHECK never measured repetition
# of published work and cannot be a veto. The check that does measure it is the one below: it compares
# the story with the pages the site has actually published inside the window.
# The threshold is measured, not picked: among the 81 pages published in the window the highest overlap
# between two different stories is 0.188, and a genuine repeat of one of them - the same event, the same
# numbers, a headline written again - scores 0.357 (Japan's 2027 budget, published 24 Dec, offered again
# on 25 Dec). 0.5 sat above the repeat and would have published it twice; 0.35 sits above every distinct
# pair measured and below the repeat.
DUP_BLOCK_OVERLAP = float(os.environ.get("FEED_DUP_BLOCK_OVERLAP") or 0.35)
DUP_WINDOW_DAYS = int(os.environ.get("FEED_DUP_WINDOW_DAYS") or 30)
DUP_NOTE_OVERLAP = float(os.environ.get("FEED_DUP_NOTE_OVERLAP") or 0.3)

# Arabic titles for one event can share few tokens, so the comparison has to look past spelling: the
# alef forms, the taa marbuta, the alef maqsura and the diacritics all fold before the words are
# compared, and the words that carry no subject are dropped.
_AR_DIACRITICS = u"\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0670\u0640"
_AR_FOLD = {0x0623: u"\u0627", 0x0625: u"\u0627", 0x0622: u"\u0627",
            0x0649: u"\u064a", 0x0629: u"\u0647", 0x0624: u"\u0648", 0x0626: u"\u064a"}
_AR_STOP = set(u"""في من على عن الى الي مع هذا هذه ذلك تلك التي الذي الذين ان كان كانت يكون تكون بعد قبل
بين كل ما لا هل ثم قد كما يوم اليوم امس غدا الان الآن خلال حول عند منذ حتى ايضا أيضا لكن او أو
هو هي هم نحن انت انا لقد وفي ومن وعلى وعن ولم فلن""".split())


# 2026-12-29 09:57 (main): words every headline carries. «اليوم» was already here; the rest were not,
# and a pair of poultry headlines shared اسعار and الدواجن and a year, so the subject word was doing the
# work alone. Measured with these added on the 07:38:00Z feed: 11 publishable rows, still 1 with links,
# still 3 links - the count does not move, which is the point of measuring before shipping it.
_GENERIC_HEADLINE_WORDS = set("""نهارده النهارده اسعار بكام سعر سعره اسعارها دولار جنيه مليون مليار
الف عام سنه سنتين جديد جديده رسمي رسميا تفاصيل بالفيديو فيديو صور بالصور عاجل الان امس غدا الاسبوع
الشهر ساعه دقيقه""".split())


# 2026-12-30 (main): الاقتباس بيظهر على الفيد وعلى الصفحة كأنه كلام الخبر. صف «أداة أكسفورد للكشف عن
# التهاب عضلة القلب» طلع اقتباسه فقرة عن الفريكة والتغذية - يعني جملة من بلوك تاني في نفس الصفحة.
# الفلتر اللي على متن الصفحة مش كفاية: الحقل ده بيتقرا لوحده، فلازم يتفحص لوحده. القاعدة عامة:
# جملة فيها ماركر بلوك (ذات صلة/أسعار/الأكثر قراءة...) مش اقتباس، وجملة مالهاش ولا كلمة مشتركة مع
# عنوان الصف مش عن الخبر - حتى لو فيها رقم.
QUOTE_BOILERPLATE = re.compile(
    r"(ذات صلة|متعلق|اقرأ|اقرا|قد يهمك|قد يعجبك|شاهد أيضا|شاهد ايضا|تابعنا|اشترك|جميع الحقوق|"
    r"أسعار الذهب|سعر الذهب|سعر الدولار|الدولار اليوم|حظك اليوم|مواقيت الصلاة|أسعار|"
    r"newsletter|subscribe|related|recommend|المزيد من|الأكثر قراءة|الأكثر مشاهدة|"
    r"توك شو|بث مباشر|الطقس|مواعيد|أضف للمفضلة)", re.I)


def quote_matches_row(sent, title):
    """True when a sentence can stand as this row's quote. False when it belongs to another story."""
    if not (sent or "").strip():
        return False
    _bp = QUOTE_BOILERPLATE.search(sent)
    if _bp:
        # 2027-01-01 14:10 (main): «أسعار» killed the الفراخ row's own quote - «وسجلت أسعار بورصة
        # الدواجن 70 جنيها» - in a row about prices. When the matched word is in the row's own title
        # it marks the subject, not a sidebar. Measured: 4 of the 8 quote-less rows get a quote
        # (6, 7, 9, 13) and 0 rows move to eligible.
        _fold = lambda x: re.sub(r"\s+", " ", (x or "").translate(str.maketrans("أإآىة", "ااايه")))
        if _fold(_bp.group(0)) not in _fold(title):
            return False
    t = title_tokens(title)
    if not t:
        return True
    return bool(title_tokens(sent) & t)


_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def title_tokens(title):
    """The words of a title that carry its subject, after folding Arabic spelling differences.

    2026-12-30 17:35 (main): الأرقام الهندية والعربية كانت بتتفرّق — «١٩٠ مباراة» و«190 مباراة»
    نفس الرقم وبيطلعوا توكنين مختلفين، فالتشابه بين صفحتين لنفس القصة نزل لـ0.07.
    """
    t = (title or "").translate(_AR_DIGITS).translate(_AR_FOLD)
    for ch in _AR_DIACRITICS:
        t = t.replace(ch, "")
    t = "".join(c if (c.isalnum() or c.isspace()) else " " for c in t)
    return set(w for w in t.split()
               if len(w) > 2 and w not in _AR_STOP and w not in _GENERIC_HEADLINE_WORDS)


def title_overlap(a, b):
    """How much two titles share, 0 to 1, as the Jaccard of their subject words."""
    ta, tb = title_tokens(a), title_tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / float(len(ta | tb))


def published_corpus(root="ala-ras-build/editorial", days=None, now=None):
    """Every page the site has published inside the window: title, slug and date, one row per language."""
    import datetime as _dt
    days = DUP_WINDOW_DAYS if days is None else days
    now = now or _dt.datetime.now(_dt.timezone.utc)
    cutoff = now - _dt.timedelta(days=days)
    rows = []
    try:
        names = sorted(f for f in os.listdir(root) if f.endswith(".json"))
    except Exception:
        return rows
    for fn in names:
        try:
            rec = json.load(open(os.path.join(root, fn), encoding="utf-8"))
        except Exception:
            continue
        for r in (rec if isinstance(rec, list) else [rec]):
            if not isinstance(r, dict):
                continue
            stamp = r.get("published_at")
            when = None
            if stamp:
                try:
                    when = _dt.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
                    if when.tzinfo is None:
                        when = when.replace(tzinfo=_dt.timezone.utc)
                except Exception:
                    when = None
            if when is not None and when < cutoff:
                continue
            for lang, body in (r.get("langs") or {}).items():
                body = body or {}
                title = body.get("title")
                if not title:
                    continue
                text = " ".join([title, body.get("dek") or ""] +
                                [str(x) for x in (body.get("body") or [])])
                rows.append({"title": title, "lang": lang, "slug": r.get("slug"),
                             "published_at": stamp, "text": text,
                             "update_of": r.get("update_of"),
                             # 2026-12-30 17:35 (main): العنوان مش الدليل الوحيد. صفحتين
                             # لنفس القصة بعنوانين مختلفين بيعدّوا من فحص التشابه (0.07).
                             "sources": [norm_source(u.get("url")) for u in (body.get("sources") or [])
                                         if isinstance(u, dict) and u.get("url")]})
    return rows


def page_live(slug, fetch=None):
    """True when the page builder answers 200 for this slug, on either surface it writes.

    2026-12-30 (competitor agent, #1312): the builder writes two kinds of page - the trend pages under
    /trends/<slug>/ and the editorial pages at /<slug>/. Asking only the trend address made every
    editorial page look missing: harry-potter-hbo-46-8m-premiere-record answers 200 at
    /harry-potter-hbo-46-8m-premiere-record/ and 404 under /trends/. Measured on the 12:30:16Z feed,
    page_exists read false on a page that had answered 200 since 03:10Z, and the record-only duplicate
    check reads this same answer. Both addresses are asked; a 200 from either is the truth.
    fetch(url) -> bool exists so a test can answer without the network.
    """
    if not slug:
        return False
    base = "https://msalah3003-blip.github.io/ala-ras-kol-daqiqa"
    quoted = urllib.parse.quote(str(slug))
    for url in ("%s/trends/%s/" % (base, quoted), "%s/%s/" % (base, quoted)):
        if fetch is not None:
            if fetch(url):
                return True
            continue
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
            if urllib.request.urlopen(req, timeout=8).status == 200:
                return True
        except Exception as exc:
            if getattr(exc, "code", None) == 200:
                return True
    return False


_BUILDER_SLUG = None


def builder_slug(it):
    """slugify() من مولّد الصفحات نفسه، مش نسخة تانية من الجدول.

    2027-01-01 (main): من 2026-12-31 المولّد (empire-app/tools/trends-pages.py) بيسمّي أي صفحة
    جديدة بحروف لاتينية عبر _ascii_slug، والفحص هنا كان بيسأل بالـslug العربي — فصف حيّ بيتقرا
    page_exists=False. نسخة تانية من الجدول هتتقادم بعد شهر وتعيد نفس العيب، فالاستيراد هو الربط.
    لو المولّد مش موجود بترجع None والفحص بيكمّل بمرشحاته القديمة.
    """
    global _BUILDER_SLUG
    if _BUILDER_SLUG is None:
        _BUILDER_SLUG = False
        try:
            import importlib.util
            _p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trends-pages.py")
            if os.path.isfile(_p):
                _spec = importlib.util.spec_from_file_location("trends_pages_builder", _p)
                _mod = importlib.util.module_from_spec(_spec)
                _spec.loader.exec_module(_mod)
                if callable(getattr(_mod, "slugify", None)):
                    _BUILDER_SLUG = _mod.slugify
        except Exception as exc:  # noqa: BLE001
            print("[page_exists] builder slug unavailable: %s" % type(exc).__name__)
    return _BUILDER_SLUG or None


def norm_source(url):
    """A source URL as host+path, so the same page counts once however it was written."""
    try:
        u = urllib.parse.urlsplit(str(url))
    except Exception:
        return ""
    host = (u.netloc or "").lower().replace("www.", "")
    path = urllib.parse.unquote(u.path or "").rstrip("/")
    return host + path


def published_source_duplicate(sources, corpus, min_shared=1, min_overlap=0.2, title=None):
    """The published page built from the same source pages, when the titles do not say so.

    2026-12-30 17:35 (main): `al-hilal-al-nassr-derby-190-matches-history` و
    `riyadh-derby-190-matches-balance-flip-2009` نفس القصة في صفحتين، والعنوانين اتشاركوا 0.07
    فالتشابه بالعنوان عدّاها. الدليل الحقيقي هو صفحات المصدر نفسها.
    """
    mine = set(x for x in (sources or []) if x)
    if len(mine) < min_shared:
        return None
    best, hit = 0, None
    for row in corpus:
        theirs = set(row.get("sources") or [])
        if not theirs:
            continue
        shared = len(mine & theirs)
        if shared > best:
            best, hit = shared, row
    if hit is None or best < min_shared:
        return None
    ov = title_overlap(title, hit.get("title")) if title else 0.0
    if title and ov < min_overlap:
        return None
    return {"shared_sources": best, "overlap": round(ov, 3), "title": hit.get("title"),
            "slug": hit.get("slug"), "published_at": hit.get("published_at")}


def published_duplicate(title, corpus, threshold=None):
    """The published page this title repeats, when it repeats one past the threshold."""
    threshold = DUP_BLOCK_OVERLAP if threshold is None else threshold
    best, hit = 0.0, None
    for row in corpus:
        ov = title_overlap(title, row.get("title"))
        if ov > best:
            best, hit = ov, row
    if hit is not None and best >= threshold:
        return {"overlap": round(best, 3), "title": hit.get("title"), "slug": hit.get("slug"),
                "published_at": hit.get("published_at")}
    return None


_AR_DIGITS = {ord(a): ord(b) for a, b in zip(u"\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669",
                                                 u"0123456789")}


def numbers_in(text):
    """The numbers a text states, normalised so an Arabic numeral and a western one compare equal."""
    t = (text or "").translate(_AR_DIGITS).replace(u"\u066b", ".").replace(u"\u066c", ",")
    out = set()
    for m in re.finditer(r"\d[\d.,]*", t):
        v = m.group(0).strip(".,")
        if v:
            out.add(v)
    return out


# A follow-up is allowed to exist beside its original only when it brings something the original did
# not have. main, 26 Dec: a new number, a new party claiming or announcing, or a new official decision
# or statement - not a different wording, not extra detail, not the same numbers in another order.
_NEW_PARTY = (u"تبنى", u"تبنت", u"يتبنى", u"أعلنت مسؤوليتها", u"اعلنت مسؤوليتها", u"أعلن مسؤوليته",
              u"أعلنت", u"أعلن", u"قرار", u"قضت", u"حكمت", u"أقرت", u"أقر", u"صادق", u"وقعت",
              u"استقال", u"أقال", u"عيّن", u"عين")
MAX_UPDATES_PER_PAGE = int(os.environ.get("FEED_MAX_UPDATES_PER_PAGE") or 1)


def _as_number(tok):
    try:
        return float(tok.replace(",", ""))
    except Exception:
        return None


def _same_figure(a, b):
    """Whether two figures are the same fact written to a different precision: 83 and 82.8 are."""
    na, nb = _as_number(a), _as_number(b)
    if na is None or nb is None:
        return a == b
    if na == nb:
        return True
    return abs(na - nb) <= max(0.5, 0.05 * max(abs(na), abs(nb)))


def material_new_fact(new_text, old_text):
    """What the follow-up brings that the original did not: (kind, the fact) or None."""
    old_numbers = numbers_in(old_text)
    fresh = set()
    for n in numbers_in(new_text):
        if any(_same_figure(n, o) for o in old_numbers):
            continue
        fresh.add(n)
    if fresh:
        return ("new_number", ", ".join(sorted(fresh)[:4]))
    old_tokens = title_tokens(old_text)
    for word in _NEW_PARTY:
        if word in (new_text or "") and word not in old_tokens and word not in (old_text or ""):
            return ("new_party_or_decision", word)
    return None


def update_verdict(new_text, original, corpus, threshold=None):
    """Whether a story that repeats a published page may stand as a follow-up, or must stop.

    Returns {"verdict": "new" | "update_of" | "block", ...}. A repeat with nothing new is a repeat and
    stops. A repeat with a material new fact becomes update_of, and only while the original carries
    fewer than MAX_UPDATES_PER_PAGE follow-ups: the third one belongs inside the original page.
    """
    rep = published_duplicate(new_text, [original], threshold)
    if not rep:
        return {"verdict": "new"}
    fact = material_new_fact(new_text, original.get("text") or original.get("title") or "")
    if not fact:
        return {"verdict": "block", "overlap": rep["overlap"], "title": rep["title"],
                "reason": "repeats a published page and brings nothing new"}
    existing = [r for r in corpus if r.get("update_of") == original.get("slug")]
    if len(existing) >= MAX_UPDATES_PER_PAGE:
        return {"verdict": "edit_original", "overlap": rep["overlap"], "title": rep["title"],
                "fact": fact, "reason": "the original already carries %d follow-up(s)" % len(existing)}
    return {"verdict": "update_of", "overlap": rep["overlap"], "title": rep["title"],
            "slug": original.get("slug"), "fact": fact}


# --- is the property this story routes to still there? ---------------------------------------------
# 26 Dec, from the indexing agent: four stories in the feed routed to oneworld-explained and the blog
# answered 404. The registered address for that slug is a GitHub Pages site and it answers 200 - the
# 404 was its blogspot twin, a URL the property never used - so the report was a wrong address rather
# than a dead property. Both are cheap to tell apart, and neither should reach a writer as a live
# target. This runs before the queue is built and can never stop a publication: a timeout is recorded
# and the story keeps its place, because a network blip is not a dead property.
DEAD_STATUS = (404, 410)
PROPERTY_CHECK_TIMEOUT = float(os.environ.get("FEED_PROPERTY_TIMEOUT") or 6)


def property_urls(path="empire-app/tools/properties.json"):
    """slug -> the address the estate registry gives for it."""
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception:
        return {}
    out = {}
    for p in (d.get("properties") or []):
        if isinstance(p, dict) and p.get("slug") and p.get("url"):
            out[p["slug"]] = p["url"]
    return out


def property_status(url, timeout=None):
    """The HTTP status of a property's address, or 'unreachable' when the check itself failed."""
    timeout = PROPERTY_CHECK_TIMEOUT if timeout is None else timeout
    try:
        req = urllib.request.Request(url, method="GET",
                                     headers={"User-Agent": "Mozilla/5.0 (trend-engine liveness)"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status
    except Exception as e:
        code = getattr(e, "code", None)
        return code if isinstance(code, int) else "unreachable"


def property_is_dead(status):
    """Only a named refusal counts as dead: a 404/410, or a 5xx the property itself returned."""
    return isinstance(status, int) and (status in DEAD_STATUS or 500 <= status <= 599)


# --- a property is judged at the address the registry gives it, not at a path that happens to 404 ------
# 2027-01-01 (main): "صلّح الفحص - أيوه، فورًا. `_NO_SITE` تقرا عنوان الريجستري مش مسار GitHub Pages
# الميت. وافحص حي مرة كل دورة مع كاش." The old list was measured on msalah3003-blip.github.io/<slug>/
# and that path 404s for every blog property, so mostaqbal-alalam and tarikh-hadarat were called dead
# while their real addresses answered 200 - 11 of 19 rows on the 10:48:00Z feed left as no_site for it.
_SITE_BLOCKED = {"atlas-water": "kind=video (a YouTube channel), not a page target"}
SITE_HEALTH_PATH = os.path.join(pub, "site_health.json")
SITE_HEALTH_MINUTES = float(os.environ.get("FEED_SITE_HEALTH_MINUTES") or 20)
REVIVAL_DAYS = float(os.environ.get("FEED_REVIVAL_DAYS") or 7)
REVIVAL_CAP = int(os.environ.get("FEED_REVIVAL_CAP") or 3)


def _blogspot_stats(url, timeout=None):
    """(last_post, posts_today, posts_7d) read from the property's own Blogger feed, or None."""
    try:
        m = re.match(r"https?://([a-z0-9-]+)\.blogspot\.com", (url or "").strip().lower())
        if not m:
            return None
        feed = "https://%s.blogspot.com/feeds/posts/default?alt=json&max-results=50" % m.group(1)
        req = urllib.request.Request(feed, headers={"User-Agent": BROWSER_UA})
        with urllib.request.urlopen(req, timeout=timeout or PROPERTY_CHECK_TIMEOUT) as r:
            # a 50-post Blogger feed runs past 400 KB and a truncated body is not JSON: measured
            # 2027-01-01, the first attempt died at char 282,791 with "Unterminated string".
            d = json.loads(r.read(4000000).decode("utf-8", "replace"))
        entries = (d.get("feed") or {}).get("entry") or []
        dates = []
        for e in entries:
            t = ((e.get("published") or {}).get("$t")) or ((e.get("updated") or {}).get("$t"))
            dt = parse_dt(t)
            if dt:
                dates.append(dt)
        if not dates:
            return {"last_post": None, "posts_today": 0, "posts_7d": 0}
        today = NOW.date()
        return {"last_post": iso(max(dates)),
                "posts_today": sum(1 for d_ in dates if d_.date() == today),
                "posts_7d": sum(1 for d_ in dates if (NOW - d_).total_seconds() <= 7 * 86400)}
    except Exception:  # noqa: BLE001
        return None


def _daily_cap(stats):
    """main, 2027-01-01: "خاصية مالهاش بوست من أسبوع أو أكتر -> ٣ صفحات في اليوم. خاصية بتنشر
    بانتظام -> سقفها زي ما هي." A site idle since December does not get indexed by being handed fifty
    pages in a day; it gets indexed by publishing steadily again."""
    if not stats:
        return None
    last = parse_dt(stats.get("last_post"))
    quiet = round((NOW - last).total_seconds() / 86400.0, 1) if last else None
    if quiet is None or quiet >= REVIVAL_DAYS:
        return {"cap": REVIVAL_CAP, "revival": True, "quiet_days": quiet}
    return {"cap": max(REVIVAL_CAP, int(round((stats.get("posts_7d") or 0) / 7.0))),
            "revival": False, "quiet_days": quiet}


def _load_site_health():
    try:
        with open(SITE_HEALTH_PATH, encoding="utf-8") as f:
            d = json.load(f) or {}
        h = d.get("sites") if isinstance(d, dict) else None
        return h if isinstance(h, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _save_site_health(sites):
    try:
        os.makedirs(pub, exist_ok=True)
        with open(SITE_HEALTH_PATH, "w", encoding="utf-8") as f:
            json.dump({"schema": "trends.site-health/1", "at": iso(NOW), "sites": sites},
                      f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write("\n")
    except Exception:  # noqa: BLE001
        pass


# --- how much a property actually publishes --------------------------------------------------------
# 2027-01-01 (main): "السقف لازم يغطي خصائص GitHub Pages كمان... اقرا آخر بوست من sitemap.xml بتاعها"
# and "صفر خاصية زادت أكتر من ١٠ صفحات في ٢٤ ساعة من غير ما أعرف". The estate's own sitemap carries every
# page on the domain with a lastmod, including folders that are not in the registry at all - which is
# exactly how a generator nobody capped shows itself. Measured 2027-01-01: 4,492 locs, 2,206 of them
# dated, prefixes molakhas 1233 · green-encyclopedia 586 · ala-ras-kol-daqiqa 525.
DOMAIN_SITEMAP = os.environ.get("FEED_DOMAIN_SITEMAP") or "https://msalah3003-blip.github.io/sitemap.xml"
CAP_EXEMPT = {"ala-ras-kol-daqiqa"}      # main: "ala-ras سقفها الحالي مقبول، متزوّدهوش"
OVER_PAGES_24H = int(os.environ.get("FEED_OVER_PAGES_24H") or 10)


def _sitemap_rows(text):
    """(loc, lastmod-or-None) per <url> block. A sitemap index is not followed here."""
    rows = []
    for blk in re.findall(r"<url>(.*?)</url>", text or "", re.S):
        m = re.search(r"<loc>\s*([^<\s]+)", blk)
        if not m:
            continue
        d = re.search(r"<lastmod>\s*([^<\s]+)", blk)
        rows.append((m.group(1), d.group(1) if d else None))
    return rows


def _prefix_of(url):
    """The first path segment of a property address, which is how the domain sitemap groups pages."""
    path = re.sub(r"^https?://[^/]+/", "", (url or "").strip())
    if not path:
        return ""
    seg = path.split("/")[0]
    if seg.endswith(".html") or seg.endswith(".htm") or "." in seg and "/" not in path:
        return ""
    return seg


def _stats_from_rows(rows):
    """pages, pages dated, last post, and how many were touched in the last day and week."""
    if not rows:
        return None
    today = NOW.date()
    last = None
    d24 = d7 = 0
    for _loc, mod in rows:
        dt = parse_dt(mod)
        if not dt:
            continue
        if last is None or dt > last:
            last = dt
        age = (NOW - dt).total_seconds()
        if age <= 86400 or dt.date() == today:
            d24 += 1
        if age <= 7 * 86400:
            d7 += 1
    return {"pages": len(rows),
            "pages_dated": sum(1 for _l, m_ in rows if m_),
            "last_post": iso(last) if last else None,
            "delta_24h": d24, "delta_7d": d7}


def _domain_pages():
    """prefix -> stats, read once from the estate's own sitemap. None when the read failed."""
    try:
        req = urllib.request.Request(DOMAIN_SITEMAP, headers={"User-Agent": BROWSER_UA})
        with urllib.request.urlopen(req, timeout=PROPERTY_CHECK_TIMEOUT * 3) as r:
            text = r.read(8000000).decode("utf-8", "replace")
        groups = {}
        for loc, mod in _sitemap_rows(text):
            groups.setdefault(_prefix_of(loc), []).append((loc, mod))
        out = {k: _stats_from_rows(v) for k, v in groups.items()}
        return {k: v for k, v in out.items() if v}
    except Exception:  # noqa: BLE001
        return None


def property_languages(path="empire-app/tools/properties.json"):
    """slug -> the language the estate registry gives for it."""
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception:
        return {}
    out = {}
    for p in (d.get("properties") or []):
        if isinstance(p, dict) and p.get("slug") and p.get("language"):
            out[p["slug"]] = p["language"]
    return out


def is_arabic_language(label):
    """The registry writes languages as 'العربية', 'video · العربية', 'English', 'Türkçe'..."""
    s = (label or "").strip().lower()
    return s in ("ar", "arabic") or "العربية" in s


# 2026-12-31 (main): the link reached 11 of 97 entries because the name had to match the Google News
# <source> string letter for letter, and the engine's names are not spelled the same way. This keeps
# a name -> domain map that every cycle adds to, and matches a name through a normalised key plus a
# 0.85 similarity, so "اليوم السابع" and "www.youm7.com" end up on one domain.
OUTLET_MAP_PATH = os.path.join(pub, "outlet-domains.json")
OUTLET_NAME_NOISE = ("أخبار", "اخبار", "نيوز", "news", "صحيفة", "جريدة", "بوابة", "موقع", "قناة", "مجلة")
_OUTLET_MAP = {}
_OUTLET_LEARNED = {}


def _outlet_key(name):
    """A name reduced to what two spellings of the same outlet share."""
    s = (name or "").strip().lower()
    s = re.sub(r"https?://", "", s)
    s = re.sub(r"^www\.", "", s)
    s = re.sub(r"\.(com|net|org|news|info|ae|eg|sa|ly|dz|tv|co|me|in)(/.*)?$", "", s)
    s = re.sub(r"[\u0623\u0625\u0622\u0627]", "\u0627", s)
    s = re.sub(r"[\u0649\u064a]", "\u064a", s)
    s = s.replace("\u0629", "\u0647")
    s = re.sub(r"[\u064b-\u0652\u0640]", "", s)
    s = re.sub(r"[^\w\s]", " ", s)
    # whole words only: "اخبار" inside "اخبارنا" is the outlet's name, not a noise word. Stripping it
    # as a substring turned "صحيفة اخبارنا" into "صحيفه نا" and cost the match it was meant to win.
    words = [w for w in s.split() if w not in OUTLET_NAME_NOISE]
    return " ".join(words)


def _load_outlet_map(path=None):
    global _OUTLET_MAP
    try:
        with open(path or OUTLET_MAP_PATH, encoding="utf-8") as f:
            _OUTLET_MAP = json.load(f) or {}
    except (OSError, ValueError):
        _OUTLET_MAP = {}
    return _OUTLET_MAP


def _outlet_domain_for(name):
    """The domain we know for an outlet name, or "" - exact key first, then the closest key."""
    if not _OUTLET_MAP:
        _load_outlet_map()
    key = _outlet_key(name)
    if not key:
        return ""
    if key in _OUTLET_MAP:
        return _OUTLET_MAP[key]
    # 2026-12-31 (main): a key shorter than 8 characters matches exactly only. Normalisation strips
    # noise words ("نيوز", "بوابة"), which leaves generic keys like "الرئيس" or "مقالات"; a fuzzy
    # match would later tie one of those to a different outlet, and a wrong domain is worse than no
    # domain.
    if len(key) < 8:
        return ""
    best, score, second = "", 0.0, 0.0
    for k, v in _OUTLET_MAP.items():
        r = difflib.SequenceMatcher(None, key, k).ratio()
        if r > score:
            best, second, score = v, score, r
        elif r > second:
            second = r
    # 2026-12-31 (main): the threshold is 0.85, not 0.80. Measured: "بانكير" matched "بنكي" at
    # exactly 0.800 and would have taken another outlet's domain - the old threshold accepted the
    # wrong answer at its own boundary. The 0.05 margin below stays.
    if score < 0.85:
        return ""
    # 2026-12-31 (main): a winner that barely beats the runner-up is a coin toss between two real
    # outlets - اسبانيا بالعربي and اوكرانيا بالعربيه score 0.81 against each other, and both are
    # separate outlets. The winner has to beat the runner-up by 0.05, otherwise no domain: a wrong
    # domain is worse than none. The map itself is not touched; the fault was in the matching.
    if score - second < 0.05:
        return ""
    return best


def _remember_outlet(name, domain):
    """Keep what a cycle learned, so the next cycle does not have to find it again."""
    if not name or not domain:
        return
    key = _outlet_key(name)
    if key and _OUTLET_MAP.get(key) != domain:
        _OUTLET_LEARNED[key] = domain


def _save_outlet_map():
    if not _OUTLET_LEARNED:
        return 0
    merged = dict(_OUTLET_MAP)
    merged.update(_OUTLET_LEARNED)
    try:
        os.makedirs(os.path.dirname(OUTLET_MAP_PATH) or ".", exist_ok=True)
        with open(OUTLET_MAP_PATH, "w", encoding="utf-8") as f:
            json.dump(dict(sorted(merged.items())), f, ensure_ascii=False, indent=1)
            f.write("\n")
        _OUTLET_MAP.update(_OUTLET_LEARNED)
    except OSError:
        return 0
    return len(_OUTLET_LEARNED)


# 2026-12-30 (main): the outlet list carried names with no link. Measured on the 21:38Z cycle:
# 103 outlet entries, 0 of them carrying a link, and the names were not even all names - "Facebook",
# "Space", "https://www.youlyou.com/" and "ekhbary24.com" sat in the same list. The publishing engine
# cannot open a name, so it counted those outlets "unreadable" and dropped candidates that were fine.
# A video site, an aggregator, a messenger or a republish is not a second outlet either: it inflates
# the count without adding a source.
OUTLET_EXCLUDE_DOMAINS = (
    "youlyou.com", "youtube.com", "youtu.be", "tiktok.com", "dailymotion.com", "vimeo.com",
    "facebook.com", "fb.watch", "instagram.com", "twitter.com", "x.com", "threads.net",
    "news.google.com", "google.com", "msn.com", "bing.com", "yahoo.com", "flipboard.com",
    "t.me", "telegram.me", "telegram.org", "whatsapp.com",
    # 2027-01-01 16:11 (main): a shortener is a link, not an outlet. t.co appeared on 2 rows and one
    # of them read 14 outlets. Measured on the 13:31:07Z feed.
    "t.co", "bit.ly", "goo.gl", "lnkd.in", "ow.ly", "tinyurl.com", "buff.ly", "is.gd", "cutt.ly",
    "shorturl.at", "rebrand.ly", "dlvr.it", "ift.tt", "wp.me",
    "blogspot.com", "blogger.com", "msalah3003-blip.github.io", "ala-ras-kol-daqiqa.com",
    # 2027-01-01 09:15 (main): قايمة المجمّعات المقيسة. كل مدخل لازم معاه دليله: اتقاس إمتى، ورجّع
    # إيه. **مش شرط «لازم يرد ٢٠٠»** — قِست ٢٠٧ منفذ (كل اللي مش مصدر) على صفحتهم الرئيسية:
    # ٣٣ بيرجعوا ٤xx، ومنهم reuters.com · france24.com · phys.org · alarabiya.net · alquds.co.uk.
    # شرط الرد كان هينزّل ٥١ من ٥٩٠ صف تحت منفذين — منع نشر بسبب حجب بوتس، مش بسبب مصدر واحد.
    #   mqalat.nl — اتقاس 2027-01-01 09:10: ar.mqalat.nl و mqalat.nl الاتنين ٤٠٣ (Cloudflare)؛
    #   ظهر منفذ تاني في ٤٤ صف-لقطة على ٦ نطاقات مصدر مختلفة؛ عمره ما كان نطاق مصدر بنجيب منه نص؛
    #   وarticle_url فاضي في الـ٤٤ كلهم. فيد 06:35:54Z: ٣ صفوف كانوا بيعدّوه منفذ تاني وواحد منهم
    #   publishable. (msader-ye.net اتقاس 09:10 ورجّع خطأ اتصال — مش مجمّع مثبت، بره القايمة.)
    "mqalat.nl",
)
OUTLET_EXCLUDE_NAMES = ("google news", "msn", "yahoo", "youtube", "يوتيوب", "telegram", "تيليجرام",
                        "facebook", "فيسبوك", "instagram", "انستجرام", "tiktok", "تيك توك")


def _outlet_domain(url):
    """The host of an outlet link, or "" - the one field the publishing engine can act on.

    2026-12-31: an outlet name is not a host. urlsplit() happily returns "اليوم السابع" as the
    hostname of "https://اليوم السابع", so every Arabic name looked like a domain and the count of
    linked outlets came out at 101 of 103 while nothing was actually linked. A host needs a dot and
    no spaces; anything else is a name and goes through the name map instead.
    """
    u = (url or "").strip()
    if not u:
        return ""
    if "//" in u:
        try:
            host = urllib.parse.urlsplit(u).hostname or ""
        except Exception:
            host = ""
    else:
        host = u
    host = host.lower().strip(".")
    if not host or " " in host or "." not in host:
        return ""
    return host


def _outlet_excluded(domain, name=""):
    """True for a video site, an aggregator, a messenger or a republish - none of them is an outlet."""
    n = (name or "").strip()
    d = (domain or "").lower() or _outlet_domain(n)
    for bad in OUTLET_EXCLUDE_DOMAINS:
        if d == bad or d.endswith("." + bad):
            return True
    low = n.lower()
    return any(low == x or low.startswith(x) for x in OUTLET_EXCLUDE_NAMES)


_TWO_PART_TLD = {"com.eg", "net.eg", "org.eg", "gov.eg", "com.sa", "com.ae", "co.uk", "com.kw",
                 "com.qa", "com.bh", "com.om", "com.jo", "com.lb", "com.ma", "com.tr", "co.in"}


def _reg_domain(d):
    """The publisher a domain belongs to, not the hostname.

    2027-01-01 (main): www.youm7.com, m.youm7.com and youm7.com are one newsroom, and the outlet count
    treated them as separate publishers. Measured on the 05:00:15Z feed: «الفلوس هتلعب معاهم» carried
    www.youm7.com + www.elwatannews.com + m.youm7.com and read outlet_count 3 when two newsrooms wrote it.
    """
    d = str(d or "").strip().lower()
    if not d:
        return ""
    d = re.sub(r"^(?:[a-z0-9-]+\.)+(?=(?:www|m|amp|mobile|beta|web)\.)", "", d)
    for p in ("www.", "m.", "amp.", "mobile.", "beta.", "web."):
        if d.startswith(p):
            d = d[len(p):]
    parts = d.split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in _TWO_PART_TLD:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if len(parts) >= 2 else d


# 2027-01-01 (main): the outlet set was recomputed from scratch every cycle, so the same story came back
# with one publisher after carrying three an hour earlier, and its verdict flipped with it. The set is
# kept per topic and unioned inside a window: a publisher that saw the story 48 hours ago still
# corroborates it, one that saw it last week does not - a union without a window is a row that passes on
# evidence nobody can still open.
OUTLET_UNION_PATH = os.path.join(pub, "state", "outlet-union.json")
OUTLET_UNION_HOURS = 48
_OUTLET_UNION = {}


def _outlet_union_load():
    global _OUTLET_UNION
    try:
        with open(OUTLET_UNION_PATH, encoding="utf-8") as f:
            _OUTLET_UNION = json.load(f) or {}
    except (OSError, ValueError):
        _OUTLET_UNION = {}
    return _OUTLET_UNION


def _outlet_union(key, fresh, now):
    """The domains that have corroborated this topic inside the window, this cycle included."""
    if not key:
        return sorted(set(fresh))
    rec = _OUTLET_UNION.get(str(key)) or {}
    keep, stamp = {}, now - datetime.timedelta(hours=OUTLET_UNION_HOURS)
    for d, ts in (rec.get("seen") or {}).items():
        t = parse_dt(ts)
        if t and t >= stamp:
            keep[d] = ts
    for d in fresh:
        keep[d] = iso(now)
    if keep:
        _OUTLET_UNION[str(key)] = {"seen": keep, "last_cycle": iso(now)}
    return sorted(keep)


def _outlet_union_save():
    if not _OUTLET_UNION:
        return 0
    stamp = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=OUTLET_UNION_HOURS)
    pruned = {}
    for k, rec in _OUTLET_UNION.items():
        seen = {d: ts for d, ts in (rec.get("seen") or {}).items()
                if (parse_dt(ts) or stamp) >= stamp}
        if seen:
            pruned[k] = {"seen": seen, "last_cycle": rec.get("last_cycle")}
    try:
        os.makedirs(os.path.dirname(OUTLET_UNION_PATH) or ".", exist_ok=True)
        with open(OUTLET_UNION_PATH, "w", encoding="utf-8") as f:
            json.dump(pruned, f, ensure_ascii=False, indent=0, sort_keys=True)
            f.write("\n")
        _OUTLET_UNION.clear()
        _OUTLET_UNION.update(pruned)
    except OSError:
        return 0
    return len(pruned)


# 2027-01-01 (main): قاعدة المصدرين تحمي من النقل الأعمى، مش تمنع الخبر الرسمي.
# مستند رسمي = مصدر تاني — ومش منفذ.
# سجل عنده منفذ صحفي واحد + مستند رسمي (بيان وزارة، بنك مركزي، برلمان، رئاسة، وكالة أنباء رسمية،
# بيان مؤسسة دولية) عنده مصدرين مستقلين. والمستند مبيتحسبش منفذ تالت: هو مصدر الخبر نفسه، مش ناشر
# بيأكده. عشان كده المستند بيتشال من عدّ المنافذ (ومن الـunion كمان) وبيتسجل في primary_documents.
_PRIMARY_DOMAIN = re.compile(
    r"(?:^|\.)(?:[a-z0-9-]+\.gov(?:\.[a-z]{2})?|gov\.[a-z]{2}|mil|int|europa\.eu|un\.org|"
    r"unesco\.org|unicef\.org|worldbank\.org|imf\.org|elysee\.fr|bundesregierung\.de|gov\.uk|"
    r"spa\.gov\.sa|wam\.ae|qna\.org\.qa|kuna\.net\.kw|petra\.gov\.jo|mena\.org\.eg|sana\.sy|"
    r"suna-news\.net)$", re.I)


def _is_primary_domain(d):
    """True when this domain is an official document, not a newsroom."""
    return bool(_PRIMARY_DOMAIN.search(str(d or "").strip().lower()))


def _outlet_entry(raw):
    """One outlet as {name, url, domain} - from a name, a bare domain, or a full URL."""
    if isinstance(raw, dict):
        name = str(raw.get("name") or "").strip()
        url = str(raw.get("url") or raw.get("link") or "").strip()
        dom = _reg_domain(str(raw.get("domain") or "").strip() or _outlet_domain(url))
        article = str(raw.get("article_url") or "").strip()
        # 2027-01-02 10:35 (main): a Google News link is a token, and keeping it in article_url made
        # resolve_article_urls skip that outlet ("already has a link") - the token blocked the very
        # fallback that could have replaced it. It is emptied here so the fallback can run.
        if article and _outlet_domain(article).endswith("news.google.com"):
            article = ""
        # 2027-01-01 (main): an article link the engine already sent is a domain we threw away - but a
        # Google News link is the aggregator, not the publisher, and reading it would hand every row an
        # outlet it does not have. Only a link on a real publisher host is used.
        if not dom and article and not _outlet_domain(article).endswith("news.google.com"):
            dom = _reg_domain(_outlet_domain(article))
        # 2027-01-02 12:08 (main): the reason an outlet has no link was built in _corroborate_from and
        # died here - this function rebuilds the dict from four keys, so `article_url_reason` never
        # reached the feed (measured: 0 of 65 outlets carried it while bing_article.tried was 9). The
        # field is carried only when it was set, so its presence means the outlet went through
        # _bing_article_url: "" is a link found, a name is the reason it was not.
        out = {"name": name or dom, "url": url, "domain": dom, "article_url": article}
        if "article_url_reason" in raw:
            out["article_url_reason"] = str(raw.get("article_url_reason") or "").strip()
        return out
    text = str(raw or "").strip()
    if not text:
        return None
    if text.lower().startswith(("http://", "https://")) or ("/" not in text and "." in text
                                                           and " " not in text):
        dom = _reg_domain(_outlet_domain(text))
        url = text if text.lower().startswith("http") else "https://" + text
        return {"name": dom or text, "url": url, "domain": dom, "article_url": ""}
    return {"name": text, "url": "", "domain": "", "article_url": ""}


OUTLET_RELEVANCE = 0.25     # a returned item counts only when its title is this close to ours
OUTLET_QUERY_PAUSE = 1.5    # Google answers the quoted form with 429 when hammered


def _story_queries(title):
    """Query variants for one story, cheapest first: exact, then looser phrasings.

    2026-12-31 (main): the exact quoted title is the form Google rate-limits hardest and answers
    most narrowly, so one query found one outlet. Looser phrasings of the same headline are what
    find the second and third coverage.
    """
    t = (title or "").strip()
    if not t:
        return []
    w = t.split()
    out = ['"%s"' % t]
    if len(w) > 6:
        out.append(" ".join(w[:8]))
        out.append(" ".join(w[:5]))
    clean = " ".join(re.sub(r'[\u00ab\u00bb"\u2026.,:!?()\[\]\u2014\u2013]', " ", t).split())
    if clean != t:
        out.append(" ".join(clean.split()[:8]))
    seen, uniq = set(), []
    for q in out:
        if q not in seen:
            seen.add(q)
            uniq.append(q)
    return uniq


BING_NEWS_RSS = "https://www.bing.com/news/search?q=%s&format=RSS"
# 2027-01-02 10:20 (main): a link on the row is what counts, and a Google News <link> is a token, not
# a link - it cannot be unwrapped without a browser. Measured on the 07:59:06Z feed, eight outlets, one
# request each (site:<domain> + the outlet's own headline): eight of eight came back with a URL on the
# publisher's host, five of the eight were the right article by content, and the three that were wrong
# were wrong on date (a 2025 page and a 2024 page both passed HTTP and passed the domain check). So the
# date decides, and a link that cannot be dated stays empty: a wrong link counts as a right one in every
# report downstream, and an empty one is visible.
BING_ARTICLE_BUDGET = int(os.environ.get("FEED_BING_ARTICLE_BUDGET") or 120)  # = NEWS_CHECK_MAX (20
# rows) x the 6-outlet cap news_corroboration already carries, not a new number: measured 0.16s an attempt.
BING_ARTICLE_MAX_AGE_HOURS = float(os.environ.get("FEED_BING_ARTICLE_MAX_AGE_HOURS") or 72)
BING_ARTICLE_STATS = {"tried": 0, "found": 0, "reasons": {}, "budget": BING_ARTICLE_BUDGET,
                      "max_age_hours": BING_ARTICLE_MAX_AGE_HOURS,
                      "note": ("one bing news rss request per outlet: site:<domain> plus the outlet's own "
                               "headline, then the url= parameter it returns. found counts the outlets that "
                               "ended with a dated link on their own host; reasons names the failure for every "
                               "outlet that did not - no_url / date_mismatch / date_unreadable / "
                               "title_mismatch / domain_mismatch / http_000 / http_<code> / budget")}
BING_RELEVANCE = 0.55      # a Bing item counts only when its title is this close to ours


def bing_corroboration(title, timeout=None, limit=4):
    """A second news index, resolved to the publisher's own domain.

    2026-12-31 (main): one index is one opinion, and Google News answers the quoted Arabic headline
    with a single source. Bing's news RSS carries the publisher's article behind its own redirect,
    so following the redirect gives the real host - measured on the 21:38Z rows: argaam.com,
    aawsat.com, youm7.com, almasryalyoum.com, almalnews.com. Relevance is our own title overlap at
    0.55, not the index's idea of a match.
    """
    timeout = BRIEF_TIMEOUT if timeout is None else timeout
    t = (title or "").strip()
    if not t:
        return []
    url = BING_NEWS_RSS % urllib.parse.quote(t)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(400000).decode("utf-8", "replace")
    except Exception:
        return []
    out = []
    seen = set()
    for m in re.finditer(r"(?is)<item>(.*?)</item>", raw):
        if len(out) >= limit:
            break
        it_title = re.search(r"(?is)<title>(.*?)</title>", m.group(1))
        link = re.search(r"(?is)<link>(.*?)</link>", m.group(1))
        if not it_title or not link:
            continue
        tt = html_mod.unescape(re.sub(r"(?s)<[^>]+>", "", it_title.group(1))).strip()
        if not tt or title_overlap(t, tt) < BING_RELEVANCE:
            continue
        target = html_mod.unescape(link.group(1).strip())
        try:
            with urllib.request.urlopen(urllib.request.Request(target, headers={"User-Agent": BROWSER_UA}),
                                        timeout=timeout) as r:
                final = r.geturl()
        except Exception:
            continue
        dom = _outlet_domain(final)
        if not dom or dom in seen or _outlet_excluded(dom, tt):
            continue
        seen.add(dom)
        out.append({"name": dom, "url": "https://" + dom + "/", "domain": dom, "article_url": final})
        _remember_outlet(dom, dom)
    return out


def news_corroboration(title, timeout=None, limit=6):
    """The distinct outlets Google News shows carrying this headline, with their own link.

    A desk feed carries one outlet by construction, so a story read from a single desk looks single-source
    even when twenty outlets have it. This asks the news search the engine already uses and counts the
    outlets it names in <source>. It returns names, not a verdict: the two-source rule stays main's, and
    what it gets is a measured list to check against.
    """
    timeout = BRIEF_TIMEOUT if timeout is None else timeout
    t = (title or "").strip()
    if not t:
        return []
    out = []
    seen = set()
    for qi, query in enumerate(_story_queries(t)):
        if qi:
            time.sleep(OUTLET_QUERY_PAUSE)
        url = ("https://news.google.com/rss/search?q=%s&hl=ar&gl=EG&ceid=EG:ar"
               % urllib.parse.quote(query))
        try:
            req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read(400000).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            # a 429 is "Google said no", not "nobody else covered it": stop asking this story
            if e.code == 429:
                break
            continue
        except Exception:
            continue
        if "<item>" not in raw:
            continue
        added = _corroborate_from(raw, t, out, seen, limit)
        if added >= limit:
            break
    return out


def _corroborate_from(raw, title, out, seen, limit):
    """Add the outlets one Google News answer names, keeping only items about this story."""
    added = 0
    for m in re.finditer(r"(?is)<item>(.*?)</item>", raw):
        if len(out) >= limit:
            break
        it_title = re.search(r"(?is)<title>(.*?)</title>", m.group(1))
        tt = ""
        if it_title:
            tt = html_mod.unescape(re.sub(r"(?s)<[^>]+>", "", it_title.group(1))).strip()
            if not tt or title_overlap(title, tt) < OUTLET_RELEVANCE:
                continue
        src = re.search(r"(?is)<source([^>]*)>(.*?)</source>", m.group(1))
        if not src:
            continue
        name = html_mod.unescape(re.sub(r"(?s)<[^>]+>", "", src.group(2))).strip()
        site = re.search(r'(?is)url=["\']([^"\']+)["\']', src.group(1))
        site_url = html_mod.unescape(site.group(1)).strip() if site else ""
        dom = _outlet_domain(site_url)
        if not name:
            continue
        if _outlet_excluded(dom, name):
            continue
        link = re.search(r"(?is)<link>(.*?)</link>", m.group(1))
        article = html_mod.unescape(link.group(1).strip()) if link else ""
        key = dom or name
        if key in seen:
            continue
        seen.add(key)
        real, why = _bing_article_url(dom, tt)
        out.append({"name": name, "url": site_url, "domain": dom,
                    "article_url": real, "article_url_reason": why})
        _remember_outlet(name, dom)
        added += 1
    return added


_MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
           "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}


def _date_in_url(url):
    """The date a publisher writes into its own path, when it writes one."""
    m = re.search(r"/(20\d\d)[/-](\d{1,2})[/-](\d{1,2})(?:[/-]|$)", url or "")
    if not m:
        m = re.search(r"/(20\d\d)-(\d{2})-(\d{2})", url or "")
    if not m:
        return None
    try:
        return datetime.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)),
                                 tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def _rss_date(body):
    """<pubDate> as a datetime. Bing writes RFC822 and this file imports no mail parser."""
    m = re.search(r"(?is)<pubDate>(.*?)</pubDate>", body or "")
    if not m:
        return None
    t = re.sub(r"\s+", " ", m.group(1)).strip()
    g = re.match(r"[A-Za-z]{3},?\s+(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})\s+(\d{1,2}):(\d{2})", t)
    if not g:
        return None
    mon = _MONTHS.get(g.group(2).lower())
    if not mon:
        return None
    try:
        return datetime.datetime(int(g.group(3)), mon, int(g.group(1)),
                                 int(g.group(4)), int(g.group(5)), tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def _count_reason(reason):
    BING_ARTICLE_STATS["reasons"][reason] = BING_ARTICLE_STATS["reasons"].get(reason, 0) + 1
    return reason


RSS_PATHS = ("/rss", "/feed", "/rss.xml", "/feed.xml", "/rss/", "/feed/")
RSS_ARTICLE_STATS = {"tried": 0, "found": 0, "feeds_ok": 0, "reasons": {}}


def _rss_article_url(domain, headline, timeout=6):
    """رابط المقال من فيد المنفذ نفسه — قبل Bing وقبل البحث.

    2027-01-02 19:55 (main): الفيد مجاني ومش بيتحجب ومش بيتحاكم، وبيرجّع آخر ٢٠–٥٠ مقال
    بالعنوان والرابط. المطابقة بتشابه الكلمات (`_article_score`) مش بتطابق حرفي.
    """
    if not domain or not headline:
        return "", "no_input"
    RSS_ARTICLE_STATS["tried"] += 1
    _best, _best_url = 0.0, ""
    _why = "no_feed"
    for _path in RSS_PATHS:
        _u = "https://%s%s" % (domain, _path)
        try:
            _req = urllib.request.Request(_u, headers={"User-Agent": BROWSER_UA,
                                                       "Accept-Language": "ar,en;q=0.8"})
            with urllib.request.urlopen(_req, timeout=timeout) as _r:
                _raw = _r.read(400000).decode("utf-8", "replace")
        except Exception as _e:  # noqa: BLE001
            _why = "http_%s" % (getattr(_e, "code", "000") or "000")
            continue
        if "<item" not in _raw and "<entry" not in _raw:
            _why = "not_a_feed"
            continue
        RSS_ARTICLE_STATS["feeds_ok"] += 1
        for _m in re.finditer(r"(?is)<(item|entry)\b.*?</\1>", _raw):
            _blk = _m.group(0)
            _t = re.search(r"(?is)<title[^>]*>(.*?)</title>", _blk)
            _l = re.search(r"(?is)<link[^>]*href=[\"']([^\"']+)[\"']", _blk) or \
                 re.search(r"(?is)<link>(.*?)</link>", _blk)
            if not _t or not _l:
                continue
            _title = html_mod.unescape(re.sub(r"(?s)<[^>]+>", "", _t.group(1))).strip()
            _link = html_mod.unescape(_l.group(1).strip())
            _sc = _title_match(headline, _title)
            if _sc > _best:
                _best, _best_url = _sc, _link
        if _best >= 0.6:
            RSS_ARTICLE_STATS["found"] += 1
            return _best_url, ""
    RSS_ARTICLE_STATS["reasons"][_why] = RSS_ARTICLE_STATS["reasons"].get(_why, 0) + 1
    return "", _why


def _bing_article_url(domain, headline, timeout=None):
    """The publisher's own article URL for this outlet and this headline, or "" and a named reason.

    2027-01-02 10:20 (main): measured on the 07:59:06Z feed, eight outlets. site:<domain> plus the
    outlet's own headline found a URL on the publisher's host eight times out of eight; five were the
    right article, one was a 2025 page, one a 2024 page, and one answered no connection at all. The two
    that were wrong passed every check except the date - which is why the date is the filter here.
    """
    if not domain or not headline:
        return "", "no_input"
    if BING_ARTICLE_STATS["tried"] >= BING_ARTICLE_BUDGET:
        return "", _count_reason("budget")
    BING_ARTICLE_STATS["tried"] += 1
    timeout = BRIEF_TIMEOUT if timeout is None else timeout
    # No quotes around the headline: a quoted query came back with zero <item> on all eight outlets,
    # while the plain form returned 12. The overlap test below does the narrowing, not the quoting.
    url = BING_NEWS_RSS % urllib.parse.quote("site:%s %s" % (domain, headline))
    try:
        req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA,
                                                   "Accept-Language": "ar,en;q=0.8"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(400000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return "", _count_reason("http_%s" % e.code)
    except Exception:
        return "", _count_reason("http_000")
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(
        hours=BING_ARTICLE_MAX_AGE_HOURS)
    reason = "no_url"
    for blk in re.finditer(r"(?is)<item>(.*?)</item>", raw):
        body = blk.group(1)
        t = re.search(r"(?is)<title>(.*?)</title>", body)
        l = re.search(r"(?is)<link>(.*?)</link>", body)
        tt = html_mod.unescape(re.sub(r"(?s)<[^>]+>", "", t.group(1))).strip() if t else ""
        link = html_mod.unescape(l.group(1)).strip() if l else ""
        if not link:
            continue
        target = (urllib.parse.parse_qs(urllib.parse.urlparse(link).query).get("url") or [""])[0]
        target = target.strip()
        if not target.startswith("http"):
            reason = "no_url"
            continue
        if _reg_domain(_outlet_domain(target)) != _reg_domain(domain):
            reason = "domain_mismatch"
            continue
        if _article_score(headline, tt) < 0.4:
            reason = "title_mismatch"
            continue
        when = _date_in_url(target) or _rss_date(body)
        if when is None:
            reason = "date_unreadable"
            continue
        if when < cutoff:
            reason = "date_mismatch"
            continue
        BING_ARTICLE_STATS["found"] += 1
        return target, ""
    return "", _count_reason(reason)
    return added


def wire_corroboration(items, wires, threshold=0.35):
    """How many separate Arabic wires carry each story, by title.

    main, 26 Dec: seven ready rows sit under "single-source" and most of them come from the wires, where
    one feed is one outlet by construction. This counts the other wires that carried the same story, so the
    claim "one outlet" can be checked instead of assumed. It records a number; it does not change why_not -
    the two-source rule is main's, and a measurement is not a licence to relax it.
    """
    rows = []
    for w in (wires or []):
        t = (w.get("title") or "").strip()
        if t and w.get("feed"):
            rows.append((w.get("feed"), t))
    if not rows:
        return 0, {}
    hits = {}
    for it in items:
        title = it.get("title_ar") or it.get("title") or ""
        if not title:
            continue
        feeds = set()
        best = 0.0
        for feed, t in rows:
            ov = title_overlap(title, t)
            if ov > best:
                best = ov
            if ov >= threshold:
                feeds.add(feed)
        if feeds:
            it["wire_outlets"] = sorted(feeds)
            it["wire_outlets_n"] = len(feeds)
            it["wire_best_overlap"] = round(best, 3)
            hits[it.get("topic_id") or title[:40]] = len(feeds)
    return sum(1 for i in items if i.get("wire_outlets_n")), hits


def _ensure_arabic_wires(path="data/trends/arabic-feeds.json", max_age_min=90):
    """The wire read is an untracked file, and a rejected push resets the tree before publishing again.

    26 Dec, measured on run 51955696756: the wire step wrote arabic-feeds.json at 14:07:59Z, the push
    was rejected, the retry ran `git reset --hard origin/main`, and the second publish read no file at
    all - the feed said "no Arabic wire read on this cycle" while nine feeds had answered 200 a minute
    earlier. The publisher now fetches the wires itself when the file is missing or old, so the order
    of the steps cannot empty the block. Bounded, and never fatal.
    """
    import subprocess
    import time
    try:
        if time.time() - os.path.getmtime(path) < max_age_min * 60:
            return True
    except Exception:
        pass
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    script = os.path.join(root, "empire-app", "tools", "trends-arabic-feeds.py")
    try:
        subprocess.run([sys.executable, script], cwd=root, capture_output=True, timeout=180)
    except Exception:
        return False
    return os.path.exists(os.path.join(root, path))


def read_arabic_wires(path="data/trends/arabic-feeds.json", top=5):
    """The Arabic wires' own read, carried into the feed so its size is visible instead of assumed.

    main, 26 Dec: more sources is the answer to a thin shortlist, and a source read that never appears in
    the feed cannot be measured. A missing file is a note, never an error.
    """
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception:
        return None
    items = d.get("items") or []
    return {"schema": d.get("schema"), "fetched_at": d.get("fetched_at"),
            "feeds": d.get("feeds"), "answered": d.get("answered"), "count": d.get("count"),
            "age_minutes": d.get("age_minutes"),
            "sources": [{k: s.get(k) for k in ("name", "status", "count", "error")}
                        for s in (d.get("sources") or [])],
            "sample": [{k: i.get(k) for k in ("feed", "title", "published_at", "age_minutes")}
                       for i in (items[:top])]}


def read_global_trends(path="data/trends/global.json", top=10):
    """What the world is searching right now, as the last global read left it.

    main, 26 Dec: the engine read news sites only and could never see a trend before it became a story;
    trends-global.py now reads Google Trends' own RSS, and this carries its rows into the feed so a page
    can show them. A missing or broken file is no feed block at all, never an error: this cannot stop a
    publish.
    """
    try:
        g = json.load(open(path, encoding="utf-8"))
    except Exception:
        return None
    rows = g.get("trends") or []
    by_geo = {}
    for r in rows:
        geo = r.get("geo") or "global"
        bucket = by_geo.setdefault(geo, [])
        if len(bucket) < top:
            bucket.append({"term": r.get("term"), "traffic": r.get("traffic"),
                           "published_at": r.get("published_at"), "age_minutes": r.get("age_minutes"),
                           "link": r.get("link")})
    return {"schema": g.get("schema"), "fetched_at": g.get("fetched_at"), "count": len(rows),
            "age_minutes": g.get("age_minutes"), "sources": g.get("sources"),
            "top_by_geo": by_geo}


def _dominant_source(items, share=0.40):
    """Name the source that supplies more than `share` of this payload's rows, or None.

    2027-01-01 (main): a feed that spins on itself reads as a thin feed - the same headlines come
    back cycle after cycle and nothing says why. The share is measured over the rows in this payload
    by the domain the row came from; above the threshold the source is named, not inferred.
    """
    from collections import Counter
    counts = Counter()
    for it in items or []:
        ds = it.get("source_domains") or []
        if isinstance(ds, str):
            ds = [ds]
        for d in dict.fromkeys([str(x) for x in ds if x]):
            counts[d] += 1
    n = len(items or [])
    if not n or not counts:
        return None
    dom, k = counts.most_common(1)[0]
    if k / float(n) <= share:
        return None
    return {"domain": dom, "rows": k, "of": n, "share": round(k / float(n), 3),
            "threshold": share,
            "top": [{"domain": d, "rows": v} for d, v in counts.most_common(5)]}


def _outlets_without_domain(items):
    """How many corroborating outlets are only a name.

    2027-01-01 (main): a second outlet with no domain is not a verified publisher, it is a string.
    Counted here so the gap is named in the report instead of hiding inside a healthy-looking count.
    """
    total = missing = 0
    for it in items or []:
        for o in (it.get("outlets") or []):
            total += 1
            if not str((o or {}).get("domain") or "").strip():
                missing += 1
    return {"entries": total, "without_domain": missing,
            "share": round(missing / float(total), 3) if total else None}


def _subjects(it_or_entry):
    """The Wikipedia subjects a story carries, folded to one form so two spellings compare equal."""
    wt = it_or_entry.get("wiki_titles") or {}
    out = set()
    # 29 Dec 06:07 (main): the engine now sends the other strong subjects the same search returned, so
    # a story carries two or three names instead of one. Same field semantics, one more source.
    extra = it_or_entry.get("wiki_entities") or []
    for v in list(wt.values() if isinstance(wt, dict) else wt or []) + list(extra or []):
        v = (v or "").strip()
        if not v:
            continue
        v = v.replace("_", " ").split("(")[0].strip()
        if len(v) >= 3:
            out.add(re.sub(r"\s+", " ", v))
    return out


# A subject that nearly every page carries cannot tie two pages together. Countries, the generic
# "Human", and year pages come up on any story at all; the list below is the floor, and the measured
# rule on top of it drops any subject that appears on more than a tenth of the pages we hold.
_GENERIC_SUBJECTS = set("""
السعودية مصر الإمارات هولندا أمريكا الولايات المتحدة روسيا الصين الهند فرنسا ألمانيا بريطانيا
المملكة المتحدة إيطاليا إسبانيا تركيا إيران إسرائيل اليابان كوريا كوريا الجنوبية كندا أستراليا
البرازيل المكسيك الأرجنتين نيجيريا جنوب أفريقيا المغرب الجزائر تونس ليبيا السودان سوريا لبنان
الأردن العراق فلسطين الكويت قطر البحرين عمان اليمن باكستان أفغانستان أوكرانيا بولندا اليونان
السويد النرويج الدنمارك فنلندا سويسرا النمسا بلجيكا البرتغال أيرلندا المجر رومانيا تشيلي بيرو
كولومبيا فنزويلا إندونيسيا ماليزيا تايلاند الفلبين فيتنام سنغافورة
Human Earth World
United States Russia China India France Germany United Kingdom Italy Spain Turkey Iran Israel
Japan South Korea Canada Australia Brazil Mexico Argentina Nigeria Netherlands Saudi Arabia Egypt
Poland Ukraine Greece Sweden Norway Denmark Finland Switzerland Austria Belgium Portugal Ireland
Indonesia Malaysia Thailand Philippines Vietnam Singapore Pakistan Afghanistan Chile Peru Colombia
""".split())
_GENERIC_SHARE = 0.10
_GENERIC_MIN_PAGES = 5
# A year page - «2023 في العلوم» - is carried by every story from that year and ties none of them.
_GENERIC_SUBJECT_RE = re.compile(r"^(?:\d{3,4}|[٠-٩]{3,4})\b")


def _is_generic_subject(sub):
    return sub in _GENERIC_SUBJECTS or bool(_GENERIC_SUBJECT_RE.match(sub))


def generic_subjects(ledger, items=None, share=_GENERIC_SHARE, min_pages=_GENERIC_MIN_PAGES):
    """The subjects that are too common to tie two pages: the fixed floor, plus the measured share.

    main, 29 Dec 06:01: one shared subject is enough, but a subject that appears on more than a tenth
    of the pages matches everything and means nothing. The fixed floor is countries and "Human"; the
    measured half only starts once enough pages carry subjects for a share to mean something.
    """
    out = set(_GENERIC_SUBJECTS)
    pool = [e for e in (ledger or {}).values() if _subjects(e)]
    if items:
        pool = pool + [i for i in items if _subjects(i)]
    if len(pool) >= min_pages:
        seen = {}
        for e in pool:
            for sub in _subjects(e):
                seen[sub] = seen.get(sub, 0) + 1
        floor = max(2, int(len(pool) * share))
        out |= {sub for sub, n in seen.items() if n > floor}
    for e in pool:
        out |= {sub for sub in _subjects(e) if _GENERIC_SUBJECT_RE.match(sub)}
    return out


# The fields that sit next to each other: a page that links only inside its own field becomes an island,
# so one of its three links may cross into a neighbouring field. main, 29 Dec 06:09.
_FIELD_NEIGHBOURS = {
    "ai": ("science",), "science": ("ai", "health"), "health": ("science",),
    "money": ("business",), "business": ("money", "engineering"), "engineering": ("cars", "business"),
    "cars": ("engineering",), "history": ("geography", "religion"), "geography": ("history",),
    "religion": ("history",), "islam": ("religion",), "aqeedah": ("religion",),
    "civilisations": ("history",),
    # The rest of the fields the engine actually emits on a live feed: 14 of them on the 03:14:34Z feed,
    # and a field with no neighbour would link only inside itself.
    "mystery": ("history", "entertainment"), "entertainment": ("kids", "mystery"),
    "kids": ("education", "entertainment"), "education": ("kids", "science"),
    "nature": ("science", "geography"), "food": ("health",),
}


_NUM_TOKEN = re.compile(r"^[0-9٠-٩]{2,}$")


def _subject_tokens(text):
    """The words of a title that can carry a subject: no stopwords, and no bare number.

    A year is not a subject. Two of the poultry row's three links shared ['2026', 'اسعار', 'الدواجن'],
    so the year was standing in for a second subject word.
    """
    return {w for w in title_tokens(text) if not _NUM_TOKEN.match(w)}


def _related_titles(a, b, subj_a=None, subj_b=None):
    """Two titles are about the same thing when they share a name or two content words.

    main, 29 Dec 08:05: the field alone produced three random links at the foot of every page - «نيك
    كانون وديون ضريبية» linked to Dubai sports investment, because both sit in the money field. Google
    reads that as noise and the reader leaves. A link is added only when the two titles share two
    content words after folding the Arabic spelling, or share a Wikipedia subject. No relation, no link.
    """
    # A year is not a subject: «2026» appears in both titles and ties nothing. Measured on the poultry
    # row, two of its three links shared ['2026', 'اسعار', 'الدواجن'] - the year was doing the work of a
    # subject word. Numbers are dropped before the comparison.
    ta, tb = _subject_tokens(a), _subject_tokens(b)
    if len(ta & tb) >= 2:
        return True
    return bool(set(subj_a or ()) & set(subj_b or ()))


def _field_links(it, ledger, cap=3, taken=(), fields=None):
    """Pages in the same field, newest first, and at most one from a neighbouring field.

    main, 29 Dec 06:09: the shared subject does not exist in the feed - a Wikipedia search on an Arabic
    headline returns country pages, and five rows out of five produced no second subject. The field does
    exist and is set on every page, so the related-stories block is built from it. Two links stay inside
    the field and the third may cross into a neighbour, so a page is never alone inside its own island.
    """
    field = it.get("field")
    if not field:
        return []
    me = it.get("page_slug")
    mine = it.get("title_ar") or it.get("title") or ""
    seen = set(taken or ())
    def pick(wanted, kind, limit):
        out = []
        pool = [e for e in (ledger or {}).values()
                if e.get("page_url") and e.get("page_slug") and e.get("page_slug") != me
                and e.get("field") in wanted and e.get("page_slug") not in seen]
        pool.sort(key=lambda e: (e.get("page_published_at") or ""), reverse=True)
        for e in pool:
            if len(out) >= limit:
                break
            # the same page can sit under two ledger keys: check inside the loop, not only on the pool
            if e.get("page_slug") in seen:
                continue
            title = e.get("page_title") or e.get("title_ar") or e.get("title")
            if not _related_titles(mine, title, _subjects(it), _subjects(e)):
                continue
            seen.add(e.get("page_slug"))
            out.append({"slug": e.get("page_slug"), "url": e.get("page_url"),
                        "title": title,
                        "published_at": e.get("page_published_at"),
                        "shared_subjects": sorted(_subject_tokens(mine) & _subject_tokens(title))[:3],
                        "field": e.get("field"), "source": kind})
        return out
    near = [f for f in (fields or _FIELD_NEIGHBOURS.get(field, ())) if f]
    same = pick((field,), "field", cap)
    # main, 29 Dec 08:05: the neighbouring field is the last resort and one link at most, and only when
    # the same field gave nothing. It was the second link on every page before this.
    if not same and near:
        same = pick(set(near), "field-adjacent", 1)
    return same


def topic_links(it, ledger, cap=3, need=1, generic=None, siblings=None):
    """Earlier pages on the same subject: one non-generic subject is enough, three links at most.

    2026-12-29 03:08 (main): the old lookup asked the ledger for the same topic_id and compared it with
    the story's own page - a function that could only ever return None, because a topic_id IS the story.
    A word-based key was measured before it was shipped and linked 1 story correctly in 4: «مخيمات غزة»
    to «مخيمات الروهينجا» through المياه and مخيمات. So the key is the subject the engine already
    resolved on Wikipedia.

    2026-12-29 06:01 (main): two shared subjects was a guess, and the first live feed proved it dead -
    seven of eight rows carry exactly one subject, so the rule could never fire and a dead feature still
    counts as working. One shared subject now, minus the generic ones. The link always points at a page
    on our own site, never at Wikipedia: the subject comes from Wikipedia, the link is ours.
    """
    # The fixed floor always applies; the caller adds the measured share on top of it.
    blocked = set(generic) if generic else set(_GENERIC_SUBJECTS)
    blocked |= {sub for sub in _subjects(it) if _GENERIC_SUBJECT_RE.match(sub)}
    mine = _subjects(it) - blocked
    if len(mine) < need:
        # No subject to go on at all: the field is the whole block, under the same two-link floor.
        _f = _field_links(it, ledger, cap)
        return _f if len(_f) >= 2 else []
    hits = []
    pool = [(tid, e, "ledger") for tid, e in (ledger or {}).items()]
    if siblings:
        pool += [("item:" + str(s.get("topic_id")), s, "batch") for s in siblings]
    for tid, e, source in pool:
        if tid == it.get("topic_id"):
            continue
        slug = e.get("page_slug")
        url = e.get("page_url")
        if not slug or not url or slug == it.get("page_slug"):
            continue
        shared = mine & (_subjects(e) - blocked)
        if len(shared) < need:
            continue
        hits.append({"slug": slug, "url": url,
                     "title": e.get("page_title") or e.get("title_ar") or e.get("title"),
                     "published_at": e.get("page_published_at"),
                     "shared_subjects": sorted(shared)[:4],
                     "source": source})
    # A page we already published first, then a page with a date, then the newest: a link to a page we
    # cannot date is the weakest link on the list, not the strongest.
    hits.sort(key=lambda h: (0 if h.get("source") == "ledger" else 1,
                             0 if h.get("published_at") else 1,
                             h.get("published_at") or ""))
    hits = hits[:cap]
    if len(hits) < cap:
        # No shared subject, or not enough of them: the field fills the rest of the block.
        hits += _field_links(it, ledger, cap - len(hits),
                             taken=[h.get("slug") for h in hits])
    # main, 29 Dec 08:05: a page with one weak link gets no section at all. A block added to look busy
    # is worse than no block: the reader learns that the links at the foot of the page mean nothing.
    return hits if len(hits) >= 2 else []


def drop_video_targets(items, path="empire-app/tools/properties.json"):
    """خاصية `kind=video` ما تاخدش صف نصّي أبدًا — بترجّع عدد اللي اترفع.

    2026-12-30 18:45 (main): إعلان وظائف اتوجّه لقناة يوتيوب عن الماء لأن `match_terms` بتاعتها
    فيها «المياه». دي مطابقة سطحية هتتكرر، مش غلطة صف واحد. الصف بيفضل زي ما هو وبيفقد الهدف بس،
    وبعدها بوابات الموقع هي اللي تقرر — مش إحنا.
    """
    try:
        props = json.load(open(path, encoding="utf-8")).get("properties") or []
    except Exception:
        return 0
    kinds = {p.get("slug"): (p.get("kind") or "") for p in props if p.get("slug")}
    dropped = 0
    for it in items:
        _hit = False
        for key in ("route_to", "target_blog"):
            slug = (it.get(key) or "").strip()
            if slug and kinds.get(slug) == "video":
                it["video_block"] = {"slug": slug, "field": key,
                                     "why": "خاصية فيديو مش هدف لصف نصّي"}
                it[key] = ""
                # needs_new_site بيتحط بس لما الصف يبقى بلا هدف خالص. صف ليه route_to سليم
                # وtarget_blog فيديو مش صف بلا هدف — بس الهدف التاني اتشال.
                if key == "route_to":
                    it["needs_new_site"] = True
                _hit = True
        if _hit:
            dropped += 1
    return dropped


def drop_non_arabic_targets(items, path="empire-app/tools/properties.json"):
    """Remove a target whose property is registered in another language; return how many were removed.

    26 Dec, main's order after the measurement: oneworld-explained is registered English and was
    being handed Arabic stories - its served page carried 3,559 Arabic characters and two English
    words. This engine writes Arabic only, so a property registered in another language is not a
    target for it, whatever the routing pass upstream said. The story keeps its row and loses its
    target, so no writer is ever handed an Arabic brief pointed at an English site.
    """
    langs = property_languages(path)
    non_arabic = {s for s, l in langs.items() if not is_arabic_language(l)}
    dropped = 0
    for it in items:
        for key in ("route_to", "target_blog"):
            slug = it.get(key)
            if slug and slug in non_arabic:
                it["language_block"] = {"slug": slug, "property_language": langs.get(slug),
                                        "field": key}
                it[key] = None
        if it.get("language_block"):
            it["needs_new_site"] = True
            dropped += 1
    return dropped


# --- the brief: what a writer needs before the first sentence -------------------------------------
# 26 Dec, main on #330: the feed carries sixteen buildable stories a cycle and none of them becomes a
# page, while the site publishes from its own editorial line. The gap is not the choosing, it is the
# research step between choosing and writing. So each shortlisted row carries the facts its source
# states, in the source's own sentences, and a three-part skeleton - extracted, never invented. This
# runs after the feed is otherwise complete and cannot stop a publish: a source that will not load
# leaves the row without a brief and the feed exactly as it was.
BRIEF_TIMEOUT = float(os.environ.get("FEED_BRIEF_TIMEOUT") or 8)
BRIEF_FACTS = int(os.environ.get("FEED_BRIEF_FACTS") or 5)
BRIEF_SECTIONS = (u"ما حدث", u"الأرقام", u"لماذا يهم")

# The speed goal main set on 26 Dec: a story should reach a brief inside an hour of the source
# publishing it. The number is only a measurement when both clocks are read from the source itself.
SPEED_TARGET_MINUTES = float(os.environ.get("FEED_SPEED_TARGET_MINUTES") or 60)
SOURCE_TIMEOUT = float(os.environ.get("FEED_SOURCE_TIMEOUT") or 8)
SOURCE_WORKERS = int(os.environ.get("FEED_SOURCE_WORKERS") or 8)
SOURCE_FETCH_MAX = int(os.environ.get("FEED_SOURCE_FETCH_MAX") or 60)
SOURCE_MIN_WORDS = int(os.environ.get("FEED_SOURCE_MIN_WORDS") or 80)
NEWS_CHECK_MAX = int(os.environ.get("FEED_NEWS_CHECK_MAX") or 20)
# main, 26 Dec: no brief without numbers. A source that states fewer than this many figures cannot
# support the page the site gate demands, so the brief is dropped and the row leaves the shortlist -
# three clean rows beat nine empty ones.
BRIEF_MIN_NUMBERS = int(os.environ.get("FEED_BRIEF_MIN_NUMBERS") or 2)
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/120.0 Safari/537.36")

# 26 Dec, main on the speed numbers: a 50-hour-old story is not a trend, it is an archive row taking a
# fresh row's place, and it is what holds the p90 at 2,993 minutes. A row older than this many hours never
# reaches the shortlist; it stays in the feed as the engine's record. The cutoff is on the source's own
# publication time, never on when we noticed. main raised it from 6 to 12 hours on 26 Dec, after a
# six-hour cutoff measured zero rows for a cycle: no rows is worse than a higher median. It is module
# level, not a local of the publish flow: the
# first version assigned it inside the flow, the speed block above that line read it through a nested
# function, and run 51901593733 died with NameError on a free variable - 20 minutes of engine work lost
# to a name that was defined 300 lines too late.
SHORTLIST_MAX_AGE_HOURS = float(os.environ.get("FEED_SHORTLIST_MAX_AGE_HOURS") or 12)


# The units a source states next to its numbers, so a figure can be carried with the thing it counts
# instead of as a bare digit. This is a lexicon, not an interpretation: what a number measures is taken
# from the words that follow it in the source's own sentence.
_UNITS = (u"%", u"٪", u"مليار", u"مليون", u"ألف", u"تريليون", u"دولار", u"جنيه", u"يورو", u"ريال",
          u"درهم", u"كيلومتر", u"كم", u"متر", u"طن", u"كيلو", u"عام", u"عامًا", u"سنة", u"سنوات",
          u"شهر", u"يوم", u"ساعة", u"دقيقة", u"قتيل", u"قتلى", u"شخص", u"نسمة", u"فدان", u"ميجاوات",
          u"جيجاوات", u"نقطة", u"مرة", u"ضعف", u"في المئة")


def number_details(sentence):
    """Each figure in a sentence with the unit and the words that follow it, taken from the sentence."""
    t = (sentence or "").translate(_AR_DIGITS).replace(u"\u066b", ".")
    out, seen = [], set()
    for m in re.finditer(r"\d[\d.,]*", t):
        value = m.group(0).strip(".,")
        if not value:
            continue
        tail = t[m.end():].split()[:5]
        unit = next((w.strip("،.:؛") for w in tail if w.strip("،.:؛") in _UNITS), None)
        measures = " ".join(w for w in tail[:3])
        key = (value, unit)
        if key in seen:
            continue
        seen.add(key)
        out.append({"value": value, "unit": unit, "measures": measures, "sentence": (sentence or "")[:240]})
    return out


def brief_from_html(raw, url=None):
    """The sentences of a source that carry numbers, longest-on-numbers first, plus its skeleton.

    A page is mostly not the article: menus, tag lists and sidebars carry numbers too, and the first
    version of this returned "i24NEWS دقيقة 1 دقيقة 1 الولايات المتحدة..." as a fact. So navigation
    and list blocks are dropped whole, the paragraphs are preferred over the page text, and a sentence
    has to read like a sentence - eight words or more, and at least three words that carry a subject.
    """
    t = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", raw or "")
    t = re.sub(r"(?is)<(nav|header|footer|aside|form|ul|ol|select)\b[^>]*>.*?</\1>", " ", t)
    paras = re.findall(r"(?is)<p\b[^>]*>(.*?)</p>", t)
    # 26 Dec: paragraphs are the article only when the article is IN paragraphs. On elbalad.news the
    # seven <p> tags are captions and related links - the story sits in divs - so the brief saw six
    # sentences and no figures at all. When the paragraphs carry less than this much text, the whole
    # cleaned page is used instead; the tag strip below still removes the markup.
    para_text = " ".join(paras)
    body = para_text if len(para_text) >= 800 else t
    body = re.sub(r"(?s)<[^>]+>", " ", body)
    body = html_mod.unescape(body)
    body = re.sub(r"\s+", " ", body)
    sentences, seen = [], set()
    for s in re.split(r"(?<=[.!\u061f\u06d4])\s+", body):
        s = s.strip()
        if not (60 <= len(s) <= 400):
            continue
        # 2026-12-28 23:10 (main): a source page is not required to be Arabic. An Arabic site writing
        # about a launch covered by space.com writes Arabic from an English page, and the Arabic-only
        # filter threw every sentence away: the Artemis row's page carried 99,752 digit characters and
        # the extractor saw none, because no sentence held an Arabic letter. The filter now tells prose
        # from chrome in either script, and each script is asked for what makes a sentence in it: three
        # subject words in Arabic, five distinct words of three letters or more in Latin text.
        arabic = bool(re.search(r"[\u0600-\u06FF]", s))
        if not arabic and not re.search(r"[A-Za-z]{3}", s):
            continue
        if len(s.split()) < 8:
            continue
        if arabic:
            if len(title_tokens(s)) < 3:
                continue
        elif len(set(w.lower() for w in re.findall(r"[A-Za-z][A-Za-z'-]{2,}", s))) < 5:
            continue
        nums = numbers_in(s)
        if not nums:
            continue
        key = s[:60]
        if key in seen:
            continue
        seen.add(key)
        sentences.append((len(nums), s))
    sentences.sort(key=lambda x: -x[0])
    facts = [s for _, s in sentences[:BRIEF_FACTS]]
    numbers, seen_n = [], set()
    for f in facts:
        for d in number_details(f):
            k = (d["value"], d["unit"])
            if k in seen_n:
                continue
            seen_n.add(k)
            numbers.append(d)
    return {"source_url": url, "facts": facts, "numbers": numbers[:12],
            "body_words": len(body.split()) if body else 0,
            "sections": list(BRIEF_SECTIONS)}


# 2026-12-28 23:10 (main): a publisher that refuses one agent is not a publisher that refuses all of
# them. Three agents now, and the third is a phone browser - some sites answer a desktop UA with 403 and
# a mobile one with the article. A source that still refuses is counted as a refused source in the
# payload, with its title and its error, so the number does not fall without anyone seeing it.
MOBILE_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
             "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")


def brief_with_retry(url, tries=3):
    """The source brief, asked of up to three agents before the source is called refused.

    A block is not always the site refusing us: some publishers answer the plain agent with 403 and a
    browser one with the article. Measured 26 Dec on gate.ahram.org.eg: 403 for every agent tried, so
    the retries are cheap insurance rather than a fix - a source that refuses all of them still ends as
    an error on the row, and the row is then counted as refused rather than dropped in silence.
    """
    last = None
    agents = (None, BROWSER_UA, MOBILE_UA)
    for i in range(max(1, min(tries, len(agents)))):
        b = brief_from_page(url, ua=agents[i])
        if not b.get("error"):
            return b
        last = b
    return last or {"source_url": url, "error": "no attempt made"}


# 27 Dec, 20:02: the fallback that was supposed to save a blocked source was returning nothing.
# Measured on the four blocked rows of the 17:30Z feed: alternate_urls gave 0 links for all four.
# The reason is in the query, not the code around it - Google News answers the exact quoted title
# with HTTP 429 (three of nine probes in one minute), the same query unquoted with 200 and 55 items,
# and the first six words with 200 and 73. And the except below swallowed the 429, so "Google said
# no" and "nobody else covered it" arrived at the caller as the same empty list. The counters say
# which one happened.
ALTERNATE_STATS = {"calls": 0, "http_429": 0, "empty": 0, "found": 0}


def alternate_urls(title, avoid_host, limit=2, timeout=None):
    """Other outlets' links for the same headline, from Google News' own search.

    main, 26 Dec: try the second source before dropping a row - most stories have more than one coverage.
    The payload carries one article URL per story and outlet names without links (#452), so the second
    coverage is found where the engine already finds its news. A blocked host is not a bad story; it is a
    host that refused one fetch.
    """
    timeout = BRIEF_TIMEOUT if timeout is None else timeout
    title = (title or "").strip()
    if not title:
        return []
    # Two queries, cheapest first: the exact title, then its first six words. Google rate-limits the
    # quoted form hardest, so an empty or refused answer from it is not the end of the search.
    queries = ['"%s"' % title, " ".join(title.split()[:6])]
    raw = None
    ALTERNATE_STATS["calls"] += 1
    for qi, query in enumerate(queries):
        url = ("https://news.google.com/rss/search?q=%s&hl=ar&gl=EG&ceid=EG:ar"
               % urllib.parse.quote(query))
        try:
            req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read(400000).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code == 429:
                ALTERNATE_STATS["http_429"] += 1
            raw = None
            continue
        except Exception:
            raw = None
            continue
        if raw and "<item>" in raw:
            break
        raw = None
    if not raw:
        ALTERNATE_STATS["empty"] += 1
        return []
    out = []
    for m in re.finditer(r"(?is)<item>(.*?)</item>", raw):
        link = re.search(r"(?is)<link>(.*?)</link>", m.group(1))
        if not link:
            continue
        u = html_mod.unescape(link.group(1).strip())
        # Google News links are news.google.com redirects that resolve to the publisher's article, so they
        # are kept: they are the only per-outlet link this feed has until #452 lands. Only a link back to
        # the host that just refused us is skipped.
        if source_host(u) == avoid_host:
            continue
        if u not in out:
            out.append(u)
        if len(out) >= limit:
            break
    if out:
        ALTERNATE_STATS["found"] += 1
    else:
        ALTERNATE_STATS["empty"] += 1
    return out


def page_published_date(url, timeout=None):
    """The date the page itself claims, from its own structured data, or None.

    main's decision, 27 Dec 20:57: the age of a story is the age of the event, not the age of the
    Arabic page that carried it. A republished four-month-old story reached the feed today as
    "2.2 hours old, ready" - ABC published it on 2026-08-09. The page states its own date in
    datePublished or article:published_time; reading it is the only way to see that.
    """
    timeout = BRIEF_TIMEOUT if timeout is None else timeout
    try:
        req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA,
                                                   "Accept": "text/html,application/xhtml+xml"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(400000).decode("utf-8", "replace")
    except Exception:
        return None
    for pat in (r'"datePublished"\s*:\s*"([^"]+)"',
                r'property=["\']article:published_time["\']\s+content=["\']([^"\']+)',
                r'content=["\']([^"\']+)["\']\s+property=["\']article:published_time'):
        m = re.search(pat, raw)
        if m:
            return m.group(1).strip()
    return None


def earliest_outlet_date(row, timeout=None):
    """The oldest publication date among the other outlets' pages for this story, or None."""
    title = row.get("title_ar") or row.get("title") or ""
    avoid = source_host(row.get("source_url") or "")
    dates = []
    for u in alternate_urls(title, avoid, limit=2, timeout=timeout):
        d = page_published_date(u, timeout=timeout)
        if d:
            dates.append((parse_dt(d) or 0, d))
    dates = [x for x in dates if x[0]]
    if not dates:
        return None
    return min(dates)[1]


def _closed_sources_path():
    return os.path.join(pub, "sources_closed.json")


def _load_closed_sources():
    """Hosts the runner cannot reach, with the date each one is worth retesting. Unreadable is empty."""
    try:
        with open(_closed_sources_path(), encoding="utf-8") as f:
            data = json.load(f) or {}
        hosts = data.get("hosts") if isinstance(data, dict) else None
        return hosts if isinstance(hosts, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _is_closed(host, closed):
    """True while the host is listed and its retest date has not come. Missing dates keep it closed."""
    try:
        e = (closed or {}).get(host)
        if not isinstance(e, dict):
            return False
        ra = parse_dt(e.get("retest_after"))
        return ra is None or NOW < ra
    except Exception:  # noqa: BLE001
        return False


def _save_closed_sources(closed):
    """Write the closed-source list back. Best effort: a failed write leaves the cycle as it was."""
    try:
        os.makedirs(pub, exist_ok=True)
        with open(_closed_sources_path(), "w", encoding="utf-8") as f:
            json.dump({"schema": "trends.closed-sources/1", "at": iso(NOW), "hosts": closed},
                      f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write("\n")
    except Exception:  # noqa: BLE001
        pass


def source_host(url):
    """The domain a URL sits on, without www - the unit a two-domain check counts in."""
    m = re.match(r"https?://([^/]+)", (url or "").strip())
    return m.group(1).lower().replace("www.", "") if m else ""


_QUOTE_LINK = re.compile(r"(https?://|www\.)")
_QUOTE_VERB = re.compile(
    r"(^|\s)(ي|ت|ن|أ|ا(?!ل))[\u0621-\u064A]{3,}"
    r"|(^|\s)(قال|أعلن|أكد|كشف|أشار|أوضح|ذكر|أضاف|بلغ|سجل|ارتفع|انخفض|وصل|قرر|أطلقت|أطلق|توقع|"
    r"حذر|نفى|أعلنت|كشفت|أشارت|ذكرت|سجلت|بلغت|ارتفعت|انخفضت|وصلت|قررت|توقعت|حذرت|نفت|أضافت)(\s|$)")
_QUOTE_CHROME = re.compile(
    r"(\s\|\s|جاري تحميل|جارٍ تحميل|No Comment|شاهد الفيديو|شاهد المزيد|شاهد أكثر|شاهد اكثر|شاهد ايضا|شاهد أيضا|"
    r"اقرأ أيضا|اقرأ ايضا|اقرأ المزيد|تابعونا|جميع الحقوق|الأكثر قراءة)")
_QUOTE_NAMED_SAID = re.compile(r"^\s*(قال|قالت)\s+[\u0621-\u064A]{3,}")
# 2027-01-01 18:25 (main): «وقال مسؤول» بعد شيل الواو بيبقى «قال مسؤول»، و`_QUOTE_NAMED_SAID`
# القديم كان بيعدّ «مسؤول» اسمًا لأنه مجرد كلمة عربية بعد «قال». اللقب مش اسم: القايمة دي
# بتفرّق «قال مسؤول» (بلا اسم) من «قال السيسي» (باسم).
_QUOTE_ROLE_WORDS = {
    "مسؤول", "مسئول", "مسؤولون", "مسئولون", "مصدر", "مصادر", "متحدث", "المتحدث",
    "ناطق", "الناطق", "بيان", "تقرير", "دراسة", "وزير", "الوزير", "رئيس", "الرئيس",
    "خبراء", "الخبراء", "باحث", "باحثون", "مسح", "مراسل", "شاهد", "شهود",
    "نقابة", "الشركة", "شركة", "مصادر", "المصادر",
}
# لقب من كلمتين بيتقري قبل اللقب المفرد: «مصادر مطلعة» · «بيان صحفي»
_QUOTE_ROLE_BIGRAMS = {"مصادر مطلعة", "مصادر مسئولة", "مصادر مسؤولة", "بيان صحفي",
                       "بيان رسمي", "مصادر رسمية", "مصادر أمنية"}
# اللي بعد اللقب لو دايب/حرف جر، يبقى اللقب واقف لوحده ومفيش اسم بعده
_QUOTE_AFTER = {
    "إن", "أن", "بأن", "إنه", "أنه", "إنها", "أنها", "إلى", "الى", "عن", "في",
    "مع", "من", "على", "لا", "لم", "لن", "قد", "كان", "كانت", "هو", "هي", "أمس",
    "اليوم", "أول", "خلال", "بعد", "قبل", "حيث", "كما", "إنما", "باسم",
}


def _quote_said_named(s):
    """«قال/قالت» + اسم. اللقب («مسؤول» · «مصدر» · «وزير») مش اسم.

    2027-01-01 18:20 (main): «قال مسؤول» مصدر غير مسمّى، و«قال الرئيس السيسي» مصدر مسمّى —
    اللقب لوحده مش اسم، واللقب اللي بعده اسم بيفضل اسمًا. فالقاعدة: لقب + حرف/دايب = بلا اسم،
    لقب + كلمة تانية = فيه اسم.
    """
    m = re.match(r"^\s*(?:قال|قالت)\s+(.+)$", s)
    if not m:
        return False
    rest = m.group(1).strip()
    toks = rest.split()
    if not toks:
        return False
    two = " ".join(toks[:2]).strip("،,.«»\"'؛:!?")
    if two in _QUOTE_ROLE_BIGRAMS:
        return False
    w = toks[0].strip("،,.«»\"'؛:!?")
    if len(w) < 3:
        return False
    if not re.search(r"[\u0621-\u064A]", w):
        return False
    if w in _QUOTE_ROLE_WORDS:
        # لقب: اسم لو اللي بعده كلمة مش دايب/حرف جر
        nxt = toks[1].strip("،,.«»\"'؛:!?") if len(toks) > 1 else ""
        if not nxt or nxt in _QUOTE_AFTER:
            return False
        return True
    return True


_QUOTE_DIAC = re.compile(r"[\u064B-\u0652\u0670]")


def pick_quote(raw):
    """A sentence that says the news, taken from the first third of the article. Numbers optional.

    2027-01-01 18:01 (main): the rule was "the first sentence carrying a number", and a quotation is
    not a number - a story with no figure in its opening sentence came out with no quote and fell out
    of the feed. Measured on the 15:47:34Z feed: 9 of 19 rows carried a quote, 10 did not.
    The order now: a real sentence (a verb, eight words or more, no link, not a bare "said"), the
    earliest one in the first 30% of the body, and a figure only breaks a tie - it is not required.
    """
    t = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", raw or "")
    t = re.sub(r"(?is)<(nav|header|footer|aside|form|ul|ol|select)\b[^>]*>.*?</\1>", " ", t)
    paras = re.findall(r"(?is)<p\b[^>]*>(.*?)</p>", t)
    para_text = " ".join(paras)
    body = para_text if len(para_text) >= 800 else t
    body = re.sub(r"(?s)<[^>]+>", " ", body)
    body = html_mod.unescape(body)
    body = re.sub(r"\s+", " ", body)
    sents = [x.strip() for x in re.split(r"(?<=[.!\u061f\u06d4])\s+", body)]
    sents = [x for x in sents if 60 <= len(x) <= 400]
    good = []
    for s in sents:
        w = s.split()
        if not (8 <= len(w) <= 30):
            continue
        if _QUOTE_LINK.search(s):
            continue
        # 2027-01-01 18:03 (main): one of five sampled quotes was the page's own headline glued to
        # its chrome - "هونغ كونغ تستقبل 2027 ... | يورونيوز جاري تحميل الفيديو No Comment فيديو."
        # A headline is not a sentence that says the news, and video pages put theirs in the body.
        if _QUOTE_CHROME.search(s):
            continue
        # 2027-01-01 18:58 (main): قاعدة «مش بادئة و» اتشالت. «و» مش علامة قطع،
        # و«وقال الرئيس الفرنسي…» جملة خبر كاملة. اللي بيمنع الجملة المقطوعة هو قاعدة
        # «قال بلا اسم» اللي تحتها، والقاعدة دي كانت بتكرّرها وترفض الحاجة الصح.
        # 2027-01-01 18:25 (main): الواو بتلزق في العربي («وقال» · «وافتتحت»)، والنجمة في
        # `_QUOTE_LEAD` كانت هتكسر كلمات عادية بتبدأ بواو («وسط» · «وزير»). الحل: شيل الواو
        # مرة واحدة، طبّق قواعد الفعل و«قال بلا اسم» على الباقي، وسيب «وسط» تبقى «سط» فمش
        # هتعدّي قاعدة الفعل لأنها مش فعل.
        _s = s
        if _s.startswith("و") and len(_s) > 1:
            _s = _s[1:].lstrip()
        _chk = _QUOTE_DIAC.sub("", _s)
        if not _QUOTE_VERB.search(_chk):
            continue
        # "قال" with nobody named is a verb with no speaker - not a quotation
        # 2027-01-01 18:30 (main): الفحص كان بيدور على «قال» لوحدها، فـ«قالت مصادر مطلعة»
        # كانت بتعدّي من غير ما تتفحص أصلًا. «قالت» بقت جوّه الشرط.
        if re.search(r"(^|\s)(قال|قالت)(\s|$)", _chk) and not _quote_said_named(_chk):
            continue
        if not re.search(r"[\u0600-\u06FF]", s) and not re.search(r"[A-Za-z]{3}", s):
            continue
        good.append(s)
    if not good:
        return None
    head = good[:max(1, int(len(sents) * 0.3))]
    for s in head:
        if numbers_in(s):
            return s
    return head[0] if head else good[0]


def source_probe(url, timeout=None):
    """What the source page itself gives: does it load, how many words, and its first numbered sentence.

    26 Dec, main: the site gate refused every row of a shortlist - two rows had no attributed quote, one
    source would not load, one body carried zero words. None of those four needed a writer to discover:
    one request per row answers all of them, and the row can be fixed or removed before it is served.
    A failed request is recorded, never raised: this can never stop a publish.
    """
    timeout = SOURCE_TIMEOUT if timeout is None else timeout
    out = {"url": url, "ok": False, "status": None, "words": 0, "quote": None,
           "quote_source": None, "host": source_host(url)}
    if not url:
        out["error"] = "no url"
        return out
    # 2026-12-29 13:04 (main): this used a bot-looking UA and took whatever came back. Measured on the
    # space.com row: the cycle saw a 421-word page and extracted zero facts, and the same URL fetched by
    # hand carries 1,844 words and five numbered sentences. A browser UA first, the phone UA when the
    # body is short - a consent wall answers a bot and serves a reader - and a body under 600 words from
    # a source that answered 200 is marked suspect instead of being counted as "no facts": a short body
    # is not a measurement, it is a fetch that did not get the article.
    raw, b, best = "", {}, {}
    # 2026-12-30 12:49 (main): an unreachable fetch was recorded on the first try and never tried again.
    # Measured today on the 08:50:11Z feed: 4 of the 13 bodyless rows were marked unreachable, and the
    # same URLs answered 200 with 335-1465 words when fetched again by hand with a browser UA. A failed
    # load is not a refused source. Three attempts, ten seconds apart, and only then is it recorded. An
    # HTTP code is never retried - the site answered, and asking again says the same thing.
    for attempt in (1, 2, 3):
        failed = None
        for ua in (BROWSER_UA, MOBILE_UA):
            try:
                # 2027-01-01 (main): the same full header set the radar now uses. Measured on the 15 URLs
                # this pass could not read: 2 answered 200 with UA + Accept alone, 7 with the whole group.
                # A path with Arabic in it is encoded first - urllib raises UnicodeEncodeError on it and
                # the row was recorded as an unreadable source.
                _u = url
                if any(ord(c) > 127 for c in _u):
                    _p = urllib.parse.urlsplit(_u)
                    _u = urllib.parse.urlunsplit((_p.scheme, _p.netloc,
                                                  urllib.parse.quote(_p.path, safe="/%:@&=+$,;~()"),
                                                  urllib.parse.quote(_p.query, safe="=&%+"), _p.fragment))
                req = urllib.request.Request(_u, headers={
                    "User-Agent": ua,
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                    "Accept-Language": "ar,ar-EG;q=0.9,en-US;q=0.8,en;q=0.7",
                    "Referer": "https://www.google.com/",
                    "Upgrade-Insecure-Requests": "1",
                    "Sec-Fetch-Dest": "document", "Sec-Fetch-Mode": "navigate",
                    "Sec-Fetch-Site": "cross-site", "Sec-Fetch-User": "?1",
                    "Cache-Control": "no-cache"})
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    raw = r.read(600000).decode("utf-8", "replace")
                    out["status"] = r.status
            except Exception as e:
                code = getattr(e, "code", None)
                out["status"] = code if isinstance(code, int) else "unreachable"
                out["error"] = "%s: %s" % (type(e).__name__, str(e)[:80])
                if isinstance(code, int):
                    return out
                failed = "unreachable"
                break
            failed = None
            try:
                b = brief_from_html(raw, url)
            except Exception:
                b = {}
            words_now = int(b.get("body_words") or 0)
            if words_now > int(best.get("body_words") or 0):
                best = b
            if words_now >= 600:
                break
            out["ua_short"] = out.get("ua_short", 0) + 1
        if failed is None or attempt == 3:
            break
        out["fetch_attempts"] = attempt
        time.sleep(10)
    b = best
    facts = b.get("facts") or []
    out["words"] = int(b.get("body_words") or 0)
    out["ok"] = bool(raw) and out["words"] > 0
    # 2026-12-29 13:27: 600 was too high. Measured on the 11:09:23Z feed it flagged 29 of 41 rows, and
    # most of them were ordinary Arabic articles of 380-564 words - a real page, called unmeasured. The
    # line that separates a failed fetch from a short article is 150 words: below it there is no article
    # on the page at all (the empty fetches measured 1, 14, 16 and 17 words), and above it the body is
    # the source's own text whatever its length. The best of the two attempts is kept, not the last.
    out["suspect"] = bool(out["ok"] and out["words"] < 150)
    # 2027-01-01 18:01 (main): the quote no longer has to carry a figure. pick_quote reads the page
    # this function already holds and returns the earliest real news sentence in its first third.
    _q = pick_quote(raw)
    if _q:
        out["quote"] = _q
        out["quote_source"] = url
    # 2027-01-01 (main): this is the only place that holds the page's HTML, so the two date signals are
    # read here and judged in the item loop, where the declared date is known. Only the signals are kept,
    # not the page: a probe result rides in memory for every row of the pass.
    if raw and _redate is not None:
        try:
            _td, _where, _snip = _redate.text_date(raw)
            _img, _imgurl = _redate.image_signal(raw, IMAGE_SEEN)
            out["text_date"] = _td.isoformat() if _td else None
            out["text_where"] = _where
            out["text_snippet"] = _snip
            out["image_date"] = _img.isoformat() if _img else None
            out["image_url"] = _imgurl
        except Exception:               # noqa: BLE001 - a page that cannot be read changes nothing
            pass
    return out


def source_verdict(probe):
    """What one probe means for the row: 'loaded', 'thin', 'drop' or 'unverified'.

    main, 26 Dec: a page has to rest on a source that answers 200 and carries at least 80 words. A source
    thinner than that cannot support a page, so the row stays in the feed and is marked thin instead of
    being handed to a writer. A page that loaded with NO body is dropped outright. A request that failed -
    a 403 from a site that blocks bots, a timeout, a DNS miss - says nothing about the story, and removing
    a real story because our fetch was refused is the mistake the dead-property check already learned not
    to make.
    """
    if not probe:
        return None
    if probe.get("status") == 200:
        words = probe.get("words") or 0
        if words <= 0:
            return "drop"
        return "loaded" if words >= SOURCE_MIN_WORDS else "thin"
    return "unverified"


def latency_minutes(event, fetched):
    """Minutes from the source's own publication time to the moment the engine saw the story.

    A negative number means the clock is impossible - the story was 'seen' before it was published,
    which is a date read wrong, not speed - so it is recorded as impossible and never averaged in.
    """
    a, b = parse_dt(event), parse_dt(fetched)
    if not (a and b):
        return None
    m = (b - a).total_seconds() / 60.0
    return round(m, 1) if m >= 0 else None


def brief_from_page(url, timeout=None, ua=None):
    """brief_from_html over one source page, or a named failure - never an exception."""
    timeout = BRIEF_TIMEOUT if timeout is None else timeout
    try:
        req = urllib.request.Request(url, headers={"User-Agent": ua or "Mozilla/5.0 (trend-engine brief)",
                                                   "Accept": "text/html,application/xhtml+xml",
                                                   "Accept-Language": "ar,en;q=0.8"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(400000).decode("utf-8", "replace")
    except Exception as e:
        return {"source_url": url, "error": ("%s: %s" % (type(e).__name__, str(e)[:100]))}
    try:
        return brief_from_html(raw, url)
    except Exception as e:
        return {"source_url": url, "error": ("parse: %s" % str(e)[:100])}


# 2026-12-29 02:12 (main): the feed's own date is not evidence. A cabinet Facebook post about 2,819 cars
# at East Port Said carried first_public_at 28/12 while the Egyptian papers ran it on 20 Dec and the
# newsroom copy was a republish - publishing that as new would break the site's own promise more than
# being late does. A story's date is now read off the source page itself where the page states one, and
# the OLDER date wins: a republish is not a date source, a social post is not a date source.
_DATE_META = (
    r'<meta[^>]+property=["\']article:published_time["\'][^>]+content=["\']([^"\']+)',
    r'<meta[^>]+name=["\'](?:publish|pubdate|date|dc\.date|article:published_time)["\'][^>]+content=["\']([^"\']+)',
    r'<meta[^>]+itemprop=["\']datePublished["\'][^>]+content=["\']([^"\']+)',
    r'"datePublished"\s*:\s*"([^"]+)"',
    r'<time[^>]+datetime=["\']([^"\']+)',
)
_SOCIAL_HOSTS = ("facebook.com", "twitter.com", "x.com", "instagram.com", "t.me", "youtube.com")


def published_at_from_html(raw, url=""):
    """The publication date the page itself states, or None. A social post states none we trust."""
    host = urllib.parse.urlparse(url).netloc.lower()
    if any(h in host for h in _SOCIAL_HOSTS):
        return None
    for pat in _DATE_META:
        m = re.search(pat, raw or "", re.I)
        if not m:
            continue
        d = parse_dt(m.group(1).strip())
        if d and 2000 < d.year < 2100:
            return d
    return None


def dup_overlap(it):
    """The measured title overlap behind the engine's duplicate verdict, or None when it carries none."""
    dc = it.get("dupcheck") or {}
    if (dc.get("verdict") or "").upper() != "CHECK":
        return None
    ov = dc.get("title_overlap")
    return ov if isinstance(ov, (int, float)) else None


def dup_blocking(it):
    """True when a story stays out of the build queue because it repeats published work."""
    if it.get("duplicate_of_published"):
        return True
    return ((it.get("dupcheck") or {}).get("verdict") or "").upper() == "TAKEN"


def dup_note(it):
    """The fact behind the verdict, so a reader sees the reason and not only the label."""
    upd = it.get("update_of")
    if upd:
        return 'update_of: %s - repeats a published page but brings a new fact (%s: %s)' % (
            upd.get("slug"), upd.get("fact_kind"), (upd.get("new_fact") or "")[:80])
    inside = it.get("belongs_inside_published")
    if inside:
        return 'belongs inside the published page %s: it already carries its follow-up, so this is an edit of that page (%s), not a new page' % (
            inside.get("slug"), (inside.get("new_fact") or "")[:80])
    rep = it.get("duplicate_of_published")
    if rep:
        return 'duplicate of a published page: titles overlap %.2f with "%s" (%s)' % (
            rep.get("overlap") or 0, (rep.get("title") or "")[:110], rep.get("published_at") or "no date")
    dc = it.get("dupcheck") or {}
    v = (dc.get("verdict") or "").upper()
    if v in ("", "CLEAR"):
        return None
    ov = dup_overlap(it)
    m = dc.get("match")
    matched = m.get("title") if isinstance(m, dict) else (m if isinstance(m, str) else None)
    if v == "CHECK":
        if ov is None:
            return "similar_to_planned: the checker matched a planned title and carried no number"
        return 'similar_to_planned: titles overlap %.2f with "%s" - a planned title, not a published one, not a block' % (
            ov, (matched or "a planned title")[:110])
    return "%s: %s" % (v.lower(), (matched or "no matched title recorded")[:110])


# 2027-01-01 09:21 (main): رابط المقال عند المنفذ التاني — المقيس إنه مش موجود في اللي بنستلمه.
# ٩٧ منفذ في الفيد، ١٠ بس عندهم article_url، و١١ عندهم رابطهم في source_urls وهو نفس المصدر.
# عيّنة ٢٠ دومين: بحث داخلي نجح في **٢ (١٠٪)** · RSS **٠** · الصفحة الرئيسية **٠** · محجوب **٤ (٢٠٪)**.
# RSS فشل مش لأن الوصول مقطوع — لأن كل منفذ بيكتب عنوانه بنفسه، فمطابقة عنوان الصف بعنوان المنفذ
# بتفشل. وروابط Google News مش قابلة للفك من غير JS (صفر data-n-au في 200KB)، وفكها = متصفح لكل
# رابط = ٩٧ متصفح في الدورة. فالمسار الوحيد العملي: بحث المنفذ نفسه، على أول منفذين في كل صف بس،
# وبسقف طلبات صريح. اللي ملقاش رابط بيفضل article_url فاضي بصراحة — مش بنخترع مصدر.
# ٢/١ ١٠:١٤ (main): السقف كان ٤٨ = ٢ × ٢٤ صف بالظبط — يعني الرقم مش سقف تكلفة، هو «منفذين لكل صف»
# متحوّل لعادة. المرشحون الحقيقيون النهاردة ٦٩ (٩٣ منفذ مسمّى − ٢٤ عندهم رابط). السقف بقى ٩٦:
# ٦٩ حاجة النهاردة، والباقي هامش للفيد لما يكبر. **والرقم اللي بيحكم على الصدق هو `outlets_untried`
# على الصف، مش الثابت ده** — أي قصور في السقف بيبان هناك.
ARTICLE_SEARCH_BUDGET = int(os.environ.get("ARTICLE_SEARCH_BUDGET") or 96)
# 2027-01-02 19:48 (main): سقف المنافذ المفحوصة في الصف. كان ٢ لصف عنده رابط، وكل منافذه لصف
# عنده صفر — والصف اللي فيه ١٥ منفذ وصفر روابط خرج كله `untried`. القياس على الفيد: ٦ من ٨٦
# منفذ بس بيرجّعوا رابط (٧٪). السقف بقى ٦، والترتيب بأولوية مش بترتيب القايمة.
ARTICLE_SEARCH_PER_ROW = int(os.environ.get("ARTICLE_SEARCH_PER_ROW") or 6)
# 2027-01-02 19:52 (main): فاصل بين استعلامات Bing، ووقف مشترك بين الصفوف على أول حجب.
BING_PAUSE = float(os.environ.get("FEED_BING_PAUSE") or 0.8)
_BING_STOPPED = [""]
ARTICLE_SEARCH_STATS = {"tried": 0, "found": 0, "blocked_attempts": 0, "blocked_domains": 0,
                        "budget": ARTICLE_SEARCH_BUDGET,
                        "note": ("search on the first two outlets of each row; the rest stay empty on purpose. "
                                 "tried/found count attempts and hits; blocked_attempts counts attempts skipped because the "
                                 "domain is on the blocklist; blocked_domains is the size of that list - the two "
                                 "were one number until 1 Jan, and a reader took the list size for a block count")}
_ARTICLE_STOP = set(("في من على الى إلى عن مع ان أن إن هذا هذه التي الذي قد كان كانت ما لا هو هي "
                    "بعد قبل بين خلال ضد حول منذ حتى او أو ثم لكن كل بعض").split())
# 2027-01-02 12:10 (main): the blocklist lived in memory only, so every cycle paid for the same
# refusals. Measured on the 09:48:55Z feed: blocked_domains 12, tried 49 - 24% of the cycle's attempts
# went to domains that had already answered 401/403/429. It is kept on disk now, and each entry expires
# after 24 hours: a refusal is a moment, not a property, so a domain that opens tomorrow is tried again.
# "blocked" here means the publisher's own search page refused - not that the publisher has no article
# (almasryalyoum.com sat on this list and carried a working article link in the same cycle). The record
# names the status, the search path and how many times the domain has been tried and refused, so a
# permanent refusal and a temporary one are told apart by a number and not by memory.
_ARTICLE_BLOCKED = {}
_ARTICLE_BLOCKED_PATH = os.path.join(pub, "state", "article-blocked.json")
_ARTICLE_BLOCKED_HOURS = float(os.environ.get("FEED_ARTICLE_BLOCK_HOURS") or 24)


def _blocked_active(dom):
    """True while this domain's refusal is still inside its 24-hour window."""
    rec = _ARTICLE_BLOCKED.get(dom) or {}
    t = parse_dt(rec.get("until"))
    return bool(t and t > datetime.datetime.now(datetime.timezone.utc))


def _article_blocked_load():
    """Read the refusals of the last 24 hours. Expired ones stay in the file for their counts."""
    global _ARTICLE_BLOCKED
    try:
        with open(_ARTICLE_BLOCKED_PATH, encoding="utf-8") as f:
            raw = json.load(f) or {}
    except (OSError, ValueError):
        _ARTICLE_BLOCKED = {}
        return _ARTICLE_BLOCKED
    _ARTICLE_BLOCKED = {d: dict(r or {}) for d, r in (raw.get("blocked") or {}).items() if d}
    return _ARTICLE_BLOCKED


def _article_blocked_save():
    """One file, one command to read it: data/trends/state/article-blocked.json."""
    if not _ARTICLE_BLOCKED:
        return 0
    now = datetime.datetime.now(datetime.timezone.utc)
    try:
        os.makedirs(os.path.dirname(_ARTICLE_BLOCKED_PATH) or ".", exist_ok=True)
        with open(_ARTICLE_BLOCKED_PATH, "w", encoding="utf-8") as f:
            json.dump({"blocked": _ARTICLE_BLOCKED, "read_at": iso(now),
                       "hours": _ARTICLE_BLOCKED_HOURS,
                       "note": ("a domain lands here when its own search page answers 401/403/429; "
                                "until is 24 hours after the last refusal, and the domain is tried again "
                                "after it. reason is the status, path is the search path that refused, "
                                "tries/fails count how often it has been attempted and refused")},
                      f, ensure_ascii=False, indent=1, sort_keys=True)
    except OSError:
        return 0
    return len(_ARTICLE_BLOCKED)


def _block_domain(domain, code, path):
    """Record one refusal with its status and the search path that refused it."""
    if not domain:
        return
    now = datetime.datetime.now(datetime.timezone.utc)
    rec = dict(_ARTICLE_BLOCKED.get(domain) or {})
    rec["reason"] = "http_%s" % code
    rec["path"] = path
    rec["until"] = iso(now + datetime.timedelta(hours=_ARTICLE_BLOCKED_HOURS))
    rec["last_refused"] = iso(now)
    rec["fails"] = int(rec.get("fails") or 0) + 1
    rec["tries"] = int(rec.get("tries") or 0) + 1
    _ARTICLE_BLOCKED[domain] = rec


_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def _article_tokens(s):
    """كلمات العنوان بعد تطبيع عربي كامل.

    2027-01-02 19:58 (main): «العنوان في الفيد مختصر أو مختلف» كانت بتخسّر ٨٨٪ من مطابقات
    الـRSS. التطبيع هنا بيشيل التشكيل والتطويل، ويوحّد أ/إ/آ→ا وى→ي وة→ه، ويوحّد الأرقام
    العربية، ويشيل «ال» البادئة.
    """
    t = re.sub(r"[\u064B-\u0652\u0640]", "", s or "")
    t = t.translate(_AR_DIGITS)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    t = re.sub(r"[^\w\u0600-\u06FF]+", " ", t).lower()
    _out = set()
    for w in t.split():
        if w.startswith("ال") and len(w) > 4:
            w = w[2:]
        if len(w) > 2 and w not in _ARTICLE_STOP:
            _out.add(w)
    return _out


def _title_match(headline, cand):
    """هل العنوانين نفس الخبر؟ — كلمات مميزة مش جملة، والأرقام وأسماء الأعلام بتوزن أكتر.

    2027-01-02 19:58 (main): ٢ كلمة مميزة مشتركة = مطابقة. رقم مشترك (٪ · مليار · مليون · عدد)
    = مطابقة لوحده. كلمة واحدة طويلة (٦+) = مطابقة قوية. النسبة بتفضل للمقارنة الرخوة.
    """
    a, b = _article_tokens(headline), _article_tokens(cand)
    if not a or not b:
        return 0.0
    shared = a & b
    if not shared:
        return 0.0
    # 2027-01-02 20:00: رقم مشترك لوحده مش مطابقة: عنوان عربي مقابل عنوان إنجليزي بيتشاركوا
    # «2027» بس. الرقم بيقوّي المطابقة لما يكون فيه كلمة مشتركة معاه.
    _words = {w for w in shared if not any(ch.isdigit() for ch in w)}
    if not _words:
        return 0.0
    if any(ch.isdigit() for w in shared for ch in w):
        return 1.0
    if len(shared) >= 2:
        return 1.0
    if len(next(iter(shared))) >= 6:
        return 0.8
    return len(shared) / float(min(len(a), len(b)))


def _article_score(title, cand):
    a, b = _article_tokens(title), _article_tokens(cand)
    if not a or not b:
        return 0.0
    return len(a & b) / float(min(len(a), len(b)))


def _search_article_url(domain, title, timeout=8):
    """The publisher's own search page, and the first link on it that matches this row's headline."""
    toks = sorted(_article_tokens(title), key=len, reverse=True)[:3]
    if not toks:
        return None
    q = urllib.parse.quote(" ".join(toks))
    for path in ("/?s=%s", "/search?q=%s", "/ar/search?q=%s", "/search/?q=%s"):
        url = "https://%s" % (domain + path % q)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0",
                                                       "Accept-Language": "ar,en;q=0.8"})
            with urllib.request.urlopen(req, timeout=timeout) as f:
                body = f.read(400000).decode("utf-8", "replace")
        except Exception as exc:
            code = getattr(exc, "code", None)
            if code in (401, 403, 429):
                _block_domain(domain, code, path.split("=")[0])
                return None
            continue
        best, best_url = 0.0, None
        for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', body, re.S):
            text = html_mod.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip()
            if len(text) < 15:
                continue
            sc = _article_score(title, text)
            if sc > best:
                best, best_url = sc, m.group(1)
        if best >= 0.4:
            return best_url
        return None
    return None


def resolve_article_urls(items, budget=None):
    """Fill article_url from the publisher's own search — first two outlets per row, capped.

    ٢/١ ١٠:١٢ (main): كل منفذ بياخد حالة باسمها. الرقم الواحد كان بيخلط تلات حاجات: منفذ اتأكدنا
    إنه ناشر الخبر · منفذ فحصناه ومالقيناش عنده · **منفذ عمرنا مافحصناهوش** (البحث بيفتح أول منفذين
    في الصف بس، والباقي «على قصد»). صف ب٩ منافذ، اتبحث في ٢، وطلعوا فاضيين، كان بيقول «صفر منافذ»
    — وهو في الحقيقة ٢ فحصهم فاضي و٧ مجاهيل. الحالة بتتكتب على المنفذ وعلى الصف، والسبب بيسمّيها.
    """
    limit = ARTICLE_SEARCH_BUDGET if budget is None else budget
    _article_blocked_load()
    _expired = {d for d in _ARTICLE_BLOCKED if not _blocked_active(d)}
    _retried = set()
    pairs = []
    skipped_blocked = 0
    # منافذ رجّعت رابط في نفس الفيد — تاريخ النجاح اللي بيحدد الأولوية.
    _known_good = {str(dd).strip().lower() for it in items
                   for dd in (it.get("corroborating_outlets") or []) if str(dd).strip()}
    for it in items:
        title = it.get("title_ar") or it.get("title") or ""
        for o in it.get("outlets") or []:
            if isinstance(o, dict) and not str(o.get("article_url") or "").strip():
                o["state"] = "untried"
        # ٢/١ ١٠:١٤ (main): الأولوية للصفوف الواقفة. صف بصفر رابط بيتفحص **كل** منافذه، وصف عنده
        # رابط أو أكتر أول اتنين كفاية — مش لأن التاني أهم، لأن الأول هو اللي واقف فعلًا. صف بـ١٢
        # منفذ وصفر رابط كان بيتفحص في ٢ ويرجع «صفر منافذ»، والعشرة الباقيين مجاهيل.
        _have = sum(1 for o in (it.get("outlets") or [])
                    if isinstance(o, dict) and str(o.get("article_url") or "").strip())
        _need_all = (_have == 0)
        n = 0
        # 2027-01-02 19:48 (main): أولوية — منفذ رجّع رابط قبل كده، وبعده منفذ مساره معروف،
        # وبعدهم الباقي. الترتيب ثابت (مرتب) عشان التشغيل يبقى قابل للتكرار.
        _outs = [o for o in (it.get("outlets") or []) if isinstance(o, dict)]

        def _rank(_o):
            _dd = str(_o.get("domain") or "").strip().lower()
            if _dd and _dd in _known_good:
                return 0
            if str(_o.get("url") or "").startswith("http"):
                return 1
            return 2
        _outs.sort(key=_rank)
        for o in _outs:
            if not isinstance(o, dict):
                continue
            if str(o.get("article_url") or "").strip():
                continue
            d = str(o.get("domain") or "").strip().lower()
            if d and _blocked_active(d):
                skipped_blocked += 1
                # 2027-01-02 19:48 (main): ٤٠٣ على صفحة بحث = «البحث مش متاح»، مش «المنفذ مش
                # متاح». الحالة اسمها الجديد، والمنفذ بيدخل مسار Bing تحت بدل ما يتشال.
                o["state"] = "search_unavailable"
            if not d or _blocked_active(d):
                continue
            if d in _expired:
                _retried.add(d)
            pairs.append((o, d, title))
            n += 1
            if not _need_all and n >= ARTICLE_SEARCH_PER_ROW:
                break
    if not pairs:
        return ARTICLE_SEARCH_STATS
    # 2027-01-02 19:52 (main): Bing الأول، والبحث جوّه المنفذ احتياطي. القياس اللي خلّى الترتيب
    # يتقلب: بحث المنافذ ٣١ محاولة → صفر رابط، Bing عدد أقل → ٤ روابط. يعني الاستراتيجية الغلط
    # كانت بتاكل المحاولات.
    # حدود الاستخدام: سقف استعلامات BING_ARTICLE_BUDGET (١٢٠)، فاصل BING_PAUSE بين كل استعلام،
    # ووقف فوري على أول 429/403/صفحة تحقق — مفيش لفّ حوالين الحجب، والبناء بيكمّل بالبحث الاحتياطي.
    _bing_done = 0
    for _o, _d, _t in list(pairs):
        if _BING_STOPPED[0]:
            break
        if BING_ARTICLE_STATS["tried"] >= BING_ARTICLE_BUDGET:
            break
        _rss, _rwhy = _rss_article_url(_d, _t)
        if _rss:
            _o["article_url"] = _rss
            _o["article_url_reason"] = ""
            _o["state"] = "verified_rss"
            ARTICLE_SEARCH_STATS["found_rss"] = ARTICLE_SEARCH_STATS.get("found_rss", 0) + 1
            continue
        _real, _why = _bing_article_url(_d, _t)
        _bing_done += 1
        if _real:
            _o["article_url"] = _real
            _o["article_url_reason"] = ""
            _o["state"] = "verified_bing"
            ARTICLE_SEARCH_STATS["found_bing"] = ARTICLE_SEARCH_STATS.get("found_bing", 0) + 1
        else:
            _o["article_url_reason"] = _why
            if str(_why).startswith(("http_429", "http_403", "captcha", "http_999")):
                _BING_STOPPED[0] = str(_why)
    ARTICLE_SEARCH_STATS["bing_first_done"] = _bing_done
    if _BING_STOPPED[0]:
        ARTICLE_SEARCH_STATS["bing_stopped"] = _BING_STOPPED[0]
        print("::warning::Bing وقف في التشغيل ده (%s) — مفيش محاولة تلفّ حوالين الحجب" % _BING_STOPPED[0])
    pairs = [p for p in pairs if not str((p[0] or {}).get("article_url") or "").strip()]
    if not pairs:
        return ARTICLE_SEARCH_STATS
    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(lambda p: _search_article_url(p[1], p[2]), pairs[:limit]))
    for (o, d, _t), url in zip(pairs[:limit], results):
        ARTICLE_SEARCH_STATS["tried"] += 1
        if url:
            o["article_url"] = url
            o["state"] = "verified"
            ARTICLE_SEARCH_STATS["found"] += 1
        else:
            o["state"] = "absent"
    # الحالات على الصف: verified = لقينا مقاله · absent = فحصناه ومالقيناش · untried = عمرنا
    # مافحصناهوش (فوق سقف المنفذين) · blocked = على لستة الحجب. المجموع = عدد المنافذ المسمّاة.
    for it in items:
        outs = [o for o in (it.get("outlets") or []) if isinstance(o, dict)]
        it["outlets_verified"] = sum(1 for o in outs if str(o.get("article_url") or "").strip())
        it["outlets_untried"] = sum(1 for o in outs if o.get("state") == "untried")
        it["outlets_absent"] = sum(1 for o in outs if o.get("state") == "absent")
        it["outlets_blocked"] = sum(1 for o in outs if o.get("state") == "blocked")
        it["outlets_search_unavailable"] = sum(1 for o in outs if o.get("state") == "search_unavailable")
    # 2027-01-01 (main): `blocked` read as "three searches were blocked" while it was the size of the
    # blocklist. Two numbers now: attempts skipped because the domain is blocked, and the list size.
    ARTICLE_SEARCH_STATS["blocked_attempts"] = skipped_blocked
    # ٢/١ ١٠:١٤ (main): العدد لوحده مايقولش حاجة. الأسماء بتتسجل — عشان تعرف إذا اللي اتحجب منفذ
    # مهم ولا نطاق ضجيج، وعشان الرقم يفضل قابل للتحقق في دورة تانية.
    ARTICLE_SEARCH_STATS["blocked_domains"] = sum(1 for d in _ARTICLE_BLOCKED if _blocked_active(d))
    ARTICLE_SEARCH_STATS["blocked_names"] = sorted(d for d in _ARTICLE_BLOCKED if _blocked_active(d))
    # 2027-01-02 12:10 (main): a domain whose window expired was tried again this cycle. retried counts
    # the ones that got a chance, retry_failed the ones that refused again - the pair is what says
    # whether a block is permanent or was a bad afternoon.
    ARTICLE_SEARCH_STATS["blocked_retried"] = len(_retried)
    ARTICLE_SEARCH_STATS["blocked_retry_failed"] = len([d for d in _retried if _blocked_active(d)])
    ARTICLE_SEARCH_STATS["blocked_saved"] = _article_blocked_save()
    ARTICLE_SEARCH_STATS["pairs_over_budget"] = max(0, len(pairs) - limit)
    ARTICLE_SEARCH_STATS["rows_with_two_outlets"] = sum(
        1 for it in items if len([o for o in (it.get("outlets") or [])
                                  if isinstance(o, dict) and str(o.get("article_url") or "").strip()]) >= 2)
    return ARTICLE_SEARCH_STATS


LINK_CHECK_BUDGET = int(os.environ.get("LINK_CHECK_BUDGET") or 120)
# 2027-01-02 03:45 (main): «الرابط شغال» يعني السيرفر جاوب على العنوان ده. ٢xx و٣xx شغال.
# ٤٠٣ و٤٠٦ و٤٢٩ = السيرفر شاف الصفحة ورفض العميل الآلي بس - الصفحة موجودة، فبتعدّ شغالة
# (اتأكدت في المتصفح: رابط alaraby بيرد ٤٠٣ على curl وبيفتح عادي). ٤٠٤ و٤١٠ و٤٥١ و٥xx
# ومفيش اتصال = مش شغال. القاعدة دي مكتوبة هنا مرة واحدة وبتتطبق على كل منفذ.
# ٢/١ ١٠:١٤ (main): ٤٠٣ في الملف ده ليها **معنيين**، والاتنين صح، ومكتوبين جانب بعض عشان محدش
# يقرا واحدة ويظنها التانية:
#   • على **رابط مقال** (`_LINK_REFUSED` تحت): الصفحة موجودة والسيرفر رفض العميل الآلي بس -> **شغالة**.
#   • على **صفحة بحث المنفذ** (`_ARTICLE_BLOCKED` فوق): المنفذ بيرفض البحث -> **يتحجب ويتشال من الدورة**.
# نفس الكود، عكس الحكم. الفرق في اللي بنطلبه: مقال موجود ولا بحث مسموح.
_LINK_REFUSED = {403, 406, 429}


# 2027-01-02 16:29 (main): the shape check below needs the page's own title and its <h2> count, and the
# status check already had the connection open. The body is kept here so the shape check costs no second
# request: 160KB per link, capped by LINK_CHECK_BUDGET links a cycle.
_LINK_BODY = {}


def _link_status(url, timeout=8):
    """HTTP status for one article url, following redirects. 0 when nothing answered."""
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Accept-Language": "ar,en;q=0.8"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            try:
                _body = r.read(160000).decode("utf-8", "replace")
            except Exception:
                _body = ""
            if _body:
                _LINK_BODY[url] = _body
            return int(getattr(r, "status", 0) or 0)
    except urllib.error.HTTPError as e:
        return int(e.code or 0)
    except Exception:
        # 2027-01-02 10:10 (main): صفر من قراءة فاشلة مش صفر. الطلب اللي ماوصلش بيرجع -1،
        # و`_link_state` بتقراها «مش عارف» مش «الرابط ميت». الغياب بيتقري غياب.
        return -1


def _link_ok(status):
    """The rule, in one place: a page the server answered for counts as working."""
    if not status:
        return False
    if 200 <= status < 400:
        return True
    return status in _LINK_REFUSED


def _root_of(url):
    """The publisher's front door for one article url: scheme + host."""
    try:
        u = urllib.parse.urlsplit(url)
        if not u.scheme or not u.netloc:
            return ""
        return "%s://%s/" % (u.scheme, u.netloc)
    except Exception:
        return ""


def _link_state(url, status=None):
    """What a failed link means: the page, or the publisher.

    2027-01-02 09:25 (main): a 503 on youm7's article turned out to be a 503 on youm7's front page too
    («الموقع تحت الصيانة»), and a 404 on parlmany's article was a 404 on the whole domain. One is a
    maintenance window that ends by itself, the other is a publisher that is gone. Counting both as a
    dead link closes sound rows during somebody else's outage and never reopens them, so the root is
    asked before the verdict:

      ok                     - the server answered for this url
      publisher_unreachable  - the front page failed the same way: temporary, the row waits
      publisher_gone         - the front page is 404/410: the domain is not there any more
      link_dead              - the front page answered and this url did not: the link itself
    """
    st = _link_status(url) if status is None else status
    if st == -1:
        return "unchecked", -1
    if _link_ok(st):
        return "ok", st
    root = _root_of(url)
    rst = _link_status(root) if root and root != url else 0
    if _link_ok(rst):
        return "link_dead", st
    if rst in (404, 410):
        return "publisher_gone", st
    if not rst or 500 <= rst < 600 or rst == 400:
        return "publisher_unreachable", st
    return "link_dead", st


STORY_MATCH_RATIO = float(os.environ.get("FEED_STORY_MATCH_RATIO") or 0.62)


def _story_key(title):
    t = re.sub(r"[^\w\u0600-\u06FF ]+", " ", (title or "").lower())
    return " ".join(t.split())


def _pool_corroborating_rows(items):
    """Two cards, one story, two outlets: the second outlet is the corroboration.

    2027-01-02 09:45 (main): measured on the 230 article-less cards, 18 of them are the same story on
    two different domains («اقتران القمر والمشتري» on akhbaar24 + sabq + fananews, «ماسي وسبيس إكس» on
    cnbcarabia + annahar). Each row counted itself single-source while the story had two independent
    outlets, and the two cards would have been two pages for one event. The rows are matched here, the
    sibling's article urls are pooled into the lead row, and every other row of the group is marked
    `duplicate_of` so the page writer makes one page, not two.
    """
    import difflib
    keys = [(it, _story_key(it.get("title_ar") or it.get("title") or "")) for it in items]
    groups, used = [], set()
    for i, (it, k) in enumerate(keys):
        if i in used or not k:
            continue
        group = [i]
        for j in range(i + 1, len(keys)):
            if j in used:
                continue
            other, ok = keys[j]
            if not ok:
                continue
            if difflib.SequenceMatcher(None, k, ok).ratio() >= STORY_MATCH_RATIO:
                group.append(j)
        if len(group) > 1:
            groups.append(group)
            used.update(group)
    pooled = 0
    for group in groups:
        rows = [items[i] for i in group]
        # the lead is the row that already has the most article links, then the newest
        rows.sort(key=lambda r: (-len([o for o in (r.get("outlets") or [])
                                       if isinstance(o, dict) and str(o.get("article_url") or "").strip()]),
                                 str(r.get("first_published") or "")))
        lead = rows[0]
        have = {(o.get("domain") or "").lower() for o in (lead.get("outlets") or []) if isinstance(o, dict)}
        for r in rows[1:]:
            for o in (r.get("outlets") or []):
                if not isinstance(o, dict):
                    continue
                u = str(o.get("article_url") or "").strip()
                d = str(o.get("domain") or "").strip().lower()
                if not u or (d and d in have):
                    continue
                lead.setdefault("outlets", []).append({"name": o.get("name") or d, "url": o.get("url") or u,
                                                       "domain": d, "article_url": u,
                                                       "same_story_from": (r.get("slug") or r.get("title_ar"))})
                if d:
                    have.add(d)
                pooled += 1
            r["duplicate_of"] = lead.get("slug") or lead.get("title_ar")
            r["duplicate_note"] = "same story as %s, matched on the headline; its outlets count for that row" % (
                lead.get("slug") or (lead.get("title_ar") or "")[:60])
        lead["same_story_rows"] = [r.get("slug") or (r.get("title_ar") or "")[:60] for r in rows[1:]]
    if groups:
        print("trends-publish: %d story groups matched, %d outlet links pooled" % (len(groups), pooled))
    return groups


_ARTICLE_PATH_BAD = (("/category/", "path_category"), ("/categories/", "path_category"),
                     ("/tag/", "path_tag"), ("/tags/", "path_tag"),
                     ("/section/", "path_section"), ("/sections/", "path_section"),
                     ("/topic/", "path_topic"), ("/topics/", "path_topic"),
                     ("/author/", "path_author"), ("/authors/", "path_author"),
                     ("/search", "path_search"), ("/listing/", "path_listing"))
ARTICLE_SHAPE_STATS = {"checked": 0, "rejected": 0, "reasons": {},
                       "note": ("checked counts the links whose shape was tested (the ones the server "
                                "answered for); rejected counts the ones that were not an article and so "
                                "do not count as a source; reasons names why: path_category / path_tag / "
                                "path_section / path_topic / path_author / path_search / path_listing / "
                                "path_paginated / path_homepage / slug_no_overlap / listing_h2 / "
                                "title_mismatch")}


def _article_path_reason(url):
    """The url's own shape, with no request: a section page is not an article."""
    p = urllib.parse.urlsplit(url or "").path.lower()
    for needle, reason in _ARTICLE_PATH_BAD:
        if needle in p:
            return reason
    if re.search(r"/page/\d+", p):
        return "path_paginated"
    if p in ("", "/"):
        return "path_homepage"
    return ""


def _article_page_reason(url, headline):
    """Why this answered link is not an article about this story, or "" when it is one.

    2027-01-02 16:29 (main): a row carried attaqa.net/category/private-files/energy-in-iraq/ as a
    source. It answers 200, so the counter took it - and a row with one real article plus one category
    page would have counted two sources. Three cheap signals, in order of certainty: the path says
    section/tag/author/search/page-N; the slug shares no word with the headline; or the page itself
    says otherwise - more than three distinct <h2> means a listing, and a <title> that shares nothing
    with the headline means a different story.
    """
    reason = _article_path_reason(url)
    if reason:
        return reason
    slug = urllib.parse.unquote((urllib.parse.urlsplit(url or "").path or "").rsplit("/", 1)[-1] or "")
    st = _article_tokens(slug.replace("-", " ").replace("_", " "))
    ht = _article_tokens(headline or "")
    if len(st) >= 3 and ht and not (st & ht):
        return "slug_no_overlap"
    body = _LINK_BODY.get(url) or ""
    if not body:
        return ""
    _t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", body)
    _pt = re.search(r"(?is)<title[^>]*>(.*?)</title>", body)
    _pt = html_mod.unescape(re.sub(r"<[^>]+>", " ", _pt.group(1))).strip() if _pt else ""
    _score = _article_score(headline, _pt) if (_pt and headline) else 1.0
    # Measured on the three links main named: a real article (mwlana) carries more than three <h2>, so
    # the count alone rejects articles. It only counts as a listing together with a title that is not
    # this story - two weak signals agreeing, not one blunt one.
    _h2 = {re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)).strip()
           for h in re.findall(r"(?is)<h2[^>]*>(.*?)</h2>", _t)}
    _h2.discard("")
    if len(_h2) > 3 and _score < 0.4:
        return "listing_h2"
    if _pt and headline and _score < 0.25:
        return "title_mismatch"
    return ""


def _shape_count(reason):
    ARTICLE_SHAPE_STATS["reasons"][reason] = ARTICLE_SHAPE_STATS["reasons"].get(reason, 0) + 1
    return reason


def _check_article_links(items, budget=None):
    """Write `article_url_status`, `article_url_state` and `article_url_ok` on every outlet that has one."""
    limit = LINK_CHECK_BUDGET if budget is None else budget
    todo = []
    for it in items:
        for o in it.get("outlets") or []:
            if not (isinstance(o, dict) and str(o.get("article_url") or "").strip()):
                continue
            # 2027-01-02 16:31 (main): a relative path is not a source. Measured on the live feed:
            # article_url held "/ai-use" (Arageek, four rows), "/2557684" (Cairo 24), "/357031"
            # (Al-Raees News) and "/الحوادث/..." (Alkhabar Live). A path has no publisher, so it is
            # rejected and named - never turned into a domain by guessing.
            if not str(o["article_url"]).strip().lower().startswith(("http://", "https://")):
                o["article_url_ok"] = False
                o["article_url_state"] = "not_an_article"
                o["article_url_reject"] = _shape_count("relative_url")
                ARTICLE_SHAPE_STATS["rejected"] += 1
                continue
            todo.append(o)
    todo = todo[:limit]
    if not todo:
        return 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        codes = list(ex.map(lambda o: _link_status(str(o["article_url"]).strip()), todo))
    states = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        states = list(ex.map(lambda p: _link_state(str(p[0]["article_url"]).strip(), p[1]),
                             zip(todo, codes)))
    _headline = {}
    for it in items:
        for o in it.get("outlets") or []:
            if isinstance(o, dict):
                _headline[id(o)] = it.get("title_ar") or it.get("title") or ""
    for o, c, (state, _st) in zip(todo, codes, states):
        o["article_url_status"] = c
        o["article_url_state"] = state
        o["article_url_ok"] = (state == "ok")
        # 2027-01-02 16:29 (main): a 200 is not a source. The shape check runs only on links the server
        # answered for, and a rejection is named on the outlet so the row can say why it lost one.
        if state == "ok":
            ARTICLE_SHAPE_STATS["checked"] += 1
            _why = _article_page_reason(str(o["article_url"]).strip(), _headline.get(id(o), ""))
            if _why:
                o["article_url_ok"] = False
                o["article_url_state"] = "not_an_article"
                o["article_url_reject"] = _shape_count(_why)
                ARTICLE_SHAPE_STATS["rejected"] += 1
    return len(todo)


_ARTICLE_AGGREGATORS = {
    "google.com", "news.google.com", "bing.com", "msn.com", "yahoo.com",
    "facebook.com", "twitter.com", "x.com", "t.co", "reddit.com", "newsbreak.com",
}


def _is_article_url(u):
    """هل الرابط ده صفحة مقال؟ التعريف اللي الحارس بيقيسه، مش تخمين."""
    try:
        _p = urllib.parse.urlparse(str(u or ""))
    except ValueError:
        return False
    if _p.scheme not in ("http", "https") or not _p.netloc:
        return False
    _path = urllib.parse.unquote(_p.path or "")
    _low = _path.lower()
    _q = (urllib.parse.unquote(_p.query or "") + " " + str(u or "")).lower()
    if not _path or _path == "/":
        return False
    if any(_x in _low for _x in ("/tags/", "/tag/", "/category/", "/section/", "/author/")):
        return False
    if "search" in _low or "?s=" in _q or "?q=" in _q or "&s=" in _q:
        return False
    if _reg_domain(_p.netloc) in _ARTICLE_AGGREGATORS:
        return False
    _segs = [_x for _x in _path.split("/") if _x]
    if len(_segs) >= 2:
        return True
    if len(_segs) == 1:
        _one = _segs[0]
        return bool(any(_ch.isdigit() for _ch in _one)) or (len(_one) >= 6 and "-" in _one)
    return False


def _final_source_truth(items):
    """A source is a link on the row, not a name in a list.

    2027-01-02 03:20 (main): measured on the 00:51:32Z feed, row
    "كيف غيّر الذكاء الاصطناعي الصحافة في 2026؟" carried outlet_count 6, outlet_count_union 4,
    outlet_count_engine 28 and single_source false - while source_urls held one link
    (alaraby.co.uk) and all six outlets had an empty article_url. The six were names the map turned
    into homepages, counted as six newsrooms that wrote the story. One link, six outlets: the row
    would have published a single-source story with "6 outlets" written on it.

    So the count is links, not names. An outlet counts when it carries an article_url; a name with
    no link is kept in `outlets_named_only` and counts for nothing. An official document counts
    only when its link is on the row - a rule that cites a document the row does not hold fails.
    The engine's number and the window's union move into `outlet_count_diag` so no second field
    competes with `outlet_count`.
    """
    _bad_links = []
    for it in items:
        urls = [str(u).strip() for u in (it.get("source_urls") or []) if str(u).strip()]
        _lead = it.get("lead_source")
        _lead_link = str((_lead or {}).get("link") or "").strip() if isinstance(_lead, dict) else ""
        if _lead_link and _lead_link not in urls:
            urls.append(_lead_link)
        _src_domains = {_reg_domain(_outlet_domain(u)) for u in urls}
        _src_domains.discard("")
        _linked, _named, _refused, _dead, _gone, _unreachable = [], [], [], [], [], []
        _unchecked = []
        _not_article = []
        for o in it.get("outlets") or []:
            if not isinstance(o, dict):
                _named.append(str(o))
                continue
            _art = str(o.get("article_url") or "").strip()
            _dom = _reg_domain(str(o.get("domain") or "") or _outlet_domain(str(o.get("url") or "")))
            if not _art:
                _named.append(o.get("name") or _dom or "")
                continue
            # 2027-01-02 03:45 (main): المنفذ بيقوّي الصف بس لما رابطه شغال. الرابط اللي
            # السيرفر رد عليه بـ٤٠٣/٤٠٦/٤٢٩ شغال (الصفحة موجودة)، واللي ٤٠٤/٥xx/مفيش اتصال مش شغال.
            if not o.get("article_url_ok"):
                _state = o.get("article_url_state") or (
                    "refused" if o.get("article_url_status") in _LINK_REFUSED else "link_dead")
                if _state == "not_an_article":
                    _not_article.append({"domain": _dom or _art,
                                         "reason": o.get("article_url_reject") or "not_an_article"})
                elif _state == "unchecked":
                    _unchecked.append(_dom or _art)
                elif _state == "refused":
                    _refused.append(_dom or _art)
                elif _state == "publisher_unreachable":
                    _unreachable.append(_dom or _art)
                elif _state == "publisher_gone":
                    _gone.append(_dom or _art)
                else:
                    _dead.append(_dom or _art)
                continue
            if _dom and _dom not in _linked:
                _linked.append(_dom)
        _src_article, _src_not_article = [], []
        for _u in urls:
            if _is_article_url(_u):
                _src_article.append(_u)
                _d2 = _reg_domain(_outlet_domain(_u))
                if _d2 and _d2 not in _linked:
                    _linked.append(_d2)
            else:
                _src_not_article.append(_u)
        it["source_urls_article"] = len(_src_article)
        it["source_urls_not_article"] = _src_not_article
        _primary = sorted({d for d in (list(_linked) + list(_src_domains)) if _is_primary_domain(d)})
        _press = [d for d in _linked if d not in _primary]
        _two_sources = (len(_press) >= MIN_OUTLETS) or (bool(_primary) and bool(_press))
        it["outlet_count_diag"] = {
            "engine": it.get("outlet_count_engine", it.get("outlet_count")),
            "union": it.get("outlet_count_union"),
            "cycle": it.get("outlet_count_cycle"),
        }
        for _k in ("outlet_count_engine", "outlet_count_union", "outlet_count_cycle"):
            it.pop(_k, None)
        it["outlet_count"] = len(_press)
        it["outlets_named_only"] = _named
        it["source_urls_n"] = len(set(urls))
        it["source_urls_domains"] = sorted(_src_domains)
        it["primary_documents"] = _primary
        it["single_source"] = not _two_sources
        # 2027-01-02 03:15 (main): صفر منافذ عندها رابط مش «مصدر واحد» - ده «مفيش تقوية أصلًا»،
        # وحالة أوحش، ومستحقة بوابة مستقلة باسمها. اللي عنده منفذ واحد برابط بيفضل يعدّي
        # واللافتة عليه، زي قرار ٢٦ ديسمبر.
        # 2027-01-02 20:05 (main): منفذين قالوا الخبر، وواحد منهم على الأقل رابطه متحقق.
        _reporting = set()
        for _o in it.get("outlets") or []:
            if not isinstance(_o, dict):
                continue
            _dd = _reg_domain(str(_o.get("domain") or "") or _outlet_domain(str(_o.get("url") or "")))
            _key = _dd or str(_o.get("name") or "").strip().lower()
            if _key:
                _reporting.add(_key)
        it["outlets_reporting"] = len(_reporting)
        it["no_corroborating_link"] = not _linked
        it["insufficient_corroboration"] = (not _linked) or (len(_reporting) < MIN_OUTLETS)
        it["corroborating_outlets"] = _linked
        it["article_links_refused"] = _refused
        it["article_links_dead"] = _dead
        it["article_links_gone"] = _gone
        it["article_links_unreachable"] = _unreachable
        it["article_links_unchecked"] = _unchecked
        it["article_links_rejected"] = _not_article
        # 2027-01-02 09:25 (main): a row whose only sources are unreachable is not refused - it is
        # waiting for a publisher to come back. The state is written so a reader can tell the two apart.
        it["waiting_on_publisher"] = bool(_unreachable or _unchecked) and not _linked and not _dead and not _gone
        if it.get("source_urls_article") and it.get("no_corroborating_link"):
            _bad_links.append(str(it.get("slug") or "?"))
        if it["insufficient_corroboration"]:
            it["insufficient_corroboration_reason"] = (
                "%d outlet%s with a working article link%s; %d refused the automated client%s; "
                "%d dead; %d gone; %d unreachable (publisher down); %d source url%s (%s); "
                "%d name%s with no link; %d verified / %d absent / %d untried (never searched) / %d blocked"
                % (len(_linked), "" if len(_linked) == 1 else "s",
                   (" (" + ", ".join(_linked) + ")") if _linked else "",
                   len(_refused), (" (" + ", ".join(_refused) + ")") if _refused else "",
                   len(_dead), len(_gone), len(_unreachable),
                   len(set(urls)), "" if len(set(urls)) == 1 else "s",
                   ", ".join(sorted(_src_domains)) or "none",
                   len(_named), "" if len(_named) == 1 else "s",
                   int(it.get("outlets_verified") or 0), int(it.get("outlets_absent") or 0),
                   int(it.get("outlets_untried") or 0), int(it.get("outlets_blocked") or 0)))
        if it["no_corroborating_link"]:
            it["no_corroborating_link_reason"] = (
                "%d outlets with an article link; %d source url%s (%s); %d name%s with no link"
                "; %d verified / %d absent / %d untried (never searched) / %d blocked"
                % (len(_linked), len(set(urls)), "" if len(set(urls)) == 1 else "s",
                   ", ".join(sorted(_src_domains)) or "none",
                   len(_named), "" if len(_named) == 1 else "s",
                   int(it.get("outlets_verified") or 0), int(it.get("outlets_absent") or 0),
                   int(it.get("outlets_untried") or 0), int(it.get("outlets_blocked") or 0)))
        if it["single_source"]:
            it["single_source_reason"] = (
                "%d outlet%s with an article link%s; %d source url%s (%s); %d name%s with no link"
                % (len(_press), "" if len(_press) == 1 else "s",
                   (" (" + ", ".join(_press) + ")") if _press else "",
                   len(set(urls)), "" if len(set(urls)) == 1 else "s",
                   ", ".join(sorted(_src_domains)) or "none",
                   len(_named), "" if len(_named) == 1 else "s"))
        _g = it.get("page_gates")
        if isinstance(_g, dict):
            _g["outlets"] = _two_sources
            it["page_gates"] = _g
            it["publishable"] = publishable_verdict(it, _g)
    _passed = sum(1 for x in items if not x.get("insufficient_corroboration"))
    _one = sum(1 for x in items if not x.get("no_corroborating_link") and int(x.get("outlets_reporting") or 0) < MIN_OUTLETS)
    _zero = sum(1 for x in items if x.get("no_corroborating_link"))
    print("source truth: عدّى %d · رسب (منفذ واحد) %d · رسب (صفر روابط) %d · الإجمالي %d"
          % (_passed, _one, _zero, len(items)))
    if _bad_links:
        print("::error::source truth: %d row(s) carry an article-shaped source_url and still say no_corroborating_link - first: %s" % (len(_bad_links), _bad_links[0]))
        sys.exit(1)

def enrich(payload):
    items = payload.get("items") or []
    # 2027-01-01 (main): an outlet can arrive as a bare name instead of a dict - a row with no source
    # URL carries the publisher's name only. Six places below read an outlet with .get(), so one string
    # in one row crashed the whole pass (twice: line 3639 then line 1293, nine runs blocked). Normalised
    # once, here, at the top of the pass, so every reader sees the same shape and the name still counts.
    for _it in items:
        _o = _it.get("outlets")
        if isinstance(_o, list) and any(not isinstance(x, dict) for x in _o):
            _it["outlets"] = [x if isinstance(x, dict) else {"name": str(x)} for x in _o]
    # 2026-12-31 13:22 (A-132): عدّاد واحد لكل صف بيخرج من الفيد بعد ما المحرك سلّمه.
    # المحرك عنده dropped_after_build؛ الناشر مالوش حاجة مقابلة، فالفجوة ٦٠ → ٢٧ كانت
    # بتتوزّع على ٣ مواضع مختلفة وواحد منها مش مكتوب. العدّاد بيعدّ، مش بيغيّر أي فلترة.
    # القايمة مغلقة: أي حاجة مش فيها تبقى "other" ولازم تفضل صفر.
    dropped_in_publish = []
    _input_items = len(items)

    def _dip(reason, it, detail=None):
        # 2027-01-01 (main): "18 stale" is three different problems and the row carried only an age.
        # Each dropped row now says when the source said it published, when the engine first saw it, and
        # whether the date was readable at all - so a slow source, a late discovery and an unreadable date
        # can be counted apart instead of guessed from a single number.
        _it = it or {}
        dropped_in_publish.append({"reason": reason,
                                   "title_ar": _it.get("title_ar"),
                                   "url": _it.get("source_url"),
                                   "detail": detail,
                                   "published_at": _it.get("published_at"),
                                   "first_seen": _it.get("story_first_seen"),
                                   "date_known": bool(_it.get("published_at")),
                                   "age_hours": _it.get("age_hours_true"),
                                   "outlets": int(_it.get("outlet_count") or 0),
                                   # 2027-01-01 (main): a row that ages out in the pool may have been routed
                                   # to a property that never publishes. Without the route on the row the
                                   # report says "stale" and hides that, so the route travels with it.
                                   "route_to": _it.get("route_to"),
                                   "route_section": _it.get("route_section"),
                                   "property_status": _it.get("property_status"),
                                   "site_status": _it.get("site_status"),
                                   # 2027-01-01 (main): "stale" was doing two jobs. The age the row had
                                   # when the engine first met it is what tells a slow source apart from a
                                   # queue that never picked it, so it travels with the row.
                                   "age_at_first_seen": _it.get("age_hours_at_first_seen")})
    rmap = radar_first_seen()
    ledger_p = os.path.join(pub, "topics.json")
    try:
        ledger = json.load(open(ledger_p, encoding="utf-8")).get("topics") or {}
    except Exception:
        ledger = {}
    hdir = os.path.join(pub, "history")
    if not ledger and os.path.isdir(hdir):
        # Seed from the snapshots still on the tree, so the ledger does not start empty and a
        # measurement can reach a topic the feed carried before the ledger existed.
        for fn in sorted(f for f in os.listdir(hdir) if f.endswith(".json")):
            try:
                old = json.load(open(os.path.join(hdir, fn), encoding="utf-8"))
            except Exception:
                continue
            for it in old.get("items") or []:
                k = topic_key(it)
                if k and k not in ledger:
                    ledger[k] = {"first_seen": old.get("generated_at"), "runs": 0}

    missing = []
    for it in items:
        it["topic_id"] = topic_key(it)
        dates = []
        for d in it.get("discovery") or []:
            sig = d.get("signal") or {}
            t = parse_dt(sig.get("published_at") or sig.get("pub_date"))
            if t:
                dates.append(t)
        it["published_at"] = iso(min(dates)) if dates else None
        it["published_at_source"] = "discovery" if dates else None
        if not dates and it.get("source_url"):
            missing.append(it)
    if missing:
        with ThreadPoolExecutor(max_workers=6) as ex:
            got = list(ex.map(lambda x: page_date(x.get("source_url")), missing[:60]))
        for it, (t, how) in zip(missing, got):
            it["published_at"] = iso(t)
            it["published_at_source"] = how

    # --- the source itself: does it load, how much text does it carry, and what does it say in numbers --
    # 26 Dec, main: the site gate refused every row of a shortlist - two rows had no attributed quote, one
    # source would not load, one body carried zero words. None of that needs a writer to discover: one
    # request per row answers all of it, and a row whose source has no body is removed here rather than
    # handed on. Bounded and unraiseable: a failed probe leaves the row exactly as it was.
    # 2027-01-01 (main): "سجّله كمصدر غير متاح من الرانر ومتلفّش عليه تاني كل دورة". A host that answers
    # nothing from the runner after the probe's three attempts is not a fetch we can retry our way out
    # of. Probing it every cycle spends a fetch slot and lands in the report as a transient error, which
    # buries a closed source inside the error count. The list is a file on the tree with a retest date
    # per host, so a source that comes back is found again instead of staying buried.
    closed_hosts = _load_closed_sources()
    closed_rows = 0
    probe_targets, probes = [], {}
    for it in items:
        u = (it.get("source_url") or "").strip()
        if u and u not in probe_targets:
            probe_targets.append(u)
    _all_probe_targets = list(probe_targets)
    probe_targets = [u for u in probe_targets if not _is_closed(source_host(u), closed_hosts)]
    if probe_targets:
        try:
            with ThreadPoolExecutor(max_workers=SOURCE_WORKERS) as ex:
                for pr in ex.map(source_probe, probe_targets[:SOURCE_FETCH_MAX]):
                    probes[pr["url"]] = pr
        except Exception:
            probes = {}
    # a retest that fails again pushes the date out instead of reopening the source on every cycle
    try:
        _retested = {source_host(u) for u in probe_targets}
        _failed = {source_host(p.get("url") or "") for p in probes.values()
                   if not isinstance(p.get("status"), int)}
        _again = sorted((_retested & _failed) & set(closed_hosts))
        if _again:
            for h in _again:
                closed_hosts[h] = dict(closed_hosts[h],
                                       retest_after=iso(NOW + datetime.timedelta(hours=24)),
                                       retests=int(closed_hosts[h].get("retests") or 0) + 1)
            _save_closed_sources(closed_hosts)
    except Exception:  # noqa: BLE001
        pass

    dropped_no_body, kept = [], []
    for it in items:
        _u = (it.get("source_url") or "").strip()
        if _u and _is_closed(source_host(_u), closed_hosts):
            # the source is closed from this runner: the row goes with the reason said out loud, and it
            # costs no fetch, so the error counters keep meaning "a fetch failed this cycle".
            it["source_verdict"] = "closed_source"
            closed_rows += 1
            _dip("source_unreachable", it, "closed_source")
            continue
        pr = probes.get(_u)
        verdict = source_verdict(pr)
        if pr:
            it["source_http"] = pr.get("status")
            it["source_verdict"] = verdict
            # 2027-01-01 (main): the dateline wins over the declared date when it is 72 hours or more
            # older, and a unique image path older than 14 days blocks the same way. An image this source
            # repeats across articles is stock and its date is ignored. Written on the item as `redated`
            # so the feed carries its own evidence, and kept in a list so a source can be read at its real
            # date next time instead of being judged by its domain.
            if _redate is not None and verdict in ("loaded", "thin"):
                try:
                    _j = _redate.judge_signals(parse_dt(it.get("published_at")),
                                               pr.get("text_date"), pr.get("text_where"),
                                               pr.get("text_snippet"),
                                               pr.get("image_date"), pr.get("image_url"))
                except Exception:       # noqa: BLE001
                    _j = None
                if _j and _j.get("redated") and _j.get("date"):
                    _declared = it.get("published_at")
                    it["redated"] = {"declared": _declared,
                                     "date": _j["date"].isoformat(),
                                     "reason": _j.get("reason"),
                                     "evidence": _j.get("evidence")}
                    it["published_at"] = iso(datetime.datetime.combine(
                        _j["date"], datetime.time(0, 0, tzinfo=datetime.timezone.utc)))
                    it["published_at_source"] = "page_" + str(_j.get("reason") or "redate")
                    REDATED.append({"source": source_host(it.get("source_url") or ""),
                                    "url": it.get("source_url"),
                                    "declared": _declared,
                                    "text_date": _j["date"].isoformat(),
                                    "where": _j.get("reason"),
                                    "evidence": _j.get("evidence"),
                                    "seen_at": iso(NOW)})
                elif _j and _j.get("evidence"):
                    it["redate_note"] = _j["evidence"]
            # main, 29 Dec 13:04: a source that answered 200 with a body under 600 words is a fetch that
            # did not get the article, not a page with no facts. It is labelled so the brief counter can
            # say "not measured" instead of "no facts", which are different problems with different fixes.
            if pr.get("suspect"):
                it["fetch_suspect"] = True
            it["body_words"] = pr.get("words") if verdict in ("loaded", "thin") else None
            # 2026-12-30 (main): اقتباس مالوش كلمة مشتركة مع عنوان الصف مش اقتباس الصف. بيتشال
            # بدل ما يظهر على الفيد، والصف بيسقط من publishable (شرطها body = quote موجود).
            if pr.get("quote") and not quote_matches_row(pr.get("quote"), it.get("title_ar")):
                # 2026-12-30 (main): اقتباس إنجليزي على عنوان عربي = ترجمة ناقصة، مش صف غلط.
                # الاقتباس بيتشال (مش هيطلع للقارئ العربي)، والصف بيفضل قابل للنشر.
                _q = pr.get("quote") or ""
                it["quote_dropped"] = ("not-arabic"
                                       if not re.search(r"[\u0600-\u06FF]", _q)
                                       and re.search(r"[\u0600-\u06FF]", it.get("title_ar") or "")
                                       else "off-topic")
                it["quote"] = None
                # 2027-01-01 (main): السبب بيسافر مع الصف، فالصفحة اللي بلا اقتباس بتقول ليه.
                it["quote_missing"] = it.get("quote_dropped")
            else:
                it["quote"] = pr.get("quote")
                # 2027-01-01 14:10 (main): the counter said 8 while 10 rows carried no quote - the two
                # extra had quote empty and no reason at all, so a reader of quote_missing never saw
                # them. Every row without a quote now says why it has none.
                if not (it.get("quote") or "").strip() and not it.get("quote_dropped"):
                    it["quote_missing"] = "no-quote-sentence"
            # 2027-01-01 (main): the branch above only runs when the fetch returned a quote, and the
            # engine sends quote_dropped with no quote at all - so quote_missing was written in a
            # branch that never ran, and the fix landed and died before the output. Measured on the
            # 06:19:01Z feed: 8 rows carried quote_dropped and 0 carried quote_missing, in latest.json
            # and in latest-full.json both. It is derived here from the row's own state instead.
            if not (it.get("quote") or "").strip() and it.get("quote_dropped"):
                it["quote_missing"] = it["quote_dropped"]
            it["quote_source"] = pr.get("quote_source")
            it["source_urls"] = [it.get("source_url")] if verdict == "loaded" else []
            it["source_domains"] = sorted({source_host(u) for u in it["source_urls"] if u})
            # 2026-12-30 12:49 (main): a source that refused every attempt is not a row the reader can
            # open, so it leaves the feed instead of staying in it marked unverified. The retry inside
            # source_probe already spent three attempts, which is the point at which "we could not read
            # it" stops being a guess about our fetch and becomes a fact about the source.
            if verdict in ("drop", "unverified"):
                dropped_no_body.append({"title_ar": it.get("title_ar"), "url": it.get("source_url"),
                                        "status": pr.get("status"), "verdict": verdict})
                _st = pr.get("status") or 0
                _dip("source_refused" if _st in (401, 403, 429, 451)
                     else ("source_unreachable" if not _st else "source_error"), it, _st)
                continue
        kept.append(it)
    if dropped_no_body:
        items = kept

    counts = {"fresh": 0, "stale": 0, "no_date": 0}
    for it in items:
        u = canon_url(it.get("source_url"))
        fs = rmap.get(u) if u else None
        how = "radar" if fs else None
        if not fs and it.get("topic_id") in ledger:
            fs, how = ledger[it["topic_id"]].get("first_seen"), "feed_ledger"
        if not fs:
            fs = (it.get("history") or {}).get("first_seen")
            how = "engine" if fs else None
        it["story_first_seen"] = fs
        it["story_first_seen_source"] = how
        cands = [t for t in (parse_dt(it.get("published_at")), parse_dt(fs)) if t]
        first = min(cands) if cands else None
        it["first_public_at"] = iso(first)
        it["story_age_hours"] = round((NOW - first).total_seconds() / 3600.0, 1) if first else None
        if not it.get("published_at") and not fs:
            it["status"] = "no_date"
        elif it["story_age_hours"] is not None and it["story_age_hours"] <= FRESH_HOURS:
            it["status"] = "fresh"
        else:
            it["status"] = "stale"
        counts[it["status"]] += 1

    # --- how fast: the source's own publication time against the moment the engine saw the story -------
    # main, 26 Dec: being first is the product, and the number that proves it is this gap, not the count
    # of stories. Both clocks are already read from the source; a negative gap is an impossible clock and
    # is counted separately instead of being averaged in.
    for it in items:
        it["event_at"] = it.get("published_at")
        it["fetched_at"] = it.get("story_first_seen")
        it["latency_minutes"] = latency_minutes(it.get("event_at"), it.get("fetched_at"))
    speed = sorted(i["latency_minutes"] for i in items if i.get("latency_minutes") is not None)
    impossible_clock = sum(1 for i in items
                           if i.get("event_at") and i.get("fetched_at")
                           and i.get("latency_minutes") is None)

    def _pct(vals, p):
        if not vals:
            return None
        k = max(1, int(round(len(vals) * p / 100.0)))
        return vals[min(k, len(vals)) - 1]

    def _event_age_hours(it):
        ev = parse_dt(it.get("event_at"))
        return round((NOW - ev).total_seconds() / 3600.0, 1) if ev else None

    live = sorted(i["latency_minutes"] for i in items
                  if i.get("latency_minutes") is not None
                  and (_event_age_hours(i) is None
                       or _event_age_hours(i) <= SHORTLIST_MAX_AGE_HOURS))
    speed_summary = {
        "target_minutes": SPEED_TARGET_MINUTES,
        "n": len(speed),
        "median_minutes": _pct(speed, 50),
        "p90_minutes": _pct(speed, 90),
        "fastest_minutes": speed[0] if speed else None,
        "slowest_minutes": speed[-1] if speed else None,
        "under_target": sum(1 for x in speed if x <= SPEED_TARGET_MINUTES),
        "impossible_clock": impossible_clock,
        "within_max_age": {"max_age_hours": SHORTLIST_MAX_AGE_HOURS, "n": len(live),
                           "median_minutes": _pct(live, 50), "p90_minutes": _pct(live, 90),
                           "under_target": sum(1 for x in live if x <= SPEED_TARGET_MINUTES)},
        "note": ("minutes from the source's own publication time to the moment the engine saw the story; "
                 "impossible_clock counts rows whose seen time is earlier than the source's own date and "
                 "is never averaged in; within_max_age is the same measure over the rows young enough "
                 "to be a trend today"),
    }

    have, by_url, by_title = site_index()
    # The trend pages this feed writes are pages too. 26 Dec, main: pages.on_site read 0 while sixteen
    # pages sat in ala-ras-kol-daqiqa/trends/ - the index only knew the editorial corpus, so the number
    # meant to answer "does this row have a page" was measuring the wrong thing.
    trend_pages = set()
    try:
        _tdir = os.path.join("ala-ras-kol-daqiqa", "trends")
        trend_pages = {d for d in os.listdir(_tdir) if os.path.isdir(os.path.join(_tdir, d))}
    except Exception:
        pass

    def _page_live(slug):
        """True only when the page builder answers 200 for this slug, on either surface it writes."""
        if not slug:
            return False
        key = str(slug)
        if key not in _page_cache:
            _page_cache[key] = page_live(key)
        return _page_cache[key]

    def trend_slug(it):
        s0 = (it.get("slug") or "").strip()
        if not s0:
            s0 = re.sub(r"[^\w\u0600-\u06FF]+", "-", (it.get("title_ar") or it.get("title") or "")).strip("-")[:70]
        return s0.strip("-")

    _page_cache = {}
    for it in items:
        page = by_url.get(canon_url(it.get("source_url"))) if it.get("source_url") else None
        if not page:
            for inst in it.get("story_instances") or []:
                u = canon_url(inst.get("url") if isinstance(inst, dict) else inst)
                page = by_url.get(u) if u else None
                if page:
                    break
        if not page:
            page = by_title.get(norm_title(it.get("title_ar") or it.get("title")))
        trend_page = None
        if not page:
            ts = trend_slug(it)
            if ts and ts in trend_pages:
                trend_page = ts
        # 2026-12-29 12:34 (main): the map is not a source of truth, and the field built from it was
        # inverted in four rows out of four - two said false with a page answering 200, two said false
        # with no page at all. The page builder writes ala-ras-kol-daqiqa/trends/<trend_slug>/, so that
        # address is asked directly and only a 200 counts. A field that lies is worse than no field.
        # 2026-12-30 15:14 (main): the row's slug and the page builder's slug are not the same string -
        # harry-potter-hbo-46-8m-premiere-record answered 200 while the row carried the Arabic title as
        # its slug, so the HEAD asked an address nobody wrote and the field said false. Both candidates
        # are asked; a 200 from either is the truth.
        # 2027-01-01 (main): المرشح الرابع هو اسم المولّد نفسه. المولّد بيكتب الصفحة الجديدة
        # بحروف لاتينية، والمرشحين التلاتة اللي فوق كلهم عربي — فالصفحة الحيّة كانت بتتقرا False.
        _bslug = None
        _bs = builder_slug(it)
        if _bs:
            try:
                _bslug = _bs(it)
            except Exception:  # noqa: BLE001
                _bslug = None
        _cand = page or trend_page or _bslug or trend_slug(it)
        _alts = [x for x in (_cand, it.get("page_slug"), trend_slug(it), _bslug) if x]
        _live = None
        for _x in dict.fromkeys(_alts):
            if _page_live(_x):
                _live = _x
                break
        it["page_exists"] = bool(_live)
        if _live:
            _cand = _live
        it["page_slug"] = _cand
        it["page_exists_editorial"] = bool(page)
        if trend_page:
            it["page_kind"] = "trend"
            # 2026-12-29 14:19 (main): an Arabic path sent raw comes back 400 from Pages every time; the
            # address in the feed is quoted so a reader, a checker and a link all get the same answer.
            it["page_url"] = ("https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/trends/%s/"
                              % urllib.parse.quote(str(trend_page)))
        else:
            it["page_url"] = ("https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/%s/" % page) if page else None
    # 2026-12-30 17:25 (main): الصف الجديد مبياخدش page_url — الحقل فوق بيتحسب للصفحات اللي
    # موجودة خلاص (page/trend_page)، والصف اللي لسه هيتنشر بيفضل None، فيطلع «جاهز للنشر» وبلا رابط.
    # المقيس على الفيد الحقيقي 17:18: 19 صف، 19 ليهم page_slug، وواحد بس ليه page_url.
    # التجميع هنا: page_slug + route_to → page_url، والخريطة من site-registry.json (section → url)
    # لأنها الملف الوحيد اللي فيه عناوين الخصائص المقيسة. خاصية مش في الخريطة = مفيش رابط (مش
    # رابط مخترع)، والسبب بيتكتب في page_url_reason عشان الفجوة تبان مش تتخفي.
    # خصائص بتتخدم على github.io ومش في site-registry.json (الملف بيغطي صفحات الريبو ده بس).
    # القياس 30/12 17:18 بـHEAD: github.io/<slug>/ = 200 · blogspot = 200/204. الخاصة اللي
    # بتتخدم على blogspot مش هنا عن قصد: عنوان البوست هناك /YYYY/MM/<slug>.html، مش /<slug>/،
    # فتجميعه من الـslug هيطلع رابط غلط — وده أسوأ من None.
    # خصائص بتتخدم على blogspot — القياس 30/12 17:18: github.io/<slug>/ = 404 وblogspot = 200/204.
    # 2027-01-01 04:10 (main): mostaqbal-alalam بلوج حيّ (blogspot = 200، مقيس 20:08) وكان
    # غايب من السيت دي ومن `_NO_SITE` في نفس الوقت، فصفوفه كانت بتموت بلا مسار نشر. اتضاف هنا
    # تحضيرًا، والنشر مقفول عليه بالثابت اللي تحت.
    _BLOG_HOSTS = {"arabeytak", "alamaq-albihar", "hekayat-alnojoom", "little-hearts-world-tv",
                   "matbakh-elbait", "simple-science-explained", "mostaqbal-alalam"}
    _EXTRA_BASES = {
        "architecture-engineer": "https://msalah3003-blip.github.io/architecture-engineer/",
        "thikaa": "https://msalah3003-blip.github.io/thikaa/",
    }
    _bases = dict(_EXTRA_BASES)
    try:
        _reg = json.load(open(os.path.join(HERE, "..", "data", "site-registry.json"), encoding="utf-8"))
        for _s in (_reg.get("sections") or []):
            _name, _url = _s.get("section"), _s.get("url")
            if _name and _url and "/" not in str(_name):
                _bases[str(_name)] = str(_url)
    except Exception as _e:
        print("trends-publish: مفيش site-registry.json (%s) — مش هيتجمّع أي page_url" % _e)
    for it in items:
        if it.get("page_url"):
            continue
        _slug = it.get("page_slug")
        _route = (it.get("route_to") or "").strip()
        if not _slug:
            continue
        _base = _bases.get(_route)
        if not _base:
            # 2026-12-30 17:25: خصائص blogspot: عنوان البوست /YYYY/MM/<slug>.html ومش قابل
            # للتجميع من الـslug. والمقيس إن مسار النشر في trends-publish.py مابيندهش blogger.py
            # خالص، فمفيش رد نشر يتقرا منه العنوان. الرابط يفضل None والسبب مكتوب.
            it["page_url_reason"] = (
                "خاصية blogspot: العنوان مش قابل للتجميع من الـslug ومفيش مسار نشر بيرجّعه (%s)"
                % _route if _route in _BLOG_HOSTS else
                "route_to مش خاصية معروفة (%s)" % (_route or "فاضي"))
            continue
        # 2027-01-01 14:10 (main): the URL was assembled as base + "/" + slug + "/" and the builder
        # writes trend pages under base + "/trends/" + slug + "/". Measured on the 11:25:30Z feed: 7
        # of the 13 publishable rows carried a page_url, all 7 answered 404, and one of them had a
        # live page at /trends/<slug>/ answering 200. A guessed path in the record is worse than an
        # empty one: the empty makes the next reader ask, the guess makes it trust.
        _qs = urllib.parse.quote(str(_slug))
        _try = ["%s/trends/%s/" % (_base.rstrip("/"), _qs), "%s/%s/" % (_base.rstrip("/"), _qs)]
        it["page_url"] = None
        it["page_url_tried"] = _try
        for _u in _try:
            try:
                _rq = urllib.request.Request(_u, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
                if urllib.request.urlopen(_rq, timeout=8).status == 200:
                    it["page_url"] = _u
                    it["page_url_reason"] = "answered 200"
                    break
            except Exception as _ex:  # noqa: BLE001
                if getattr(_ex, "code", None) == 200:
                    it["page_url"] = _u
                    it["page_url_reason"] = "answered 200"
                    break
        if not it["page_url"]:
            it["page_url_reason"] = "المسارين ردوا غير ٢٠٠ — مفيش رابط مسجّل"
    # 2026-12-30 17:30 (main): الخصائص الستة اللي على blogspot مفيش ليهم مسار نشر في الكود.
    # المسار في empire-app/tools/blogspot_publish.py، والسجلات في
    # empire-app/data/blogspot-records/<property>/<slug>.json (مجلد لكل خاصية، مش editorial).
    # **مقفول افتراضيًا**: من غير BLOGSPOT_PUBLISH=1 مفيش بوست بيتنشر.
    _bs_on = (os.environ.get("BLOGSPOT_PUBLISH") or "").strip() == "1"
    _bs_token = os.environ.get("BLOGGER_ACCESS_TOKEN")
    # 2026-12-30 18:32 (main): المفتاح بيتفتح خاصية واحدة كل مرة. BLOGSPOT_PUBLISH_ONLY لستة
    # أسماء خصائص مفصولة بفاصلة — أي خاصية مش فيها ما بتتنشرش حتى لو المفتاح العام مفتوح.
    # من غيرها السلوك زي ما كان بالظبط.
    _bs_only = [s.strip() for s in (os.environ.get("BLOGSPOT_PUBLISH_ONLY") or "").split(",") if s.strip()]
    # 2027-01-01 04:10 (main): وقف على البلوج لحد ٦ يناير ٢٠٢٧. الحماية هنا مش في الوركفلو،
    # لأن `BLOGSPOT_PUBLISH_ONLY` فاضي معناه «كل الخصائص» مش «مفيش حاجة» — فلو المفتاح العام
    # اتفتح والتوكن موجود، الخاصية دي كانت هتتنشر في أول دورة. الثابت ده بيتقرأ قبل أي شرط تاني،
    # فمهما كانت المتغيرات، mostaqbal-alalam ما بيتنشرش. يتشال بقرار من main بس — مش بتاريخ
    # بيمشي لوحده، عشان ما يحصلش نشر وأحد مش واخد باله.
    _BLOGSPOT_HOLD = {"mostaqbal-alalam"}
    try:
        from blogspot_publish import publish_one as _bs_publish, record_path as _bs_record_path
    except Exception as _e:
        _bs_publish = None
        print("trends-publish: blogspot_publish مش متاح (%s)" % _e)
    if _bs_publish:
        for it in items:
            _route = (it.get("route_to") or "").strip()
            if _route not in _BLOG_HOSTS or it.get("page_url") or not it.get("page_slug"):
                continue
            if _route in _BLOGSPOT_HOLD:
                it["blogspot_status"] = "held"
                it["blogspot_hold"] = "موقوف بقرار main لحد 2027-01-06"
                continue
            if _bs_only and _route not in _bs_only:
                it["blogspot_status"] = "not_selected"
                continue
            _rec_path = _bs_record_path(_route, it.get("page_slug"))
            if not os.path.exists(_rec_path):
                it["blogspot_status"] = "no_record"
                it["page_url_reason"] = "مفيش سجل في %s — مفيش حاجة تتنشر" % _rec_path
                continue
            try:
                _rec = json.load(open(_rec_path, encoding="utf-8"))
            except Exception as _e:
                it["blogspot_status"] = "bad_record"
                it["page_url_reason"] = "السجل مش مقروء (%s)" % str(_e)[:60]
                continue
            _res = _bs_publish(_rec, _route, _bs_token, publish=_bs_on)
            it["blogspot_status"] = _res.get("status")
            if _res.get("url"):
                it["page_url"] = _res["url"]
            elif _res.get("reason"):
                it["page_url_reason"] = _res["reason"]
    # --- when the world first published it, and whether that is new ---------------------------------
    # 25 Dec, P-003 from the competitor agent: the feed read as if a story were new because the engine
    # had only just seen it. first_seen and runs say when WE met the story, never when the world did.
    # first_published is the earliest publication date we can actually see (the outlet's own page date
    # or the earliest feed pubDate), and freshness is decided from it alone: new under 48 hours, stale
    # at or past it, and unverified when there is no date at all - an undated story is not new, and
    # saying so is better than a number nobody can stand behind.
    STALE_HOURS = float(os.environ.get("FEED_STALE_HOURS") or 48)
    freshness_counts = {"new": 0, "stale": 0, "unverified": 0}
    for it in items:
        it["first_published"] = it.get("first_public_at")
        age = it.get("story_age_hours")
        if it.get("first_published") is None:
            it["freshness"] = "unverified"
        elif age is not None and age > STALE_HOURS:
            it["freshness"] = "stale"
        else:
            it["freshness"] = "new"
        freshness_counts[it["freshness"]] += 1

    # --- an English property is not a target for Arabic copy ------------------------------------------
    # The story keeps its row and loses its target; see drop_non_arabic_targets. Nothing here can stop a
    # publish: it only removes a wrong target.
    drop_non_arabic_targets(items)
    # نفس المكان ونفس المنطق: الهدف الغلط بيتشال قبل بوابات الموقع، عشان الصف يبقى متاح لها.
    print("video targets dropped: %d" % drop_video_targets(items))

    # --- a story's date is read from the page, and the older date wins ---------------------------------
    STALE_HOURS = float(os.environ.get("FEED_STALE_HOURS") or 12)
    stale_story = []
    stale_unverified_rows = []
    stale_checked = 0
    stale_unverified = 0
    _dated = [it for it in items
              if it.get("source_url")
              and (it.get("story_age_hours") is None or it.get("story_age_hours") <= STALE_HOURS)]
    if _dated:
        def _one(it):
            try:
                req = urllib.request.Request(it["source_url"], headers={
                    "User-Agent": BROWSER_UA, "Accept": "text/html,application/xhtml+xml",
                    "Accept-Language": "ar,en;q=0.6"})
                with urllib.request.urlopen(req, timeout=SOURCE_TIMEOUT) as r:
                    raw = r.read(300000).decode("utf-8", "replace")
                return it, published_at_from_html(raw, it["source_url"])
            except Exception:  # noqa: BLE001
                return it, None
        with ThreadPoolExecutor(max_workers=SOURCE_WORKERS) as _ex:
            for it, src_date in _ex.map(_one, _dated):
                stale_checked += 1
                feed_date = parse_dt(it.get("first_public_at")) or parse_dt(it.get("published_at"))
                # 2026-12-29 03:02 (main): the feed's own date is not a substitute for the page's. A row
                # whose page states no date - a social post, a 403, a page that simply carries none - has
                # an unknown age, and an unknown age does not publish. Measured on the 00:14Z feed: of 35
                # rows with a source, 26 state a date, 6 refuse the fetch, 2 state none and 1 is social,
                # so six rows inside the window would stop under this rule and twenty-six still publish.
                if src_date is None:
                    older = None
                else:
                    older = min([d for d in (src_date, feed_date) if d])
                if not older:
                    # 2026-12-29 02:13 (main): unverified is not a pass. A story whose every source is
                    # a social post or a 403 has an unknown age, and an unknown age does not go out as
                    # breaking news: silence about a story beats a story of unknown age. Seven of the
                    # thirty-five rows on the 23:50Z feed were in this state.
                    stale_unverified += 1
                    it["why_not"] = "stale_unverified"
                    # 2026-12-30 (main): المكان مش حالة. الحالة تروح `exclusion`، والـroute_to
                    # بيفضل فاضي - الصف ده مش بينشر أصلًا فمالوش مكان.
                    it["exclusion"] = "stale_unverified"
                    it["route_to"] = ""
                    it["needs_new_site"] = False
                    stale_unverified_rows.append({"title_ar": (it.get("title_ar") or "")[:60],
                                                  "source_url": it.get("source_url")})
                    continue
                it["source_published_at"] = iso(src_date) if src_date else None
                it["age_hours"] = round((NOW - older).total_seconds() / 3600.0, 1)
                if it["age_hours"] > STALE_HOURS:
                    it["why_not"] = "stale_story"
                    it["stale_hours"] = it["age_hours"]
                    it["stale_from"] = "source_page" if (src_date and older == src_date) else "feed"
                    it["exclusion"] = "stale"
                    it["route_to"] = ""
                    it["needs_new_site"] = False
                    stale_story.append({"title_ar": (it.get("title_ar") or "")[:60],
                                        "age_hours": it["age_hours"], "from": it["stale_from"],
                                        "source_url": it.get("source_url")})
    print("stale gate: checked %d, stale %d, unverified %d" % (stale_checked, len(stale_story), stale_unverified))

    # --- our own site is a target too -----------------------------------------------------------------
    # main, 26 Dec: 28 cycles, 189 stories, 27 routing targets and not one story ever routed to
    # ala-ras-kol-daqiqa. The site's own sections were read off the served page rather than guessed -
    # تقنية · اقتصاد · علوم · عالم · مصر · ثقافة · رياضة · أديان - and each engine field is mapped to the
    # section it belongs in. This claims only rows nobody else can take: a story that already has a
    # property keeps it, because taking one away from another property is a decision for the estate, not
    # for the publisher.
    ROUTE_SITE = os.environ.get("FEED_ROUTE_SITE") or "ala-ras-kol-daqiqa"
    ROUTE_SITE_FIELDS = {
        "tech": "tech", "technology": "tech", "ai": "tech", "space": "science", "science": "science",
        "nature": "science", "health": "science", "world": "world", "geography": "world",
        "money": "money", "business": "money", "economy": "money", "cars": "money", "home": "money",
        "egypt": "egypt", "culture": "culture", "mystery": "culture", "food": "culture",
        "sport": "sport", "faith": "faith", "religion": "faith",
        # 2026-12-31 11:10 (main): travel and education are in. The old note parked them because the
        # first two rows they would have claimed did not belong under ثقافة - that is a rule for a
        # niche property, and this is a news site whose job is to cover every field. The gates are
        # unchanged: a thin source is refused by CLEAN_MIN_WORDS / CLEAN_MIN_FACTS like any other row.
        "travel": "world", "education": "culture",
    }
    # The payload marks a story with no property by the literal string "needs a new property", not by an
    # empty route - five rows carried it on the 04:59Z feed. Both spellings mean the same thing here.
    NO_PROPERTY = {"", "needs a new property"}
    # 2026-12-30 21:54 (main): البانّي بقى موجود — `empire-app/tools/trends-pages.py`،
    # و`PROPERTY_SITES["akhbar"]` = https://msalah3003-blip.github.io/akhbar/trends/،
    # و`use_property("akhbar")` بيوجّه OUTDIR على `akhbar/trends` (مقيس: الصفحة الرئيسية
    # /akhbar/trends/ بترد 200). فالسِت بقت فاضية: صفوف akhbar بتروح للكاتب بدل ما تتحبس.
    # الكود اللي تحت بيفضل موجود لأي خاصية جديدة تطلع من غير بانّي — ساعتها اسمها بيتحط هنا
    # والتوجيه بيرجع للموقع الرئيسي لحد ما بانّيها يتبني، ومكانها الأصلي بيتسجّل في route_was.
    NO_BUILDER_SITE_PROPS = set()
    for it in items:
        if (it.get("route_to") or "").strip() not in NO_BUILDER_SITE_PROPS:
            continue
        it["route_was"] = it.get("route_to")
        it["route_to"] = ROUTE_SITE
        it["route_section"] = ROUTE_SITE_FIELDS.get((it.get("field") or "").strip().lower())
        it["route_source"] = "site:no-builder-fallback"
        it["needs_new_site"] = False
    routed_to_site = 0
    for it in items:
        if it.get("exclusion"):
            continue
        if (it.get("route_to") or "").strip().lower() not in NO_PROPERTY:
            continue
        section = ROUTE_SITE_FIELDS.get((it.get("field") or "").strip().lower())
        if not section:
            continue
        it["route_to"] = ROUTE_SITE
        it["route_section"] = section
        it["route_source"] = "site:field-no-property"
        it["needs_new_site"] = False
        routed_to_site += 1

    # --- the site takes the cycle's strongest stories, not what is left over ------------------------
    # main, 2026-12-29 01:07: three feed cycles carried 48 unique stories, six reached the site, and none
    # of the six was the site's own subject: two flagged target_blog "حكايات النجوم", two health rows
    # bound for clinics, a children's drawing exhibition, one entertainment row with no source. In the
    # same cycles the digital stories went to blogs - $243m bitcoin to ashum, 25,000 Vodafone customers
    # to thughrat, a million drones to akhbar, a 25-outlet science story to simple-science. A blog taking
    # a strong story buys little; the site taking it builds the authority we are trying to index. So the
    # top five by score route to the site every cycle whatever their target_blog says, and the story that
    # was taken from a property is recorded with where it was going, so the move is visible and not a
    # silent rewrite.
    SITE_TOP_N = int(os.environ.get("FEED_SITE_TOP_N") or 5)
    site_taken = []
    # 2026-12-29 02:00: the first version asked for why_not == "ready" here, and the payload came back
    # with site_taken empty on a feed that held 24 ready rows - the flag is not settled this early in the
    # flow, so the filter emptied the list and the rule never fired. The rule is about score and routing,
    # not about the readiness flag: excluded rows stay excluded, a row already on the site stays there,
    # and the rest are ordered by score.
    _cands = [it for it in items
              if (it.get("route_to") or "").strip().lower() not in ("", "needs a new property")
              and (it.get("route_to") or "") != ROUTE_SITE
              and not str(it.get("route_to") or "").startswith("excluded")
              and not it.get("exclusion")]
    # main, 2026-12-29 17:47: the rule says the site takes the cycle's strongest story to build the
    # site's authority. Sorting by score alone gave the site four rows whose standing was not ok while
    # all seven ready rows went to blogs - the code doing the opposite of what the comment says.
    # Readiness first (publishable, standing ok, source loaded), score second: same candidates, same
    # cap, only the order changes.
    # 2026-12-29 18:50: `publishable` is set at line 1926, after this block, so asking for it here
    # answered False for every row and the order never changed - the first cycle printed
    # "taking 5 (0 ready first)" on a feed that ended with eight ready rows. Readiness is computed
    # here from the same three inputs publishable is built from, plus the standing and the source.
    def _ready(it):
        # 2026-12-29 20:02: the diagnostic line answered it - why_not is None for every candidate at
        # this point ({"None": 24} on the 17:39 cycle), so asking for it made the order a no-op twice.
        # Readiness here is what publishable will be built from minus the flag that does not exist yet:
        # standing ok, source loaded, not an excluded row, no new site needed.
        return 1 if (not str(it.get("route_to") or "").startswith("excluded")
                     and not it.get("exclusion")
                     and not it.get("needs_new_site")
                     and (it.get("standing") or {}).get("ok") is True
                     and it.get("source_verdict") == "loaded") else 0
    _cands.sort(key=lambda it: (-_ready(it), -float(it.get("score") or 0)))
    print("site routing: %d candidates, taking %d (%d ready first)"
          % (len(_cands), min(SITE_TOP_N, len(_cands)), sum(1 for it in _cands if _ready(it))))
    # 2026-12-29 19:25: the count above is the only evidence of whether the order can fire, and it
    # printed 0 on a feed that ends with four ready rows. This line says which input is missing at the
    # moment the order runs, so the next cycle answers it instead of us guessing.
    from collections import Counter as _C
    print("site routing inputs: why_not %s · standing_ok %d/%d · source_verdict %s"
          % (dict(_C(str(it.get("why_not")) for it in _cands)),
             sum(1 for it in _cands if (it.get("standing") or {}).get("ok") is True), len(_cands),
             dict(_C(str(it.get("source_verdict")) for it in _cands))))
    for it in _cands[:SITE_TOP_N]:
        was = it.get("route_to")
        it["route_taken_from"] = was
        it["route_to"] = ROUTE_SITE
        it["route_section"] = ROUTE_SITE_FIELDS.get((it.get("field") or "").strip().lower())
        it["route_source"] = "site:top5-by-score"
        site_taken.append({"title_ar": (it.get("title_ar") or "")[:60], "score": it.get("score"),
                           "was_routed_to": was})
    # A story with no matching property can be the site's, but the site is not a floor for leftovers:
    # main, 2026-12-29 01:09 - a rule that routes every unmatched row to the site is a rule that fills
    # the site with what nobody else wanted. An unmatched row passes the same gates the site asks of any
    # row - a score at or above the floor, two independent outlets, and a number in its own headline -
    # and a row that fails is counted with its reasons instead of being routed. The floor is measured:
    # the ready rows of the 21:59Z feed scored 27.9 to 50.0 with a median of 41.4, so 40 sits at the
    # median rather than at a round number picked by eye.
    SITE_MIN_SCORE = float(os.environ.get("FEED_SITE_MIN_SCORE") or 40)
    site_unmatched_rejected = []
    for it in items:
        if it.get("exclusion"):
            continue
        if (it.get("route_to") or "").strip().lower() not in NO_PROPERTY:
            continue
        _t = it.get("title_ar") or ""
        _why = []
        if float(it.get("score") or 0) < SITE_MIN_SCORE:
            _why.append("score %s < %s" % (it.get("score"), SITE_MIN_SCORE))
        if int(it.get("outlet_count") or 0) < 2:
            _why.append("outlet_count %s < 2" % it.get("outlet_count"))
        if not re.search(r"[0-9\u0660-\u0669]", _t):
            _why.append("no number in the headline")
        if _why:
            site_unmatched_rejected.append({"title_ar": _t[:60], "score": it.get("score"),
                                            "outlet_count": it.get("outlet_count"),
                                            "why": _why})
            it["site_unmatched_rejected"] = _why
            continue
        it["route_to"] = ROUTE_SITE
        it["route_section"] = ROUTE_SITE_FIELDS.get((it.get("field") or "").strip().lower())
        it["route_source"] = "site:no-property-gated"
        it["needs_new_site"] = False
        routed_to_site += 1

    # --- geography: where the story happened, measured from the source and the headline ---------------
    # main, 28 Dec 17:52: a geography field before any routing change. The queue could not answer
    # "how many local Egyptian stories a day" without reading headlines by eye.
    EG_DOMAINS = {
        "masrawy.com", "youm7.com", "almasryalyoum.com", "dostor.org", "sada-elbalad.net",
        "tahrirnews.com", "albawabhnews.com", "mobtada.com", "elfagr.org", "vetogate.com",
        "cairo24.com", "shorouknews.com", "ahram.org.eg", "akhbarelyom.com", "algomhuria.net.eg",
        "elwatannews.com",
    }
    EG_PLACES = (
        "القاهرة", "الجيزة", "الإسكندرية", "الاسكندرية", "أسيوط", "اسيوط", "المنيا", "سوهاج", "قنا",
        "الأقصر", "الاقصر", "أسوان", "اسوان", "البحر الأحمر", "مطروح", "شرم الشيخ", "الغردقة",
        "بورسعيد", "السويس", "الإسماعيلية", "الاسماعيلية", "دمياط", "الدقهلية", "المنصورة",
        "الشرقية", "الزقازيق", "القليوبية", "بنها", "كفر الشيخ", "الغربية", "طنطا", "المنوفية",
        "شبين الكوم", "البحيرة", "دمنهور", "الفيوم", "بني سويف", "بنى سويف", "العريش", "سيناء",
        "الوادي الجديد", "مرسى مطروح", "العاصمة الإدارية", "مدينة نصر", "المعادي", "حلوان",
    )

    def geo_of(it):
        """{country, place, scope, basis} — من نطاق المصدر ومن العنوان، مش تخمين على النية."""
        doms = [str(d).strip().lower() for d in (it.get("source_domains") or [])]
        for o in (it.get("outlets") or []):
            o = str(o).strip().lower()
            if "." in o:
                doms.append(o)
        su = (it.get("source_url") or "").strip().lower()
        if su:
            doms.append(re.sub(r"^https?://([^/]+).*$", r"\1", su))
        doms = [(d[4:] if d.startswith("www.") else d) for d in doms if d]
        eg_domain = any(d.endswith(".eg") or d in EG_DOMAINS for d in doms)
        title = (it.get("title_ar") or "") + " " + (it.get("title") or "")
        place = next((p for p in EG_PLACES if p in title), None)
        country = "EG" if (eg_domain or place) else None
        if country == "EG":
            scope = "domestic" if place else "egypt-related"
        else:
            scope = "unknown"
        basis = "+".join([x for x in (("domain" if eg_domain else ""),
                                      ("title" if place else "")) if x])
        return {"country": country, "place": place, "scope": scope, "basis": basis}

    for it in items:
        it["geo"] = geo_of(it)
    print("geo: %d of %d rows Egyptian (domestic %d)"
          % (sum(1 for it in items if (it.get("geo") or {}).get("country") == "EG"), len(items),
             sum(1 for it in items if (it.get("geo") or {}).get("scope") == "domestic")))

    # --- which candidates are ready to be built, and why the rest are not -----------------------------
    # 25 Dec: the feed carried 47 stories and one of them had a page. The site line asked for an order
    # to work in and a reason per row, so the reason is measured from facts the engine already holds -
    # never guessed: its own duplicate verdict, whether the estate has a property for the story, the
    # story's age against FRESH_HOURS, and how many outlets carry it.
    def why_not(it):
        if dup_blocking(it):
            return "duplicate-check"
        if it.get("property_dead"):
            return "dead-property"
        if it.get("source_verdict") == "thin":
            return "thin-source"
        if it.get("needs_new_site"):
            return "no-property"
        if it.get("freshness") == "unverified":
            return "unverified-date"
        if it.get("freshness") == "stale":
            return "old"
        if int(it.get("outlet_count") or 0) <= 1:
            return "single-source"
        return "ready"

    # Which of the properties this payload routes to still answer. One request per slug, six at a
    # time, and nothing here can stop the publish: the result is a label on the item and a count.
    urls = property_urls()
    slugs = sorted({i.get("route_to") for i in items
                    if i.get("route_to") and not i.get("needs_new_site") and i.get("route_to") in urls})
    # one live check per property per cycle, cached on the tree so a second pass inside the same window
    # does not repeat it. The address is the registry's, which is the one a reader opens.
    _sh_cache = _load_site_health()
    # the domain sitemap is one fetch for every page property on it, so it is cached the same way
    domain_pages = None
    _d = _sh_cache.get("_domain") or {}
    _d_at = parse_dt(_d.get("checked_at"))
    if _d and _d_at and (NOW - _d_at).total_seconds() < SITE_HEALTH_MINUTES * 60:
        domain_pages = _d.get("prefixes")
    else:
        domain_pages = _domain_pages()
        if domain_pages is not None:
            # a day-by-day count is the only way to see a generator whose pages carry no lastmod: measured
            # 2027-01-01, green-encyclopedia lists 586 pages and dates one of them, so a lastmod delta
            # cannot see it grow while a page count can.
            _by_day = (_d.get("pages_by_day") or {})
            _today = NOW.date().isoformat()
            _by_day[_today] = {k: v.get("pages") for k, v in domain_pages.items()}
            for _old in sorted(_by_day)[:-8]:
                _by_day.pop(_old, None)
            _sh_cache["_domain"] = {"checked_at": iso(NOW), "prefixes": domain_pages,
                                    "pages_by_day": _by_day}
            _save_site_health(_sh_cache)
    # pages added since the last earlier snapshot, per prefix. None until a second day exists.
    page_delta_total = {}
    try:
        _bd = (_sh_cache.get("_domain") or {}).get("pages_by_day") or {}
        _days = sorted(_bd)
        _today_s = NOW.date().isoformat()
        _prev = [d_ for d_ in _days if d_ < _today_s]
        if _prev and _today_s in _bd:
            _p = _bd[_prev[-1]] or {}
            for _k, _v in (_bd[_today_s] or {}).items():
                if isinstance(_v, int) and isinstance(_p.get(_k), int):
                    page_delta_total[_k] = _v - _p[_k]
    except Exception:  # noqa: BLE001
        page_delta_total = {}
    site_health = {}
    _to_check = []
    for s_ in slugs[:40]:
        _e = _sh_cache.get(s_)
        _at = parse_dt((_e or {}).get("checked_at"))
        if _e and _at and (NOW - _at).total_seconds() < SITE_HEALTH_MINUTES * 60:
            site_health[s_] = _e
        else:
            _to_check.append(s_)
    if _to_check:
        def _probe_site(s_):
            _url = urls[s_]
            _old = _sh_cache.get(s_) or {}
            st = property_status(_url)
            stats = None
            _src = None
            if isinstance(st, int) and st < 400:
                if "blogspot." in (_url or ""):
                    stats = _blogspot_stats(_url)
                    _src = "blog-feed"
                else:
                    _d = domain_pages or {}
                    _p = _prefix_of(_url)
                    stats = _d.get(_p) if _p in _d else None
                    _src = "domain-sitemap" if stats else None
                    if stats:
                        stats = dict(stats, posts_today=stats.get("delta_24h"),
                                     posts_7d=stats.get("delta_7d"))
            e = {"url": _url, "status": st, "checked_at": iso(NOW), "stats_from": _src}
            if stats:
                e.update(stats)
            # 2027-01-01 (main): "٤٢٩ معناها محدود مش ميت، ومفيش سبب إن الحد يختفي لأن الموقع رد بضغط.
            # آخر قياس ناجح يفضل صالح ٢٤ ساعة، وبعدها يسقط ويسجّل cap_unknown." A ceiling that vanishes
            # on a rate-limit reply is not a ceiling, and one that outlives its measurement is a guess -
            # so the last good reading carries a date and expires.
            if s_ in CAP_EXEMPT:
                e["cap"] = None
                e["cap_source"] = "exempt"
            elif stats:
                _cap = _daily_cap(stats)
                if _cap:
                    e.update(_cap)
                e["cap_source"] = "live"
                e["last_good_at"] = iso(NOW)
            else:
                _lg = parse_dt(_old.get("last_good_at"))
                _age = round((NOW - _lg).total_seconds() / 3600.0, 1) if _lg else None
                if _lg and _age is not None and _age <= 24 and _old.get("cap") is not None:
                    for _k in ("cap", "revival", "quiet_days", "posts_today", "posts_7d", "last_post"):
                        if _old.get(_k) is not None:
                            e[_k] = _old[_k]
                    e["cap_source"] = "last_good(%sh)" % _age
                    e["last_good_at"] = _old.get("last_good_at")
                else:
                    e["cap"] = None
                    e["cap_source"] = "unknown"
            return s_, e
        with ThreadPoolExecutor(max_workers=6) as ex:
            for s_, e in list(ex.map(_probe_site, _to_check)):
                site_health[s_] = e
        _sh_cache.update({k: v for k, v in site_health.items()})
        _save_site_health(_sh_cache)
    health = {s_: (e or {}).get("status") for s_, e in site_health.items()}
    _cap_used = {}
    for it in items:
        st = health.get(it.get("route_to"))
        if st is not None:
            it["property_status"] = st
            if property_is_dead(st):
                it["property_dead"] = {"slug": it.get("route_to"), "url": urls.get(it.get("route_to")),
                                       "status": st}

    # The repeat check runs against what the site has actually published, which is the only definition
    # of a duplicate that protects the index and the reader. A near miss is recorded, a repeat blocks.
    corpus = published_corpus()
    for it in items:
        title = it.get("title_ar") or it.get("title")
        rep = published_duplicate(title, corpus) if title else None
        # 2026-12-30 15:14 (main): the corpus is ala-ras-build/editorial/*.json - a record, not a page.
        # Two stories were blocked as "duplicate, overlap 1.00" against records whose pages appear on no
        # surface at all (sitemap 483 links, index-all 52, Blogger feed 71). A record with no live page
        # cannot be a duplicate the reader has already met, so the block is only taken when the matched
        # slug answers 200 on the site.
        # 2026-12-30 15:40 (competitor agent, #1312): a record whose page answers at its root address is
        # a real published page, and so is one this row already matched by url or by title in the
        # editorial index (page_exists_editorial). Either makes the block stand; neither, and the row
        # was held against a record no reader can reach.
        if rep and not (_page_live(rep.get("slug")) or it.get("page_exists_editorial")):
            it["duplicate_record_only"] = {"slug": rep.get("slug"), "overlap": rep.get("overlap"),
                                           "note": "matched a record with no live page; not a block"}
            rep = None
        if rep:
            original = next((r for r in corpus if r.get("slug") == rep.get("slug")), None)
            verdict = update_verdict(title, original or {}, corpus) if original else {"verdict": "block"}
            if verdict.get("verdict") == "update_of":
                it["update_of"] = {"slug": verdict.get("slug"), "overlap": verdict.get("overlap"),
                                   "fact_kind": (verdict.get("fact") or ("", ""))[0],
                                   "new_fact": (verdict.get("fact") or ("", ""))[1]}
            elif verdict.get("verdict") == "edit_original":
                it["belongs_inside_published"] = {"slug": (original or {}).get("slug"),
                                                  "overlap": verdict.get("overlap"),
                                                  "new_fact": (verdict.get("fact") or ("", ""))[1]}
                it["duplicate_of_published"] = rep
            else:
                it["duplicate_of_published"] = rep
        else:
            best = 0.0
            near = None
            for row in corpus:
                ov = title_overlap(title or "", row.get("title"))
                if ov > best:
                    best, near = ov, row
            if near is not None and best >= DUP_NOTE_OVERLAP:
                it["near_published"] = {"overlap": round(best, 3), "title": near.get("title"),
                                        "slug": near.get("slug")}
    # main, 26 Dec 23:04: a news site serving a nineteen-hour-old story, let alone a twenty-five-day-old
    # one, as "new" is a credibility problem, not a label detail. The engine's own freshness window is
    # wider than the window a story has to be a trend in, so the served feed said "new" for rows the
    # shortlist had already rejected as old: on the 20:19:57Z feed 26 rows said new and 6 of them were
    # 18.8-31.5 hours old. The ceiling is the trend window itself, measured on whichever age is larger.
    AGE_CEILING_HOURS = float(os.environ.get("FEED_NEW_MAX_AGE_HOURS") or 12)
    # 27 Dec, my call (main, 08:32: internal decisions are the agent's): a two-hour window was
    # starving the feed - on the 06:35:11Z feed 36 of 42 pool rows left as stale and eligible fell to
    # 3. Widening "new" to 24h would call a twenty-hour-old story new, which is the credibility
    # problem the owner named on 26 Dec. So the window keeps its edge and gains a name: under 12 hours
    # is new, twelve to twenty-four is a follow-up and says so on the page, and only past twenty-four
    # does a row leave the pool.
    FOLLOWUP_MAX_AGE_HOURS = float(os.environ.get("FEED_FOLLOWUP_MAX_AGE_HOURS") or 24)
    aged_out = 0
    followups = 0
    for it in items:
        ev = parse_dt(it.get("event_at"))
        ev_h = round((NOW - ev).total_seconds() / 3600.0, 1) if ev else None
        story_h = it.get("story_age_hours")
        true_h = max([h for h in (ev_h, story_h) if isinstance(h, (int, float))] or [0.0])
        it["age_hours_true"] = round(true_h, 1)
        if it.get("freshness") == "new" and true_h > AGE_CEILING_HOURS:
            it["freshness_was_new"] = True
            if true_h <= FOLLOWUP_MAX_AGE_HOURS:
                it["freshness"] = "followup"
                it["age_note"] = "متابعة — الخبر عمره %s ساعة" % it["age_hours_true"]
                followups += 1
            else:
                it["freshness"] = "stale"
                it["age_note"] = "أقدم من %s ساعة" % FOLLOWUP_MAX_AGE_HOURS
                aged_out += 1
    # the freshness counters were built before the ceiling, so they have to be rebuilt after it
    freshness_counts = {"new": 0, "followup": 0, "stale": 0, "unverified": 0}
    for it in items:
        f = it.get("freshness")
        if f in freshness_counts:
            freshness_counts[f] += 1
    # main, 27 Dec: labelling is not enough. A row past the ceiling that stays in the pool keeps the
    # feed's numbers down and the reader's page stale, so it leaves the pool entirely: 29 of 42 rows were
    # stale on the 00:24:23Z feed, and leaving them in made eligible fall whatever the read cadence.
    # only a row we can prove is past the ceiling leaves: "unverified" means no date was readable, and
    # dropping those emptied the feed on the smoke fixture and turned five runs red (01:52-02:07Z).
    # 2027-01-01 (main): "خلّي سبب السقوط صادق". Every row past the ceiling left as `stale`, which told the
    # reader the story was old and told nobody why it was still here. The two states are different
    # problems: a row already past the ceiling the first time the engine saw it is a slow discovery, and
    # a row that was young when met and only became old by waiting is the cycle's ceiling filling up.
    # Measured on the 09:50:04Z feed: 13 of 15 stale rows were routed to a property answering 200, so the
    # destination was never what killed them.
    pruned_from_pool = 0
    capacity_rows = 0
    stale_rows = 0
    for it in items:
        if it.get("freshness") != "stale":
            continue
        pruned_from_pool += 1
        _fs = parse_dt(it.get("story_first_seen"))
        _pa = parse_dt(it.get("first_public_at")) or parse_dt(it.get("published_at"))
        _seen_age = (round((_fs - _pa).total_seconds() / 3600.0, 1)
                     if (_fs and _pa) else None)
        it["age_hours_at_first_seen"] = _seen_age
        if _seen_age is not None and _seen_age <= FOLLOWUP_MAX_AGE_HOURS:
            capacity_rows += 1
            _dip("capacity", it, _seen_age)
        else:
            stale_rows += 1
            _dip("stale", it, it.get("age_hours_true"))
    items = [it for it in items if it.get("freshness") != "stale"]
    # the served payload is this dict, so the cut has to happen there too: pruning only the local list
    # left the feed at 41 items while the summary said 29 were pruned (00:49:15Z).
    payload["items"] = items
    _published_corpus = published_corpus()
    for it in items:
        it["why_not"] = why_not(it)
        # main, 29 Dec 06:09: "ready" promised more than it delivered - the six rows the stale gate had
        # already taken out of routing were counted as ready, because the recompute above overwrites the
        # verdict the gate had written. A second field says what can actually be built, and the gate
        # keeps reading why_not until this one has proved itself in a live cycle.
        # main, 26 Dec 17:38: a single-source row is labelled, not dropped. Measured on the 13:33Z and
        # 14:44Z feeds, the news search named a second outlet for 0 of 14 rows and the Arabic wires for
        # 1 of 9, so the two-source gate was not filtering weak stories - it was filtering all of them.
        # A page carrying the source's own quote with a visible "single source" label is worth more than
        # no page, and the row keeps the fact as a label so the count stays measurable.
        if it["why_not"] == "single-source":
            it["single_source"] = True
            it["why_not"] = "ready"
        # 29 Dec 07:02: read after the flip above, not before it. why_not() answers "single-source" for a
        # one-outlet row and the line below turns that into "ready", so computing publishable first
        # marked 13 single-source rows unpublishable and counted them as rows the reader was promised.
        # 2026-12-30 18:50 (A-132): التوجيه بقى بحكم واحد. main 18:25: target_blog هو نية الكاتب
        # (الموضوع → الخاصية)، وroute_to مجرد مسار يتبعه؛ لو اختلفوا، target_blog يكسب والـroute_to
        # يتصحح، والتعارض بيتسجل في route_conflict عشان يبان في الفيد مش يتخبى. والصف اللي مالهوش
        # route_to ولا target_blog مبيعدّيش (main 18:21).
        # 2027-01-01 (main): the hardcoded dead list is gone. A property is judged by the live check on
        # the address the registry gives it - the same check that already ran above - so a property that
        # answers 200 is never called no_site, and one that answers 404 still is. atlas-water stays
        # blocked by name because its kind is video, which is a fact about the property, not its status.
        _NO_SITE = tuple(_SITE_BLOCKED)
        _tb = str(it.get("target_blog") or "").strip()
        _rt = str(it.get("route_to") or "").strip()
        if _tb and _rt and _tb != _rt:
            it["route_conflict"] = {"target_blog": _tb, "route_to": _rt, "resolved_by": "target_blog"}
            it["route_to"] = _tb
            _rt = _tb
        elif not _rt and _tb:
            it["route_to"] = _tb
            it["route_filled_from"] = "target_blog"
            _rt = _tb
        elif not _rt:
            it["route_gate"] = "route_to فاضي"
        if _rt in _SITE_BLOCKED:
            it["site_status"] = "no_site"
            it["site_blocked"] = {"slug": _rt, "why": _SITE_BLOCKED[_rt]}
        elif _rt:
            _h = site_health.get(_rt) or {}
            if property_is_dead(_h.get("status")):
                it["site_status"] = "no_site"
                it["site_dead"] = {"slug": _rt, "status": _h.get("status"), "url": _h.get("url")}
            elif _h.get("cap") is not None:
                # main, 2027-01-01: a revived property takes three pages a day until it publishes again.
                # The rows beyond the ceiling are held with their own name, not called dead: a property
                # at its ceiling is a scheduling fact and the row is still good tomorrow.
                _used = _cap_used.get(_rt, int(_h.get("posts_today") or 0))
                it["site_cap"] = {"slug": _rt, "cap": int(_h["cap"]), "used": _used,
                                  "last_post": _h.get("last_post"), "quiet_days": _h.get("quiet_days"),
                                  "revival": bool(_h.get("revival"))}
                if _used >= int(_h["cap"]):
                    it["site_status"] = "daily_cap"
                else:
                    it["site_status"] = "ok"
                    _cap_used[_rt] = _used + 1
            elif _h:
                # checked and answering: the row is not blocked by its property, and the check is on the
                # row so a report can tell "we looked and it is up" from "we never looked".
                it["site_status"] = "ok"
        _gates = page_gates(it)
        it["page_gates"] = _gates
        # 2026-12-30 12:47 (main): page_gates.body passes on a brief alone, so a row whose source
        # refused the fetch still counted as publishable. Measured on the 08:50:11Z feed: 36 rows, 13
        # with body_words 0 - 9 x HTTP 403, 4 x unreachable - and 6 of them flagged publishable with no
        # source text at all. A brief is the angle, not the news; the source's own words are body_words,
        # and a row that has none cannot become a page. (body_words is set from the page fetch:
        # loaded/thin carry a count, anything else carries None.)
        it["publishable"] = publishable_verdict(it, _gates)
        note = dup_note(it)
        if note:
            it["dupcheck_note"] = note
        # 2026-12-30 17:35 (main): نفس القصة بصفحتين — الدليل من صفحات المصدر، مش من العنوان.
        # ده بلاغ مش بوابة: مفيش صف بيتوقف بسبب السطر ده.
        _srcs = [norm_source(u) for u in (it.get("source_urls") or
                                          ([it.get("source_url")] if it.get("source_url") else [])) if u]
        _sd = published_source_duplicate(_srcs, _published_corpus,
                                        title=it.get("title_ar") or it.get("title"))
        if _sd and not it.get("duplicate_of_published"):
            it["duplicate_source_of"] = _sd
            it["dupcheck_source_note"] = ('same source page and titles overlap %.2f with the published page "%s" (%s)'
                                          % (_sd.get("overlap") or 0,
                                             (_sd.get("title") or "")[:110],
                                             _sd.get("published_at") or "no date"))

    # --- the page a returning reader comes back to: the same topic's earlier page ---------------------
    # A lookup in the ledger the engine already keeps, one line per story, and nothing that can stop a
    # publish: a topic whose page does not exist yet has no link.
    _generic = generic_subjects(ledger, items)
    for it in items:
        # main, 29 Dec 09:54: a link is for a page, so it is counted only on the rows the page builder
        # will publish - two outlets and a quote, the same bar trends-pages.py applies. Counting links on
        # rows that can never reach a page is a number that promises work nobody will see: six of thirty
        # eight rows carried links and four of them are single-source, so they never get a page at all.
        _links = (topic_links(it, ledger, generic=_generic, siblings=items)
                  if int(it.get("outlet_count") or 0) >= 2 and it.get("quote") else [])
        it["topic_links"] = _links
        it["topic_prev"] = _links[0] if _links else None

    # 25 Dec, main's decision: the three focus fields - aqeedah, history and civilisations, engineering
    # and architecture - set the priority of the feed, they do not cut it. Every story the engine found
    # stays in the feed and keeps its row; the ones that belong to a focus field come first, the rest
    # follow at a lower weight. Publishing itself is decided elsewhere and still needs a word for
    # anything outside the three.
    FOCUS_FIELDS = {"engineering", "history", "religion", "islam", "aqeedah", "civilisations"}
    FOCUS_PROPERTIES = {
        "architecture-engineer", "architecture-engineer-video", "load-logic",
        "tarikh-hadarat", "history-civilizations-video",
        "alaamaq", "atlas-water", "lemaza-nansa", "map-evidence-files",
    }
    for it in items:
        it["focus"] = bool((it.get("route_to") in FOCUS_PROPERTIES)
                           or ((it.get("field") or "").strip().lower() in FOCUS_FIELDS))

    # Readiness stays the gate and focus is the weight inside it: a story that is single-source, old or
    # under a duplicate check cannot be written today whatever field it sits in, so ranking it first
    # would only put an unbuildable row at the top of the work order. On the 18:00Z feed none of the 7
    # focus candidates was ready and all 7 ready ones sat outside the three fields - with focus above
    # readiness the first seven ranks would have been stories nobody can publish. This way the weight
    # costs nothing now and takes over the moment a focus story becomes buildable.
    def rank_key(it):
        return (0 if it.get("why_not") == "ready" else 1,
                0 if it.get("focus") else 1,
                0 if it.get("freshness") == "new" else 1,
                -(float(it.get("score") or 0)),
                -(int(it.get("outlet_count") or 0)),
                it.get("story_age_hours") if it.get("story_age_hours") is not None else 0.0)

    # 26 Dec, main 19:40: a trend page is a page for `pages.on_site`, but it is a quote and a label, not
    # the article. Counting it as the row's page emptied the shortlist on the 17:27:30Z feed (eligible 6,
    # count 0, briefs 0) because the best rows had just been given trend pages. Candidacy is about the
    # editorial page; the counter is about any page at all.
    open_candidates = sorted((i for i in items if not i.get("page_exists_editorial")), key=rank_key)
    for n, it in enumerate(open_candidates, 1):
        it["candidate_rank"] = n
    for it in items:
        if it.get("page_exists"):
            it["candidate_rank"] = None
    # The order of the items array is what a reader sees first, so it follows the same key: pages
    # already on the site first, then the candidates in their rank order. Nothing is dropped - the
    # array keeps every story the engine found, the focus rows just come first.
    items.sort(key=lambda i: (0 if i.get("page_exists") else 1, rank_key(i)))
    why_counts = {}
    for it in items:
        why_counts[it["why_not"]] = why_counts.get(it["why_not"], 0) + 1

    # --- the shortlist: the few rows worth building today ---------------------------------------------
    # R-54 (25 Dec, the owner): quality over quantity, the trend filters more and carries fewer rows.
    # The feed keeps every story it found - that is its job as the engine's record - but the served
    # list now names the handful that earned a place and the fact that earned it. Measured on the
    # 17:44Z feed: 44 rows and 7 ready; the other 37 were duplicate checks, single-source, stale or
    # without a property. A reader should not have to run that filter in their head.
    SHORTLIST_MAX = int(os.environ.get("FEED_SHORTLIST_MAX") or 5)

    shortlist = []
    eligible = []
    skipped_old = []
    for it in open_candidates:
        if it.get("why_not") != "ready" or it.get("freshness") not in ("new", "followup"):
            continue
        if not (it.get("title_ar") or "").strip():
            continue
        age = it.get("story_age_hours")
        # 48 hours is where the feed calls a story stale, but a row worth building today is younger
        # than that: a 31.7-hour-old item topped the first shortlist run, and R-54 is about quality.
        # The cutoff is measured from the source's own publication time, not from when we noticed.
        ev = parse_dt(it.get("event_at"))
        ev_age = round((NOW - ev).total_seconds() / 3600.0, 1) if ev else None
        row_cap = (SHORTLIST_MAX_AGE_HOURS if it.get("freshness") == "new"
                   else FOLLOWUP_MAX_AGE_HOURS)
        if isinstance(ev_age, (int, float)) and ev_age > row_cap:
            skipped_old.append({"title_ar": it.get("title_ar"), "age_hours": ev_age,
                                "event_at": it.get("event_at")})
            continue
        fit = it.get("fit") or {}
        eligible.append({
            "topic_id": it.get("topic_id"),
            "title_ar": it.get("title_ar"),
            "field": it.get("field"),
            "property": it.get("route_to"),
            "focus": bool(it.get("focus")),
            "score": it.get("score"),
            "fit_score": fit.get("score"),
            "fit_basis": fit.get("basis"),
            "fit_ar": it.get("fit_ar"),
            "outlet_count": it.get("outlet_count"),
            "published_at": it.get("first_published"),
            "source_url": it.get("source_url"),
            "story_age_hours": age,
            "freshness": it.get("freshness"),
            "age_hours_true": it.get("age_hours_true"),
            "topic_prev": it.get("topic_prev"),
            "source_ok": it.get("source_verdict") == "loaded",
            "why": "%s outlets, %s old, property %s, fit %s" % (
                it.get("outlet_count"),
                ("%.1f h" % age) if isinstance(age, (int, float)) else "date unknown",
                it.get("route_to"), fit.get("score")),
        })
    # The fit score is the engine's own measure of how well the story matches the property it routes
    # to, and it is the difference between a strong row and a weak one: on the fixture the crime blotter
    # that routes to a car-maintenance blog scores 70 while the AI and ocean rows score 90 and 85. So the
    # shortlist is ordered by fit, not by the engine score, and the weakest matches fall out of the five
    # slots instead of a hand-set threshold deciding it.
    # A row whose source answered is worth more than a row whose source refused us: the brief has to come
    # from the page, and a row that cannot produce one is dropped below anyway.
    eligible.sort(key=lambda r: (0 if r.get("source_ok") else 1,
                                 -(r.get("fit_score") or 0), -(float(r.get("score") or 0))))
    # 26 Dec, main on the 19:18Z shortlist: a crime blotter routed to a car-maintenance blog and a
    # Christmas greeting routed to structural engineering both made the five at fit 70. Three strong
    # rows beat five with two weak ones, so a row has to reach the fit floor to be shown at all, and a
    # short cycle is allowed to carry fewer than the maximum.
    SHORTLIST_MIN_FIT = float(os.environ.get("FEED_SHORTLIST_MIN_FIT") or 80)
    shown = [r for r in eligible if (r.get("fit_score") or 0) >= SHORTLIST_MIN_FIT]
    shortlist = shown[:SHORTLIST_MAX]
    # A row held under the floor is recorded rather than dropped silently: a story that is ready, fresh
    # and has a property but no property good enough is a routing fact worth seeing, not a row to hide.
    # Each shown row gets its brief, from its own source, with a hard timeout and no way to raise.
    def brief_accepts(b, row):
        """Two shapes, two bars.

        Analysis needs numbers: an analysis without numbers is an opinion, and we do not publish
        opinions. Breaking needs a fact and a source: 1,200-1,800 characters about something that
        happened, carried by two outlets, with two sentences that can be quoted verbatim. Holding a
        breaking row to the numbers bar is why nine of twenty eligible rows sat unbriefed.
        """
        if len(b.get("numbers") or []) >= BRIEF_MIN_NUMBERS:
            return True, "analysis"
        quotes = [f for f in (b.get("facts") or []) if len(str(f).split()) >= 6]
        if (row.get("outlet_count") or 0) >= 2 and len(quotes) >= 2:
            return True, "breaking"
        return False, "thin"

    dropped_no_brief = []
    kept_rows = []
    for row in shortlist:
        url = row.get("source_url")
        if not url:
            dropped_no_brief.append({"title_ar": row.get("title_ar"), "reason": "no source url"})
            continue
        b = brief_with_retry(url)
        if len(b.get("numbers") or []) < BRIEF_MIN_NUMBERS:
            # The row is not dropped on one host's refusal: another outlet's coverage is tried first.
            for alt in alternate_urls(row.get("title_ar") or row.get("title"), source_host(url)):
                b2 = brief_with_retry(alt)
                if len(b2.get("numbers") or []) >= BRIEF_MIN_NUMBERS:
                    b2["alternate_of"] = url
                    b = b2
                    break
        _ok, _shape = brief_accepts(b, row)
        if not _ok:
            dropped_no_brief.append({"title_ar": row.get("title_ar"),
                                     "reason": b.get("error") or ("%d numbers, %d outlets" % (
                                         len(b.get("numbers") or []), row.get("outlet_count") or 0))})
            continue
        b["shape"] = _shape
        # The line that says why this row is on the list at all: how many outlets carried it, how old
        # it is, and the property it fits with its score. Every part is a fact the feed already holds -
        # it is a placement line, not an editorial angle, and it is labelled as one.
        age = row.get("story_age_hours")
        b["placement"] = "%s outlets, %s old, %s (fit %s)" % (
            row.get("outlet_count"),
            ("%.1f h" % age) if isinstance(age, (int, float)) else "unknown age",
            row.get("property"), row.get("fit_score"))
        b["outline"] = list(BRIEF_SECTIONS)
        # The line that gives a returning reader somewhere to go: the earlier page on this subject.
        b["topic_prev"] = row.get("topic_prev")
        row["brief"] = b
        kept_rows.append(row)
    # main's decision, 27 Dec 20:57: a republished story is not a new story. Before the shortlist is
    # final, the other outlets' own dates are read; when one of them is older than the freshness
    # window, the row is marked republished-old and taken off the list a writer works from. It stays
    # in the feed as the engine's record.
    republished_old = 0
    for row in kept_rows:
        if int(row.get("outlet_count") or 0) < 2:
            continue
        try:
            d = earliest_outlet_date(row)
        except Exception:
            d = None
        if not d:
            continue
        row["earliest_outlet_at"] = d
        ts = parse_dt(d) or 0
        seen = parse_dt(row.get("published_at") or "") or 0
        if ts and seen and (seen - ts) > SHORTLIST_MAX_AGE_HOURS * 3600:
            row["republished_old"] = True
            row["why_not"] = "republished-old"
            row["republished_hours_older"] = round((seen - ts) / 3600.0, 1)
            republished_old += 1
    shortlist = [r for r in kept_rows if not r.get("republished_old")]
    if republished_old:
        # why_counts was built before this pass ran, so a row that just became republished-old would
        # still be counted as ready in the summary while carrying the new label on the row itself.
        why_counts = {}
        for it in items:
            why_counts[it["why_not"]] = why_counts.get(it["why_not"], 0) + 1

    # 27 Dec, main 15:15: the brief ceiling was costing more than it saved. Five rows a cycle got a
    # brief, so every article past those five meant reading the source by hand - twelve minutes of work
    # against four from a brief. The shortlist stays five, because it is the answer to "what do we
    # write today"; the brief is now built for every eligible row, because it is the material a writer
    # needs and it costs a fetch that runs beside the others.
    BRIEF_MAX = int(os.environ.get("FEED_BRIEF_MAX") or 40)
    already_briefed = {r.get("topic_id") for r in kept_rows}
    brief_queue = [r for r in eligible if r.get("topic_id") not in already_briefed][:BRIEF_MAX]

    # 27 Dec, main 19:36: eleven of fourteen queued rows went without a brief and every one of them
    # was counted as "thin". Thin is not a cause - a brief can miss the bar for three different
    # reasons, and they call for three different fixes: the page gave no numbers (extraction or the
    # source itself), the page gave numbers but no quotable sentences, or only one outlet carried the
    # row so the breaking bar could never be met however good the page was. Counting them separately
    # is the difference between reading a cause and guessing at one.
    def _brief_reasons(b, row):
        out = []
        # 27 Dec, 19:58: measured on the 17:30Z feed by fetching every source_url with the engine's own
        # headers - 9 of 32 answered HTTP 403 (alarabiya, ft.com, mc-doualiya, darelhilal, investing,
        # economygates, gate.ahram, alaraby). A blocked page carries no numbers because we never read
        # it, not because it had none, and counting the two the same way hides the wall behind a
        # parser story. body_words separates the other direction: a 30-word video blurb is a page that
        # exists and holds no prose, so the row needs a different outlet, not a looser parser.
        if b.get("error"):
            out.append("blocked")
        if (b.get("body_words") or 0) < 200:
            out.append("short_page")
        if len(b.get("numbers") or []) < BRIEF_MIN_NUMBERS:
            out.append("no_numbers")
        if len([f for f in (b.get("facts") or []) if len(str(f).split()) >= 6]) < 2:
            out.append("few_facts")
        if (row.get("outlet_count") or 0) < 2:
            out.append("single_outlet")
        return out

    def _brief_one(row):
        url = row.get("source_url")
        if not url:
            return row, None, ["no_url"]
        b = brief_with_retry(url)
        if len(b.get("numbers") or []) < BRIEF_MIN_NUMBERS:
            for alt in alternate_urls(row.get("title_ar") or row.get("title"), source_host(url)):
                b2 = brief_with_retry(alt)
                if len(b2.get("numbers") or []) >= BRIEF_MIN_NUMBERS:
                    b2["alternate_of"] = url
                    b = b2
                    break
        _ok, _shape = brief_accepts(b, row)
        if _ok:
            b["shape"] = _shape
            return row, b, []
        return row, None, _brief_reasons(b, row)

    briefed_extra = 0
    brief_no_url = 0
    brief_thin = 0
    # the three reasons behind a thin brief, counted separately so the next cycle can name the cause
    # 2026-12-29 13:02 (main): the name said «no numbers» and the measurement said «no fact sentence at
    # all» - the extractor keeps only sentences that carry a number, so a body with no numeric sentence
    # produces zero facts, not zero numbers. A reader of the old name fixes the wrong thing.
    brief_no_facts_extracted = 0
    brief_thin_few_facts = 0
    brief_thin_single_outlet = 0
    brief_blocked = 0
    # A refused source is a fact about access, not a quiet gap: the count alone let four rows leave the
    # list tonight without a name attached. The sample carries the title, the url and the error of up to
    # five refusals so the next reader can see which publishers said no and why.
    brief_blocked_sample = []
    # The count says there is a problem; the name says where it is. A row with fewer than two numbers
    # leaves with its title, its source and what the page actually gave the extractor, so the next
    # reader opens the page instead of guessing which of fifteen rows it was.
    brief_no_numbers_sample = []
    brief_thin_short_page = 0
    if brief_queue:
        with ThreadPoolExecutor(max_workers=6) as ex:
            for row, b, reasons in ex.map(_brief_one, brief_queue):
                if not b:
                    # the payload has to say why a row went without, or the next reader counts a
                    # gap it cannot explain: no source to fetch, or a source that gave too little.
                    if not row.get("source_url"):
                        brief_no_url += 1
                    else:
                        brief_thin += 1
                        if "no_numbers" in reasons:
                            brief_no_facts_extracted += 1
                            if len(brief_no_numbers_sample) < 5:
                                brief_no_numbers_sample.append({
                                    "title_ar": row.get("title_ar"),
                                    "source_url": row.get("source_url"),
                                    "numbers_found": len((b or {}).get("numbers") or []),
                                    "body_words": (b or {}).get("body_words"),
                                    "error": ((b or {}).get("error") or "")[:80] or None})
                        if "few_facts" in reasons:
                            brief_thin_few_facts += 1
                        if "single_outlet" in reasons:
                            brief_thin_single_outlet += 1
                        if "blocked" in reasons:
                            brief_blocked += 1
                            if len(brief_blocked_sample) < 5:
                                brief_blocked_sample.append({
                                    "title_ar": row.get("title_ar"),
                                    "source_url": row.get("source_url"),
                                    "error": ((b or {}).get("error") or "")[:120]})
                        if "short_page" in reasons:
                            brief_thin_short_page += 1
                    continue
                b["outline"] = list(BRIEF_SECTIONS)
                b["placement"] = "%s outlets, %s old, %s (fit %s)" % (
                    row.get("outlet_count"),
                    ("%.1f h" % row.get("story_age_hours"))
                    if isinstance(row.get("story_age_hours"), (int, float)) else "unknown age",
                    row.get("property"), row.get("fit_score"))
                row["brief"] = b
                briefed_extra += 1

    # the brief has to land on the item the payload serves, not on the copy built for the shortlist
    _by_topic = {i.get("topic_id"): i for i in items}
    for _row in kept_rows + brief_queue:
        _it = _by_topic.get(_row.get("topic_id"))
        if _it is not None and _row.get("brief"):
            _it["brief"] = _row["brief"]

    below_fit = [{"title_ar": r.get("title_ar"), "property": r.get("property"),
                  "fit_score": r.get("fit_score"), "field": r.get("field")}
                 for r in eligible if (r.get("fit_score") or 0) < SHORTLIST_MIN_FIT]
    payload["shortlist"] = shortlist

    page_counts = {
        "on_site": sum(1 for i in items if i.get("page_exists")),
        "candidates": sum(1 for i in items if not i.get("page_exists")),
        "site_pages": len(have),
    }

    for it in items:
        k = it.get("topic_id")
        if not k:
            continue
        e = ledger.get(k) or {"first_seen": new, "runs": 0}
        e["last_seen"] = new
        e["runs"] = int(e.get("runs", 0)) + 1
        for f in ("title", "title_ar", "field", "source_url"):
            if it.get(f):
                e[f] = it[f]
        e["published_at"] = it.get("published_at") or e.get("published_at")
        e["story_first_seen"] = it.get("story_first_seen") or e.get("story_first_seen")
        e["status"] = it.get("status")
        e["best_score"] = max(float(e.get("best_score") or 0), float(it.get("score") or 0))
        # 25 Dec: the writing stage had no number because the page carries no link back to the story.
        # The first publish that finds a page for this topic stamps it here, so the wait from the
        # story's own publication date to the page existing becomes a measured number in the feed
        # itself - the same number the site line is asked to keep under an hour.
        if it.get("page_exists") and not e.get("page_published_at"):
            e["page_published_at"] = new
            e["page_slug"] = it.get("page_slug")
            e["page_url"] = it.get("page_url")
            e["page_title"] = it.get("title_ar") or it.get("title")
            # 2026-12-29 03:08 (main): the page's own subject, kept with the page. Matching stories on
            # shared words measured 1 correct link in 4; a Wikipedia title is a name, not a word, and it
            # is the only thing here that can say two stories are the same subject.
            if it.get("wiki_titles"):
                e["wiki_titles"] = it.get("wiki_titles")
            if it.get("wiki_entities"):
                e["wiki_entities"] = it.get("wiki_entities")
            fp = parse_dt(it.get("first_published"))
            e["write_latency_hours"] = round((NOW - fp).total_seconds() / 3600.0, 1) if fp else None
            # A stamp only measures the writing stage when the page appeared while we were watching.
            # If the page was already there the first time this topic was seen, the number is an upper
            # bound and must never enter an average: 78.9 hours read as a measurement once and it was
            # only the age of a page nobody had timed.
            e["write_latency_kind"] = "measured" if e.get("page_seen_missing_at") else "upper-bound"
        if not it.get("page_exists") and not e.get("page_seen_missing_at"):
            e["page_seen_missing_at"] = new
        it["page_published_at"] = e.get("page_published_at")
        it["write_latency_hours"] = e.get("write_latency_hours")
        it["write_latency_kind"] = e.get("write_latency_kind")
        ledger[k] = e
    if len(ledger) > 20000:
        ledger = dict(sorted(ledger.items(), key=lambda kv: kv[1].get("last_seen") or "")[-20000:])
    with open(ledger_p + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"schema": "trends.topics/1", "updated_at": new, "count": len(ledger),
                   "topics": ledger}, f, ensure_ascii=False, indent=0)
    os.replace(ledger_p + ".tmp", ledger_p)

    # The world's own trend read, carried into the feed so a page can show it. Absent is a note, not a failure.
    global_trends = read_global_trends(os.path.join(pub, "global.json"))
    _ensure_arabic_wires(os.path.join(pub, "arabic-feeds.json"))
    arabic_wires = read_arabic_wires(os.path.join(pub, "arabic-feeds.json"))
    try:
        _wires_raw = json.load(open(os.path.join(pub, "arabic-feeds.json"), encoding="utf-8")).get("items") or []
    except Exception:
        _wires_raw = []
    wire_hits, _wire_map = wire_corroboration(items, _wires_raw)
    # A row the engine calls single-source is checked against the news search, because a desk feed is one
    # outlet by construction. Bounded to the rows it could change and never fatal.
    news_checked = 0
    for it in items:
        if not it.get("single_source") and int(it.get("outlet_count") or 0) > 1:
            continue
        if news_checked >= NEWS_CHECK_MAX:
            break
        outlets = news_corroboration(it.get("title_ar") or it.get("title"))
        news_checked += 1
        if outlets:
            it["outlets"] = outlets
            it["news_outlets"] = [o["name"] for o in outlets]
            it["news_outlets_n"] = len(outlets)

    # 2026-12-30 (main): one shape for every row, and a link wherever one exists. The engine's own
    # outlet list mixed names, bare domains and full URLs ("Facebook", "Space", "ekhbary24.com",
    # "https://www.youlyou.com/" all sat in it), and not one entry carried a link. This turns every
    # entry into {name, url, domain, article_url}, drops the video sites, aggregators, messengers and
    # republishes that were being counted as separate outlets, and keeps the engine's own number in
    # outlet_count_engine so the record loses nothing.
    _outlet_union_load()
    _bing_used = 0
    _linked = {}
    for it in items:
        for raw in it.get("outlets") or []:
            e = _outlet_entry(raw)
            if e and e.get("url"):
                _linked.setdefault(e["name"], (e["url"], e["domain"]))
    for it in items:
        title = it.get("title_ar") or it.get("title") or ""
        engine_count = it.get("outlet_count")
        rows, seen, dropped, unverified = [], set(), [], []
        _google_hit = bool(it.get("news_outlets"))
        _bing_hit = False
        _map_hit = False
        for raw in it.get("outlets") or []:
            e = _outlet_entry(raw)
            if not e:
                continue
            if not e["url"] and e["name"] in _linked:
                e["url"], e["domain"] = _linked[e["name"]]
            if not e["domain"]:
                e["domain"] = _outlet_domain(e["url"])
            if not e["domain"]:
                # 2026-12-31 (main): the name -> domain map, exact key then 0.85 similarity. Without
                # it the link reached 11 of 97 entries; the engine's names never match Google's.
                e["domain"] = _outlet_domain_for(e["name"])
                _map_hit = _map_hit or bool(e["domain"])
            # 2027-01-01 (main): one newsroom is one outlet whatever host served it.
            e["domain"] = _reg_domain(e["domain"])
            if e["domain"] and not e["url"]:
                e["url"] = "https://" + e["domain"] + "/"
            if _outlet_excluded(e["domain"], e["name"]):
                dropped.append(e["name"])
                continue
            if not e["domain"]:
                # 2027-01-01 (main): an outlet with no domain is a name, not a publisher. It stays in
                # outlets_unverified so nothing is lost, and it does not count.
                unverified.append({"name": e["name"]})
                continue
            key = e["domain"]
            if key in seen:
                continue
            seen.add(key)
            rows.append(e)
        # 2026-12-31 (main): a row that still has fewer than two verified domains is asked of the
        # second index. Only those rows, so a cycle does not spend the budget on rows that already
        # pass; the measured effect is one extra row in eighteen, which is the honest size of it.
        if len({r["domain"] for r in rows if r["domain"]}) < 2:
            for extra in bing_corroboration(title):
                if extra["domain"] in {r["domain"] for r in rows}:
                    continue
                rows.append(extra)
                _bing_used += 1
                _bing_hit = True
        # 2026-12-31 (main): nothing in this file ever set single_source back to False, so a row
        # the engine read as one-outlet stayed labelled that way after the extraction found it two
        # domains (measured: 3 of 9 rows mislabelled). The label is the fact, computed here once,
        # before either branch writes a reason, and both branches read it.
        _verified = sorted({r["domain"] for r in rows if r["domain"]})
        # 2027-01-01 (main): the document is a second source and never an outlet. It leaves the outlet
        # count and the union, so a ministry that published the story itself cannot confirm it, and it
        # is listed in primary_documents so the reason is visible in the feed.
        _primary = sorted({d for d in (list(_verified) + list(it.get("source_domains") or []))
                           if _is_primary_domain(d)})
        _press = [d for d in _verified if d not in _primary]
        it["primary_documents"] = _primary
        # 2027-01-01 (main): this cycle's set and the window's set, both reported.
        _union = _outlet_union(it.get("topic_id") or it.get("slug") or it.get("title_ar"), _press, NOW)
        it["outlets_this_cycle"] = len(_verified)
        if not rows and not dropped:
            # 2026-12-31 (main): a row with no outlet at all was skipped before it could say why.
            # Measured on the 23:20Z cycle: 15 single-source rows, one of them with no reason.
            it["single_source"] = not (bool(_primary) and bool(_union))
            it["single_source_reason"] = it.get("single_source_reason") or (
                "0 verified outlets; google news %s, bing %s, map %s"
                % ("found" if _google_hit else "none", "found" if _bing_hit else "none",
                   "hit" if _map_hit else "miss"))
            if not it.get("why_not") or it.get("why_not") == "ready":
                it["why_not"] = "single-source"
            continue
        # 2026-12-31 (main): a row that ends with one verified outlet has to say so by name, and a
        # row that fails the outlets gate is not publishable. Measured on the 21:38Z feed: five
        # single-source rows, all five carried why_not="ready" and three of them said
        # publishable=true while page_gates.outlets was false - the reason existed nowhere.
        # 2027-01-01 (main): one press outlet + one official document is two independent sources.
        _two_sources = (len(_union) >= MIN_OUTLETS) or (bool(_primary) and bool(_union))
        it["source_kind"] = ("primary+press" if (_primary and _union)
                             else ("primary" if _primary else "press"))
        it["single_source"] = not _two_sources
        if it["single_source"]:
            it["single_source_reason"] = "%d verified outlet%s%s; google news %s, bing %s, map %s" % (
                len(_verified), "" if len(_verified) == 1 else "s",
                (" (" + ", ".join(_verified) + ")") if _verified else "",
                "found" if _google_hit else "none",
                "found" if _bing_hit else "none",
                "hit" if _map_hit else "miss")
            if not it.get("why_not") or it.get("why_not") == "ready":
                it["why_not"] = "single-source"
        it["outlets"] = rows
        if unverified:
            it["outlets_unverified"] = unverified
        # 2026-12-31 (main): the outlets gate was computed before this pass, so a row whose count
        # just moved from one domain to two kept page_gates.outlets=false and stayed blocked while
        # it qualified. The gate is recomputed from the count that is actually in the payload, and
        # publishable follows the three gates instead of disagreeing with them (measured on the
        # 23:20Z cycle: one row with two verified domains and outlets=false, two rows publishable
        # with outlets=false).
        _gates = it.get("page_gates")
        if isinstance(_gates, dict):
            _gates["outlets"] = _two_sources
            it["page_gates"] = _gates
            # 2027-01-01 04:29 (main): قرار ٢٦ ديسمبر — المصدر الواحد **label مش بوابة**.
            # الصف اللي عدّى بوابتي المتن والصفحة بيتنشر ومكتوب عليه «مصدر واحد» في الصفحة
            # (القالب بيطبعها)، ومش بيتقفل بـ`why_not`. اللي مالوش متن بيفضل مقفول.
            if (it.get("single_source") and it.get("why_not") == "single-source"
                    and _gates.get("body") and _gates.get("no_page")):
                it["why_not"] = "ready"
            it["publishable"] = publishable_verdict(it, _gates)
        it["outlet_count_engine"] = engine_count
        # 2027-01-01 (main): the count a reader sees is the window's set, and this cycle's number sits
        # beside it so "wrote it today" and "wrote it in the window" are both visible.
        # 2027-01-01 16:13 (main): the count said 14 while the row carried 11 outlets - it was the
        # window union, not the row's own list. A counter names what it counts: this is the list.
        it["outlet_count_union"] = len(_union)
        it["outlet_count"] = len([o for o in (it.get("outlets") or []) if isinstance(o, dict)])
        it["outlet_count_cycle"] = len(rows)
        it["outlets_excluded"] = dropped
        it["news_outlets"] = [r["name"] for r in rows]
        it["news_outlets_n"] = len(rows)

    # 2026-12-31 (main): a row cannot carry why_not="ready" while single_source is true. The 26 Dec
    # flip turns the label back into "ready" so a single-source row still publishes, and the outlet
    # pass only re-labels the rows it measured again - so a row marked single-source by the earlier
    # pass kept "ready" and the reason existed nowhere (measured: سهم-تسلا row, publishable false,
    # page_gates.outlets false, why_not "ready"). Normalised here, after publishable is computed, so
    # nothing downstream changes. thin-source and the other reasons stay as they are.
    # 2027-01-01 04:29 (main): المصدر الواحد label مش بوابة. اللي عدّى البوابتين واتحسب
    # `publishable` بيفضل `ready` والتسمية في `single_source` و`single_source_reason` (والقالب
    # بيطبعها على الصفحة). التسمية بـ`why_not` كانت بتقفل الصفحة في `trends-pages.py` بعد ما
    # الحكم عليها يبقى publishable — وده اللي خلّى ٥ صفوف «جاهزة» ومفيش صفحة.
    for it in items:
        # 2027-01-01 14:10 (main): a row classified onto a property with no site is not a row that can
        # be published. It falls back to the news property and says where it came from, so the record
        # keeps the truth instead of silently pointing at a 404.
        _r = (it.get("route_to") or "").strip()
        if _r and _r != REROUTE_FALLBACK and not site_alive(_r):
            it["rerouted_from"] = _r
            # 2027-01-01 17:45 (١٢٣): سبب الترحيل في حقله. كان بيتكتب في publishable_reason
            # وبيفضل عليها بعد ما الصف يبقى publishable على الموقع البديل.
            it["reroute_reason"] = "site not live: %s" % _r
            it["route_to"] = REROUTE_FALLBACK
            # 2027-01-01 18:10 (main): السقف اليومي بيتقاس على الوجهة، مش على الخاصية اللي اترحّل
            # منها الصف. `site_cap` كان بيتسجل قبل الترحيل، فصف وجهته `ala-ras-kol-daqiqa` (معفاة
            # من السقف) فضل محبوس على سقف `mostaqbal-alalam` ٣/٣ — موقع مش رايحله ومش بينشر من
            # ٨.٢ يوم. مقيس على فيد 15:47:34Z: ٢ صفوف محبوسة كده (SRMG · هل يساعد الذكاء).
            # العدّاد بيتحسب على المكان اللي الصفحة هتنزل فيه، والمعفاة بتتحقق على الوجهة كمان.
            _dst = REROUTE_FALLBACK
            _h2 = site_health.get(_dst) or {}
            it.pop("site_cap", None)
            if _dst in CAP_EXEMPT or _h2.get("cap") is None:
                it["site_status"] = "ok"
                it["site_cap_exempt"] = _dst
            else:
                _used2 = _cap_used.get(_dst, int(_h2.get("posts_today") or 0))
                it["site_cap"] = {"slug": _dst, "cap": int(_h2["cap"]), "used": _used2,
                                  "last_post": _h2.get("last_post"),
                                  "quiet_days": _h2.get("quiet_days"),
                                  "revival": bool(_h2.get("revival"))}
                if _used2 >= int(_h2["cap"]):
                    it["site_status"] = "daily_cap"
                else:
                    it["site_status"] = "ok"
                    _cap_used[_dst] = _used2 + 1
            # 2027-01-01 15:32 (main): a rerouted row must not become a second page for a story the
            # site already carries. If it does, it is recorded and skipped - no page, no publishable.
            _dup = None if it.get("page_exists") else already_published(it)
            if _dup:
                it["skipped_duplicate"] = _dup
                it["publishable"] = False
            else:
                # 2027-01-01 16:11 (main): calling publishable_verdict(it) with no gates recomputed
                # page_gates from the row's later state and bypassed the verdict the pass had already
                # stored. Measured on the 13:31:07Z feed: 2 rows carried publishable true with
                # page_gates.body false. The stored gates are the answer; this only re-asks the
                # question that changed - the route.
                it["publishable"] = publishable_verdict(it, it.get("page_gates"))
        if (it.get("single_source") and it.get("why_not") == "ready"
                and not it.get("publishable")):
            it["why_not"] = "single-source"
        # 2027-01-01 14:10 (main): why_not said "ready" on rows the daily cap was holding, so five
        # rows read as ready and hard done by. The field that answers "why not" now answers.
        elif (it.get("why_not") == "ready" and not it.get("publishable")
                and it.get("site_status") == "daily_cap"):
            it["why_not"] = "daily_cap"

    _union_saved = _outlet_union_save()
    if _union_saved:
        print("trends-publish: outlet union holds %d topics" % _union_saved)
    _learned = _save_outlet_map()
    if _learned:
        print("trends-publish: outlet name map +%d (now %d)" % (_learned, len(_OUTLET_MAP)))
    # 2027-01-01 (main): a row can carry an outlet as a bare name instead of a dict, and this summary
    # called .get() on every element - one string in one row crashed enrich() and stopped the publish on
    # nine consecutive runs (AttributeError: 'str' object has no attribute 'get', line 3639). A name with
    # no link is a real state: it is counted in `entries` and counts for neither url nor domain.
    _all_outlets = [o if isinstance(o, dict) else {"name": str(o)}
                    for it in items for o in (it.get("outlets") or [])]
    resolve_article_urls(items)
    # 2027-01-02 09:45 (main): the same story on two outlets is one story with two sources.
    _matched = _pool_corroborating_rows(items)
    # 2027-01-02 03:45 (main): a link is checked before it is allowed to corroborate.
    _checked = _check_article_links(items)
    if _checked:
        print("trends-publish: checked %d article links" % _checked)
    # 2027-01-02 03:20 (main): the count runs after the links are resolved, because before
    # resolution every outlet is a name and every row looks corroborated.
    _final_source_truth(items)
    summary = {
        "schema": "trends.feed-enrichment/1",
        "article_search": ARTICLE_SEARCH_STATS,
        "article_shape": ARTICLE_SHAPE_STATS,
        "bing_article": BING_ARTICLE_STATS,
        "at": iso(NOW),
        "fresh_hours": FRESH_HOURS,
        "items": len(items),
        "with_published_at": sum(1 for i in items if i.get("published_at")),
        "with_story_first_seen": sum(1 for i in items if i.get("story_first_seen")),
        "from_radar": sum(1 for i in items if i.get("story_first_seen_source") == "radar"),
        "status_counts": counts,
        "dropped_in_publish": {
            "input_items": _input_items,
            "published_items": len(items),
            "count": len(dropped_in_publish),
            "unaccounted": _input_items - len(items) - len(dropped_in_publish),
            "by_reason": {r: sum(1 for d in dropped_in_publish if d["reason"] == r)
                          for r in sorted({d["reason"] for d in dropped_in_publish})},
            "rows": dropped_in_publish[:60],
            "closed_reasons": ["source_refused", "source_unreachable", "source_error",
                               "no_body", "stale", "capacity", "title_fragment", "other"],
            "note": ("input_items is what the engine handed over, published_items is what the feed "
                     "carries, count is every row removed between them with a reason from "
                     "closed_reasons, and unaccounted must be 0. A non-zero unaccounted is a removal "
                     "point with no reason written, not a rounding difference."),
        },
        "age_ceiling": {"hours": AGE_CEILING_HOURS, "labelled_new_to_stale": aged_out,
                        "followup_hours": FOLLOWUP_MAX_AGE_HOURS, "labelled_followup": followups,
                        "pruned_from_pool": pruned_from_pool,
                        # 2027-01-01 (main): the number that decides (أ) or (ب) later - how many rows left
                        # because the cycle's ceiling filled, and how many were already old when met.
                        "capacity": capacity_rows, "stale_on_arrival": stale_rows},
        "source_health": {"closed_rows": closed_rows,
                          "closed_hosts": sorted(h for h in closed_hosts
                                                 if _is_closed(h, closed_hosts)),
                          "probe_targets": len(_all_probe_targets),
                          "probed": len(probe_targets)},
        "global": global_trends or {"note": "no global trend read on this cycle"},
        "arabic_wires": arabic_wires or {"note": "no Arabic wire read on this cycle"},
        "outlets": {
            "map_entries": len(_OUTLET_MAP),
            "map_learned": _learned,
            "entries": len(_all_outlets),
            "with_url": sum(1 for o in _all_outlets if o.get("url")),
            "with_domain": sum(1 for o in _all_outlets if o.get("domain")),
            "excluded_entries": sum(len(it.get("outlets_excluded") or []) for it in items),
            "from_bing": _bing_used,
            "rows_with_2plus": sum(1 for it in items if int(it.get("outlet_count") or 0) >= 2),
            "note": ("every outlet carries a link and a domain; video sites, aggregators, messengers "
                     "and republishes are dropped from the count, not counted as sources"),
        },
        "news_corroboration": {
            "checked": news_checked,
            "with_2plus": sum(1 for i in items if (i.get("news_outlets_n") or 0) >= 2),
            "single_source_rows": sum(1 for i in items if i.get("single_source")),
            "note": ("outlets Google News names for the same headline, checked on the rows the engine calls "
                     "single-source; recorded only, the two-source rule is main's"),
        },
        "wire_corroboration": {
            "items_with_matches": wire_hits,
            "threshold": 0.35,
            "single_source_items": sum(1 for i in items if i.get("single_source")),
            "single_source_with_2plus_wires": sum(1 for i in items
                                                  if i.get("single_source")
                                                  and (i.get("wire_outlets_n") or 0) >= 2),
            "note": ("how many separate Arabic wires carried each story, by title; recorded only - the "
                     "two-source rule is main's and this number does not relax it"),
        },
        "speed": speed_summary,
        "sources": {
            "probed": len(probes),
            "loaded": sum(1 for p in probes.values() if p.get("ok")),
            "failed": sum(1 for p in probes.values() if not p.get("ok")),
            "with_quote": sum(1 for i in items if i.get("quote")),
            "with_body": sum(1 for i in items if (i.get("body_words") or 0) > 0),
            "dropped_no_body": len(dropped_no_body),
            "dropped": dropped_no_body[:10],
            "unverified": sum(1 for i in items if i.get("source_verdict") == "unverified"),
            "two_domains": sum(1 for i in items if len(i.get("source_domains") or []) >= 2),
            "note": ("one request per row: does the source load, how many words it carries, and the first "
                     "sentence of it that states a number. The payload carries one article URL per story "
                     "and outlet names without links, so two domains per row is measured here, never assumed"),
        },
        "ledger_topics": len(ledger),
        "pages": page_counts,
        "candidates": {"ready": why_counts.get("ready", 0), "open": len(open_candidates),
                       "why_not": why_counts},
        "freshness": freshness_counts,
        "properties": {
            "checked": len(health),
            "non_arabic_targets": sum(1 for i in items if i.get("language_block")),
            "routed_to_site": routed_to_site,
            "route_site": ROUTE_SITE,
            "route_site_fields": sorted(ROUTE_SITE_FIELDS),
            "non_arabic_note": ("stories whose routed property is registered in another language: the "
                                "target is dropped and the story waits for an Arabic property"),
            "dead": sorted({i["property_dead"]["slug"] for i in items if i.get("property_dead")}),
            # main, 2027-01-01: the numbers he wants on every report. no_site must reach zero for a
            # property that answers 200; a row held at a property's daily ceiling says so instead.
            "no_site": sum(1 for i in items if i.get("site_status") == "no_site"),
            "no_site_rows": [{"slug": (i.get("site_blocked") or i.get("site_dead") or {}).get("slug"),
                              "why": (i.get("site_blocked") or {}).get("why")
                              or ("dead: %s" % (i.get("site_dead") or {}).get("status")),
                              "title_ar": (i.get("title_ar") or "")[:50]}
                             for i in items if i.get("site_status") == "no_site"][:10],
            "daily_cap_rows": sum(1 for i in items if i.get("site_status") == "daily_cap"),
            # main, 2027-01-01: "page_delta لكل خاصية في التقرير... ولو خاصية زادت أكتر من ١٠ صفحات
            # في ٢٤ ساعة بلّغني في نفس التقرير بأول سطر". The list is computed from the estate's own
            # sitemap, so a folder with no registry entry is caught the same way a property is.
            "page_delta": {k: (page_delta_total.get(k) if k in page_delta_total
                               else (v or {}).get("delta_24h"))
                           for k, v in (domain_pages or {}).items()
                           if page_delta_total.get(k) or (v or {}).get("delta_24h")},
            "page_delta_source": ("pages-count between daily snapshots" if page_delta_total
                                  else "lastmod only - no earlier snapshot yet"),
            "pages_24h": {k: {"pages": v.get("pages"), "delta_24h": v.get("delta_24h"),
                              "delta_7d": v.get("delta_7d"), "last_post": v.get("last_post"),
                              "dated": v.get("pages_dated")}
                          for k, v in sorted((domain_pages or {}).items(),
                                             key=lambda kv: -(kv[1].get("delta_24h") or 0))[:15]},
            "over_pages_24h": [{"slug": k,
                                "delta_24h": (page_delta_total.get(k) if k in page_delta_total
                                              else v.get("delta_24h")),
                                "by_lastmod": v.get("delta_24h"), "pages": v.get("pages")}
                               for k, v in sorted((domain_pages or {}).items(),
                                                  key=lambda kv: -(max(page_delta_total.get(kv[0]) or 0,
                                                                       kv[1].get("delta_24h") or 0)))
                               if max(page_delta_total.get(k) or 0,
                                      v.get("delta_24h") or 0) > OVER_PAGES_24H],
            "page_delta_note": ("delta_24h counts pages whose lastmod falls in the last day on the "
                                "estate sitemap; a page with no lastmod cannot be counted and pages_dated "
                                "says how many could"),
            "site_health": {s_: {"url": e.get("url"), "status": e.get("status"),
                                 "last_post": e.get("last_post"), "posts_today": e.get("posts_today"),
                                 "cap": e.get("cap"), "revival": e.get("revival"),
                                 "quiet_days": e.get("quiet_days"), "checked_at": e.get("checked_at"),
                                 # 2027-01-01 (main): the per-property numbers travel with the property,
                                 # so a cap can be read against what the property actually did today.
                                 "stats_from": e.get("stats_from"), "pages": e.get("pages"),
                                 "cap_source": e.get("cap_source"),
                                 "last_good_at": e.get("last_good_at"),
                                 "pages_dated": e.get("pages_dated"),
                                 "delta_24h": e.get("delta_24h"), "delta_7d": e.get("delta_7d")}
                            for s_, e in site_health.items() if not str(s_).startswith("_")},
            "unreachable": sorted({s_ for s_, st in health.items() if st == "unreachable"}),
            "note": ("dead means the property answered 404/410 or a 5xx; unreachable is a failed check "
                     "and does not stop a story"),
        },
        "duplicates": {
            "window_days": DUP_WINDOW_DAYS,
            "threshold": DUP_BLOCK_OVERLAP,
            "corpus_rows": len(corpus),
            "blocked": sum(1 for i in items if i.get("duplicate_of_published")),
            "updates": sum(1 for i in items if i.get("update_of")),
            "belongs_inside": sum(1 for i in items if i.get("belongs_inside_published")),
            "max_updates_per_page": MAX_UPDATES_PER_PAGE,
            "near_misses": sum(1 for i in items if i.get("near_published")),
            "note": ("blocked counts stories that repeat a page published inside the window; near_misses "
                     "counts stories within %.1f of the threshold and are recorded, not stopped"
                     % DUP_NOTE_OVERLAP),
        },
        "shortlist": {"max": SHORTLIST_MAX, "count": len(shortlist), "eligible": len(eligible),
                      "briefs": sum(1 for i in items if i.get("brief")),
                      "brief_max": BRIEF_MAX, "briefs_extra": briefed_extra,
                      "briefs_missing": len(brief_queue) - briefed_extra,
                      "brief_no_url": brief_no_url, "brief_thin": brief_thin,
                      # a thin brief has three causes and they need three fixes: the page gave no
                      # numbers, it gave no quotable sentences, or only one outlet carried the row.
                      # The three are counted independently, so they need not sum to brief_thin.
                      "brief_no_facts_extracted": brief_no_facts_extracted,
                      "fetch_suspect": sum(1 for i in items if i.get("fetch_suspect")),
                      "fetch_suspect_sample": [{"title_ar": (i.get("title_ar") or "")[:60],
                                                "source_url": i.get("source_url"),
                                                "body_words": i.get("body_words")}
                                               for i in items if i.get("fetch_suspect")][:5],
                      "brief_thin_few_facts": brief_thin_few_facts,
                      "brief_thin_single_outlet": brief_thin_single_outlet,
                      # and the two that say the brief never had a chance: the page refused us
                      # (blocked) or the page holds almost no prose (short_page).
                      "brief_blocked": brief_blocked,
                      "brief_blocked_sample": brief_blocked_sample,
                      "brief_no_numbers_sample": brief_no_numbers_sample,
                      "brief_thin_short_page": brief_thin_short_page,
                      # and whether the second outlet was even reachable: Google News answers the
                      # exact quoted title with 429 more often than the six-word query, and the
                      # difference is the whole fallback for a host that refused us.
                      "brief_alternates": dict(ALTERNATE_STATS),
                      # a story republished today that an outlet carried weeks ago is not news:
                      # counted here so the feed says how many were caught, not just that the rule exists.
                      "republished_old": republished_old,
                      "briefs_breaking": sum(1 for i in items
                                             if (i.get("brief") or {}).get("shape") == "breaking"),
                      "briefs_shortlist": sum(1 for r in shortlist if (r.get("brief") or {}).get("facts")),
                      "brief_errors": sum(1 for r in shortlist if (r.get("brief") or {}).get("error")),
                      # Counted over every row, not the five-row shortlist: a number measured on five
                      # rows cannot say whether the site's pages are linked to each other.
                      "with_topic_link": sum(1 for i in items if i.get("topic_links")),
                      "topic_link_rows_publishable": sum(1 for i in items
                                                         if int(i.get("outlet_count") or 0) >= 2
                                                         and i.get("quote")),
                      "topic_links_total": sum(len(i.get("topic_links") or []) for i in items),
                      "topic_link_candidates": sum(1 for i in items if i.get("field")),
                      "topic_link_candidates_subject": sum(1 for i in items if _subjects(i)),
                      "topic_links_by_field": sum(1 for i in items for l in (i.get("topic_links") or [])
                                                  if l.get("source") == "field"),
                      "topic_links_adjacent_field": sum(1 for i in items for l in (i.get("topic_links") or [])
                                                        if l.get("source") == "field-adjacent"),
                      "quote_missing": sum(1 for i in items if i.get("quote_missing")),
                      # 2027-01-01 (main): press / primary / primary+press, and the rows that carry a
                      # document, so "how many stories did an official document unlock" is a number.
                      "source_kind": {k: sum(1 for i in items if i.get("source_kind") == k)
                                      for k in ("press", "primary", "primary+press")},
                      "primary_document_rows": [
                          {"title_ar": (i.get("title_ar") or "")[:60], "route_to": i.get("route_to"),
                           "documents": i.get("primary_documents")}
                          for i in items if i.get("primary_documents")][:10],
                      "publishable": sum(1 for i in items if i.get("publishable")),
                      # 2027-01-01 (main): every funnel number carries its reason, and a feed that
                      # repeats itself names the source doing it. None when no source is above the share.
                      "dominant_source": _dominant_source(items),
                      # 2027-01-01 (main): the share of outlet entries that carry no domain. 30% on the
                      # 02:15Z feed - a name is not a verified publisher, and the count says so.
                      "outlets_without_domain": _outlets_without_domain(items),
                      "ready_not_publishable": sum(1 for i in items if i.get("why_not") == "ready"
                                                   and not i.get("publishable")),
                      "ready_not_publishable_sample": [
                          {"title_ar": (i.get("title_ar") or "")[:60], "route_to": i.get("route_to")}
                          for i in items if i.get("why_not") == "ready" and not i.get("publishable")][:6],
                      # Named, not counted: main asked to see what the generic rule takes out.
                      "topic_generic_subjects": sorted(generic_subjects(ledger, items))[:40],
                      "topic_generic_floor": len(_GENERIC_SUBJECTS),
                      "topic_link_need": 1,
                      "topic_links_from_batch": sum(1 for i in items for l in (i.get("topic_links") or [])
                                                    if l.get("source") == "batch"),
                      "max_age_hours": SHORTLIST_MAX_AGE_HOURS,
                      "skipped_old": len(skipped_old),
                      "min_numbers": BRIEF_MIN_NUMBERS,
                      "dropped_no_brief": len(dropped_no_brief),
                      "dropped_no_brief_sample": dropped_no_brief[:5],
                      "skipped_old_sample": skipped_old[:5],
                      "min_fit": SHORTLIST_MIN_FIT,
                      "below_fit_floor": len(below_fit),
                      "below_fit": below_fit[:10],
                      "of_items": len(items),
                      # main, 25 Dec: log the spread of the five across the properties every cycle. A
                      # single property taking the majority for five cycles running is not a taste
                      # question, it is a routing skew, and it should be visible as a number.
                      "stale_hours": STALE_HOURS,
                      "stale_story": len(stale_story),
                      "stale_story_sample": stale_story[:6],
                      "stale_checked": stale_checked,
                      "stale_unverified": stale_unverified,
                      "stale_unverified_sample": stale_unverified_rows[:6],
                      "site_top_n": SITE_TOP_N,
                      "site_taken": site_taken,
                      # What the move cost each property, so the trade is a number and not a claim.
                      "site_taken_by_property": {k: sum(1 for r in site_taken if r.get("was_routed_to") == k)
                                                 for k in sorted({r.get("was_routed_to") for r in site_taken
                                                                  if r.get("was_routed_to")})},
                      "site_min_score": SITE_MIN_SCORE,
                      "site_unmatched_rejected": len(site_unmatched_rejected),
                      "site_unmatched_rejected_sample": site_unmatched_rejected[:5],
                      "by_property": {k: sum(1 for r in shortlist if r.get("property") == k)
                                      for k in sorted({r.get("property") for r in shortlist if r.get("property")})},
                      "bar": ("ready, under %.0f hours old and carrying an Arabic title: not a duplicate "
                              "check, not single-source, not stale, not without a property" % FRESH_HOURS)},
        "ranking": {
            "focus_first": True,
            "focus_fields": sorted(FOCUS_FIELDS),
            "focus_properties": sorted(FOCUS_PROPERTIES),
            "focus_items": sum(1 for i in items if i.get("focus")),
            "other_items": sum(1 for i in items if not i.get("focus")),
            "focus_ready": sum(1 for i in items if i.get("focus") and i.get("why_not") == "ready"),
            "ready_items": sum(1 for i in items if i.get("why_not") == "ready"),
            "note": ("the three focus fields set the order, not the contents: every story stays in the "
                     "feed, and a focus story ranks first among the rows that can actually be built"),
        },
        "writing": {
            "pages_stamped": sum(1 for i in items if i.get("page_published_at")),
            "measured_hours": [i.get("write_latency_hours") for i in items
                               if i.get("write_latency_hours") is not None and i.get("write_latency_kind") == "measured"],
            "upper_bound_hours": [i.get("write_latency_hours") for i in items
                                  if i.get("write_latency_hours") is not None and i.get("write_latency_kind") != "measured"],
        },
    }
    payload["feed_enrichment"] = summary
    print("enriched %(items)d items: published_at %(with_published_at)d, story_first_seen "
          "%(with_story_first_seen)d (radar %(from_radar)d), %(status_counts)s, ledger %(ledger_topics)d"
          % summary)
    return payload

if not payload.get("items"):
    raise SystemExit("payload has no items, refusing to publish")
# The two state artifacts used to be copied only if the engine left a file behind, so a missing one left
# the previous copy in place and the step still printed "published ... with N items". A missing state file
# is a named failure now, checked before anything is written.
state = {f: os.path.join(".engine/data", f) for f in ("topics.json", "translations.json")}
missing = [p for p in state.values() if not os.path.exists(p)]
if missing:
    for p in missing:
        print("::error::engine state file missing: %s. Refusing to publish: the previous %s would ride "
              "along under a green publish." % (p, os.path.basename(p)))
    sys.exit(1)
payload = enrich(payload)

# --- two files: what a consumer reads, and everything the engine produced -------------------------
# 25 Dec: latest.json was 2.8 MB for 49 items and one key - handoff - was 1.08 MB of it. Nothing that
# reads the feed needs that. The dashboard, the prerender, the site build, the watchdog and the
# freshness gate read items, handoff.new_sites_line, run, demand_signals, title_dedupe, watchlist and
# generated_at. The rest is the engine's own record of the pass: worth keeping, not worth serving to
# every reader. It moves to latest-full.json, which the app build reads instead, and the history
# snapshot stays whole.
THIN_ITEM_DROP = (
    "discovery", "explain", "reach", "lead", "lead_source", "classification", "fit", "fit_ar",
    "sentiment", "weights", "weights_used", "niche", "niche_basis", "niche_reason", "platforms",
    "frames", "headline_sources", "publishing_use", "signal_layer", "pattern", "source_families",
    "discovery_sources", "unused_angle", "suggested_property", "route_confidence", "route_engine",
    "geographies", "title_ar_coverage_kind", "title_ar_glossary", "title_ar_glossary_coverage",
    "title_ar_note", "angle_ar_generic", "angle_ar_kind", "needs_new_site_engine",
    "new_site_reason", "foreign_note", "property", "story_rule", "seed_guard",
    "title_content_words", "title_complete", "title_ar_coverage",
)
# properties: 109 KB of site, blog and channel rows that /properties/ is generated from. It was
# moved out with the rest of the heavy blocks on 25 Dec and put back the same day: the generator reads
# it from the served feed, and a feed that cannot generate its own index is not thin, it is broken.
# 2027-01-01 (main): the engine computes a reason at every stage and the feed carried none of them, so
# the funnel read as a black box - 5374 raw rows became 69 topics and nothing said why. Copied here with
# each stage's own closed reason list, so a number can be argued with instead of believed. A stage that
# is absent did not run this pass; it is never written as a zero.
# Measured on the engine payload of 11 Dec: the eight stages are 191 KB raw. dupcheck alone is 185 KB of
# per-outlet comparison, so its evidence lists stay in latest-full.json (the app build reads that) and
# only its rule and counts are served; every other stage is cut to 25 evidence rows with the number cut
# stated beside it. Served funnel: ~6 KB.
_FUNNEL_STAGES = ("title_gate", "field_block", "named_block", "seed_guard", "no_fit",
                  "new_property_filter", "dupcheck", "dropped_after_build")
_FUNNEL_DROP = {"dupcheck": ("estate", "lead_pass", "comparisons")}


def _funnel_stage(name, v, max_rows=25):
    if not isinstance(v, dict):
        return v
    skip = _FUNNEL_DROP.get(name) or ()
    out = {}
    for k, val in v.items():
        if k in skip:
            continue
        if isinstance(val, list):
            out[k] = val[:max_rows]
            if len(val) > max_rows:
                out[k + "_more"] = len(val) - max_rows
        elif isinstance(val, dict):
            inner = {}
            for kk, vv in val.items():
                if isinstance(vv, list):
                    inner[kk] = vv[:max_rows]
                    if len(vv) > max_rows:
                        inner[kk + "_more"] = len(vv) - max_rows
                else:
                    inner[kk] = vv
            out[k] = inner
        else:
            out[k] = val
    return out


payload["funnel"] = {k: _funnel_stage(k, payload.get(k)) for k in _FUNNEL_STAGES
                     if payload.get(k) is not None}
payload["funnel"]["_note"] = ("every stage below carries the reason its own pass recorded; a stage that "
                              "is absent did not run, and no count here stands without one")
THIN_TOP = ("generated_at", "window_hours", "engine", "run", "feed_health", "feed_enrichment",
            "funnel", "title_dedupe", "demand_signals", "properties", "shortlist")


def thin_item(it):
    o = {k: v for k, v in it.items() if k not in THIN_ITEM_DROP}
    dc = o.get("dupcheck")
    if dc:
        # 26 Dec: the served feed kept only the verdict, so a reader could not tell a real duplicate
        # from a checker that was unsure - the number that decides it now travels with it.
        m = dc.get("match")
        o["dupcheck"] = {"verdict": dc.get("verdict"),
                         "title_overlap": dc.get("title_overlap"),
                         "matched_title": (m.get("title") if isinstance(m, dict) else None)}
    comp = o.get("components")
    if comp:
        o["components"] = {k: {"score": (v or {}).get("score") if isinstance(v, dict) else v}
                           for k, v in comp.items()}
    return o


def thin_properties(p):
    """/properties/ reads the note, the slug, the count and the topic titles - nothing else.

    The rows themselves come from empire-app/tools/properties.json; the feed only supplies the topics
    matched to each slug. Carrying name, url, subject and language here as well made a second source
    of truth for data this repository already holds, and 110 KB of it.
    """
    if not isinstance(p, dict):
        return p
    rows = []
    for r in (p.get("rows") or []):
        rows.append({"slug": r.get("slug"),
                     "topic_count": r.get("topic_count"),
                     "topics": [{"title": (t or {}).get("title") or (t or {}).get("topic")}
                                for t in (r.get("topics") or []) if isinstance(t, dict)]})
    return {"note": p.get("note"), "rows": rows}


def thin_payload(full):
    thin = {k: full[k] for k in THIN_TOP if k in full}
    if "properties" in thin:
        thin["properties"] = thin_properties(thin["properties"])
    h = full.get("handoff") or {}
    thin["handoff"] = {"new_sites_line": h.get("new_sites_line") or []}
    thin["watchlist"] = [{"slug": w.get("slug"), "title": w.get("title"),
                          "title_ar": w.get("title_ar"), "field": w.get("field"),
                          "source_url": w.get("source_url"), "why": "watchlist"}
                         for w in (full.get("watchlist") or []) if isinstance(w, dict)]
    thin["items"] = [thin_item(it) for it in (full.get("items") or [])]
    return thin


FULL = os.path.join(pub, "latest-full.json")
TMP = os.path.join(pub, "latest-full.json.tmp")
with open(TMP, "w", encoding="utf-8") as f:
    json.dump(payload, f, ensure_ascii=False)
os.replace(TMP, FULL)
thin = thin_payload(payload)
TMP = os.path.join(pub, "latest.json.tmp")
with open(TMP, "w", encoding="utf-8") as f:
    json.dump(thin, f, ensure_ascii=False)
os.replace(TMP, os.path.join(pub, "latest.json"))
print("feed: %d bytes served, %d bytes full, %d items, %d with a page"
      % (os.path.getsize(os.path.join(pub, "latest.json")), os.path.getsize(FULL),
         len(thin["items"]), sum(1 for i in thin["items"] if i.get("page_exists"))))
# 2027-01-01 (main): the redating list is built from evidence, not from names - one line per article a
# page itself contradicts, with the source, the link, the declared date, the date the page states and
# where it states it. radar.py reads a source on this list at its real date; nothing is deleted for it.
if REDATED:
    _RP = os.path.join(pub, "redated.json")
    try:
        _old = json.load(open(_RP, encoding="utf-8")) if os.path.exists(_RP) else {}
        _rows = (_old.get("records") or []) if isinstance(_old, dict) else []
    except Exception:                   # noqa: BLE001
        _rows = []
    _seen = {(r.get("source"), r.get("url")) for r in _rows if isinstance(r, dict)}
    for _r in REDATED:
        if (_r.get("source"), _r.get("url")) not in _seen:
            _rows.append(_r)
            _seen.add((_r.get("source"), _r.get("url")))
    _rows = _rows[-500:]
    try:
        with open(_RP + ".tmp", "w", encoding="utf-8") as _f:
            json.dump({"generated_at": iso(NOW),
                       "sources": sorted({r.get("source") for r in _rows if r.get("source")}),
                       "count": len({r.get("source") for r in _rows if r.get("source")}),
                       "records": _rows}, _f, ensure_ascii=False, indent=1)
        os.replace(_RP + ".tmp", _RP)
        print("redated: %d source(s) on the list, %d record(s) this pass"
              % (len({r.get("source") for r in _rows if r.get("source")}), len(REDATED)))
    except Exception as _e:             # noqa: BLE001
        print("redated: list not written (%s)" % type(_e).__name__)
# --- the Egypt queue: the section's own feed, so local coverage stops waiting for leftovers -------
# main, 28 Dec 17:52. Floor is main's condition: two outlets, so a water leak or a single-source
# incident does not become news. Nothing is taken from another property here.
EG_QUEUE = os.path.join(pub, "egypt-queue.json")
eg_all = [it for it in payload.get("items") or []
          if (it.get("geo") or {}).get("country") == "EG"]
eg_rows = [it for it in eg_all
           if int(it.get("outlet_count") or 0) >= 2
           and it.get("why_not") in ("ready", "no-property")]
eg_rows.sort(key=lambda it: (-float(it.get("score") or 0), str(it.get("story_first_seen") or "")))
eg_doc = {"schema": "trends.egypt-queue/1", "generated_at": new,
          "floor": "outlet_count >= 2", "count": len(eg_rows),
          "rows": [{"slug": it.get("slug"), "title_ar": it.get("title_ar"),
                    "title": it.get("title"), "score": it.get("score"),
                    "outlet_count": it.get("outlet_count"),
                    "place": (it.get("geo") or {}).get("place"),
                    "scope": (it.get("geo") or {}).get("scope"),
                    "source_url": it.get("source_url"),
                    "story_first_seen": it.get("story_first_seen"),
                    "page_exists": it.get("page_exists"),
                    "why_not": it.get("why_not")} for it in eg_rows]}
TMP = EG_QUEUE + ".tmp"
with open(TMP, "w", encoding="utf-8") as f:
    json.dump(eg_doc, f, ensure_ascii=False, indent=1)
os.replace(TMP, EG_QUEUE)
print("egypt queue: %d rows kept, %d Egyptian rows dropped for one outlet"
      % (len(eg_rows), sum(1 for it in eg_all if int(it.get("outlet_count") or 0) < 2)))

stamp = new.replace("-", "").replace(":", "")
shutil.copyfile(FULL, os.path.join(pub, "history", stamp + ".json"))
hdir = os.path.join(pub, "history")
for f in sorted(f for f in os.listdir(hdir) if f.endswith(".json"))[:-24]:
    os.remove(os.path.join(hdir, f))
have = set(os.listdir(hdir))
ipath = os.path.join(pub, "history.json")
try:
    runs = json.load(open(ipath)).get("runs") or []
except Exception:
    runs = []
items = payload.get("items") or []
entry = {"generated_at": new, "items": len(items), "snapshot": "history/" + stamp + ".json",
         "top": [{"title": i.get("title"), "score": i.get("score")} for i in items[:5]]}
runs = [r for r in runs if r.get("generated_at") != new]
runs.insert(0, entry)
runs = runs[:168]
for r in runs:
    if (r.get("snapshot") or "").split("/")[-1] not in have:
        r["snapshot"] = None
json.dump({"updated_at": runs[0]["generated_at"] if runs else None, "runs": runs},
          open(ipath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for f, p in state.items():
    shutil.copyfile(p, os.path.join(pub, "state", f))
write_status(new, True)
print("published", new, "with", len(items), "items")
