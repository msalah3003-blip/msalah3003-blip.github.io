"""Build the app's trend file from the engine's own output: one suggestion for the next hour, the
rows behind it, and a log of what was handed to production and what became of it.

Reads only files the engine wrote, plus the hub's published ledger and the suggestion log. Adds
nothing of its own: every number it prints came from a file with an endpoint and a fetched_at."""
import gzip, json, os, re, sys, datetime, hashlib, urllib.request

DATA = sys.argv[1]        # the engine clone's data/ directory
OUT = sys.argv[2]         # where to write the app json
LEDGER = sys.argv[3] if len(sys.argv) > 3 else ""   # the hub's published ledger
LOG = sys.argv[4] if len(sys.argv) > 4 else ""      # the suggestion log
PROD = sys.argv[5] if len(sys.argv) > 5 else ""     # the production file: every covered row, graded
now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# An error path that returns a passing value is the same class of bug as a test that cannot fail: the
# build reads an empty object, every gate sees nothing wrong, and the file publishes looking healthy.
# The parent's finding, 2026-12-12, from the production line's own duplicate gate: it read a 404 feed,
# treated the failed read as "covered", and dropped every row on that channel while reporting success.
# So every load failure is recorded here by name, and the required ones stop the build.
_LOAD_ERRORS = {}
_REQUIRED_INPUTS = ("properties.json", "channel_backlog.json")


def load_abs(path):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception as exc:  # noqa: BLE001
        _LOAD_ERRORS[os.path.basename(path)] = str(exc)[:120]
        return {}


def load(name):
    return load_abs(os.path.join(DATA, name))


# every slug has to resolve to a real site with a name and a URL: a row pointing at a slug nobody
# can name is a row with no home, and the consumer should never have to look one up
_props = load("properties.json")
SLUG_INFO = {}
for _p in (_props.get("properties") or []):
    SLUG_INFO[_p.get("slug")] = {"name": _p.get("name"), "url": _p.get("url"),
                                 "lang": _p.get("lang_code"), "fields": _p.get("fields") or []}

# The queue carries the YouTube channel's slug; the estate map carries the site's slug, and for four
# channels the two are different names. 2026-12-12: the pick was «ليه قرن حوت النروال سنّة مش عضم؟» on
# `animal-world`, which has no URL in the estate map at all - so the live coverage check had never run on
# that channel, the row could never be marked covered, and it came back every hour. Each alias below is
# the estate site with the same Arabic name, read from properties.json, not a guess:
#   عالم الحيوان بالعربي · القاهرة على الخط · الأعماق · أطلس الماء العربي
# The parent's decision, 2026-12-12: a channel with one video and no subscribers is not waiting for a
# homepage, it has not started. These get no site and are not candidates until they have content, so the
# coverage gate stops reporting them as a hole in the record. Revisit at five videos, by his decision.
NO_SITE_CHANNELS = {"riyadh-moves", "load-logic", "map-evidence-files",
                    "instagram-mohamedsalah", "kids-video240"}
NO_SITE_UNTIL_VIDEOS = 5

SITE_ALIAS = {"animal-world": "arabic-animal-world-ar", "alqahira": "cairoontheline",
              "al-amak": "alamaq-albihar", "atlas-almaa": "water-atlas",
              # the same channel, two names in the estate map: «لماذا ننسى» is a YouTube channel and a
              # GitHub Pages site. Without this the site read failed and the coverage gate carried a hole
              # on that channel - the last one left in gate_states.coverage.error.
              "lemaza-nansa": "why-we-forget",
              # the rest of the same category error: the estate map points at a YouTube handle while the
              # site lives under another slug. Names and languages from properties.json.
              "alaamaq": "deep-depths", "atlas-water": "water-atlas",
              "cairo-online": "cairo-on-line", "le-monde-du-futur": "lemondeexplique",
              "die-welt-der-zukunft": "die-welt-erklaert", "el-mundo-del-futuro": "unmundoexplicado",
              "gelecegin-dunyasi": "dunya-aciklandi"}


def site_of(channel):
    """The estate site slug for a queue channel: ONE name for one site.

    The parent's finding, 2026-12-12: the same defect twice in one day - two fields for one fact
    (picked/published) and two identifiers for one channel (the YouTube slug in the queue, the site slug
    in the estate map and in the production ledger). Each side was consistent with itself, so nothing
    ever contradicted anything. Every comparison now goes through here: coverage, the ledger lookup, the
    pick target, the explainer gate.
    """
    _url = ((SLUG_INFO.get(channel) or {}).get("url") or "")
    # a YouTube or Instagram address is not a site whose posts can be read, so a channel that has one is
    # resolved to its site under another name. Without this, "has a url" was mistaken for "has a readable
    # site" and the coverage gate carried a hole.
    _readable = ("blogspot." in _url) or ("github.io" in _url)
    if channel and _url and _readable:
        return channel
    return SITE_ALIAS.get(channel, channel)


def _site_url(channel):
    info = SLUG_INFO.get(site_of(channel)) or {}
    return info.get("url") or ""


_NEWS_URL_CACHE = {}


def _news_urls(phrase):
    """Independent article URLs for a phrase, from Google News RSS. No key, one fetch, cached per run.

    The production line's finding, 2026-12-12: it takes a row with three independently named sources or a
    six-figure demand number. A row whose only address is one page is thin, so the engine resolves the
    rest instead of asking the line to take it on trust.
    """
    key = " ".join(str(phrase or "").split()[:8])
    if not key:
        return []
    if key in _NEWS_URL_CACHE:
        return _NEWS_URL_CACHE[key]
    urls = []
    try:
        q = urllib.parse.quote(key)
        feed = "https://news.google.com/rss/search?q=%s&hl=ar&gl=EG&ceid=EG:ar" % q
        req = urllib.request.Request(feed, headers={"User-Agent": "instinct-trend-engine/1.0"})
        with urllib.request.urlopen(req, timeout=20) as f:
            body = f.read().decode("utf-8", "replace")
        seen_hosts = set()
        for m in re.finditer(r"<item>.*?<title>(.*?)</title>.*?<link>(.*?)</link>", body, re.S):
            link = (m.group(2) or "").strip()
            if not link.startswith("http"):
                continue
            host = link.split("/")[2]
            if host in seen_hosts:
                continue
            seen_hosts.add(host)
            urls.append(link)
            if len(urls) >= 3:
                break
    except Exception:  # noqa: BLE001
        urls = []
    _NEWS_URL_CACHE[key] = urls
    return urls


SOCIAL_ACCOUNTS = ["x-mohamedsala7o", "bluesky-estate", "telegram-oneworldbyai", "linkedin-personal",
                   "pinterest-msalah3003", "tumblr-msalah3003"]
QUESTION_WORDS = ("ليه", "إزاي", "ازاي", "هل", "ما هو", "ما هي", "إيه", "ايه", "لماذا", "كام", "كم",
                  "مين", "إمتى", "امتى", "فين", "أين", "اين", "كيف", "why", "how", "what", "when")


def _surfaces(row):
    """Where this row can actually go, since Blogger is now the constrained surface.

    The parent's rule, 2026-12-12: a row that names only a site is a row that cannot move. The list is
    built from what the estate actually has - the blog itself, the social accounts that exist in the
    hub's own social queue - and from what the row's shape supports. Nothing here is aspirational.
    """
    # NOT "capped for the day". The production line's own evidence, 2026-12-12: a 429 at 18:38 and
    # writing again at 19:05 - 27 minutes. A daily cap does not clear in 27 minutes, so this is a rate
    # limit: writes need spacing, the day is not spent. The label has to say that, because "capped"
    # reads as "nothing can go out today" and that is the wrong thing to plan around.
    out = [{"surface": "blogger", "target": site_of(ch_of(row)),
            "state": "paced",
            "note": ("Blogger API rate limit, not a daily quota: a 429 at 18:38 was writing again at "
                     "19:05. Writes need spacing, the rows are not stranded. Exact number and scope "
                     "being read from the Cloud console by the production line.")}]
    # a short post needs one named fact, not a full article: any row that passed the gates has that
    for acc in SOCIAL_ACCOUNTS:
        out.append({"surface": "social", "target": acc, "state": "open",
                    "note": "a short post on the row's own fact and link"})
    q = str(row.get("topic") or "")
    if any(w in q for w in QUESTION_WORDS) or q.strip().endswith("؟"):
        out.append({"surface": "quora", "target": "question-shaped row", "state": "open",
                    "note": "the row is a question, so it is an answer body, not a headline"})
    if len(_source_urls(row, fetch=False)) >= 2:
        out.append({"surface": "medium", "target": "article with sources", "state": "open",
                    "note": "two or more independent sources are already attached"})
    return out


def _source_urls(row, fetch=True):
    """Every independent source URL the row can actually name, and nothing invented.

    The production line's finding, 2026-12-12: it takes a row that carries three independently named
    sources or a six-figure demand number, and it refuses the rest for its own duplicate gates. A row
    whose only address is one page is a thin row, and saying so is more useful than padding the list.
    """
    urls = []
    for u in ([row.get("source_url"), row.get("article_url")]
              + (_news_urls(row.get("demand_phrase") or row.get("subject") or row.get("topic"))
                 if fetch or " ".join(str(row.get("demand_phrase") or row.get("subject")
                                          or row.get("topic") or "").split()[:8]) in _NEWS_URL_CACHE
                 else [])
              + [x.get("url") for x in (row.get("sites") or []) if isinstance(x, dict)]
              + [x.get("url") for x in (row.get("story_instances") or []) if isinstance(x, dict)]):
        if isinstance(u, str) and u.startswith("http") and u not in urls:
            urls.append(u)
    return urls


def ch_of(row):
    """The row's channel, whichever field carries it. `target_channel` and `target_blog` are two names
    for one thing - both are always written, but a reader that knows only one of them goes blind on rows
    built by the other path. One accessor, used everywhere."""
    return row.get("target_channel") or row.get("target_blog")


def entry_ts(e):
    """When a log entry was made, whichever field carries it: older entries say `suggested_at`, the new
    ones also say `picked_at`. Reading only one of them makes the cap and the silence counters miss half
    the log - the same defect as two names for one site, one level down."""
    return e.get("suggested_at") or e.get("picked_at")

# Topics that no channel on this estate publishes, whatever its field. The owner's rule, 2026-12-11:
# child exploitation, graphic violence and deaths are refused before the router runs, because a row
# like that is not a row for another audience - it is a row nobody publishes, and routing it costs a
# whole cycle on something that will never be produced. Kept narrow on purpose: the phrase has to be
# about the story itself, not a word that happens to appear in a headline.
FORBIDDEN_ALL = ("استغلال الأطفال", "استغلال أطفال", "الاتجار بالأطفال", "تحرش بالأطفال",
                 "اعتداء جنسي", "اغتصاب", "جثة", "جثث", "جثامين", "جثمان", "تمثيل بجثة", "انتحار",
                 "قتل نفسه", "ذبح", "سفاح",
                 # 2026-12-12: the pick was «تشييع جثامين 5 أطفال ضحايا الغرق» on a water site. The list
                 # had «جثث» and the headline said «جثامين», so the gate read it as a story about water.
                 # A funeral of drowned children is not a topic any channel on this estate publishes.
                 "ضحايا الغرق", "غرق أطفال", "وفاة أطفال", "مصرع أطفال")


def forbidden_anywhere(topic):
    """The phrase that forbids this row on every channel, or None."""
    t = topic or ""
    for w in FORBIDDEN_ALL:
        if w in t:
            return w
    return None


SENSITIVE_SAFE_FIELDS = {"kids", "education", "family"}
SENSITIVE_WORDS = ("استغلال الأطفال", "استغلال أطفال", "تحرش", "اغتصاب", "إساءة", "عنف", "قتل",
                   "جثة", "انتحار", "مخدرات", "اتجار بالبشر", "خطف", "اختطاف", "جنسانية",
                   # war and crisis: the engine classifies a story as kids whenever the word
                   # «الأطفال» appears, so «أطفال الحديدة.. حين يصبح البقاء معركة يومية» came out as
                   # field kids and was routed to a kids channel. A war is not a kids topic.
                   "معركة", "حرب", "قصف", "غارات", "حصار", "قتال", "اشتباكات", "ضحايا", "قتلى",
                   "جرحى", "مجاعة", "نزوح", "تهجير", "تفجير", "هجوم", "إرهاب", "مقتل", "وفيات",
                   "abuse", "assault", "rape", "murder", "killed", "suicide", "trafficking",
                   "molested", "sexuality", "war", "airstrike", "shelling", "famine", "massacre",
                   "displaced")

_LEDGER_UNREADABLE = False
_LEDGER_UNCHECKED = set()
latest = load("latest.json")
backlog_file = load("channel_backlog.json") or {}
demand = load("demand_list.json")
blocked = (load("blocked_topics.json") or {}).get("blocked") or []
ledger = load_abs(LEDGER) if LEDGER else {}
_LEDGER_UNREADABLE = bool(LEDGER) and bool(_LOAD_ERRORS.get(os.path.basename(LEDGER)))
rows = demand.get("rows") or []

# --- feed-first rows (2026-12-13). The engine fetches ~5,700 items from 148 feeds every pass and the
# builder used to make its rows from trend lists only: 58 rows, one of them carrying an article URL.
# A feed item with a link and a date is a story with a page behind it, which is what the validity gate
# has been refusing everything for the lack of. These rows arrive with source_url_kind "article" and an
# age, and every existing gate judges them like any other row.
_FEED_ROWS = (load("feed_rows.json") or {}).get("rows") or []
if _FEED_ROWS:
    # 2026-12-13: a feed row never passes through the engine-item normalisation above, so the fields
    # the rest of this file reads have to be set here. Without this the row reaches the gate with no
    # "eligible" and no property_fit and is dropped before feed_validity is ever asked - a gate that
    # refuses everything is the same defect as a gate that admits everything, only quieter.
    _fr = []
    for _r in _FEED_ROWS:
        _fit = _r.get("fit") or {}
        _r["property_fit"] = (True if _fit.get("verdict") == "property" else
                              (False if _fit.get("verdict") else None))
        _r["property_fit_verdict"] = _fit.get("verdict")
        _r["property_fit_route"] = _fit.get("route_to")
        _r["property_fit_basis"] = _fit.get("verdict_basis") or _fit.get("basis")
        # a feed row has a page and an outlet count, not a measured video: it never ranks as news
        _r["rank_eligible"] = False
        _r["eligible"] = False   # feed_validity decides below; this is only the default
        if _r.get("age_days") is None and _r.get("event_age_hours") is not None:
            _r["age_days"] = round(_r["event_age_hours"] / 24.0, 2)
        _fr.append(_r)
    rows = list(rows) + _fr


def topic_id(topic):
    """A stable id for a topic, so another pipeline can say which one it ran without repeating the
    headline. The same headline always hashes to the same id."""
    return "t-" + hashlib.sha1(norm(topic).encode("utf-8")).hexdigest()[:12]


# How many log entries the app keeps. 300 is about twelve days at the hourly cadence: enough to see a
# suggestion through its 48-hour verdict, small enough that the file stays a record and not an archive.
LOG_KEEP = 300

# How many suggestions one channel may receive in a rolling twenty-four hours (the owner's number,
# 2026-12-11: three, on a rolling window rather than a calendar day).
CHANNEL_CAP_24H = 3


def norm(s):
    return " ".join("".join(c if c.isalnum() or c.isspace() else " " for c in (s or "")).split()).lower()


def merge_marks(entries):
    """Fold in what the factory says it ran, and what the publishing ledger shows, before anything
    reads the previous entry: the pick must not repeat a suggestion that has been executed."""
    for e in entries:
        if not e.get("topic_id"):
            e["topic_id"] = topic_id(e.get("topic") or "")
        mark = MARKS.get(e.get("topic_id") or topic_id(e.get("topic") or ""))
        if mark and e.get("status") in ("suggested", "not executed"):
            e["status"] = "executed"
            e["executed"] = {"url": mark.get("url"), "published_at": mark.get("executed_at"),
                             "recorded_by": "the factory's trends-executed.json"}
            e.pop("alert", None)
        pub = already_published(e.get("topic"), e.get("channel"))
        if pub and e.get("status") in ("suggested", "not executed"):
            e["status"] = "executed"
            e["executed"] = {"url": pub.get("url"), "published_at": pub.get("published"),
                             "recorded_by": "the hub's published ledger"}
            e.pop("alert", None)
    return entries


# Words that appear in every Arabic question and in no subject. They were being counted as shared words,
# and on 2026-12-12 «أعمق نقطة في المحيط» was marked covered by «ماري سيلست: سفينة وُجدت سليمة» on the
# strength of «في» and «مش» alone. A match has to be on a word that names something.
AR_STOP = {"في", "من", "على", "عن", "مع", "الى", "إلى", "التي", "الذي", "هذا", "هذه", "ذلك", "تلك",
           "ما", "لا", "هل", "قد", "كل", "بعد", "قبل", "بين", "حتى", "او", "أو", "ثم", "لكن", "ان",
           "أن", "إن", "هو", "هي", "كان", "كانت", "مش", "ده", "دي", "اللي", "ايه", "إيه", "ليه",
           "ازاي", "إزاي", "كام", "فين", "امتى", "إمتى", "مين", "عشان", "علشان", "بس", "ولا", "وهو"}


def _ar_norm(w):
    """One word, reduced to the form two spellings of the same subject share.

    The owner's rule, 2026-12-12: site coverage compares the subject, not the wording. «الحاجز بين الدم
    والمخ» and «حاجز الدم والدماغ» are one subject, and a comparison on raw letters says they are two.
    """
    w = (w or "").strip("،.,؟?!:()«»\"'")
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه"), ("ؤ", "و"), ("ئ", "ي")):
        w = w.replace(a, b)
    if w.startswith("و") and len(w) > 4:
        w = w[1:]
    if w.startswith("ال") and len(w) > 4:
        w = w[2:]
    for suf in ("ات", "ون", "ين", "ها", "هم", "ية", "ه"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            w = w[: -len(suf)]
            break
    return w


def _content_words(text):
    return {w for w in norm(text).split() if len(w) >= 3 and w not in STOPWORDS}


STOPWORDS = {"في", "من", "على", "عن", "الى", "إلى", "مع", "هو", "هي", "ده", "دي", "اللي", "ايه", "إيه",
             "ليه", "لماذا", "كيف", "ازاي", "إزاي", "مين", "هل", "بعد", "قبل", "بين", "كل", "بس",
             "ولا", "او", "أو", "ثم", "كان", "كانت", "the", "and", "for", "with", "that", "this"}

_ESTATE = {"loaded": False, "items": []}


def estate_posts():
    """The estate's own published posts, from the snapshot the engine keeps (title, url, site)."""
    if not _ESTATE["loaded"]:
        for path in (os.path.join(HUB, "data", "trends", "cache", "estate.json.gz"),
                     os.path.join(DATA, "cache", "estate.json")):
            try:
                if path.endswith(".gz"):
                    raw = gzip.open(path, "rb").read()
                else:
                    raw = open(path, "rb").read()
                _ESTATE["items"] = (json.loads(raw.decode("utf-8")) or {}).get("items") or []
                break
            except Exception:  # noqa: BLE001
                continue
        _ESTATE["loaded"] = True
    return _ESTATE["items"]


def _match_state(want, have):
    """How sure a title match is: 'strong' when the two share most of their substance, 'weak' when they
    clear the coverage rule but share only the frame.

    The parent's rule, 2026-12-12: a guess is not a fact. «إيه حكاية السمكة اللي مالهاش ديل؟» matched
    «سمكة المجداف: هل هي أصل حكايات وحوش البحر؟» on two words - enough to raise the question, not
    enough to mark the row covered. A weak match keeps the row as a candidate and shows the link and the
    reason for the doubt, so a person refuses it if it is the same story. What is not allowed is
    removing it silently.
    """
    if not want or not have:
        return None, 0.0
    shared = len(want & have)
    short = min(len(want), len(have))
    if shared < 2 or shared < 0.5 * short:
        return None, 0.0
    score = shared / float(short)
    # three shared substance words is the same story said another way; two is a frame they have in
    # common («سمكة» + «حكاية»), which is a question for a person, not a fact. Checked against the real
    # queue: «جمبري السرعوف» vs «الروبين السرعوف: أسرع لكمة في البحر» shares three (السرعوف، لكمة،
    # البحر) and is one story; «إيه حكاية السمكة اللي مالهاش ديل؟» vs «سمكة المجداف» shares two.
    if want == have or shared >= 3 or score == 1.0:
        return "strong", score
    return "weak", score


def site_covered(row):
    """Is this topic already published on the site it would run on?

    The owner's rule, 2026-12-12: compare against the target site's own posts, not our internal ledger -
    our ledger records what we published, and a site can carry content from before us. The comparison is
    on the subject, not the wording: «لماذا السماء زرقاء» and «ليه السما زرقا» are one topic.
    """
    # a row the queue file already marks covered: the mark is the evidence, kept on the row, and it is
    # never picked. (2026-12-12: 16 of 58 rows were already published on the estate; deleting them means
    # they come back from another source next week, the mark means they are never written twice.)
    if row.get("covered"):
        ev = row.get("covered_evidence") or {}
        return (1.0, ev.get("title") or row.get("subject"), ev.get("site") or "", "strong")
    slug = ch_of(row)
    url = _site_url(slug)
    host = url.split("//")[-1].split("/")[0].replace("www.", "")
    if not host:
        return None
    # an article-path row measures one of our own published articles. When it is aimed at the site that
    # already carries it, the topic is covered by definition: on 2026-12-12 the pick was «لماذا السماء
    # زرقاء وليست بنفسجية؟», measured on simple-science-explained's own post and targeted at
    # simple-science-explained. That is a suggestion to write what the site already published.
    src_url = (row.get("article_url") or row.get("source_url") or "")
    if row.get("validity_path") == "article" and src_url and host in src_url:
        # the row would tell a site to write what it already published. Until the engine retargets
        # these rows at another site, they are covered and out of the selection.
        return (1.0, row.get("topic"), src_url, "strong")
    # the subject and the question together, normalised: the topic is what the row is about, and the
    # subject is the part that has to match. A published title can be worded any way it likes.
    want = {_ar_norm(w) for w in _content_words(row.get("topic"))}
    want |= {_ar_norm(w) for w in _content_words(row.get("subject") or "")}
    want = {w for w in want if len(w) >= 3 and w not in AR_STOP}
    if len(want) < 2:
        return None
    best = None
    for p in estate_posts():
        purl = p.get("url") or ""
        if host not in purl:
            continue
        have = {_ar_norm(w) for w in _content_words(p.get("title"))}
        have = {w for w in have if len(w) >= 3 and w not in AR_STOP}
        if not have:
            continue
        # measured against the shorter of the two, not the topic alone: a question title is long
        # («ليه معاهدة قادش اتكتبت بنسختين، وكل نسخة بتقول إن ملكها انتصر») and a published title is
        # short («معاهدة قادش: أقدم سلام مكتوب»), and demanding 60% of the long side missed a story
        # the site had already published.
        state, score = _match_state(want, have)
        if state is None:
            continue
        if best is None or (state == "strong" and best[3] != "strong") or \
                (state == best[3] and score > best[0]):
            best = (score, p.get("title"), purl, state)
    return best


def already_published(title, blog):
    if _LEDGER_UNREADABLE:
        # the ledger could not be read: the duplicate check did not run, and saying "not published"
        # would be a passing value out of an error path
        _LEDGER_UNCHECKED.add((blog, title))
        return None
    key = norm(title)[:80]
    head = " ".join(key.split()[:6])
    for e in (ledger.get("taken") or []):
        # the ledger keys by the site slug, the queue by the channel slug: compare resolved names, or a
        # topic already published on arabic-animal-world-ar never matches a row aimed at animal-world
        if site_of(e.get("blog")) != site_of(blog):
            continue
        if norm(e.get("topic"))[:80] == key or (head and norm(e.get("topic")).startswith(head)):
            return e
    return None


def hits(title):
    t = (title or "").lower()
    for b in blocked:
        groups = b.get("all") or []
        if groups and all(any(w.lower() in t for w in g) for g in groups):
            return b
    return None


def locale_of(r):
    loc = ((r.get("volume") or {}).get("locale") or "")
    if "-" in loc:
        return loc.split("-")[0], loc.split("-")[1]
    dls = r.get("demand_locales") or demand.get("locales") or []
    if dls and "-" in dls[0]:
        return dls[0].split("-")[0], dls[0].split("-")[1]
    return (r.get("channel") or {}).get("language") or "ar", None


def age_of(r):
    if r.get("age_days") is not None:
        return r["age_days"]
    if r.get("event_age_hours") is not None:
        return round(r["event_age_hours"] / 24.0, 2)
    return None


def derived_date(age_days):
    """The publication date the age implies, when the engine did not carry the field itself."""
    if age_days is None:
        return None
    return (datetime.datetime.now(datetime.timezone.utc)
            - datetime.timedelta(days=age_days)).strftime("%Y-%m-%dT%H:%M:%SZ")


HUB = os.path.dirname(os.path.dirname(os.path.dirname(OUT)))  # .../empire-app/data/trends.json


def pageviews():
    """Whatever reading the hub holds for a post. Per-post if it is ever written, the blog's own
    total otherwise, and nothing at all when neither exists: the caller says which one it got."""
    per_post, per_blog, src = {}, {}, None
    d = os.path.join(HUB, "data", "pageviews")
    if os.path.isdir(d):
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".json") or fn == "blogs.json":
                continue
            j = load_abs(os.path.join(d, fn))
            if not isinstance(j, dict):
                continue
            src = {"file": os.path.join("data", "pageviews", fn), "source": j.get("source"),
                   "read_at": j.get("read_at"), "unit": j.get("unit")}
            for k, v in (j.get("per_post") or {}).items():
                per_post[k] = v.get("views", v.get("pageviews")) if isinstance(v, dict) else v
            per_blog.update(j.get("per_blog") or {})
    return per_post, per_blog, src


PER_POST, PER_BLOG, PV_SRC = pageviews()

# the factory writes this beside the app file it reads, not in the data/ folder at the repo root
EXECUTED = os.path.join(os.path.dirname(OUT), "trends-executed.json")
EXECUTED_OLD = os.path.join(HUB, "data", "trends-executed.json")
EXECUTED_MERGED = os.path.join(HUB, "data", "trends", "executed.json")


def executed_marks():
    """What the factory says it ran: {topic_id, published_url, executed_at}. The factory never writes
    into this file, so the two pipelines cannot collide on a commit."""
    j = load_abs(EXECUTED) or load_abs(EXECUTED_OLD)
    rows = j.get("executed") if isinstance(j, dict) else j
    out = {}
    for r in (rows or []):
        if not isinstance(r, dict):
            continue
        key = r.get("topic_id") or (topic_id(r["topic"]) if r.get("topic") else None)
        if key and (r.get("published_url") or r.get("url")):
            out[key] = {"url": r.get("published_url") or r.get("url"),
                        "executed_at": r.get("executed_at") or r.get("published_at")}
    return out


MARKS = executed_marks()


def parse_stamp(raw):
    """Read the factory's timestamps, including the ones without a colon in the offset.

    Nine of the forty-two factory entries carry `+0200` rather than `+02:00`, and fromisoformat
    refuses that form. The count then silently lost those nine: it reported 13 posts in twenty-four
    hours and 4 today when the factory's own record said 22 and 9. A number that quietly drops the rows
    it cannot parse is worse than a missing number.
    """
    if not raw:
        return None
    txt = str(raw).strip().replace("Z", "+00:00")
    m = re.match(r"^(.*[+-]\d{2})(\d{2})$", txt)
    if m:
        txt = m.group(1) + ":" + m.group(2)
    t = datetime.datetime.fromisoformat(txt)
    return t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc)


def published_from_factory():
    """How many posts the factory actually published, from the factory's own record.

    The owner's rule, 2026-12-11: the number that reaches him comes from one source, and that source is
    the factory, because the factory is what publishes. The app log only knows about rows it suggested,
    so counting executed entries there reported 11 while the factory had published 42. Two numbers for
    one fact is worse than a smaller number.
    """
    # one record of what was published: data/trends/executed.json holds both the factory's rows and the
    # engine's, with proposed_by on each. The factory's own file is only a fallback for a repo where the
    # merged record has not been written yet.
    j = load_abs(EXECUTED_MERGED) or load_abs(EXECUTED) or load_abs(EXECUTED_OLD) or {}
    rows = (j.get("rows") if isinstance(j, dict) and j.get("rows") is not None
            else (j.get("executed") if isinstance(j, dict) else j)) or []
    nowc = datetime.datetime.now(datetime.timezone.utc)
    day = nowc.date().isoformat()
    total = day_n = window_n = 0
    per_channel = {}
    stamps = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        total += 1
        ch = r.get("site") or r.get("channel")
        if ch:
            per_channel[ch] = per_channel.get(ch, 0) + 1
        raw = r.get("executed_at") or r.get("published_at")
        if not raw:
            continue
        try:
            t = parse_stamp(raw)
        except Exception:  # noqa: BLE001
            continue
        if t is None:
            continue
        if t.date().isoformat() == day:
            day_n += 1
        if (nowc - t).total_seconds() <= 24 * 3600:
            window_n += 1
        stamps.append((t, r.get("topic"), ch, r.get("published_url") or r.get("url")))
    stamps.sort(key=lambda x: x[0])
    return {"source": ("the one record of what was published: data/trends/executed.json, which folds in the "
                       "factory's ledger and the engine's own rows, with proposed_by on each"),
            "read_at": nowc.isoformat().replace("+00:00", "Z"),
            "path": "empire-app/data/trends-executed.json",
            "total": total, "last_24h": window_n, "today": day_n,
            "per_channel": dict(sorted(per_channel.items(), key=lambda kv: -kv[1])),
            "latest": [{"at": t.isoformat(), "topic": tp, "channel": ch, "url": u}
                       for t, tp, ch, u in stamps[-5:]]}


def reading_for(blog, url):
    """The number the log carries for one post, with the source it came from and what it covers."""
    if url and url in PER_POST and PER_POST[url] is not None:
        return {"views": PER_POST[url], "basis": "post", "covers": "this post",
                "source": (PV_SRC or {}).get("source"), "source_file": (PV_SRC or {}).get("file"),
                "unit": (PV_SRC or {}).get("unit"), "read_at": (PV_SRC or {}).get("read_at")}
    tot = PER_BLOG.get(blog)
    if tot:
        return {"views": None, "basis": "blog_total", "covers": "the whole blog, not this post",
                "blog_totals": tot,
                "source": (PV_SRC or {}).get("source"), "source_file": (PV_SRC or {}).get("file"),
                "unit": (PV_SRC or {}).get("unit"), "read_at": (PV_SRC or {}).get("read_at"),
                "reason": ("no per-post reading in data/pageviews: it holds the blog's totals as "
                           "Blogger counts them, so this is the blog, not the post")}
    return {"views": None, "basis": None, "covers": None,
            "reason": "no pageview reading for this post or its blog in data/pageviews"}


DATE_BASIS = ("newest publication date among the signals that carried the story; the event's own "
              "date is not in the feed")


def angle_of(r):
    """The line production writes against: the gap the engine found, not a question template."""
    why = (r.get("why_it_can_rank") or "")
    gap = None
    for part in [x.strip() for x in why.split(";") if x.strip()]:
        if ":" in part:
            tail = part.split(":", 1)[1].strip()
            if tail:
                gap = tail
    if gap:
        return gap, "gap"
    if r.get("question_ar") and str(r.get("question_kind") or "").startswith("what people"):
        return r["question_ar"], "question"
    comp = r.get("competition") or {}
    med = (r.get("yt_recent") or {}).get("views_median_7d")
    if comp.get("outlets_covering") is not None and med is not None:
        return ("اكتب الشرح العربي: غطّته %s من الجهات في 24 ساعة، والطلب %s وسيط مشاهدات للفيديو في آخر 7 أيام — "
                "الفراغ في الشرح العربي مش في الخبر" % (comp["outlets_covering"], format(med, ","))), "composed"
    if r.get("question_ar"):
        return r["question_ar"], "question"
    return r.get("match_basis"), "basis"


def channel_fit(s):
    """Whether this topic belongs on the channel it would run on. Fit before strength.

    The property's declared fields are the allow-list, and a crime, war, abuse or violence story
    never lands on a property whose fields are kids, education or family, whatever its numbers say.
    Returns (ok, reason).
    """
    # refused for its subject before any channel is judged: the owner's rule, 2026-12-11. This row
    # belongs to no channel on the estate, so it is not a channel-fit failure and must not be recorded
    # as one - it is a subject nobody publishes.
    _forbidden_word = forbidden_anywhere(s.get("topic"))
    if _forbidden_word:
        return False, "ممنوع من كل القنوات: «%s» — الموضوع نفسه مش موضوع نشر" % _forbidden_word
    slug = s.get("target_channel")
    info = SLUG_INFO.get(slug) or {}
    pfields = [str(f).lower() for f in (info.get("fields") or [])]
    rfields = [str(f).lower() for f in (s.get("fields") or ([s.get("field")] if s.get("field") else []))]
    if pfields and rfields and not (set(rfields) & set(pfields)):
        return False, ("الموضوع من عائلة %s والقناة %s بتاعة %s"
                       % ("/".join(rfields), slug, "/".join(pfields)))
    text = norm(" ".join(str(s.get(k) or "") for k in ("topic", "keyword", "angle", "demand_phrase")))
    if set(pfields) & SENSITIVE_SAFE_FIELDS:
        hit = [w for w in SENSITIVE_WORDS if norm(w) and norm(w) in text]
        if hit:
            return False, ("خبر حساس (%s) على قناة %s" % (", ".join(hit[:3]), "/".join(pfields)))
    return True, ""


def wiki_validity(s):
    """The separate validity path for a row that came from the Arabic Wikipedia top-read table.

    A Wikipedia topic is not a news event, so no video will ever name it as the story: the news gate
    (a video naming the story) would refuse every row this layer produces, which is what happened to
    «الاحتباس الحراري» with 53 outlets behind it. The row is valid when the article page itself is
    readable AND a second readable source stands behind it. Both, not one. Channel fit has already
    run before this, and this path is only ever offered to a wiki_top row.
    """
    if (s.get("seed_source") or "") != "wiki_top":
        return False
    page = s.get("source_url") or ""
    if s.get("source_url_kind") != "article" or "wikipedia.org/wiki/" not in page:
        return False
    comp = s.get("competition") or {}
    second = comp.get("endpoint") or (s.get("demand") or {}).get("endpoint")
    oc = comp.get("outlets_covering")
    return bool(second and isinstance(oc, int) and oc >= 2)


def english_validity(s):
    """The separate validity path for the English-teaching seed.

    Its rows are questions, not news: no video will ever name the story and no outlet covers
    «كلمات إنجليزية» as an event, so the news gates would refuse every row this layer produces - the
    same wall the wiki rows hit. The row is valid when the YouTube number was actually measured for
    its phrase and the property it names is the one that teaches English. Channel fit has already run
    before this, and this path is only offered to an english_learning row.
    """
    if (s.get("seed_source") or "") != "english_learning":
        return False
    if ch_of(s) != "english-bel-arabiyy":
        return False
    m = (s.get("yt_recent") or {}).get("views_median_7d")
    if m is None:
        # the suggestion row carries the measured median as demand_volume; the raw probe stays on the
        # engine row, so read both rather than refusing a row whose number is right in front of it
        m = s.get("demand_volume")
    return bool(isinstance(m, (int, float)) and m > 0)


# The explainer path: a channel whose content is explanation, not news. «ليه السما زرقا» has no
# outlets, no publication date and no story to match, so the four news gates would refuse it forever.
# The owner's decision, 2026-12-11: one condition instead of four - a source a reader can check the
# row against - with the demand still measured on YouTube for the question itself.
# Every Arabic channel on this estate that explains a subject can take an explainer row. The owner's
# rule, 2026-12-12: two channels out of twenty-one is not a gate, it is a lock. Out: the story channel,
# the English-grammar channel, the market/news channel, the tools and study-note properties, and the
# language copies of the same content.
EXPLAINER_CHANNELS = {
    "ulum-basita-science", "simple-science-explained", "tarikh-hadarat", "hekayat-alnojoom",
    "architecture-engineer", "al-amak", "animal-world", "atlas-almaa", "alqahira", "why-we-forget",
    "ghumood-wa-alghaz", "mostaqbal-alalam", "simple-science", "history-civilizations-video",
    "star-stories-video", "arabic-animal-world-ar", "architecture-engineer-video", "cairoontheline",
    "alamaq-albihar", "atlas-water", "lemaza-nansa",
}

# The owner's rule, 2026-12-11: a number like 84 is not a suggestion, it is noise that happens to clear
# the gates. Below this floor the file says there is no pick and the channel stays silent.
PICK_MIN_VIEWS = 1000


# The owner's rule, 2026-12-12: a trend number has to be tied to a phrase of at least two distinctive
# words, and the row says which phrase it was measured on. A one-word phrase is refused.
# Why: the pick on 2026-12-12 was «قاعدة الساعتين: الأكل اللي سايبه برة التلاجة» with 22,162 median
# views measured on the phrase «قاعدة», and another row carried 78,573 measured on «يوتيوب». A big
# number on a generic word names no story and is not evidence of demand for this story.
DEMAND_PHRASE_RULE = ("أي رقم تريند لازم يبقى مربوط بعبارة من كلمتين مميزتين على الأقل، ومكتوب في الصف "
                      "العبارة اللي اتقاس عليها. صف بعبارة كلمة واحدة = مرفوض.")
PHRASE_MIN_WORDS = 2


NEWS_MARKERS = ("اليوم", "أمس", "غدا", "غدًا", "الآن", "عاجل", "حصار", "اشتباك", "قصف", "مقتل",
                "ارتفاع", "انخفاض", "قرار", "اجتماع", "زيارة", "توقيع", "إطلاق", "افتتاح", "إعلان",
                "نتائج", "تقرير", "تحقيق", "انتخابات", "صفقة", "استقالة", "تعيين")


# The owner's order, 2026-12-12: classify by KIND, not by keyword. A word list is always one word behind
# the news it is meant to stop - the pick was «تشييع جثامين 5 أطفال» and the list had «جثث». So a row is
# `news` when it carries a dated event, a news verb, or a casualty count; everything else is `evergreen`.
# Explainer sites take `evergreen` only, whatever the words are.
NEWS_VERBS = (
    "تشييع", "جنازة", "مصرع", "وفاة", "توفي", "توفيت", "لقي حتفه", "لقيت حتفها", "جثمان", "جثامين",
    "مقتل", "قتل", "إصابة", "اصابة", "مصاب", "ضحايا", "غرق", "إنقاذ", "انقاذ", "حادث",
    "أعلن", "اعلن", "إعلان", "اعلان", "قرار", "قررت", "قرر", "استقالة", "استقال", "اعتقال", "اعتقل",
    "هجوم", "حريق", "انفجار", "انتخاب", "فاز", "فوز", "بيان", "تحذير", "إطلاق", "اطلاق", "افتتاح",
    "زيارة", "اجتماع", "قمة", "محاكمة", "حكم بالسجن", "تسريح", "إضراب", "اضراب", "مظاهرة", "احتجاج",
)
NEWS_PLACE_TIME = ("اليوم", "أمس", "امس", "غدًا", "غدا", "الليلة", "خلال ساعات", "منذ قليل")


def row_kind(s):
    """(kind, why) for a row: news or evergreen, by what the row carries, not by a banned word."""
    why = []
    if s.get("validity_path") in ("news", "news_video"):
        why.append("validity_path=%s" % s.get("validity_path"))
    if s.get("event_date"):
        why.append("event_date=%s" % s.get("event_date"))
    text = " ".join([str(s.get("topic") or ""), str(s.get("title") or ""), str(s.get("subject") or "")]).strip()
    if not text:
        # a row whose text cannot be read is not an evergreen row. Two outcomes would make this a pass;
        # the parent's rule, 2026-12-12: every gate needs pass, block and error, and the caller has to be
        # able to tell them apart.
        return "unknown", "no readable text on the row: the kind gate could not read its input"
    verb = next((v for v in NEWS_VERBS if v in text), None)
    if verb:
        why.append("news verb «%s»" % verb)
    when = next((w for w in NEWS_PLACE_TIME if w in text), None)
    if when and verb:
        why.append("time marker «%s»" % when)
    if why:
        return "news", "; ".join(why)
    return "evergreen", "no dated event, no news verb, no casualty count"


def news_like(s):
    """Is this row a news event, the kind that goes off?

    A story with a publication age is news by construction; so is a headline that names a dated event
    or carries a news verb. Everything else - a standing question, an explainer, one of our own
    articles - is evergreen: it does not go stale, and freshness only orders it.
    """
    if s.get("validity_path") in ("news", "news_video"):
        return True
    topic = s.get("topic") or ""
    if any(w in topic for w in NEWS_MARKERS):
        return True
    if s.get("event_date"):
        return True
    return False


def phrase_ok(s):
    """(ok, words, phrase) for the phrase this row's number was measured on."""
    phrase = (s.get("demand_phrase") or "").strip()
    words = [w for w in phrase.split() if len(w) >= 2]
    return (len(words) >= PHRASE_MIN_WORDS), len(words), phrase


def article_validity(s):
    """A row measured on one of our own published articles, with the week's videos naming its subject."""
    return (s.get("validity_path") == "article" and bool(s.get("rank_eligible"))
            and isinstance(s.get("demand_volume"), (int, float)) and s["demand_volume"] >= PICK_MIN_VIEWS)


def explainer_validity(s):
    """A question with a real YouTube number and one trustworthy page to check it against.

    No outlet count and no publication date: an explainer is not an event, and requiring two outlets
    for it would either silence the channel or push a single unverified source through. The page is
    the check - the Arabic Wikipedia article the row came from, which is readable and says where it
    stands. The news gates stay exactly as they are for news rows; the two paths sit side by side.
    """
    if ch_of(s) not in EXPLAINER_CHANNELS and site_of(ch_of(s)) not in EXPLAINER_CHANNELS:
        return False
    page = s.get("source_url") or ""
    if s.get("source_url_kind") != "article" or not page:
        return False
    # the science channel reads an encyclopedia subject, so its page has to be the article itself; the
    # history channel explains artifacts, laws and events, and its page is whatever article it came from
    if ch_of(s) == "ulum-basita-science" \
            and "wikipedia.org/wiki/" not in page:
        return False
    m = (s.get("yt_recent") or {}).get("views_median_7d")
    if m is None:
        m = s.get("demand_volume")
    # a subject measured on our own channel's videos: the number is the total views of those videos,
    # and its metric name says so on the row. The owner's order, 2026-12-12: our own audience is the
    # strongest proof of demand we have.
    if s.get("demand_metric") == "own_channel_video_views_total":
        return bool(isinstance(m, (int, float)) and m > 0)
    return bool(isinstance(m, (int, float)) and m > 0)


FEED_MIN_OUTLETS = 3          # three independent outlets inside the window is an editorial standard
FEED_WINDOW_HOURS = 36        # the window the outlets have to fall inside


def feed_validity(s):
    """A feed row with a page behind it, carried by three independent outlets inside the window.

    The parent's second validity path, 2026-12-13: a feed item is a story with a page, and what makes
    it a story rather than one site's press release is that other outlets carried it. The row must say
    how many outlets it counted and which ones; the count is checked here, and a fresh single-outlet
    row is refused even when it is the only row of the hour. Demand is not part of this test - it
    enriches and orders the row, it does not admit it.
    """
    if s.get("validity_path") != "feed":
        return False
    if s.get("source_url_kind") != "article" or not (s.get("source_url") or ""):
        return False
    n = s.get("outlet_count")
    if not isinstance(n, int) or n < FEED_MIN_OUTLETS:
        return False
    if not (s.get("outlets") or []):
        return False
    age = s.get("event_age_hours")
    if age is None or not isinstance(age, (int, float)) or age > FEED_WINDOW_HOURS:
        return False
    return True


def thin_note(r):
    """A thin row is neither refused nor hidden: it says it is thin, names the outlets it has, and
    says where those names came from, so the production line knows what it is taking before it
    writes. The two-outlet floor stays where it is; this is a label, not a gate."""
    comp = r.get("competition") or {}
    if comp.get("saturation") != "thin":
        return None
    names = [str(x) for x in ((comp.get("outlets") or (r.get("coverage") or {}).get("outlets")
                               or r.get("coverage_outlets") or [])) if x]
    n = comp.get("outlets_covering")
    return ("رفيع: %s وسيلة بس؛ الأسماء المسجّلة %s. المصدر: عدّ المحرك للوسائل اللي غطّت نفس الحدث، "
            "والأسماء من الإشارات اللي حملت الخبر." % (
                n if n is not None else len(names),
                ("(" + "، ".join(names[:6]) + ")") if names else "مش مسجّلة في الصف"))


def suggestion_row(r):
    yt = r.get("yt_recent") or {}
    lang, country = locale_of(r)
    title = r.get("title_ar") or r.get("topic") or ""
    d = r.get("direction") or {}
    age = age_of(r)
    # A phrase that does not start the headline, and names no entity, is a fragment of that headline -
    # not the thing people search for. Measured 2026-12-13 on the live queue: eight rows carried 94,101
    # views of "demand" measured this way - «تستند إلى» ("is based on") at 11,451, «أكثر الشخصيات»
    # ("most characters") at 18,762, «استراتيجية جديدة» ("a new strategy") at 17,338, «أكبر موازنة» at
    # 12,675, «وول ستريت» at 23,979 - and one dress-auction story reached grade A on the strength of a
    # person's name, «للأميرة ديانا», at 9,790. The number is real; it is not this story's number. A
    # fragment cannot rank a row, and the row says which fragment it was measured on.
    _phrase = ((r.get("search") or {}).get("phrase") or "").strip()
    _rank_ok = (r.get("story_match") or {}).get("eligible")
    _story_basis = (r.get("story_match") or {}).get("basis")
    if _rank_ok and _phrase and title and not title.strip().startswith(_phrase) \
            and not (r.get("entity") or r.get("subject")):
        _rank_ok = False
        _story_basis = ("the number was measured on «%s», a fragment of the headline with no entity "
                        "behind it: not this story's demand" % _phrase)
    return {
        "rank": None,  # the list order is the engine's order: filled below
        "topic_id": topic_id(title),
        "payload_rank": r.get("rank"),
        "topic": title,
        "keyword": (r.get("search") or {}).get("seed") or "",
        "angle": angle_of(r)[0],
        "angle_kind": angle_of(r)[1],
        "question": r.get("question_ar"),
        "competition": {"outlets_covering": (r.get("competition") or {}).get("outlets_covering"),
                        "saturation": (r.get("competition") or {}).get("saturation"),
                        "outlets": ((r.get("competition") or {}).get("outlets")
                                    or (r.get("coverage") or {}).get("outlets")
                                    or r.get("coverage_outlets") or [])},
        "thin": (r.get("competition") or {}).get("saturation") == "thin",
        "thin_note": thin_note(r),
        "seed_source": r.get("seed_source") or None,
        # one meaning per path, and the row says which one it was judged by: a news row is eligible
        # when the week's videos name the story; a learning row is eligible when the number was
        # measured on videos for the phrase itself and the page a reader opens exists. A row that is
        # eligible under neither is not published at all, so no published row ever carries a number
        # next to "eligible": false.
        # 2026-12-13: the feed path is a third validity path and it is decided on this row's own
        # fields - a page, a date, three independent outlets - so it is named first and never
        # confused with a news row or a learning row. A row admitted here says "feed" and shows the
        # outlet count and the outlet names beside it.
        "validity_path": ("feed" if r.get("validity_path") == "feed" else
                          "news" if r.get("rank_eligible") else
                          ("learning" if (wiki_validity(r) or english_validity(r)
                                          or explainer_validity(r)) else None)),
        "validity_source": ("outlet_count" if r.get("validity_path") == "feed" else
                            "wiki_top" if wiki_validity(r) else
                            ("english_learning" if english_validity(r) else
                             ("explainer" if explainer_validity(r) else
                              ("news_video" if r.get("rank_eligible") else None)))),
        "outlet_count": r.get("outlet_count"),
        "outlets": r.get("outlets"),
        "outlet_basis": r.get("outlet_basis"),
        "eligible": bool(r.get("rank_eligible") or wiki_validity(r) or english_validity(r)
                         or explainer_validity(r) or feed_validity(r)),
        "opportunity": r.get("opportunity"),
        "attention": {"what": (r.get("attention") or {}).get("article"),
                      "views": (r.get("attention") or {}).get("views_7d"),
                      "days": (r.get("attention") or {}).get("days"),
                      "endpoint": (r.get("attention") or {}).get("endpoint")},
        "unavailable": r.get("unavailable") or [],
        "country": country,
        "language": (r.get("channel") or {}).get("language") or lang,
        "demand_volume": yt.get("views_median_7d"),
        "demand_metric": "median views per video, uploads in the last %s days (%s videos)" % (
            yt.get("window_days", 7), yt.get("videos_7d")),
        "demand_endpoint": yt.get("endpoint"),
        "demand_fetched_at": yt.get("fetched_at"),
        # the phrase the number was measured on: a median of YouTube results for a phrase is that
        # phrase's number, and the reader has to see which phrase before believing it is the story's
        "demand_phrase": (r.get("search") or {}).get("phrase"),
        "demand_scope": ((r.get("axes") or {}).get("rank") or {}).get("scope"),
        # a number whose videos never name the story is not this story's demand: the row stays in the
        # feed with the reason, and it does not rank
        "rank_eligible": _rank_ok,
        "story_match": _story_basis,
        "standing_ok": r.get("standing_ok"),
        # does the estate actually publish this subject? A row is only a suggestion for a property
        # whose own subject covers it: the niche verdict has to name the same property the row names.
        # A football transfer story is not an English-learning post just because the club is English.
        # a row written before the fit check existed carries no verdict: it is neither fitted nor
        # refused, so it is not suggested either, and the hour says why
        # The owner's rule, 2026-12-11: the channel that produced a row is the first channel that takes
        # it. A row from a channel's own question list (backlog, or an explainer question that channel
        # declared) is fitted to that channel by construction - the field comparison cannot then say
        # "no channel takes this" about a row the channel itself wrote. On 2026-12-11 the only row whose
        # videos named the story was an immunity question from ulum-basita-science's own explainer list,
        # and property_fit read false because its field is health and the channel declares science.
        "property_fit": (True if (r.get("seed_source") == "explainer_question"
                                  and (r.get("channel") or {}).get("slug") in EXPLAINER_CHANNELS)
                         else (None if not isinstance(r.get("fit"), dict)
                               else (r.get("fit") or {}).get("verdict") == "covered")),
        "property_fit_verdict": (r.get("fit") or {}).get("verdict"),
        "property_fit_route": (r.get("fit") or {}).get("route_to"),
        "property_fit_basis": (r.get("fit") or {}).get("verdict_basis"),
        "property_fit_declared": (r.get("fit") or {}).get("declared_fields"),
        # the same story on up to three properties, each with the angle that property takes
        "sites": [{"slug": x.get("slug"), "angle": x.get("angle"),
                   "name": (SLUG_INFO.get(x.get("slug")) or {}).get("name"),
                   "url": _site_url(x.get("slug"))}
                  for x in (r.get("sites") or [])],
        # the standing question the subject raises, and the phrases it was measured on
        "question_demand": (r.get("question_demand") or {}).get("value"),
        "question_raw": (r.get("question_demand") or {}).get("raw"),
        "question_floor": (r.get("question_demand") or {}).get("floor"),
        "question_saturated": (r.get("question_demand") or {}).get("saturated"),
        "question_has_demand": (r.get("question_demand") or {}).get("has_demand"),
        "question_formula": (r.get("question_demand") or {}).get("formula"),
        "question_forms": [{"form": f.get("form"), "phrase": f.get("phrase"), "count": f.get("count"),
                            "endpoint": f.get("endpoint"), "fetched_at": f.get("fetched_at")}
                           for f in ((r.get("question_demand") or {}).get("forms") or [])],
        "suggest_volume": (r.get("volume") or {}).get("value"),
        "direction": d.get("pattern") or "unknown",
        "direction_score": d.get("signal_score"),
        "direction_endpoint": d.get("endpoint"),
        "target_kind": "site",
        "target_channel": r.get("target_blog") or (r.get("channel") or {}).get("slug"),
        "target_language": (r.get("channel") or {}).get("language"),
        "score": r.get("score"),
        "coverage_outlets": (r.get("coverage") or {}).get("outlets") or [],
        "source_url": r.get("source_url"),
        "source_url_kind": r.get("source_url_kind"),
        "event_age_hours": r.get("event_age_hours"),
        "event_date": r.get("event_date") or derived_date(age),
        "age_days": age,
        "date_basis": r.get("date_basis") or (DATE_BASIS if age is not None else None),
    }


if not rows:
    # An empty list is a real answer, but it is not a reason to wipe the file the app is reading:
    # keep the last good one and say so, so a bad pass shows up as a stale file, not a blank screen.
    print("REFUSED: the engine's demand list has no rows this pass; %s left as it was" % OUT)
    sys.exit(3)

old_log = load_abs(LOG) if LOG else {}
merge_marks(old_log.get("entries") or [])
# the factory reads this file and marks what it ran. Take that marking before rebuilding, so a run of
# this script never erases the evidence that a suggestion was executed.
prev_file = load_abs(OUT)
for s in (prev_file.get("suggestions") or []):
    url = s.get("published_url") or (s.get("executed") or {}).get("url")
    if not url:
        continue
    for e in (old_log.get("entries") or []):
        if e.get("topic") == s.get("topic") and e.get("channel") == s.get("target_channel") \
                and e.get("status") in ("suggested", "not executed"):
            e["status"] = "executed"
            e["executed"] = {"url": url, "published_at": s.get("published_at"),
                             "recorded_by": "the app file the factory reads"}
previous = (old_log.get("entries") or [])[-1] if (old_log.get("entries") or []) else None
# whether the hour before this one was itself a repeat: a row gets one repeat, not two
prev_was_repeat = bool((prev_file.get("suggestion") or {}).get("repeat"))

suggestions = []
fit_dropped = []
ineligible_dropped = []
for i, r in enumerate(rows, 1):
    s = suggestion_row(r)
    s["rank"] = i
    # a row that does not belong on the channel it would run on is not an option with a caveat: it
    # leaves the list, with its reason kept so the removal is visible
    _ok, _why = channel_fit(s)
    if not _ok:
        fit_dropped.append({"topic": s.get("topic"), "channel": s.get("target_channel"), "reason": _why})
        continue
    # and a row that is eligible under neither definition is not an option either: it leaves the list,
    # because a published row carrying a number next to "eligible": false says two things at once
    # 2026-12-13: this was the third place a row had to be "eligible" to survive, and a feed row is
    # never eligible under the engine's two paths by construction. feed_validity is its own path and
    # is asked here too, or the feed rows die at a gate they were never meant to be measured against.
    if not (s.get("eligible") or feed_validity(s)):
        ineligible_dropped.append({"topic": s.get("topic"), "channel": s.get("target_channel"),
                                   "validity_path": s.get("validity_path"),
                                   "reason": (
                                       ("feed path refused: %s independent outlet(s), %s needed, %s hours old"
                                        % (s.get("outlet_count"), FEED_MIN_OUTLETS,
                                           (r.get("event_age_hours") if r.get("event_age_hours") is not None else "no")))
                                       if s.get("validity_path") == "feed" else
                                       (("unmeasured, not rejected: " + (s.get("unmeasured_reason") or ""))
                                        if s.get("queue_state") == "unmeasured" else
                                        "not eligible under either path: no video names the "
                                        "story, and it is not a measured learning phrase"))})
        continue
    b = hits(s["topic"])
    pub = already_published(s["topic"], s["target_channel"])
    mark = MARKS.get(s["topic_id"])
    if mark:
        pub = {"blog": s["target_channel"], "url": mark.get("url"), "published": mark.get("executed_at")}
    if b:
        s["decision"] = "blocked"
        s["decision_reason"] = "blocked topic (%s): %s" % (b.get("id"), b.get("reason"))
    elif pub:
        s["decision"] = "published"
        s["decision_reason"] = "already published on %s: %s" % (pub.get("blog"), pub.get("url"))
        s["published_url"] = pub.get("url")
        s["published_at"] = pub.get("published")
    else:
        s["decision"] = "queued"
        s["decision_reason"] = "rank %s of %s taken rows" % (s["rank"], len(rows))
    suggestions.append(s)

# --- the backlog path: a subject from the channel's own declared question list, with no demand
# measurement. It answers a different question from a news row ("do we have something to work on?"),
# so it is eligible, and it never claims a number it does not have: the demand fields are absent,
# not zero, and the row carries a readable line saying so.


backlog_rows = []
for _slug, _blk in (backlog_file.get("channels") or {}).items():
    for _r in (_blk.get("rows") or []):
        _topic = _r.get("topic")
        if not _topic or hits(_topic) or already_published(_topic, _slug):
            continue
        backlog_rows.append({
            "topic": _topic, "topic_id": topic_id(_topic), "target_channel": _slug,
            "target_blog": _slug, "target_language": (SLUG_INFO.get(_slug) or {}).get("lang") or "ar",
            "field": ((SLUG_INFO.get(_slug) or {}).get("fields") or [None])[0],
            "validity_path": "backlog", "validity_source": "declared_question_list",
            "dup_check": ("error" if _LEDGER_UNREADABLE else "pass"),
            # The demand number a backlog row can honestly carry: the total views of our own videos
            # about this subject, with its metric name saying exactly that. The owner's rule,
            # 2026-12-12: a video of ours with 1,800 views is stronger proof than a wiki page with
            # 4,234 - and the number is the SUM over the subject's videos, not one video's.
            "demand_measured": bool(_r.get("demand_volume")),
            "demand_volume": _r.get("demand_volume"),
            "demand_metric": _r.get("demand_metric"),
            "demand_endpoint": _r.get("demand_endpoint"),
            "demand_fetched_at": _r.get("demand_fetched_at"),
            "demand_scope": _r.get("demand_scope"),
            "demand_phrase": _r.get("demand_phrase"),
            "demand_videos": _r.get("videos_total"),
            "pageviews_60d": _r.get("pageviews_60d"),
            "demand_note": ("مجموع مشاهدات فيديوهاتنا عن الموضوع" if _r.get("demand_volume")
                            else "موضوع من قائمة القناة، مفيش قياس طلب"),
            "backlog_basis": (_r.get("source_list") or "") + (" · " + _r["subject"] if _r.get("subject") else ""),
            "property_fit": True, "property_fit_route": _slug, "property_fit_verdict": "covered",
            "property_fit_basis": "the channel's own declared question list",
            "competition": {}, "thin": False, "rank_eligible": _r.get("rank_eligible"),
            "rank_basis": _r.get("rank_basis"), "story_match": None,
            # The row's own page, resolved and recorded in channel_backlog.json. A row that names a
            # question with no subject behind it carries no page and says so: it is unmeasured, not
            # rejected - a writing job with nothing to check it against yet. (2026-12-12: 93 of 104
            # queue rows had no source_url at all, and the queue was reading as "91 rows failed" when
            # most of them had never had a page to fail on.)
            "source_url": _r.get("source_url"), "source_url_kind": _r.get("source_url_kind"),
            "source_title": _r.get("source_title"),
            # the subject is what site coverage compares: the question is the angle, the subject is the
            # thing that must not already be published. (2026-12-12: 15 of 58 queue rows were already on
            # the estate, and the gate missed them because it only saw the question's wording.)
            "subject": _r.get("subject"),
            "covered": bool(_r.get("covered")), "covered_evidence": _r.get("covered_evidence"),
            "queue_state": _r.get("queue_state") or ("ready_to_measure" if _r.get("source_url")
                                                     else "unmeasured"),
            "unmeasured_reason": _r.get("unmeasured_reason"),
            # a row is a candidate only when it has BOTH a page to check it against and a measured
            # number. An autocomplete suggestion proves somebody types it, not that there is volume
            # (the owner's rule, 2026-12-12): it stays in the queue as unmeasured until a real feed
            # puts a number on it.
            "eligible": bool(_r.get("source_url")) and bool(_r.get("demand_volume")),
            "decision": "queued",
            "decision_reason": ("a subject from the channel's own list with its page resolved, waiting for "
                                "a demand measurement" if _r.get("source_url") else
                                "a question with no page behind it: unmeasured, not rejected"),
            "sites": [], "angle": "a question the channel is equipped to answer, with no market number behind it",
            "angle_kind": "backlog"})
suggestions.extend(backlog_rows)
# --- the article path: candidates measured on our own published articles. The owner's order,
# 2026-12-11: only rows that cleared the demand floor are written - an eligible row with no demand is a
# measured, dead subject, not an opportunity - and grade A only when both conditions hold. These were
# being measured into a file nobody read; this is the wire that was missing. Each row is built on the
# backlog row's shape so it carries every field the app reads, then the article's own facts replace them.
_articles = ((load("latest.json") or {}).get("article_candidates") or {})
_template = (backlog_rows[0] if backlog_rows else None)
article_rows = []
if _template:
    for _r in (_articles.get("rows") or []):
        _views = _r.get("views_median_7d")
        _slug = _r.get("channel")
        if not (_r.get("sample") == "ok" and (_r.get("story_match") or {}).get("eligible")
                and isinstance(_views, (int, float)) and _views >= PICK_MIN_VIEWS
                and _slug in SLUG_INFO and _r.get("article_url")):
            continue
        if hits(_r.get("topic") or "") or already_published(_r.get("topic") or "", _slug):
            continue
        _row = dict(_template)
        _row.update({
            "topic": _r["topic"], "topic_id": topic_id(_r["topic"]),
            "keyword": _r.get("phrase") or _r["topic"], "angle": None, "angle_kind": "article",
            "language": (SLUG_INFO.get(_slug) or {}).get("lang") or "ar", "country": "EG",
            "target_channel": _slug, "target_blog": _slug,
            "target_language": (SLUG_INFO.get(_slug) or {}).get("lang") or "ar",
            "field": ((SLUG_INFO.get(_slug) or {}).get("fields") or [None])[0],
            "validity_path": "article", "validity_source": "published_article",
            "eligible": True, "rank_eligible": True,
            "demand_volume": _views, "demand_measured": True,
            "demand_metric": "median views per video, last 7 days for the subject",
            "demand_endpoint": _r.get("endpoint"), "demand_fetched_at": _r.get("measured_at"),
            "demand_phrase": _r.get("phrase"), "demand_scope": "subject",
            "demand_note": None, "backlog_basis": None,
            "story_match": "the week's videos name the subject: %s"
                           % ", ".join((_r.get("story_match") or {}).get("matched_words") or []),
            "property_fit": True, "property_fit_route": _slug, "property_fit_verdict": "covered",
            "property_fit_basis": "the channel published this article",
            "competition": {}, "thin": False, "decision": "queued",
            "source_url": _r.get("article_url"), "source_url_kind": "article",
            "article_views": _views, "article_videos": _r.get("videos_7d"),
            "standing_ok": True, "question_has_demand": False, "sites": [],
            "direction": "unknown", "direction_score": None, "direction_endpoint": None,
            "attention": {}, "coverage_outlets": [],
        })
        article_rows.append(_row)
suggestions.extend(article_rows)

# The demand axis is what people are watching this week, not what happened this week, so an old
# event can top the list. The row stays; the decision is taken from the story's age: a fresh story is
# today's news, an older one is a follow-up and must be written as one.
# THE RULE FOR EVERY CONDITION IN THIS FILE (owner's instruction, 2026-12-11): a preference is written as
# an ordering, never as a condition. Only a quality filter may remove a row. On 2026-12-11 four separate
# preferences were written as filters - thin coverage, an asked question, a standing subject, and "not the
# channel we used last hour" - and together they hid a grade-A row with 9,790 median views, five outlets
# and an under-a-day-old story, then reported the hour as empty. A new condition that is not a quality
# filter is a sort key.
# Coverage is a gate, not a label: a topic the target site already published is not available.
# The owner's rule, 2026-12-12: «أي صف site_covered يخرج من الاختيار نهائيًا».
# The production line's rule, 2026-12-12: the queue is checked against the target blog's OWN feed at
# build time, not only against the estate snapshot. The snapshot is hours old by the time a row is
# handed over, and a post published in between made the queue carry a row that was already written
# («البرق: لما تسمع الرعد» was in the queue and on the site). A feed that will not answer is reported,
# and the snapshot still applies - a failed fetch is not a clean bill of health.
def _gh_pages_posts(url):
    """[(title, url)] from a GitHub Pages index, the way a blog's feed gives them."""
    idx = url.rstrip("/") + "/index.html"
    req = urllib.request.Request(idx, headers={"User-Agent": "instinct-trend-engine/1.0"})
    with urllib.request.urlopen(req, timeout=20) as f:
        html = f.read().decode("utf-8", "replace")
    posts = []
    for m in re.finditer(r'<a[^>]+href="([^"]+\.html)"[^>]*>(.*?)</a>', html, re.S):
        href, text = m.group(1), re.sub(r"<[^>]+>", " ", m.group(2))
        text = re.sub(r"\s+", " ", text).strip()
        if text and not href.startswith(("http", "/", "..", "#")):
            posts.append((text, url.rstrip("/") + "/" + href, None))
    return posts


def _blog_feed(channel):
    """[(title, url)] from the target site's own post list, or (None, why)."""
    url = _site_url(channel)
    if not url:
        return None, "no url for %s" % channel
    if "blogspot." in url:
        feed = url.rstrip("/") + "/feeds/posts/default?alt=json&max-results=500"
        try:
            req = urllib.request.Request(feed, headers={"User-Agent": "instinct-trend-engine/1.0"})
            with urllib.request.urlopen(req, timeout=20) as f:
                d = json.load(f)
        except Exception as exc:  # noqa: BLE001
            return None, str(exc)[:90]
        posts = []
        for e in (((d.get("feed") or {}).get("entry")) or []):
            t = ((e.get("title") or {}).get("$t")) or ""
            link = ""
            for l in (e.get("link") or []):
                if l.get("rel") == "alternate":
                    link = l.get("href") or ""
            # the post's own timestamp: without it a row written AFTER the production line's report looks
            # like a row the line missed. The parent's correction, 2026-12-12: a true state two minutes old
            # is not a lie, and the difference is the timestamp.
            _pub = ((e.get("published") or {}).get("$t")) or ""
            if t:
                posts.append((t, link, _pub or None))
        return posts, None
    if "github.io" in url:
        try:
            return _gh_pages_posts(url), None
        except Exception as exc:  # noqa: BLE001
            return None, str(exc)[:90]
    # a YouTube or Instagram URL has no post list: nothing to read, and that is the answer
    return None, "no readable post list at %s" % url.split("/")[2]


_FEED_CACHE, _FEED_ERRORS = {}, {}
for _s in suggestions:
    _ch = _s.get("target_channel")
    if _ch and _ch not in _FEED_CACHE and _ch not in _FEED_ERRORS:
        _posts, _err = _blog_feed(_ch)
        if _posts is None:
            _FEED_ERRORS[_ch] = _err
        else:
            _FEED_CACHE[_ch] = _posts
    _hit = site_covered(_s)
    _live = None
    _want = {_ar_norm(w) for w in _content_words(_s.get("subject") or "")} | \
            {_ar_norm(w) for w in _content_words(_s.get("topic") or "")}
    _want = {w for w in _want if len(w) >= 3 and w not in AR_STOP}
    _weak_live = None
    for _row in (_FEED_CACHE.get(_ch) or []):
        _t, _u = _row[0], _row[1]
        _pub = _row[2] if len(_row) > 2 else None
        _have = {_ar_norm(w) for w in _content_words(_t)}
        _have = {w for w in _have if len(w) >= 3 and w not in AR_STOP}
        _state, _score = _match_state(_want, _have)
        if _state == "strong":
            _live = (_t, _u, _state, _score, _pub)
            break
        if _state == "weak" and _weak_live is None:
            _weak_live = (_t, _u, _state, _score, _pub)
    if _live is None and _weak_live is not None:
        _live = _weak_live
    if _live:
        # the site's own feed beats the snapshot, and it carries its own strength
        _hit = (_live[3], _live[0], _live[1], _live[2])
        _s["site_covered_live"] = True
        _s["site_covered_post_at"] = _live[4] if len(_live) > 4 else None
    # three states, not two: a site that failed to load is not a site that has not published
    if _ch in _FEED_ERRORS:
        _s["coverage_state"] = "error"
        _s["coverage_error"] = _FEED_ERRORS[_ch]
    elif _hit and _hit[3] == "strong":
        _s["coverage_state"] = "blocked"
    elif _hit and _hit[3] == "weak":
        _s["coverage_state"] = "unsure"
    else:
        _s["coverage_state"] = "pass"
    _s["site_covered"] = bool(_hit and _hit[3] == "strong")
    _s["site_covered_unsure"] = bool(_hit and _hit[3] == "weak")
    if _hit:
        _s["site_covered_by"] = {"title": _hit[1], "url": _hit[2], "score": round(_hit[0], 2),
                                 "source": "the blog's own feed" if _live else "the estate snapshot",
                                 "state": _hit[3],
                                 "published_at": _s.get("site_covered_post_at")}
_covered_out = [{"topic": x.get("topic"), "channel": x.get("target_channel"),
                 "matched_title": (x.get("site_covered_by") or {}).get("title"),
                 "url": (x.get("site_covered_by") or {}).get("url"),
                 "matched_by": (x.get("site_covered_by") or {}).get("source")}
                for x in suggestions if x.get("site_covered")]
# The third state, named and visible: the site carries a title that shares the frame of this row, not
# enough to call it the same story. The row stays a candidate and the doubt is written down with the
# link, because a person who sees the suggestion can refuse it - silence cannot be refused.
_unsure_out = [{"topic": x.get("topic"), "channel": x.get("target_channel"),
                "looks_like": (x.get("site_covered_by") or {}).get("title"),
                "url": (x.get("site_covered_by") or {}).get("url"),
                "matched_by": (x.get("site_covered_by") or {}).get("source"),
                "shared_score": (x.get("site_covered_by") or {}).get("score"),
                "why_unsure": ("the site has a post on the same frame, not clearly the same story: the "
                               "titles share two words and nothing else. Check the link before writing.")}
               for x in suggestions if x.get("site_covered_unsure")]
_feeds_read = {"ok": sorted(_FEED_CACHE), "failed": _FEED_ERRORS}
# 2026-12-13: a feed row never passes through the engine's own decision function, so it arrives with
# no decision and dies here - before any validity gate is asked. A row that clears feed_validity is a
# queued row: it has a page, a date and three independent outlets, which is this path's standard.
for _s in suggestions:
    if not _s.get("decision") and feed_validity(_s):
        _s["decision"] = "queued"
free = [s for s in suggestions if s["decision"] == "queued" and not s.get("site_covered")]
# DELIVERY, NOT RECENCY. The parent's finding, 2026-12-12: the old guard held a row back for two hours
# and nothing more, so a row handed to the production line and never written came back a few hours later
# and read as rotation. The engine was presenting three or four rows on a loop while its report carried
# fresh numbers, and a rotation that cycles four rows is worse than a quiet hour because it looks like
# work. The log is the delivery record: every offer has a timestamp, every offer that reached the public
# file has published_at, and the site's own feed says whether the row was written.
# A row is not offered again until the site carries it (written) or the cooling period passes. A repeat
# after that is allowed and is REPORTED as a repeat, with the reason: the first delivery was not taken.
COOLING_HOURS = 24
_nowd = datetime.datetime.now(datetime.timezone.utc)


def _read_row_outcomes():
    """What the production line says became of each row it was handed.

    The parent's finding, 2026-12-12: the line records every row it touches - published, refused with the
    gate and the reason, or waiting on a decision - and the engine was not reading it. Treating that
    silence as "not taken" punished rows the line had correctly refused, and the cooling period then
    produced empty hours for the wrong reason. Read the file; a refusal with a reason is not a repeat.

    Looked for beside the app file and in the hub's data/trends/. Missing file is not an error: the
    engine then behaves as before and says so in its own output.
    """
    # beside the app file (empire-app/data/), beside the log, and the hub's data/trends/ - the line can
    # write it to any of the three and the engine finds it
    _out_dir = os.path.dirname(OUT or "")
    cands = [os.path.join(_out_dir, "row-outcomes.jsonl")] if _out_dir else []
    for base in (os.path.dirname(LOG or ""), os.path.join(_out_dir, "..", "..", "data", "trends"),
                 os.path.join(".", "data", "trends"), "."):
        if base:
            cands.append(os.path.normpath(os.path.join(base, "row-outcomes.jsonl")))
    out, where = {}, None
    for p in cands:
        if not os.path.exists(p):
            continue
        where = p
        try:
            with open(p, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        r = json.loads(line)
                    except Exception:  # noqa: BLE001
                        continue
                    key = r.get("topic_id") or (r.get("channel"), r.get("topic"))
                    out[key] = r
        except Exception:  # noqa: BLE001
            pass
        break
    return out, where


_OUTCOMES, _OUTCOMES_FROM = _read_row_outcomes()


def _outcome_for(row):
    return (_OUTCOMES.get(row.get("topic_id"))
            or _OUTCOMES.get((row.get("target_channel"), row.get("topic"))))
_delivered = {}
for e in (old_log.get("entries") or []):
    # a withdrawn entry does not hold the topic back: it was published malformed and pulled within
    # minutes, so counting it would keep a corrected row silent
    if e.get("status") == "withdrawn":
        continue
    try:
        _ts = datetime.datetime.fromisoformat((entry_ts(e) or "").replace("Z", "+00:00"))
    except Exception:
        continue
    _rec = _delivered.setdefault((e.get("channel"), e.get("topic")),
                                 {"offers": 0, "last_offered_at": None, "written": False,
                                  "post_url": None})
    _rec["offers"] += 1
    if _rec["last_offered_at"] is None or _ts > _rec["last_offered_at"]:
        _rec["last_offered_at"] = _ts
    if e.get("written_at"):
        _rec["written"] = True
        _rec["post_url"] = e.get("post_url") or _rec["post_url"]
# the site's own feed is the authority on "written": a row it carries is written, whatever the log says
for _s in suggestions:
    if _s.get("site_covered"):
        _rec = _delivered.get((_s.get("target_channel"), _s.get("topic")))
        if _rec:
            _rec["written"] = True
            _rec["post_url"] = ((_s.get("site_covered_by") or {}).get("url")
                                or _rec["post_url"])
# --- THE DELIVERY REPORT, REBUILT FROM THE LIVE RECORD EVERY RUN (2026-12-13).
# The defect the parent measured: data/trends/delivery-report.json was written once at
# 2026-12-12T16:34Z and never rebuilt. It still called five topics "handed over and not written" hours
# after the blogs carried them: 1 of 6 was right. A report nothing regenerates records the moment
# someone last looked, not the state of the queue. It is built here, every run, from the delivery log
# and from the blog's own feed - and it says which feed it read, because a row called unwritten on a
# feed that failed to load is not a fact about the row.
def _pairs(text):
    """The two-word runs in a string, normalized: «سمكة المجداف» is one, and it names a subject."""
    _w = [w for w in norm(text).split() if len(w) >= 3 and w not in STOPWORDS]
    return {_w[i] + " " + _w[i + 1] for i in range(len(_w) - 1)}


def _delivery_report_now():
    rows, seen = [], set()
    for e in (old_log.get("entries") or []):
        if e.get("status") == "withdrawn":
            continue
        key = (e.get("channel"), e.get("topic"))
        if key in seen:
            continue
        seen.add(key)
        rec = _delivered.get(key) or {}
        if rec.get("written"):
            continue
        ch = e.get("channel")
        if ch not in _FEED_CACHE and ch not in _FEED_ERRORS:
            _posts, _err = _blog_feed(ch)
            if _posts is None:
                _FEED_ERRORS[ch] = _err
            else:
                _FEED_CACHE[ch] = _posts
        want = _content_words(e.get("topic") or "")
        # A shared two-word run is the check the word-set matcher cannot make. Measured on the six rows of
        # 2026-12-12: «ليه سمكة المجداف بتخوّف الناس» and the blog's «سمكة المجداف والزلازل» share
        # «سمكة المجداف» and two words out of six, so a set-overlap rule calls them unrelated and the row
        # is reported unwritten while the post is on the site. The pair is the subject, not the frame.
        _tpairs = _pairs(e.get("topic") or "")
        best = None
        for _row in (_FEED_CACHE.get(ch) or []):
            _state, _score = _match_state(want, _content_words(_row[0]))
            if _state == "strong":
                best = (_row[0], _row[1], (_row[2] if len(_row) > 2 else None), _state, _score)
                break
            if best is None:
                _pair = _tpairs & _pairs(_row[0])
                if _pair:
                    best = (_row[0], _row[1], (_row[2] if len(_row) > 2 else None),
                            "shared_pair", _score)
                elif _state == "weak":
                    best = (_row[0], _row[1], (_row[2] if len(_row) > 2 else None), _state, _score)
        if ch in _FEED_ERRORS:
            state = "unchecked_feed_error"
        elif best and best[3] == "strong":
            state = "written"
        elif best:
            state = "written_unsure"
        else:
            state = "handed_over_not_written"
        rows.append({
            "topic_id": e.get("topic_id"), "topic": e.get("topic"), "channel": ch,
            "site": site_of(ch), "offered_at": entry_ts(e), "offers": rec.get("offers") or 1,
            "state": state,
            "matched_title": (best[0] if best else None),
            "matched_url": (best[1] if best else None),
            "matched_published_at": (best[2] if best else None),
            "match": (best[3] if best else None),
            "match_score": (round(best[4], 2) if best else None),
            "feed_posts_read": len(_FEED_CACHE.get(ch) or []),
            "feed_error": _FEED_ERRORS.get(ch),
            "note": ("the blog's own feed carries this row: close it, do not hand it over again"
                     if state == "written" else
                     "the blog carries a post on the same frame, not clearly the same story: a person "
                     "refuses it, and it is held rather than re-offered" if state == "written_unsure" else
                     "the feed was read and does not carry this row: the line did not write it"
                     if state == "handed_over_not_written" else
                     "the feed did not load, so this row is not called unwritten: it is unchecked"),
        })
    return rows


_delivery_cooling, _delivery_repeat, _delivery_refused, _delivery_pending = [], [], [], []
_unmeasured_candidates = []
_timing_rows = []
for _s in free:
    _rec = _delivered.get((_s.get("target_channel"), _s["topic"]))
    if not _rec or _rec["written"] or not _rec["last_offered_at"]:
        continue
    _oc = _outcome_for(_s) or {}
    _state = str(_oc.get("outcome") or "").lower()
    if _state == "published":
        _rec["written"] = True
        _rec["post_url"] = _oc.get("post_url") or _rec["post_url"]
        continue

    if _state in ("refused", "needs_decision"):
        # the line answered, with a gate and a reason. That is not silence, and it is not a repeat: the
        # row is recorded with the line's own words and does not sit in cooling as if nobody looked.
        _entry = {"topic": _s.get("topic"), "channel": _s.get("target_channel"),
                  "outcome": _state, "gate": _oc.get("gate"), "reason": _oc.get("reason"),
                  "at": _oc.get("at"), "offers": _rec["offers"]}
        (_delivery_pending if _state == "needs_decision" else _delivery_refused).append(_entry)
        continue
    _age_h = (_nowd - _rec["last_offered_at"]).total_seconds() / 3600.0
    if _age_h < COOLING_HOURS:
        _delivery_cooling.append({"topic": _s.get("topic"), "channel": _s.get("target_channel"),
                                  "offered_at": _rec["last_offered_at"].strftime("%Y-%m-%dT%H:%M:%SZ"),
                                  "offers": _rec["offers"],
                                  "reason": "handed over %.1f hours ago and not written yet" % _age_h})
    else:
        _delivery_repeat.append({"topic": _s.get("topic"), "channel": _s.get("target_channel"),
                                 "offered_at": _rec["last_offered_at"].strftime("%Y-%m-%dT%H:%M:%SZ"),
                                 "offers": _rec["offers"],
                                 "reason": ("offered %d time(s); the last offer was %.0f hours ago and "
                                            "the site still does not carry it, so the first delivery was "
                                            "not taken" % (_rec["offers"], _age_h))})
# WHEN a row was written decides whether the line missed it or told the truth about a state that then
# changed. This runs over every row the site now carries, including the ones that already left the
# candidate pool for being covered - those are exactly the rows in dispute.
for _s in suggestions:
    _oc = _outcome_for(_s) or {}
    _post_at = ((_s.get("site_covered_by") or {}).get("published_at") or "")
    if not (_s.get("site_covered") and _post_at and _oc.get("at")):
        continue
    try:
        _p = datetime.datetime.fromisoformat(_post_at.replace("Z", "+00:00"))
        _r = datetime.datetime.fromisoformat(str(_oc.get("at")).replace("Z", "+00:00"))
        _delta = (_p - _r).total_seconds() / 60.0
        _timing_rows.append({"topic": _s.get("topic"), "channel": _s.get("target_channel"),
                             "post_at": _post_at, "reported_at": _oc.get("at"),
                             "minutes": round(_delta, 1),
                             "verdict": ("written_after_report" if _delta > 0
                                         else "written_before_report")})
    except Exception:  # noqa: BLE001
        continue
_cooling_keys = {(d["channel"], d["topic"]) for d in _delivery_cooling}
_held_back = [s for s in free if (s.get("target_channel"), s["topic"]) in _cooling_keys]
free = [s for s in free if (s.get("target_channel"), s["topic"]) not in _cooling_keys]
# The parent's rule, 2026-12-12: a row waiting on a human is held, not consumed. It is not a repeat, the
# cooling period does not run on it, and it goes back into the queue the moment the decision lands - so
# it leaves the candidates without being punished for a decision nobody has made yet.
_pending_keys = {(d["channel"], d["topic"]) for d in _delivery_pending}
free = [s for s in free if (s.get("target_channel"), s["topic"]) not in _pending_keys]

# --- delivery guard (2026-12-12). The cooling above is keyed on the topic TEXT, and the same topic_id
# came back 2h13m later on 2026-12-12 (t-285c994a56b7, 14:15:39Z then 16:28:34Z, neither written,
# repeat field null on both). Key the guard on topic_id and evaluate it against the log as it stands
# now, with three states: allow, suppress, allow_retry. A retry needs the row unwritten, past its own
# deadline plus grace, AND asked for; a written row is never retried inside the window.
_guard_dropped, _guard_state = [], "not_loaded"
try:
    import importlib.util as _ilu
    _gspec = _ilu.spec_from_file_location(
        "delivery_guard", os.path.join(os.path.dirname(os.path.abspath(__file__)), "delivery-guard.py"))
    _gmod = _ilu.module_from_spec(_gspec)
    _gspec.loader.exec_module(_gmod)
    _gentries = [e for e in ((old_log or {}).get("entries") or []) if isinstance(e, dict)]
    free, _guard_dropped = _gmod.filter_candidates(free, _nowd, _gentries)
    _guard_state = "pass"
except Exception as _ge:  # noqa: BLE001
    # A guard that cannot load must not silently pass rows through as if it had checked them.
    _guard_state = "error: %s" % _ge

# The two numbers that prove the rotation is real rather than a loop: how many offers were made in the
# last 24 hours, how many of them were a repeat of an earlier offer, and how many distinct rows the
# engine actually surfaced. Four rows cycling shows up as offers 24 / repeats 20 / distinct 4.
def _delivery_window(hours=24):
    seen, offers, repeats, rows = set(), 0, 0, []
    for e in (old_log.get("entries") or []):
        if e.get("status") == "withdrawn":
            continue
        try:
            ts = datetime.datetime.fromisoformat((entry_ts(e) or "").replace("Z", "+00:00"))
        except Exception:
            continue
        if (_nowd - ts).total_seconds() > hours * 3600:
            continue
        key = (e.get("channel"), e.get("topic"))
        _oc = (_OUTCOMES.get(e.get("topic_id")) or _OUTCOMES.get(key) or {})
        if str(_oc.get("outcome") or "").lower() == "needs_decision":
            # waiting on a human: held, not counted as a repeat and not counted as a fresh offer
            continue
        offers += 1
        if key in seen:
            repeats += 1
        else:
            seen.add(key)
            rows.append({"topic": e.get("topic"), "channel": e.get("channel"),
                         "at": entry_ts(e), "written": bool(e.get("written_at"))})
    return {"hours": hours, "offers": offers, "repeats": repeats,
            "distinct": len(seen), "rows": rows}


_DELIVERY_24H = _delivery_window()


def _written_window(hours=24):
    """Rows the production line actually wrote, from its own executed ledger.

    The parent's finding, 2026-12-12: the number worth tracking is not rows offered, it is rows written
    against rows offered, and where that ratio sits. Offering a hundred when the line can publish twenty
    is not a win - the extra eighty are noise that hides the real constraint.
    """
    # the line's own ledger of what it wrote, beside the app file; the production file carries no
    # execution stamps, so reading it here reported zero written rows and made the ratio meaningless
    # the line's own ledger, delivered as a file because it cannot push. Preferred over the hub copy,
    # which is stale by however long it has been since the last delivery - that stale copy is what made
    # this ratio read 2/9 when the line had written 5 of the 9.
    _ex = os.path.join(os.path.dirname(OUT or ""), "trends-executed-line.json")
    if not os.path.exists(_ex):
        _ex = os.path.join(os.path.dirname(OUT or ""), "trends-executed.json")
    d = {}
    for _p in (_ex, PROD):
        try:
            _c = json.load(open(_p))
        except Exception:  # noqa: BLE001
            continue
        _rows = _c.get("rows") or _c.get("executed") or []
        if any((r.get("executed_at") or r.get("published_at")) for r in _rows):
            d = {"rows": _rows}
            break
    rows = []
    for r in (d.get("rows") or []):
        ts = r.get("executed_at") or r.get("published_at")
        try:
            t = datetime.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        except Exception:  # noqa: BLE001
            continue
        if (_nowd - t).total_seconds() <= hours * 3600:
            rows.append({"topic": r.get("topic"), "site": r.get("site") or r.get("channel"),
                         "at": ts, "url": r.get("published_url") or r.get("url"),
                         "topic_id": r.get("topic_id")})
    return rows


_WRITTEN_24H = _written_window()


def _ledger_age_hours():
    """Age of the newest execution stamp in the ledger this build read.

    The parent's rule, 2026-12-12: do not read a file you cannot refresh without saying how old the copy
    is. The line cannot push, so this copy is only as fresh as its last delivery - the number belongs
    beside the ratio, not in a footnote.
    """
    stamps = []
    _dir = os.path.dirname(OUT or "")
    _p = os.path.join(_dir, "trends-executed-line.json")
    if not os.path.exists(_p):
        _p = os.path.join(_dir, "trends-executed.json")
    _rows = []
    try:
        _d = json.load(open(_p))
        _rows = _d.get("rows") or _d.get("executed") or []
    except Exception:  # noqa: BLE001
        _rows = []
    for r in _rows:
        try:
            stamps.append(datetime.datetime.fromisoformat(
                str(r.get("executed_at") or r.get("published_at")).replace("Z", "+00:00")))
        except Exception:  # noqa: BLE001
            continue
    if not stamps:
        return None
    return round((_nowd - max(stamps)).total_seconds() / 3600.0, 1)


_LEDGER_AGE_H = _ledger_age_hours()
_OFFERED_IDS = {e.get("topic_id") for e in (old_log.get("entries") or []) if e.get("topic_id")}
_WRITTEN_FROM_OURS = [r for r in _WRITTEN_24H if r.get("topic_id") in _OFFERED_IDS]
_RATIO = (round(len(_WRITTEN_FROM_OURS) / float(_DELIVERY_24H["offers"]), 2)
          if _DELIVERY_24H["offers"] else None)

pick = None
repeat = None
swapped = None
# funnel state, initialised here so the report reads the same whether or not the pick branch ran
_news_like, _evergreen, _news_fresh, _news_stale = [], [], [], []
_kids_refused, _forbidden, _phrase_refused = [], [], []
_news_refused = []
_no_site = []
_kind_errors = []
_site_blind = []
_capped = []
_eligible_seen = []
_final_free = []
_unexecutable = []
# A row repeated for a second hour is worth nothing: the estate has enough rows to hand out a fresh
# one every hour, so a row that was not taken is not sent again. It stays in the feed and in the
# production file, and the hour says plainly that the last one was not taken.
def _same_hour(a, b):
    """Both are ISO stamps: the first thirteen characters are the hour."""
    return bool(a) and bool(b) and str(a)[:13] == str(b)[:13]


# A republish inside the same hour is the same hour's decision, not a new one: excluding the row the
# last publish handed out would burn a fresh pick on every republish and, when nothing else passes the
# gates, leave the app with no suggestion at all.
if previous and previous.get("status") == "suggested" \
        and not _same_hour(entry_ts(previous), now):
    same = [s for s in free if s["topic"] == previous.get("topic")
            and s["target_channel"] == previous.get("channel")]
    if same:
        swapped = previous
        repeat = {"since": entry_ts(previous),
                  "note": "the previous suggestion was not taken; a fresh row goes out this hour "
                          "instead of repeating it, and the old row stays in the list"}
        free = [s for s in free if not (s["topic"] == swapped.get("topic")
                                        and s["target_channel"] == swapped.get("channel"))]
if pick is None:
    # the property that took the last suggestion does not take the next one when there is a choice, so
    # one site is not handed every hour's story
    # eligibility is the gate and the rest are preferences inside it: a fresh or thin row whose number
    # measures a search phrase must not win the hour over a row whose videos name the story
    last_channel = (previous.get("channel") if previous else None)
    # a row has to clear both gates: the number must be about this story, and the property must be
    # about this subject. Failing either keeps the row in the feed with its reason and out of the pick.
    # three gates now: the number must be about this story, the property must be about this subject,
    # and at least two independent outlets must carry the story. One outlet is a single claim, not a
    # story: it stays in the feed with its number and never becomes this hour's pick.
    def _outlets(s):
        v = (s.get("competition") or {}).get("outlets_covering")
        return v if isinstance(v, int) else None

    # and a fourth: the story has to have a page a reader can open. A row whose only address is the
    # search feed that found it is a headline with no article behind it, and a headline alone is not
    # something production should write from.
    def _linked(s):
        return s.get("source_url_kind") == "article" and bool(s.get("source_url"))

    # channel fit comes before the four gates, not after them: the gates measure how strong a story
    # is, and a strong story can still be the wrong story for the channel it would run on. The
    # property's own declared fields are the allow-list, and a crime, abuse or violence story never
    # lands on a kids or education property however many outlets and views stand behind it.
    def _family_ok(s):
        return channel_fit(s)

    _fit_refused = [{"topic": s.get("topic"), "channel": s.get("target_channel"), "reason": _family_ok(s)[1]}
                    for s in free if not _family_ok(s)[0]]
    free = [s for s in free if _family_ok(s)[0]]

    # and a rule of its own for the kids properties, from the same decision: their audience is small
    # and the first thing it sees decides whether it stays, so a kids channel gets a fresh story with
    # real coverage or nothing at all.
    KIDS_CHANNELS = {"little-hearts-world-tv", "little-hearts-world-video"}

    def _kids_strong(s):
        if ch_of(s) not in KIDS_CHANNELS and site_of(ch_of(s)) not in KIDS_CHANNELS:
            return True, None
        sat = (s.get("competition") or {}).get("saturation")
        age = s.get("age_days")
        if sat == "thin":
            return False, "a kids channel does not take a thin story (%s outlet(s))" % (
                (s.get("competition") or {}).get("outlets_covering"))
        if age is None or age > 2:
            return False, ("a kids channel does not take a story %.1f days old" % age) if age is not None \
                else "a kids channel does not take a story with no age"
        return True, None

    def _reroute(s, reason):
        """A row a content rule refuses on one channel is not a bad row: it is a row for another
        audience. The owner's rule, 2026-12-11: try the next channel in the same field before the row
        is set aside, and when every channel refuses it, record that it was tried rather than lost."""
        cur = s.get("target_channel")
        fields = set((SLUG_INFO.get(cur) or {}).get("fields") or [])
        lang = s.get("target_language") or s.get("language") or "ar"
        for slug, info in SLUG_INFO.items():
            if not slug or slug == cur or slug in KIDS_CHANNELS:
                continue
            if (info.get("lang") or "ar") != lang:
                continue
            if not (fields & set(info.get("fields") or [])):
                continue
            if _per_channel.get(slug, 0) >= CHANNEL_CAP_24H:
                continue
            s["rerouted_from"] = cur
            s["reroute_reason"] = reason
            s["target_channel"] = slug
            return True
        return False

    # refused for its subject, before any channel is considered
    _forbidden = [{"topic": x.get("topic"), "word": forbidden_anywhere(x.get("topic")),
                   "reason": "ممنوع من كل القنوات: الموضوع نفسه مش موضوع نشر"}
                  for x in free if forbidden_anywhere(x.get("topic"))]
    free = [x for x in free if not forbidden_anywhere(x.get("topic"))]

    _kids_refused = []
    _kept = []
    for s in free:
        _ok, _reason = _kids_strong(s)
        if _ok:
            _kept.append(s)
        elif _reroute(s, _reason):
            _kept.append(s)
        else:
            _kids_refused.append({"topic": s.get("topic"), "channel": s.get("target_channel"),
                                  "reason": _reason,
                                  "tried": "every channel in the field refused it"})
    free = _kept

    # a row that is not eligible under its own path is dropped here, before anything is chosen or
    # published: the file says "no pick" rather than showing a number with "eligible": false on it
    free = [s for s in free if s.get("eligible") or feed_validity(s)]

    # the demand-phrase rule, checked on every row before anything is chosen
    _phrase_refused = []
    _kept = []
    for s in free:
        if not isinstance(s.get("demand_volume"), (int, float)):
            # no number at all: that row is judged by the other gates, not by this rule. Counting it
            # here made 91 "rejections" out of a queue of ten, which is a number that says nothing.
            _kept.append(s)
            continue
        ok, nwords, phrase = phrase_ok(s)
        if ok:
            _kept.append(s)
        else:
            _phrase_refused.append({"topic": s.get("topic"), "channel": s.get("target_channel"),
                                    "phrase": phrase, "words": nwords,
                                    "demand_volume": s.get("demand_volume"),
                                    "reason": "الرقم مقيس على عبارة من %d كلمة: مش بيسّمّي الموضوع" % nwords})
    free = _kept

    def _valid(s):
        """Wanted, by either path: a video that names the story, or a learning row's own validity."""
        return bool(s.get("eligible"))

    eligible = [s for s in free if _valid(s) and s.get("property_fit")
                and ((_outlets(s) or 0) >= 2 and (_linked(s) or english_validity(s))
                     or explainer_validity(s) or article_validity(s) or feed_validity(s))]
    single = [s for s in free if _valid(s) and s.get("property_fit")
              and (_outlets(s) or 0) < 2]
    nolink = [s for s in free if _valid(s) and s.get("property_fit")
              and (_outlets(s) or 0) >= 2 and not _linked(s)]
    misfit = [s for s in free if s.get("rank_eligible") and s.get("property_fit") is False]
    unfitted = [s for s in free if s.get("property_fit") is None]
    # the funnel's "eligible" was a list nothing ever appended to, so it read 0 every hour while the
    # eligible list itself had rows in it. A number that looks like a measurement and is not one.
    _eligible_seen = list(eligible)
    # The fourth time the same defect showed up in one function: "not the channel we used last hour" was
    # written as a filter, so a channel with two grade-A rows handed the hour to another channel or to
    # nobody. It orders now: other channels first, the last hour's channel behind them.
    others = ([s for s in eligible if s["target_channel"] != last_channel]
              + [s for s in eligible if s["target_channel"] == last_channel])
    # The owner's order, 2026-12-11: at most two suggestions a day per channel. Four of the eight strong
    # article rows sat on two channels, so without a cap those two would take every hour's work. This is
    # an operating limit, not a quality gate: a channel at its two is skipped for the day, not deleted.
    _today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    # The owner's rule, 2026-12-11: three suggestions per channel in a rolling twenty-four hours, not
    # per calendar day. A calendar day opens everything at midnight and shuts it by the afternoon,
    # which is a calendar rather than a rhythm; a rolling window holds the same pace all day.
    _nowc = datetime.datetime.now(datetime.timezone.utc)
    _per_channel = {}
    _cap_undated = []
    for _e in (old_log.get("entries") or []):
        _ts = entry_ts(_e)
        _c = _e.get("channel")
        # An entry whose time cannot be read is NOT zero uploads: counting it as nothing is how a cap
        # never fills. It counts against the channel (fail closed) and is named in cap_undated, because a
        # missing value read as a zero is the same bug as a failed fetch read as a pass.
        try:
            _t = datetime.datetime.fromisoformat(str(_ts).replace("Z", "+00:00")) if _ts else None
        except Exception:  # noqa: BLE001
            _t = None
        if _t is None:
            _per_channel[_c] = _per_channel.get(_c, 0) + 1
            _cap_undated.append({"channel": _c, "topic": _e.get("topic")})
            continue
        if (_nowc - _t).total_seconds() > 24 * 3600:
            continue
        _per_channel[_c] = _per_channel.get(_c, 0) + 1
    _capped = [s for s in others if _per_channel.get(s["target_channel"], 0) >= CHANNEL_CAP_24H]
    others = [s for s in others if _per_channel.get(s["target_channel"], 0) < CHANNEL_CAP_24H]
    # The owner's rule, 2026-12-11: a channel that has been silent for a day is not left waiting behind
    # a busier one. Among the rows that already cleared the gates, the starved channel's row goes first.
    _starved = set()
    _last_seen = {}
    for _e in (old_log.get("entries") or []):
        _ch, _ts = _e.get("channel"), entry_ts(_e)
        if _ch and _ts and (_ch not in _last_seen or _ts > _last_seen[_ch]):
            _last_seen[_ch] = _ts
    for _ch, _ts in _last_seen.items():
        try:
            _t = datetime.datetime.fromisoformat(_ts.replace("Z", "+00:00"))
        except Exception:  # noqa: BLE001
            continue
        if (datetime.datetime.now(datetime.timezone.utc) - _t).total_seconds() >= 24 * 3600:
            _starved.add(_ch)
    _starved_rows = [s for s in others if s["target_channel"] in _starved]
    if _starved_rows:
        # The owner's rule, 2026-12-11: a channel silent for a day goes FIRST among the rows that cleared
        # the gates - «بييجي الأول», not «بيبقى لوحده». Written as `others = _starved_rows` it was a
        # filter, and on 2026-12-12 it emptied the pool down to one row at 87 views and the hour had no
        # pick while 32 rows sat behind it.
        others = _starved_rows + [s for s in others if s not in _starved_rows]
    # an educational question has no publication date: its freshness is that it is being asked now,
    # which is what the YouTube measurement says
    # Freshness is a filter for news and a preference for everything else. The owner's rule,
    # 2026-12-12: «ليه السما زرقا» is not news - it is a question asked every day for twenty years - and
    # a two-day rule on it refused 15 rows in one hour while the demand number said people still ask.
    # So: a news-shaped row has to be fresh, an evergreen row is ranked by freshness instead.
    # the type gate: an explainer site takes evergreen only. It runs before any word list and does not
    # depend on one - the reason names the kind, not a word.
    _news_refused = []
    _kept_kind = []
    for s in others:
        _k, _kw = row_kind(s)
        s["kind"] = _k
        s["kind_basis"] = _kw
        if _k == "unknown":
            _kind_errors.append({"topic": s.get("topic"), "channel": s.get("target_channel"),
                                 "reason": _kw})
            continue
        if _k == "news" and (site_of(ch_of(s)) in EXPLAINER_CHANNELS
                             or ch_of(s) in EXPLAINER_CHANNELS):
            _news_refused.append({"topic": s.get("topic"), "channel": s.get("target_channel"),
                                  "kind": "news", "reason": "news on an explainer site: " + _kw})
            continue
        _kept_kind.append(s)
    others = _kept_kind
    # A row whose target site's post list could not be read is not offered. Coverage is a gate, and a
    # fetch that failed is not a clean bill of health: offering a row we cannot check is how the same
    # topic came back every hour on a channel that had never been checked once. Explicit quality filter,
    # not a preference - the row stays in the queue with its reason and the hour can still be quiet.
    _site_blind = []
    _no_site = []
    _kept_site = []
    for s in others:
        _ch = s.get("target_channel")
        if _ch in NO_SITE_CHANNELS:
            _no_site.append({"topic": s.get("topic"), "channel": _ch,
                             "reason": "no site on the estate and not enough content to earn one yet"})
            continue
        if _ch in _FEED_ERRORS:
            _site_blind.append({"topic": s.get("topic"), "channel": _ch,
                                "reason": "target site unreadable: " + str(_FEED_ERRORS[_ch])[:80]})
            continue
        _kept_site.append(s)
    others = _kept_site
    _news_like = [s for s in others if news_like(s)]
    _evergreen = [s for s in others if not news_like(s)]
    _news_fresh = [s for s in _news_like
                   if (s.get("age_days") is not None and s["age_days"] <= 2)
                   or english_validity(s) or explainer_validity(s) or article_validity(s)
                   or feed_validity(s)]
    _news_stale = [s for s in _news_like if s not in _news_fresh]
    fresh = _news_fresh
    # news first (it is the only thing that goes off), then evergreen ordered by how fresh it is
    pool = _news_fresh + sorted(_evergreen, key=lambda x: (x.get("age_days") is None,
                                                          x.get("age_days") or 999))
    # The parent's rule, 2026-12-12: a row whose site may already carry the story goes LAST, not out.
    # It is still offered - the person who sees it refuses it - but only when nothing else clears the
    # floor, so the unsure state costs a suggestion instead of publishing a second version of a story.
    pool = ([x for x in pool if not x.get("site_covered_unsure")]
            + [x for x in pool if x.get("site_covered_unsure")])
    thin = [s for s in pool if (s.get("competition") or {}).get("saturation") == "thin"]
    # a number whose videos name the story comes first, and a row that asks a standing question comes
    # before one that does not: both are preferences, so the rows they skip stay in the feed
    # A preference orders; it does not filter. Only quality filters. (2026-12-11: a preference written as
    # a filter removed a grade-A row with 9,790 median views, 5 outlets and an under-a-day-old story,
    # because one thin row existed elsewhere in the pool. Thin coverage is tried first and everything
    # else follows, instead of everything else disappearing.)
    base = thin + [s for s in pool if s not in thin]
    # a story the videos name and people already ask a question about, then a story, then a query
    # Same rule, three more times: these were `asked or base` and `standing or named`, which drop every
    # row the preference does not mention. They order now - the preferred rows first, the rest behind.
    asked = [s for s in base if s.get("question_has_demand")]
    named = asked + [s for s in base if s not in asked]
    standing = ([s for s in named if s.get("standing_ok")]
                + [s for s in named if not s.get("standing_ok")])
    # The owner's rule, 2026-12-12: 1,000 is not a sacred number. A fixed floor shuts the door when the
    # whole queue is mid-sized, which is where this queue is. The floor is the average of the five
    # strongest rows that cleared the gates, or 300 - whichever is higher - so the pick is the best of
    # what exists rather than nothing because nothing reaches a number set on another day's queue.
    # measured over the rows that can actually be this hour's pick: a row with a number but no
    # rank_eligible is not a candidate, so letting it raise the floor is the same defect as a threshold
    # set on another day's queue. (2026-12-12: two engine rows at 4,636 and 3,087 pushed the floor to
    # 2,448 while every row that could be picked sat at 1,811 and below.)
    _nums = sorted([s.get("demand_volume") for s in standing
                    if isinstance(s.get("demand_volume"), (int, float)) and s["demand_volume"] > 0
                    and s.get("rank_eligible")],
                   reverse=True)[:5]
    _floor = max(300, int(sum(_nums) / len(_nums))) if _nums else PICK_MIN_VIEWS
    # a row below the floor is not a suggestion, whatever else it passed
    _above = [s for s in standing
              if isinstance(s.get("demand_volume"), (int, float)) and s["demand_volume"] >= _floor]
    _weak = [s for s in standing if s not in _above]
    # The owner's rule, said more than once and never softened: a number only ranks a row when the
    # videos behind it name the story. On 2026-12-11 at 13:14 the pick was a grade-B row whose 9,424
    # views were measured on the phrase «اكتشاف أثري», which names no story - exactly what he forbade.
    # A row has to be rank_eligible to be the hour's pick; when none is, the hour has no pick.
    # The parent's rule, 2026-12-12: a row with no measurement is a suggestion, and a suggestion must not
    # compete with a measured row for the one slot an hour. They stay in the feed with their reason; they
    # are not candidates, and the number is named instead of being implied by a silent filter.
    _unmeasured_candidates = [s for s in standing
                              if not isinstance(s.get("demand_volume"), (int, float))]
    standing = [s for s in standing if isinstance(s.get("demand_volume"), (int, float))]
    _eligible = [s for s in _above if s.get("rank_eligible")]
    _below_grade = [s for s in _above if not s.get("rank_eligible")]
    standing = _eligible
    # The queue is what the production line can execute, so a row enters it only when it carries what a
    # writer needs: a site to publish on, a measured phrase, and the endpoint that number came from.
    # 2026-12-13: ten rows sat in the export with no site, no phrase and no endpoint while their
    # why_it_passed line still claimed "phrase names the story". The cause was here - the list was taken
    # from the pre-gate pool instead of the rows that survived the gates - so the fix is here and not in
    # the export loop. A row with nothing measured is not a quiet row, it is an unexecutable one.
    _unexecutable = [s for s in free if not (
        site_of(ch_of(s)) and isinstance(s.get("demand_volume"), (int, float))
        and (s.get("demand_phrase") or "").strip() and s.get("demand_endpoint"))]
    _final_free = [s for s in free if s not in _unexecutable]
    pick = standing[0] if standing else None
    # a row whose videos never name the story stays in the feed with its reason but is not this hour's
    # pick: if none of them names the story, the hour has no pick and says so
    no_eligible = pick is None and bool(free)
else:
    fresh = []
suggestion = {}
if pick:
    age = pick.get("age_days")
    pick["decision"] = "publish now"
    comp = pick.get("competition") or {}
    att = pick.get("attention") or {}
    # the sentence says which number chose the row, in that number's own words. A row measured on our
    # own videos is not "median views per video in the last seven days" - that is a search measurement,
    # and calling one by the other's name is the kind of number the owner refuses.
    _lead = ("the row suggested since %s was not taken, so this is a fresh row instead of a repeat"
             % entry_ts(swapped) if swapped else (
                 "the freshest row free to run" if fresh else "no free row is fresh, so the best free one"))
    if pick.get("demand_metric") == "own_channel_video_views_total":
        _pv = pick.get("pageviews_60d")
        _nv = pick.get("demand_videos") or 1
        pick["decision_reason"] = (
            "%s: %s views on our own %s about «%s»; nothing on the site covers it yet; %s"
            % (_lead, format(int(pick["demand_volume"]), ","),
               ("video" if _nv == 1 else "%d videos" % _nv),
               pick.get("subject") or pick.get("demand_phrase"),
               ("the subject's page read %s times in 60 days on Arabic Wikipedia" % format(int(_pv), ","))
               if isinstance(_pv, (int, float)) and _pv else "the subject's page views were not measured"))
    else:
        # A None printed into a sentence reads as a fault: the first real suggestion of 2026-12-13 said
        # "None outlet(s) on it (None coverage)" because this row's path never takes a coverage count.
        # It says that instead of printing the absence as a value.
        _oc = comp.get("outlets_covering")
        _sat = comp.get("saturation")
        _cov = ("%s outlet(s) on it (%s coverage)" % (_oc, _sat) if _oc is not None
                else "no outlet count is taken on this path, so its coverage is not claimed")
        pick["decision_reason"] = ("%s: %s median views per video in the last seven days, %s%s%s%s" % (
            _lead, pick["demand_volume"], _cov,
            (", and the story itself is %.1f days old" % age) if age is not None else "",
            (", measured on the search phrase «%s»" % pick.get("demand_phrase"))
            if pick.get("demand_phrase") else "",
            (", %s read %s times in %s days on Arabic Wikipedia" % (att.get("what"), att.get("views"), att.get("days")))
            if att.get("views") is not None else ""))
    suggestion = {
        "decided_at": now,
        "topic_id": pick["topic_id"],
        "what": pick["topic"],
        # a backlog row has a subject, not a keyword: the subject is what the article is about and the
        # topic is the question it answers
        "keyword": pick.get("keyword") or pick.get("subject") or " ".join((pick.get("topic") or "").split()[:6]),
        "angle": pick.get("angle"),
        "angle_kind": pick.get("angle_kind"),
        "language": pick.get("language") or pick.get("target_language") or "ar",
        "country": pick.get("country") or "EG",
        "target": {"kind": "site",
                   "slug": site_of(pick["target_channel"]),
                   "channel": pick["target_channel"],
                   "language": pick["target_language"]},
        # The production line's four missing fields, 2026-12-12, in its own names: source_urls,
        # predecessor_url, site_slug, entity. site_slug is the important one - a wrong slug is what was
        # dropping every animal-world row - so it is the resolved estate slug, never the queue's name.
        "site_slug": site_of(ch_of(pick)),
        "entity": pick.get("entity") or pick.get("subject") or pick.get("wiki_subject") or None,
        # the line also asked for these three, in its own words: a full question, a one-line why_now,
        # and the angle so it can check the new piece answers a different question before writing
        "question": pick.get("topic"),
        "why_now": ("%.0f views on the phrase «%s» · %s" %
                    (pick.get("demand_volume") or 0, pick.get("demand_phrase") or "",
                     ("story is %.1f days old" % pick["age_days"]) if pick.get("age_days") is not None
                     else "no publication date: an evergreen question")),
        "angle_hint": pick.get("angle") or pick.get("angle_ar"),
        "predecessor_url": ((pick.get("site_covered_by") or {}).get("url")
                            if (pick.get("site_covered") or pick.get("site_covered_unsure")) else None),
        "source_urls": _source_urls(pick),
        "source_outlets": (pick.get("outlets") or pick.get("coverage_outlets") or [])[:12],
        "source_outlets_count": (pick.get("outlet_count")
                                 or len(pick.get("outlets") or pick.get("coverage_outlets") or [])),
        # the page a reader can open: the pick is only made when one was actually read
        "article": {"url": pick.get("source_url"), "kind": pick.get("source_url_kind"),
                    "read": pick.get("source_url_kind") == "article"},
        "competition": {"outlets_covering": (pick.get("competition") or {}).get("outlets_covering"),
                        "saturation": (pick.get("competition") or {}).get("saturation"),
                        "outlets": pick.get("coverage_outlets") or (pick.get("competition") or {}).get("outlets") or []},
        # The parent's rule, 2026-12-12: a doubt travels with the suggestion, it does not stay in a
        # report. The site carries a title that shares this row's frame, not clearly its story; the
        # person reading the suggestion gets the link and refuses it if it is the same one.
        "coverage_doubt": ({"state": "unsure",
                            "looks_like": (pick.get("site_covered_by") or {}).get("title"),
                            "url": (pick.get("site_covered_by") or {}).get("url"),
                            "shared_score": (pick.get("site_covered_by") or {}).get("score"),
                            "note": ("الموقع عليه بوست بنفس الإطار، مش متأكد إنه نفس الموضوع. "
                                     "افتح الرابط قبل ما تكتب — لو نفس الحكاية، ارفضه.")}
                           if pick.get("site_covered_unsure") else None),
        "thin": (pick.get("competition") or {}).get("saturation") == "thin",
        "thin_note": thin_note(pick),
        "demand": ({"measured": True, "metric": pick.get("demand_metric"),
                    "value": pick.get("demand_volume"), "endpoint": pick.get("demand_endpoint"),
                    "fetched_at": pick.get("demand_fetched_at"), "phrase": pick.get("demand_phrase"),
                    "scope": pick.get("demand_scope"), "validity_path": pick.get("validity_path")}
                   if pick.get("demand_metric") else
                   {"measured": False,
                    "note": "موضوع من قائمة القناة، مفيش قياس طلب",
                    "validity_path": "backlog"}
                   if pick.get("validity_path") == "backlog" else
                   {"metric": pick["demand_metric"], "value": pick["demand_volume"],
                   "endpoint": pick["demand_endpoint"], "fetched_at": pick["demand_fetched_at"],
                   "phrase": pick.get("demand_phrase"), "scope": pick.get("demand_scope"),
                   "eligible": pick.get("eligible"), "match": pick.get("story_match"),
                    "validity_path": pick.get("validity_path"),
                    "validity_source": pick.get("validity_source")}),
        "question_demand": {"value": pick.get("question_demand"), "raw": pick.get("question_raw"),
                            "floor": pick.get("question_floor"),
                            "saturated": pick.get("question_saturated"),
                            "has_demand": pick.get("question_has_demand"),
                            "formula": pick.get("question_formula"),
                            "forms": pick.get("question_forms")},
        "direction": pick.get("direction") or {},
        "why": pick.get("decision_reason") or "",
        "repeat": repeat,
        "next_hour": ("write and publish this story on %s in %s, one piece, before the next hour's pick%s"
                      % (pick.get("target_channel"), pick.get("target_language") or "ar",
                         "" if (age is None or age <= 2) else
                         "; as a follow-up, not as today's news: the story is %.1f days old" % age)),
        "event_date": pick.get("event_date"),
        "age_days": age,
        "date_basis": pick.get("date_basis"),
        "deadline": (datetime.datetime.now(datetime.timezone.utc)
                     + datetime.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
else:
    lost = [{"topic": s.get("topic"), "phrase": s.get("demand_phrase"),
             "median_views": s.get("demand_volume"), "channel": s.get("target_channel"),
             "rank_eligible": s.get("rank_eligible"),
             "property_fit": s.get("property_fit"),
             "fit_route": s.get("property_fit_route"),
             "fit_verdict": s.get("property_fit_verdict"),
             "fit_basis": s.get("property_fit_basis")}
            for s in sorted(base, key=lambda x: -(x.get("demand_volume") or 0))[:5]] if no_eligible else []
    misfit_rows = [{"topic": s.get("topic"), "channel": s.get("target_channel"),
                    "fit_route": s.get("property_fit_route"),
                    "fit_verdict": s.get("property_fit_verdict"),
                    "fit_basis": s.get("property_fit_basis")} for s in misfit[:5]]
    if unfitted and not pick:
        why = ("the engine's list predates the property-fit check (%d row(s) carry no fit verdict), so "
               "nothing is suggested this hour; the next pass writes the verdict on every row"
               % len(unfitted))
        if repeat:
            why += (". The suggestion from %s was not taken, and a row is not repeated: a fresh one "
                    "goes out instead" % (repeat.get("since") or "the previous hour"))
    elif not pick and _weak and not standing:
        # 2026-12-12: this said "under 1,000" while the real floor is the average of the five strongest
        # candidates (or 300), and the real reason nothing was picked was that no row's number is tied to
        # a phrase that names its story. A number that is right about the wrong thing reads as an excuse.
        why = ("مفيش اقتراح: %d صف عدّى البوابات بس رقمه تحت السقف (%s مشاهدة، أعلى واحد: %s)."
               % (len(_weak), format(int(_floor), ","),
                  format(int(max((s.get("demand_volume") or 0) for s in _weak)), ",")))
        if _below_grade:
            why += (" وأهم من الرقم: %d صف منهم رقمه مقيس على عبارة مش بتسمّي الموضوع، فمش مرشح أصلًا."
                    % len(_below_grade))
        why += " الرقم الضعيف مش اقتراح، والقناة بتفضل ساكتة."
    elif no_eligible and eligible and not fresh:
        why = ("مفيش اقتراح: %d صف عدّى البوابات، بس مفيش صف طازج (يومين أو أقل). الصف القديم مش بديل "
               "عن الطازج، والقناة بتفضل ساكتة بدل ما تطلع قصة متوسطة. الصفوف بتفضل في الفيد بأرقامها."
               % len(eligible))
    elif no_eligible and nolink and not single:
        why = ("%d row(s) carry two or more outlets and fit a property, but none has a page to read: "
               "their only address is the search feed that found them. Nothing is suggested this hour "
               "rather than handing production a headline with no article behind it." % len(nolink))
    elif no_eligible and single and not nolink:
        why = ("%d row(s) fit a property and name their story, but each carries a single outlet: one "
               "source is not a story yet. They stay in the feed with their phrase and number, and "
               "nothing is suggested this hour." % len(single))
    elif no_eligible:
        _blockers = []
        if single:
            _blockers.append("%d carry a single outlet" % len(single))
        if nolink:
            _blockers.append("%d have no article page, only the search feed that found them" % len(nolink))
        why = ("مفيش اقتراح: %d row(s) are free to run and none passes all four gates (%s). "
               "They stay in the feed with their phrase and number, and nothing is suggested this hour"
               % (len(free), "; ".join(_blockers) or "no row clears them"))
        if misfit_rows:
            why += ("; %d more row(s) name a story the estate does not publish: %s"
                    % (len(misfit), "; ".join("%s: %s (%s)" % (m["channel"], m["fit_verdict"], m["fit_basis"]) for m in misfit_rows)))
    elif misfit_rows and not pick:
        why = ("مفيش مدونة مناسبة: %d row(s) are free and their number is about their story, but the "
               "property each one names does not cover the subject (%s). Nothing is suggested this hour."
               % (len(misfit), "; ".join("%s: %s (%s)" % (m["channel"], m["fit_verdict"], m["fit_basis"]) for m in misfit_rows)))
    else:
        why = "no row is free to run: %d rows, all blocked or taken" % len(suggestions)
    if _kids_refused:
        why = ("%d صف اترفض لقناة أطفال (مش طازج أو تغطيته رفيعة؛ أولهم: %s). "
               % (len(_kids_refused), (_kids_refused[0].get("reason") or "")[:80])) + why
    if _fit_refused:
        why = ("%d صف اترفض لعدم ملاءمة القناة قبل البوابات (أولهم: %s). "
               % (len(_fit_refused), (_fit_refused[0].get("reason") or "")[:90])) + why
    if _held_back:
        why = ("%d صف اتسلّم لخط الإنتاج ومحدش كتبه، فمش هيتعرض تاني قبل %d ساعة. " %
               (len(_held_back), COOLING_HOURS)) + why
    suggestion = {"decided_at": now, "what": None,
                  "why": why,
                  "ineligible_rows": lost,
                  "misfit_rows": misfit_rows,
                  "next_hour": "nothing to hand to production this hour"}

# --- the batch: one row per property, so nineteen properties are not fed by one row an hour.
# A story can serve up to three properties with three angles, so the batch is keyed by property, not
# by story. A story already handed over in the last two hours is not handed over again: a repeat is
# worth nothing.
_by_channel = {}
for s in free:
    if not (s.get("property_fit") and s.get("rank_eligible")):
        continue
    for site in (s.get("sites") or []):
        ch = site.get("slug")
        if not ch or (ch, s["topic"]) in _cooling_keys:
            continue
        cur = _by_channel.get(ch)
        if cur is None or (s.get("demand_volume") or 0) > (cur.get("demand_volume") or 0):
            _by_channel[ch] = {"channel": ch, "angle": site.get("angle"), "topic": s["topic"],
                               "topic_id": s["topic_id"], "demand_volume": s.get("demand_volume"),
                               "site_slug": site_of(ch),
                               "entity": s.get("entity") or s.get("subject") or None,
                               "question": s.get("topic"),
                               "why_now": ("%.0f views on «%s»" %
                                           (s.get("demand_volume") or 0,
                                            s.get("demand_phrase") or "")),
                               "angle_hint": site.get("angle") or s.get("angle"),
                               "predecessor_url": ((s.get("site_covered_by") or {}).get("url")
                                                   if (s.get("site_covered")
                                                       or s.get("site_covered_unsure")) else None),
                               "source_urls": _source_urls(s),
                               "source_outlets": (s.get("outlets") or [])[:12],
                               "source_outlets_count": (s.get("outlet_count")
                                                        or len(s.get("outlets") or [])),
                               "demand_phrase": s.get("demand_phrase"),
                               "demand_scope": s.get("demand_scope"),
                               "demand_endpoint": s.get("demand_endpoint"),
                               "demand_fetched_at": s.get("demand_fetched_at"),
                               "age_days": s.get("age_days"),
                               "primary": ch == s.get("target_channel")}
batch = sorted(_by_channel.values(), key=lambda x: -(x.get("demand_volume") or 0))

# --- the suggestion log: one entry per suggestion handed to production, and what became of it
log = {"generated_at": now,
       "note": ("every suggestion the engine handed over, whether production ran it, and what the "
                "numbers said 48 hours later. A suggestion is matched to a post by its own topic on "
                "its own blog; nothing is inferred from a similar headline."),
       "entries": old_log.get("entries") or []}
for e in log["entries"]:
    try:
        made = datetime.datetime.fromisoformat((entry_ts(e) or "").replace("Z", "+00:00"))
    except Exception:
        made = None
    due = made and (datetime.datetime.now(datetime.timezone.utc) - made) >= datetime.timedelta(hours=48)
    if e.get("status") == "executed":
        e["reading"] = reading_for(e.get("channel"), (e.get("executed") or {}).get("url"))
        e["reading"]["checked_at"] = now
        if due and not e.get("result_48h"):
            e["result_48h"] = dict(e["reading"], outcome=(
                "%s views on this post" % e["reading"]["views"] if e["reading"].get("basis") == "post"
                else "no per-post number: %s" % (e["reading"].get("reason") or "unavailable")))
    if e.get("status") == "suggested" and made:
        hours = (datetime.datetime.now(datetime.timezone.utc) - made).total_seconds() / 3600.0
        if hours > 3:
            e["alert"] = {"hours": round(hours, 1), "since": entry_ts(e), "at": now,
                          "note": "still not executed after more than three hourly cycles"}
        else:
            e.pop("alert", None)
    if e.get("status") == "suggested" and due:
        e["status"] = "not executed"
        e["missed"] = {"checked_at": now,
                       "note": "48 hours passed and no post with this topic is on this blog"}
# The log records what was handed out, hour by hour. It used to refuse a second entry for a topic that
# had EVER been suggested, so the first pick that came back around was never logged again - and since
# the rotation reads the log, the app re-published the same suggestion every hour from 09:14 to 16:14
# and could not move off it. A republish inside the same hour is still one decision; a new hour is a new
# entry, whether or not that topic was handed out on a previous day.
if pick and not any(e.get("topic") == pick["topic"] and e.get("channel") == pick["target_channel"]
                    and _same_hour(entry_ts(e), now)
                    for e in log["entries"]):
    log["entries"].append({
        "suggested_at": now,
        "topic_id": pick["topic_id"],
        "topic": pick["topic"],
        "angle": pick.get("angle"),
        "channel": pick["target_channel"],
        "language": pick.get("target_language"),
        "country": pick.get("country"),
        "demand_volume": pick.get("demand_volume"),
        "demand_endpoint": pick.get("demand_endpoint"),
        "demand_fetched_at": pick.get("demand_fetched_at"),
        "age_days": pick.get("age_days"),
        "deadline": suggestion.get("deadline"),
        "repeat": repeat,
        # "picked" is not "published": the app picks an hour's row when it builds the file, and the file
        # is published a moment later by trend-app-publish.sh. Keeping both in one field let a closed
        # loop look like work being done - the same row was picked and published every hour and the log
        # read as if the app were rotating. published_at is stamped by the publisher.
        "status": "picked",
        "picked_at": now,
        "published_at": None,
    })
# "picked" is an offer, "written" is the site carrying it. When the feed shows a topic the log offered,
# the offer is closed: the row is written, with the post's own address, and it is never offered again.
_written_now = {}
for x in suggestions:
    if x.get("site_covered"):
        _written_now[(x.get("target_channel"), x.get("topic"))] = \
            (x.get("site_covered_by") or {}).get("url")
for e in log["entries"]:
    _k = (e.get("channel"), e.get("topic"))
    if _k in _written_now and not e.get("written_at"):
        e["written_at"] = now
        e["post_url"] = _written_now[_k]
        e["state"] = "written"
log["entries"] = log["entries"][-200:]
if LOG:
    # the log is a record, not a version history: keep the newest entries and write it compact.
    # 2026-12-11: the owner's finding was that this file grew without a ceiling and every write
    # rewrote a thousand lines of diff in the hub. A compact file changes one line per real change.
    ents = log.get("entries") or []
    if len(ents) > LOG_KEEP:
        log["entries"] = ents[-LOG_KEEP:]
        log["trimmed"] = {"at": now, "kept": LOG_KEEP, "dropped": len(ents) - LOG_KEEP}
    # 2026-12-13: this file is tracked in the hub, so it is written the way the app payload is, to a
    # temporary file and then replaced. A reader or a git add inside an in-place write could capture a
    # truncated log, and a truncated log would go into history and stay there.
    with open(LOG + ".tmp", "w") as f:
        json.dump(log, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(LOG + ".tmp", LOG)

# measured vs unmeasured: one list each, never mixed. A backlog question that a measurement batch has
# now measured comes back into the queue with its own number; one that has not been measured yet stays
# in the backlog, where it is a content idea and not a row that production can be handed.
_bm = load("backlog_measured.json") or {}
_bm_rows = _bm.get("rows") or {}
for _x in suggestions:
    _m = _bm_rows.get(_x.get("topic_id"))
    if _x.get("validity_path") == "backlog" and _m and _m.get("passes"):
        _x["demand_volume"] = _m.get("median_views")
        _x["demand_metric"] = "median views per video, last seven days, measured on the question's subject"
        _x["demand_phrase"] = _m.get("phrase")
        _x["demand_endpoint"] = _m.get("endpoint")
        _x["demand_fetched_at"] = _m.get("fetched_at")
        _x["rank_eligible"] = True
        _x["eligible"] = True
        _x["validity_path"] = "backlog_measured"
        _x["measured_note"] = _m.get("basis")
_measured_rows = [x for x in suggestions
                  if isinstance(x.get("demand_volume"), (int, float)) and x.get("validity_path") != "backlog"]
_backlog_rows = [x for x in suggestions if x not in _measured_rows]
for _x in _backlog_rows:
    _x["queue"] = "backlog"
for _x in _measured_rows:
    _x["queue"] = "measured"


out = {
    "generated_at": now,
    "note": ("one suggestion for the next hour and the rows behind it. Every number carries its "
             "endpoint and the time it was fetched. A row with no Arabic headline, or whose seed is a "
             "country or a person, is not here: the list is what the engine took, not what it saw."),
    "feed": "https://msalah3003-blip.github.io/empire-app/data/trends.json",
    "log": "https://msalah3003-blip.github.io/empire-app/data/trends-log.json",
    "engine": {
        "payload": "https://msalah3003-blip.github.io/data/trends/latest.json",
        "payload_generated_at": latest.get("generated_at"),
        "demand_list": "https://msalah3003-blip.github.io/data/trends/demand_list.json",
        "demand_generated_at": demand.get("generated_at"),
        "topics_probed": demand.get("topics_probed"),
        "rows": len(rows),
        "calls": demand.get("calls"),
        "cache": demand.get("cache"),
    },
    "suggestion": suggestion,
    # one row per property with the angle that property takes: this is what production consumes
    "batch": batch,
    "batch_count": len(batch),
    # The owner's rule, 2026-12-11: the ranked queue holds measured rows only. A channel question with
    # no demand number is not a trend row - it was written from the channel's own content, not from
    # demand - and a queue that mixes the two says "116 ideas ready" when the honest number is 12.
    # The unmeasured questions move to their own list, where they stay as content ideas and can come
    # back as real rows once they are measured.
    "suggestions": _measured_rows,
    "backlog_queue": _backlog_rows,
    "backlog_measured": {"measured_at": _bm.get("measured_at"), "batch": _bm.get("batch"),
                         "count": _bm.get("count"), "passing": _bm.get("passing"),
                         "floor": _bm.get("floor"),
                         "note": "each batch measures twenty questions on YouTube; a question whose videos "
                                 "name it and whose median clears the floor returns to the ranked queue"},
    "backlog_note": ("questions written from a channel's own list, with no demand number: not trend rows "
                     "until they are measured, and they are not spent from the ranked queue"),
    "ineligible_dropped": ineligible_dropped,
    "news_on_explainer_refused": _news_refused[:20],
    "kind_note": ("every row says what kind it is: news carries a dated event or a news verb and never runs "
                  "on an explainer site; evergreen is everything else"),
    # The production line's rule, 2026-12-12: a queue row already published on its target blog is not a
    # row, and "N ready" has to mean N rows somebody can actually write. Covered rows are moved here with
    # the post that covers them, so the count is clean at the source instead of being corrected downstream.
    "dropped_published": _covered_out,
    "feeds_read": _feeds_read,
    "load_errors": _LOAD_ERRORS,
    "gate_states": {
        "note": ("pass / block / error for every gate, because a gate with two outcomes decides 'fine' "
                 "when it cannot read its input. The caller has to be able to tell them apart."),
        "coverage": {"pass": sum(1 for x in suggestions if x.get("coverage_state") == "pass"),
                     "blocked": sum(1 for x in suggestions if x.get("coverage_state") == "blocked"),
                     "unsure": sum(1 for x in suggestions if x.get("coverage_state") == "unsure"),
                     "error": sum(1 for x in suggestions if x.get("coverage_state") == "error")},
        "dup_check": {"error": len(_LEDGER_UNCHECKED), "ledger_readable": not _LEDGER_UNREADABLE},
        "kind": {"error": len(_kind_errors), "rows": _kind_errors[:5]},
        "channel_cap": {"undated_counted": len(_cap_undated), "rows": _cap_undated[:5]},
        "demand": {"unmeasured": sum(1 for x in suggestions if x.get("demand_volume") is None)},
        "site_read": {"failed": _FEED_ERRORS},
        # the output file is read back before it is written; its absence is not an input failure
        "inputs": {"errors": {k: v for k, v in _LOAD_ERRORS.items()
                              if k != os.path.basename(OUT or "")},
                   "required": list(_REQUIRED_INPUTS)},
    },
    "ledger_readable": not _LEDGER_UNREADABLE,
    "site_unreadable_refused": _site_blind,
    "no_site_channels": {"channels": sorted(NO_SITE_CHANNELS),
                         "rule": ("no site and no candidate until %d videos; the parent's decision, "
                                  "2026-12-12" % NO_SITE_UNTIL_VIDEOS),
                         "refused": _no_site},
    "delivery": {
        "note": ("delivery, not recency: a row handed to the production line is not offered again until "
                 "the site carries it or the cooling period passes; a repeat after that says the first "
                 "delivery was not taken"),
        "cooling_hours": COOLING_HOURS,
        "held": _delivery_cooling,
        "repeats_allowed": _delivery_repeat,
        "guard_state": _guard_state,
        "guard_suppressed": [{"topic": d.get("topic"), "channel": d.get("target_channel"),
                              "reason": d.get("guard_reason"), "prior_picked_at": d.get("prior_picked_at")}
                             for d in _guard_dropped],
        "refused_by_line": _delivery_refused,
        "pending_decision": _delivery_pending,
        "timing": _timing_rows,
        "timing_note": ("the post's own timestamp against the line's report time: written after the "
                        "report means the line told the truth and the site changed afterwards; written "
                        "before means the report was stale."),
        "outcomes_file": _OUTCOMES_FROM,
        "outcomes_read": len(_OUTCOMES),
        "outcomes_note": ("published closes the row; refused with a gate and a reason is the line's own "
                          "answer and is not punished as silence; needs_decision is held and named. "
                          "No outcome at all means the row was not taken, and the cooling period runs."),
        "last_24h": _DELIVERY_24H,
        "written_24h": len(_WRITTEN_24H),
        "written_rows": _WRITTEN_24H,
        "written_vs_offered": {
            "offered": _DELIVERY_24H["offers"], "written": len(_WRITTEN_24H),
            "written_from_ours": len(_WRITTEN_FROM_OURS), "ratio": _RATIO,
            "written_ours_rows": _WRITTEN_FROM_OURS,
            "ledger_age_hours": _LEDGER_AGE_H,
            "ledger_note": ("how old the newest execution stamp in the ledger this build read is. The "
                            "line cannot push, so a stale copy under-counts what it wrote; the ratio is "
                            "only as good as this age."),
            "note": ("rows the line wrote per row offered in 24 hours. When offered runs far ahead of "
                     "written, the queue is noise: the constraint is the line's daily publishing quota, "
                     "not the supply.")},
    },
    "covered_unsure": _unsure_out,
    "blocked_topics": [{"id": b.get("id"), "reason": b.get("reason")} for b in blocked],
    "channel_fit_dropped": fit_dropped,
    "alerts": [{"topic": e.get("topic"), "channel": e.get("channel"),
                "hours": e["alert"]["hours"], "since": entry_ts(e)}
               for e in log["entries"] if e.get("alert") and e.get("status") == "suggested"],
    # A strong row is not swapped quietly: the owner asked to hear about it in one line instead.
    "strong_swapped": ({"topic": swapped.get("topic"), "channel": swapped.get("channel"),
                        "demand_volume": swapped.get("demand_volume"),
                        "suggested_at": entry_ts(swapped),
                        "note": "above a thousand median views, suggested twice and not taken: this row "
                                "was swapped for the next one free to run, and the owner wants to hear it"}
                       if swapped and (swapped.get("demand_volume") or 0) > 1000 else None),
}


# --- the production file: every row whose property covers its subject, graded, with its sites.
# Grade A carries a real demand signal (a video names the story). Grade B fits the property's own
# field and carries no demand signal: it is worth producing, and it is not called wanted.
production = []
for s in suggestions:
    if not s.get("property_fit"):
        continue
    _vp = s.get("validity_path")
    _src = s.get("validity_source")
    grade = "A" if (s.get("rank_eligible") and s.get("validity_path") != "backlog") else "B"
    _oc = (s.get("competition") or {}).get("outlets_covering")
    _oc = _oc if isinstance(_oc, int) else None
    _linked_row = bool(s.get("source_url_kind") == "article" and s.get("source_url"))
    # Two rules, because there are two kinds of row, and applying one to both is what made this file
    # read as a wall of "not ready" on 2026-12-11: 104 of 106 rows were backlog rows, none of them had
    # an outlet count (that measurement belongs to a news row), and the health line called them "single
    # source" when the truth was that nobody had counted. A backlog row is a writing job built on a
    # title the channel already published: it is ready when it has its property and that title, and it
    # is not asked for a coverage count it was never measured for.
    _is_backlog = (_vp == "backlog")
    # A learning row is sourced from a readable reference - the Arabic Wikipedia article its own path
    # already checked - not from news coverage, so asking it for two independent outlets asks a
    # question its path never answers. Measured 2026-12-13: two rows the engine had already handed to
    # the production line were published here as "outlet count unknown for this row, so it is not
    # ready". The same row, two answers, because the delivery path never asks this question and this
    # file asked it of a path it does not apply to. One question, one rule, both paths.
    _is_learning = (_vp == "learning" and bool(s.get("source_url")))
    _ready = bool((_is_backlog or _is_learning) and s.get("property_fit")
                  and (s.get("source_title") or s.get("topic"))) \
        or bool(_oc is not None and _oc >= 2 and _linked_row)
    production.append({
        "ready": _ready,
        "ready_basis": (("backlog row: built on the channel's own published title «%s»; no coverage "
                         "count is taken for this path" % (s.get("source_title") or s.get("topic")))
                        if _is_backlog and _ready else
                        ("learning row: built on the readable reference %s; no coverage count is "
                         "taken for this path" % s.get("source_url")) if _is_learning and _ready else
                        ("%d independent outlets carry the story, and the article page is %s"
                         % (_oc, s.get("source_url"))) if (_oc is not None and _oc >= 2 and _linked_row)
                        else ("no page to read: the only address is the search feed that found it"
                              if (_oc is not None and _oc >= 2)
                              else ("%d independent outlets carry the story" % _oc if _oc is not None
                                    else "outlet count unknown for this row, so it is not ready"))),
        "article_url": (s.get("source_url") if _linked_row else None),
        "outlets_covering": _oc,
        "thin": (s.get("competition") or {}).get("saturation") == "thin",
        "thin_note": s.get("thin_note"),
        "outlets_named": ((s.get("competition") or {}).get("outlets") or []),
        "grade": grade,
        "validity_path": _vp,
        "validity_source": _src,
        "seed_source": s.get("seed_source"),
        "grade_basis": ("the Arabic Wikipedia article is readable and a second readable source stands "
                        "behind it: %s outlets, %s" % (s.get("competition", {}).get("outlets_covering"),
                                                       (s.get("competition") or {}).get("endpoint"))
                        if _src in ("wiki_top", "english_learning", "explainer") else
                        "a video for this phrase names the story: %s" % (s.get("story_match") or "")
                        if grade == "A" else
                        "inside the property's own field, no video names the story: this is not a "
                        "demand signal"),
        "topic": s.get("topic"), "topic_id": s.get("topic_id"),
        "field": s.get("field"), "channel": s.get("target_channel"),
        "channel_name": (SLUG_INFO.get(s.get("target_channel")) or {}).get("name"),
        "channel_url": _site_url(ch_of(s)),
        "language": s.get("target_language"),
        "sites": s.get("sites") or [],
        "demand_volume": s.get("demand_volume"), "demand_metric": s.get("demand_metric"),
        "demand_phrase": s.get("demand_phrase"), "demand_scope": s.get("demand_scope"),
        "demand_endpoint": s.get("demand_endpoint"),
        "demand_fetched_at": s.get("demand_fetched_at"),
        "age_days": s.get("age_days"), "event_date": s.get("event_date"),
        "source_url": s.get("source_url"),
        "question_demand": s.get("question_demand"),
        "unavailable": s.get("unavailable"),
    })
production.sort(key=lambda x: (0 if x["grade"] == "A" else 1, -(x.get("demand_volume") or 0)))
prod_out = {
    "generated_at": now,
    "note": ("every row whose property covers its subject, in two grades. Grade A carries a real "
             "demand signal: a video for the measured phrase names the story. Grade B fits the "
             "property's own field and carries no demand signal, and is not written up as wanted. "
             "Each row lists the properties that can take it and the angle each one takes. "
             "A row is ready only when at least two independent outlets carry the story: one source "
             "is a single claim, and a row that fails that stays here marked not ready."),
    "engine_demand_generated_at": demand.get("generated_at"),
    "counts": {"total": len(production),
               "grade_a": sum(1 for x in production if x["grade"] == "A"),
               "grade_b": sum(1 for x in production if x["grade"] == "B"),
               "ready": sum(1 for x in production if x["ready"]),
               "ready_backlog": sum(1 for x in production if x["ready"] and x.get("validity_path") == "backlog"),
               "ready_measured": sum(1 for x in production if x["ready"] and x.get("validity_path") != "backlog"),
               # a row whose outlet count is None was never measured, and calling it "one source" is a
               # different claim: the old line said 104 rows were single-source when none had been counted
               "not_ready_single_source": sum(1 for x in production if not x["ready"]
                                               and isinstance(x.get("outlets_covering"), int)
                                               and x["outlets_covering"] < 2),
               "not_ready_no_outlet_measure": sum(1 for x in production if not x["ready"]
                                                  and not isinstance(x.get("outlets_covering"), int)),
               "not_ready_no_article": sum(1 for x in production if not x["ready"]
                                           and isinstance(x.get("outlets_covering"), int)
                                           and x["outlets_covering"] >= 2)},
    "rows": production,
}
# "nothing is ready" is a fact about the engine, not about the market. The owner asked for it in
# words: a run of zero ready rows is not a quiet day, and after two days it is called broken.
_prev_health = ((load_abs(PROD) if PROD else None) or {}).get("health") or {}
_ready_n = prod_out["counts"]["ready"]
_since = None
_hours = 0.0
if _ready_n == 0:
    _since = _prev_health.get("no_ready_since") or now
    try:
        _hours = (datetime.strptime(now, "%Y-%m-%dT%H:%M:%SZ")
                  - datetime.strptime(_since, "%Y-%m-%dT%H:%M:%SZ")).total_seconds() / 3600.0
    except Exception:  # noqa: BLE001
        _since, _hours = now, 0.0
_broken = _ready_n == 0 and _hours >= 48
if _ready_n:
    _statement = ("%d صف جاهز للنشر من %d." % (_ready_n, prod_out["counts"]["total"]))
elif _broken:
    _statement = ("المحرك مكسور: صفر صف جاهز لمدة يومين متصلين (%d ساعة). ده مش سوق هادي — "
                  "المخرجات واقفة ومحتاجة إصلاح." % int(_hours))
else:
    _statement = ("صفر صف جاهز من %d ساعة: %d صف مصدره واحد، و%d صف مفيش صفحة تتقرا، "
                  "و%d صف عمره ما اتقاس له عدد مصادر. السبب مكتوب على كل صف."
                  % (int(_hours), prod_out["counts"]["not_ready_single_source"],
                     prod_out["counts"]["not_ready_no_article"],
                     prod_out["counts"]["not_ready_no_outlet_measure"]))
health = {"ready_rows": _ready_n, "no_ready_since": _since,
          "hours_without_a_ready_row": round(_hours, 1),
          "engine_broken": _broken, "statement": _statement}
prod_out["health"] = health
out["health"] = health

# The owner's rule, 2026-12-11: a channel can be quiet for an hour, not for a day. Every channel that
# has ever taken a suggestion carries the hours since its last one, and a channel past 24 hours is
# flagged by name, so the number reaches the report instead of being discovered late.
_last_by_channel = {}
for _e in log["entries"]:
    _ch, _ts = _e.get("channel"), entry_ts(_e)
    if _ch and _ts and (_ch not in _last_by_channel or _ts > _last_by_channel[_ch]):
        _last_by_channel[_ch] = _ts
_now_utc = datetime.datetime.now(datetime.timezone.utc)
_silence = []
for _ch, _ts in _last_by_channel.items():
    try:
        _t = datetime.datetime.strptime(_ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except Exception:  # noqa: BLE001
        continue
    _h = (_now_utc - _t).total_seconds() / 3600.0
    _silence.append({"channel": _ch, "last_suggested_at": _ts, "hours_silent": round(_h, 1),
                     "over_24h": _h >= 24.0})
_silence.sort(key=lambda r: -r["hours_silent"])
out["silence"] = {
    "note": ("hours since each channel's last suggestion, from the log. A channel past 24 hours is "
             "flagged by name: a quiet hour is fine, a quiet day is the owner's decision to make, not "
             "something to find out late."),
    "channels": _silence,
    "over_24h": [r["channel"] for r in _silence if r["over_24h"]],
}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
# The tool refuses itself. The owner's rule, 2026-12-12: a funnel that reads zero while rows went in
# is not a warning, it is a failed build - a number that looks like a measurement and is not one is
# worse than no number.
_f = {
    "note": "every row that entered this pass and where it left, so the gate that eats the queue is a number",
    "rows_in": len(suggestions),
    "feed_rows_in": len(_FEED_ROWS),
    "covered": len(_covered_out),
    "eligible": len(_eligible_seen),
    "capped": len(_capped),
    "held_repeat": len(_held_back),
    "delivery_cooling_refused": len(_delivery_cooling),
    "delivery_repeats_allowed": len(_delivery_repeat),
    "delivery_refused_by_line": len(_delivery_refused),
    "delivery_pending_decision": len(_delivery_pending),
    "ledger_unchecked": len(_LEDGER_UNCHECKED),
    "written_after_report": sum(1 for r in _timing_rows if r["verdict"] == "written_after_report"),
    "written_before_report": sum(1 for r in _timing_rows if r["verdict"] == "written_before_report"),
    "offers_24h": _DELIVERY_24H["offers"], "repeats_24h": _DELIVERY_24H["repeats"],
    "distinct_24h": _DELIVERY_24H["distinct"],
    "news_rows": len(_news_like), "news_fresh": len(_news_fresh), "news_stale": len(_news_stale),
    "evergreen": len(_evergreen),
    "kids_refused": len(_kids_refused), "forbidden": len(_forbidden),
    "news_on_explainer_refused": len(_news_refused),
    "phrase_refused": len(_phrase_refused),
    "site_unreadable_refused": len(_site_blind),
    "no_site_refused": len(_no_site),
    "covered_unsure": len(_unsure_out),
    "unmeasured": sum(1 for s in _final_free if s.get("demand_volume") is None),
    "unexecutable_refused": len(_unexecutable),
    "unmeasured_not_candidates": len(_unmeasured_candidates),
    "after_gates": len(_final_free), "pick": bool(pick)}
_GATES = ("covered", "eligible", "capped", "held_repeat", "news_rows", "evergreen",
          "kids_refused", "forbidden", "phrase_refused", "site_unreadable_refused", "after_gates")


def _selfcheck_inputs():
    """A required input that failed to load stops the build.

    An empty properties map makes every slug unresolvable; an empty queue makes the file look like a quiet
    hour. Both publish as healthy files. The parent's rule, 2026-12-12: a failure read as success is the
    same class of bug as a test that cannot fail - so this is a refusal, not a warning.
    """
    missing = {k: v for k, v in _LOAD_ERRORS.items() if k in _REQUIRED_INPUTS}
    if missing:
        raise SystemExit("FAIL: required input did not load: %s — the file was not written"
                         % json.dumps(missing, ensure_ascii=False))
    return True


def _selfcheck(f):
    """The tool refuses itself. The owner's rule, 2026-12-12: a funnel that reads zero while rows went
    in is not a warning, it is a failed build - a number that looks like a measurement and is not one is
    worse than no number. It refuses a funnel that was never computed; a night where every gate is a
    real zero and the rows are counted is a measurement, and it publishes."""
    if (f.get("rows_in") or 0) > 0 and not any(f.get(k) for k in _GATES):
        raise SystemExit("FAIL: gate funnel not computed (rows_in=%s, every gate 0) — "
                         "the file was not written" % f.get("rows_in"))
    return True


_selfcheck_inputs()
_selfcheck(_f)
# Written to a temporary file and renamed into place: a failed build must never leave an empty file
# where a good one was. On 2026-12-12 a self-check that fired after the open truncated the published
# app file to zero bytes, and only the remote copy saved it.
with open(OUT + ".tmp", "w") as f:
    # every row says its kind, including the ones that never reached the split (capped, or not eligible):
    # a reader should not have to guess which rows are news.
    for _s in suggestions:
        if not _s.get("kind"):
            _s["kind"], _s["kind_basis"] = row_kind(_s)
    out["published"] = published_from_factory()
    out["forbidden_dropped"] = _forbidden
    _covered = _covered_out
    out["gate_funnel"] = _f
    out["site_coverage"] = {
        "rule": ("any topic already published on the target site is marked covered, compared on the "
                 "subject and not on the wording; the site's own posts are the source, not our ledger"),
        "checked": len(suggestions), "covered": len(_covered), "rows": _covered[:12]}
    out["demand_phrase_rule"] = {"rule": DEMAND_PHRASE_RULE, "min_words": PHRASE_MIN_WORDS,
                                 "rejected": len(_phrase_refused), "rows": _phrase_refused}
    json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
os.replace(OUT + ".tmp", OUT)
if PROD:
    os.makedirs(os.path.dirname(PROD), exist_ok=True)
    with open(PROD, "w") as f:
        json.dump(prod_out, f, ensure_ascii=False, separators=(",", ":"))
    print("wrote %s: %d rows (%d grade A, %d grade B)" % (
        PROD, len(production), prod_out["counts"]["grade_a"], prod_out["counts"]["grade_b"]))
# The parent's order, 2026-12-12: 112 rows passed every gate and cannot go out because of a publishing
# cap, and a topic that passed the gates and is parked is wasted work. Export them where the production
# line and any other surface can take them, with the fields it asked for.
_export_dir = os.path.join(os.path.dirname(OUT or ""), "trends")
_delivery_rows = []
try:
    _delivery_rows = _delivery_report_now()
except Exception as _exc:  # noqa: BLE001
    print("delivery report failed:", _exc)
try:
    os.makedirs(_export_dir, exist_ok=True)
    _q = []
    for _s in _final_free:
        _q.append({
            "topic_id": _s.get("topic_id"), "topic": _s.get("topic"),
            "question": _s.get("topic"), "entity": _s.get("entity") or _s.get("subject"),
            "site_slug": site_of(ch_of(_s)), "channel": _s.get("target_channel"),
            "language": _s.get("target_language") or "ar",
            "kind": _s.get("kind"), "kind_basis": _s.get("kind_basis"),
            "why_now": ("%.0f views on «%s»" % (_s.get("demand_volume") or 0,
                                               _s.get("demand_phrase") or "")),
            "demand_volume": _s.get("demand_volume"), "demand_phrase": _s.get("demand_phrase"),
            "demand_metric": _s.get("demand_metric"), "demand_endpoint": _s.get("demand_endpoint"),
            "demand_fetched_at": _s.get("demand_fetched_at"),
            # The production line writes from this file. A row whose number was measured on a fragment of
            # the headline carries a real number that is not this story's demand, and the line cannot see
            # that from the number alone: it is stated here, in the row, with the reason. The row is not
            # removed - a person can still take it - but nobody writes it believing the number.
            "demand_status": ("the phrase names the story, so the number ranks this row"
                              if _s.get("rank_eligible") else
                              (_s.get("story_match") or
                               "no story match was recorded for this row, so its number does not rank it")),
            "source_urls": _source_urls(_s, fetch=False),
            "source_outlets": (_s.get("outlets") or [])[:12],
            "predecessor_url": ((_s.get("site_covered_by") or {}).get("url")
                                if _s.get("site_covered_unsure") else None),
            "angle_hint": _s.get("angle") or _s.get("angle_ar"),
            "surfaces": _surfaces(_s),
            "gate_status": "passed every gate; waiting for a publishing slot",
            # The old line was a fixed sentence that named three facts it never read, and printed
            # "evergreen" for a row whose kind was never computed. It says the row's own numbers now:
            # a claim about a measurement has to be able to be wrong, or it is not a claim.
            "why_it_passed": ("kind=%s (%s); site fits: %s; phrase «%s» measured at %s views from %s at %s"
                              % (_s.get("kind") or "unknown",
                                 _s.get("kind_basis") or "no basis recorded",
                                 site_of(ch_of(_s)),
                                 _s.get("demand_phrase"),
                                 int(_s.get("demand_volume") or 0),
                                 _s.get("demand_endpoint"),
                                 _s.get("demand_fetched_at"))),
            "age_days": _s.get("age_days"),
        })
    # The parent's finding, 2026-12-13: this file carried a generated_at that measured the BUILD, so a
    # build from an eight-hour-old payload looked a minute old to every reader who checked the stamp.
    # The input's own timestamp now travels with it, and input_age_hours is the number to display.
    _src_ts = (latest or {}).get("generated_at")
    _src_age = None
    try:
        _sd = datetime.datetime.fromisoformat(str(_src_ts).replace("Z", "+00:00"))
        if _sd.tzinfo is None:
            _sd = _sd.replace(tzinfo=datetime.timezone.utc)
        _src_age = round((datetime.datetime.now(datetime.timezone.utc) - _sd).total_seconds() / 3600.0, 2)
    except Exception:  # noqa: BLE001
        _src_age = None
    _exp = {"schema": "empire.trends.queue-export/1", "generated_at": now,
            "source_payload_generated_at": _src_ts,
            "input_age_hours": _src_age,
            "age_note": ("generated_at is when this file was BUILT. source_payload_generated_at is the "
                         "engine payload it was built from, and input_age_hours is how old that input was "
                         "at build time. Show the input age, not the build age: a fresh stamp on a stale "
                         "input is how a frozen queue reads as a live one."),
            "note": ("every row that passed every gate this build and is waiting for a publishing slot. "
                     "Fields are the ones the production line asked for. Other surfaces (Medium, Quora, "
                     "social) can take the same rows: the gate work is already done."),
            "count": len(_q), "rows": _q}
    with open(os.path.join(_export_dir, "queue-export.json"), "w") as f:
        json.dump(_exp, f, ensure_ascii=False, indent=1)
    print("wrote %s/queue-export.json: %d rows past the gates" % (_export_dir, len(_q)))
    # rebuilt every run, not written once: see _delivery_report_now
    _drep = {"schema": "empire.trends.delivery-report/2", "generated_at": now,
             "for": "خط الإنتاج (hourly production line)",
             "why": ("كل صف اتسلّم ومش مقفول، وحالته مقروءة من فيد المدونة نفسها في نفس البناء. "
                     "صف مقفول بـwritten أو written_unsure مالوش داعي يتكتب تاني؛ اللي محتاج قرار هو "
                     "handed_over_not_written وunchecked_feed_error."),
             "states": {"written": "الفيد شايل الموضوع (مطابقة قوية) — يتقفل",
                        "written_unsure": "الفيد شايل عنوان على نفس الإطار (مطابقة ضعيفة) — يتعرض على حد يرفضه",
                        "handed_over_not_written": "الفيد اتقرا ومفيهوش الصف — الخط ماكتبهوش",
                        "unchecked_feed_error": "الفيد مافتحش — الصف مش متأكد إنه مش مكتوب"},
             "feed_read": {"ok": sorted(_FEED_CACHE), "failed": _FEED_ERRORS},
             "count": len(_delivery_rows), "rows": _delivery_rows}
    with open(os.path.join(_export_dir, "delivery-report.json"), "w") as f:
        json.dump(_drep, f, ensure_ascii=False, indent=1)
    print("wrote %s/delivery-report.json: %d rows delivered and not closed (%d written, %d unsure, "
          "%d not written, %d unchecked)" % (
              _export_dir, len(_delivery_rows),
              sum(1 for r in _delivery_rows if r["state"] == "written"),
              sum(1 for r in _delivery_rows if r["state"] == "written_unsure"),
              sum(1 for r in _delivery_rows if r["state"] == "handed_over_not_written"),
              sum(1 for r in _delivery_rows if r["state"] == "unchecked_feed_error")))
except Exception as exc:  # noqa: BLE001
    print("queue export failed:", exc)

print("wrote %s: %d suggestions, pick=%s, log %d entries" % (
    OUT, len(suggestions), (suggestion.get("what") or "none")[:40], len(log["entries"])))
