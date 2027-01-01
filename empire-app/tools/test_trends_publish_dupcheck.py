#!/usr/bin/env python3
"""A story must stop when it repeats published work, and must pass when it does not.

Measured 26 Dec on the 18:09:46Z feed: 17 of 44 rows sat under the engine's verdict CHECK with a mean
title overlap of 0.07 and a maximum of 0.11, comparing unrelated stories - a baby born in flight
against a report on BBC bomb-making instructions. The engine's checker compares a story with a title
the network has already PLANNED (dupcheck.match.where == "future"), so CHECK never measured repetition
of published work. The check that does is against the pages the site has published, and this test holds
both halves of it: the planner match no longer blocks, and a real repeat of a published page does.

The test reads the real functions out of trends-publish.py rather than re-implementing them, so a change
to the publisher that this test does not know about fails here instead of in the feed. The three "not a
duplicate" rows are the real titles and the real overlaps from that feed; the published rows are real
pages from ala-ras-build/editorial.

Run: python3 empire-app/tools/test_trends_publish_dupcheck.py
"""
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PUBLISHER = os.path.join(HERE, "trends-publish.py")
WANTED = ("title_tokens", "title_overlap", "published_corpus", "published_duplicate",
          "dup_overlap", "dup_blocking", "dup_note", "numbers_in", "material_new_fact",
          "update_verdict", "_same_figure", "_as_number", "property_is_dead", "property_urls",
          "brief_from_html", "number_details",
          "property_languages", "is_arabic_language", "drop_non_arabic_targets", "topic_links", "_subjects", "generic_subjects", "_field_links", "_related_titles", "_subject_tokens",
          "source_verdict", "latency_minutes", "source_host", "parse_dt")
CONSTANTS = ("BRIEF_TIMEOUT", "BRIEF_FACTS", "BRIEF_SECTIONS", "_UNITS",
             "DEAD_STATUS", "PROPERTY_CHECK_TIMEOUT", "SOURCE_MIN_WORDS", "SPEED_TARGET_MINUTES",
             "DUP_BLOCK_OVERLAP", "DUP_WINDOW_DAYS", "DUP_NOTE_OVERLAP",
             "_AR_DIACRITICS", "_AR_FOLD", "_AR_STOP", "_AR_DIGITS", "_NEW_PARTY",
             "MAX_UPDATES_PER_PAGE", "_GENERIC_SUBJECTS",
             "_GENERIC_SHARE", "_GENERIC_MIN_PAGES",
             "_GENERIC_SUBJECT_RE", "_FIELD_NEIGHBOURS",
             "_GENERIC_HEADLINE_WORDS", "_NUM_TOKEN")


def load(path=PUBLISHER):
    """Pull the duplicate-decision functions and the constants they read out of the publisher."""
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src)
    parts = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in WANTED:
            parts.append(ast.get_source_segment(src, node))
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id in CONSTANTS:
                    parts.append(ast.get_source_segment(src, node))
    body = "\n\n".join(parts)
    for name in WANTED:
        if ("def %s(" % name) not in body:
            raise SystemExit("publisher no longer defines %s()" % name)
    for name in CONSTANTS:
        if name not in body:
            raise SystemExit("publisher no longer defines %s" % name)
    ns = {"os": os, "re": __import__("re"), "html_mod": __import__("html"),
          "urllib": __import__("urllib.request").request, "json": __import__("json"),
          "datetime": __import__("datetime"), "email": __import__("email.utils")}
    exec(body, ns)
    return ns


def warn(msg):
    """A loud warning that does not fail the build: an annotation, the step summary, and stderr."""
    print("::warning title=page_exists::%s" % msg)
    print("WARN %s" % msg)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        try:
            with open(summary, "a", encoding="utf-8") as fh:
                fh.write("\n- %s\n" % msg)
        except Exception:  # noqa: BLE001
            pass


def load_optional(path, names, consts=()):
    """The page_exists functions, or None when the publisher no longer defines them.

    Deliberately not part of load(): that one exits, and this file runs inside trends.yml where an
    exit stops the feed. A missing function is a warning here, never an outage.
    """
    try:
        src = open(path, encoding="utf-8").read()
        tree = ast.parse(src)
    except Exception:  # noqa: BLE001
        return None
    parts = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            parts.append(ast.get_source_segment(src, node))
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id in consts:
                    parts.append(ast.get_source_segment(src, node))
    body = "\n\n".join(parts)
    for name in names:
        if ("def %s(" % name) not in body:
            return None
    ns = {"os": os, "re": __import__("re"), "json": __import__("json")}
    exec(body, ns)
    return ns


def item(verdict, overlap=None, matched="a planned title", published=None):
    dc = {"verdict": verdict}
    if overlap is not None:
        dc["title_overlap"] = overlap
    if matched is not None:
        dc["match"] = {"title": matched, "where": "future"}
    it = {"dupcheck": dc}
    if published:
        it["duplicate_of_published"] = published
    return it


def cases(ns):
    """(label, item, should_block) - the planner cases first, then the published ones."""
    overlap = ns["title_overlap"]
    corpus = [
        {"title": "البرهان يغيّر اسم الجيش السوداني.. والمسيّرات داخلة من جديد", "slug": "a",
         "published_at": "2026-12-24T05:00:00+02:00"},
        {"title": "اليابان تقر موازنة ٢٠٢٧ بـ١٥١٫٦ تريليون ين — الدفاع ١٣٫٤ مليار دولار", "slug": "b",
         "published_at": "2026-12-24T05:00:00+02:00"},
    ]
    same = corpus[0]["title"]
    reworded = same.replace("يغيّر", "يبدّل")
    new_story = "زامبيا: أربع شركات للمياه تعزز قدرة إمدادات المياه لفائدة ٨٣٠ ألف شخص"
    out = [
        ("planner: baby born in flight vs BBC bomb report, overlap 0.0",
         item("CHECK", 0.0, "جروك وجيميني أعطيا بي بي سي تعليمات صنع قنبلة"), False),
        ("planner: Alexandria engineering delegation vs an AI fatwa piece, overlap 0.0",
         item("CHECK", 0.0, "ليه ما تسألش تطبيق ذكاء اصطناعي عن فتوى؟"), False),
        ("planner: price map vs an explainer on inflation, overlap 0.067",
         item("CHECK", 0.067, "ما هو التضخم؟ ولماذا ترتفع الأسعار"), False),
        ("planner: child labour case vs a child labour explainer, overlap 0.111",
         item("CHECK", 0.111, "إيه اللي بيخلي طفل يشتغل في القاهرة"), False),
        ("planner: a verdict with no number no longer blocks on its own",
         item("CHECK", None), False),
        ("engine: already taken still blocks", item("TAKEN", 0.02), True),
        ("engine: clear", item("CLEAR"), False),
        ("engine: no duplicate block at all", {}, False),
    ]
    rep_same = ns["published_duplicate"](same, corpus)
    rep_reworded = ns["published_duplicate"](reworded, corpus)
    rep_new = ns["published_duplicate"](new_story, corpus)
    out += [
        ("published: the same title again blocks", item("CLEAR", None, None, rep_same), True),
        ("published: the same story reworded blocks", item("CLEAR", None, None, rep_reworded), True),
        ("published: an unrelated new story passes", item("CLEAR", None, None, rep_new), False),
    ]
    checks = [
        ("same title scores 1.0", round(overlap(same, same), 3) == 1.0),
        ("a reworded title still scores above the threshold",
         overlap(same, reworded) >= ns["DUP_BLOCK_OVERLAP"]),
        ("two different published stories score below it",
         overlap(corpus[0]["title"], corpus[1]["title"]) < ns["DUP_BLOCK_OVERLAP"]),
    ]
    return out, checks


def main():
    ns = load()
    out, checks = cases(ns)
    failures = []
    for label, it, want in out:
        got = ns["dup_blocking"](it)
        mark = "ok  " if got == want else "FAIL"
        if got != want:
            failures.append(label)
        print("%s %-62s blocked=%s expected=%s" % (mark, label, got, want))
        if got and not ns["dup_note"](it):
            failures.append(label + " (no note)")
            print("     FAIL a blocked row carries no dupcheck_note")
    for label, ok in checks:
        print("%s %s" % ("ok  " if ok else "FAIL", label))
        if not ok:
            failures.append(label)
    # --- a follow-up may stand beside its original only when it brings something new -------------
    kuwait_old = {
        "slug": "kuwait-blames-iraq-groups-drone-attacks-article-51",
        "title": "الكويت تحمّل «فصائل من العراق» مسيّرات الخميس وتتمسك بالمادة 51",
        "text": "وزارة الخارجية الكويتية أدانت الجمعة هجمات بطائرات مسيّرة قالت إن «فصائل وميليشيات "
                "وجماعات مسلحة» شنتها من الأراضي العراقية مساء الخميس، ووصفتها بأنها انتهاك لسيادة "
                "الكويت، مع الإشارة لحق الدفاع عن النفس وفق المادة 51",
        "update_of": None,
    }
    kuwait_new = ("كتائب حزب الله تتبنى مسيّرات الكويت: استهدفنا قاعدة أميركية والسعودية تدين "
                  "الكويت تحمّل فصائل من العراق مسيّرات الخميس وتتمسك بالمادة 51")
    japan_old = {
        "slug": "japan-fy2027-record-budget-defense-debt",
        "title": "اليابان تقر موازنة ٢٠٢٧ بـ١٥١٫٦ تريليون ين — الدفاع ١٣٫٤ تريليون ين و٨٢٫٨ مليار دولار",
        "text": "أقرت اليابان موازنة ٢٠٢٧ بـ١٥١٫٦ تريليون ين، الدفاع ١٣٫٤ تريليون ين و٨٢٫٨ مليار دولار",
        "update_of": None,
    }
    japan_new = "اليابان تقر موازنة ٢٠٢٧ بـ١٥١٫٦ تريليون ين — الدفاع ١٣٫٤ تريليون ين و٨٢٫٨ مليار دولار"
    corpus_u = [kuwait_old, japan_old]
    v_claim = ns["update_verdict"](kuwait_new, kuwait_old, corpus_u)
    v_repeat = ns["update_verdict"](japan_new, japan_old, corpus_u)
    capped = dict(kuwait_old, slug="already-updated")
    v_capped = ns["update_verdict"](
        kuwait_new, capped, corpus_u + [{"slug": "follow-up-1", "update_of": "already-updated",
                                         "title": "متابعة أولى", "text": "متابعة أولى"}] +
        [{"slug": "follow-up-2", "update_of": "already-updated", "title": "متابعة تانية",
          "text": "متابعة تانية"}])
    extra = [
        ("update: a claim that was not in the original makes it update_of",
         v_claim.get("verdict") == "update_of"),
        ("update: the same numbers with nothing new stays blocked", v_repeat.get("verdict") == "block"),
        ("update: 83 against a published 82.8 is the same figure, not a new fact",
         ns["_same_figure"]("83", "82.8") and not ns["material_new_fact"]("بنحو 83 مليار", "٨٢٫٨ مليار")),
        ("update: 5 dead against a published 3 is a new fact",
         bool(ns["material_new_fact"]("مقتل 5", "مقتل 3"))),
        ("update: the second follow-up is an edit of the original page",
         v_capped.get("verdict") == "edit_original"),
        ("update: an unrelated story is neither", ns["update_verdict"](
            "زامبيا: أربع شركات للمياه تعزز إمدادات المياه", kuwait_old, corpus_u).get("verdict") == "new"),
    ]
    snippet = (
        "<html><body><nav>i24NEWS دقيقة 1 دقيقة 1 الولايات المتحدة السعودية إسرائيل</nav>"
        "<p>ورفع البنك سعر الفائدة الرئيسي إلى 1.5% في اجتماعه يوم 18 ديسمبر، مقارنة بـ1.25% "
        "سابقًا، وهو أعلى مستوى منذ 31 عامًا في تاريخ البنك.</p>"
        "<ul><li>سعر الذهب 3743 جنيهًا</li></ul></body></html>")
    brief = ns["brief_from_html"](snippet, "https://example.invalid/x")
    joined = " ".join(brief.get("facts") or [])
    brief_cases = [
        ("brief: the article paragraph is kept", "1.5%" in joined and "31 عامًا" in joined),
        ("brief: the navigation list is dropped", "i24NEWS" not in joined),
        ("brief: a bullet list is dropped", "3743" not in joined),
        ("brief: the skeleton has three sections", len(brief.get("sections") or []) == 3),
        ("brief: the numbers are carried", any(d.get("value") == "1.5" for d in (brief.get("numbers") or []))),
        ("brief: the body word count is carried", (brief.get("body_words") or 0) > 0),
    ]
    nd = ns["number_details"]("ورفع البنك سعر الفائدة الرئيسي إلى 1.5% في اجتماعه يوم 18 ديسمبر")
    num_cases = [
        ("numbers: the value is carried", any(d["value"] == "1.5" for d in nd)),
        ("numbers: the percent unit is attached", any(d["unit"] == "%" for d in nd)),
        ("numbers: the sentence comes with it", all(d.get("sentence") for d in nd)),
        ("numbers: the year 18 keeps a place too", any(d["value"] == "18" for d in nd)),
    ]
    dead_cases = [
        ("a 404 is dead", ns["property_is_dead"](404) is True),
        ("a 410 is dead", ns["property_is_dead"](410) is True),
        ("a 503 is dead", ns["property_is_dead"](503) is True),
        ("a 200 is alive", ns["property_is_dead"](200) is False),
        ("a redirect status is alive", ns["property_is_dead"](301) is False),
        ("a failed check is not a dead property", ns["property_is_dead"]("unreachable") is False),
    ]
    # 26 Dec, main's order: an English property is not a target for Arabic copy. The registry's own
    # language label decides, and the story keeps its row.
    import json as _json
    import tempfile as _tempfile
    _dir = _tempfile.mkdtemp()
    _props = os.path.join(_dir, "properties.json")
    _json.dump({"properties": [
        {"slug": "oneworld-explained", "language": "English"},
        {"slug": "load-logic", "language": "video · English"},
        {"slug": "tarikh-hadarat", "language": "العربية"},
    ]}, open(_props, "w", encoding="utf-8"))
    _items = [{"route_to": "oneworld-explained", "target_blog": "oneworld-explained", "title_ar": "خبر"},
              {"route_to": "tarikh-hadarat", "target_blog": "tarikh-hadarat", "title_ar": "خبر"}]
    _n = ns["drop_non_arabic_targets"](_items, _props)
    lang_cases = [
        ("language: the English target is dropped",
         _items[0].get("route_to") is None and _items[0].get("target_blog") is None),
        ("language: the dropped target is recorded",
         (_items[0].get("language_block") or {}).get("property_language") == "English"),
        ("language: the story keeps its place",
         _items[0].get("title_ar") == "خبر" and _items[0].get("needs_new_site") is True),
        ("language: the Arabic property is untouched",
         _items[1].get("route_to") == "tarikh-hadarat" and not _items[1].get("language_block")),
        ("language: one story counted", _n == 1),
        ("language: 'video · English' is not Arabic", ns["is_arabic_language"]("video · English") is False),
        ("language: 'العربية' is Arabic", ns["is_arabic_language"]("العربية") is True),
    ]
    # 26 Dec, main's order: a new page links back to the earlier page on the same subject.
    # 29 Dec, main: the link is the same SUBJECT, not the same story. The old test asserted that the
    # ledger's page for the same topic_id is linked - a lookup that could only ever return None, because
    # a topic_id IS the story and its page is its own page. A word key was measured at one correct link
    # in four, so the key is now the Wikipedia subject, two shared at minimum, three links at most.
    _ledger = {
        "t1": {"page_slug": "old-page", "page_url": "https://x/old-page/", "page_title": "صفحة قديمة",
               "page_published_at": "2026-12-20T10:00:00Z",
               "wiki_titles": {"ar": "نادي الأهلي (مصر)", "en": "Al Ahly SC"}},
        "t2": {"page_slug": "its-own", "page_url": "https://x/its-own/",
               "wiki_titles": {"ar": "نادي الأهلي (مصر)", "en": "Al Ahly SC"}},
        "t3": {"runs": 3},
        "t4": {"page_slug": "one-subject", "page_url": "https://x/one-subject/",
               "wiki_titles": {"ar": "نادي الأهلي (مصر)"}},
    }
    _lk = ns["topic_links"]
    _l1 = _lk({"topic_id": "new", "page_slug": "new-page",
               "wiki_titles": {"ar": "نادي الأهلي (مصر)", "en": "Al Ahly SC"}}, _ledger)
    topic_cases = [
        ("topic: two shared subjects make a link", bool(_l1) and _l1[0].get("slug") == "old-page"),
        ("topic: its address comes with it", bool(_l1) and _l1[0].get("url") == "https://x/old-page/"),
        ("topic: its title comes with it", bool(_l1) and _l1[0].get("title") == "صفحة قديمة"),
        ("topic: a story never links to its own page",
         all(h.get("slug") != "its-own" for h in _lk({"topic_id": "t2", "page_slug": "its-own",
                                                      "wiki_titles": {"ar": "نادي الأهلي (مصر)",
                                                                      "en": "Al Ahly SC"}}, _ledger))),
        # 29 Dec 06:01, main: two shared subjects was my guess and the first live feed killed it - seven
        # of eight rows carry exactly one subject, so the rule could never fire and still counted as
        # working. One subject is enough, minus the generic ones, and the link is always our own page.
        ("topic: one shared subject is enough",
         any(h.get("slug") == "one-subject" for h in _l1)),
        ("topic: a generic subject ties nothing",
         _lk({"topic_id": "n", "wiki_titles": {"ar": "السعودية"}},
             {"o": {"page_slug": "saudi", "page_url": "https://x/saudi/",
                    "wiki_titles": {"ar": "السعودية"}}}) == []),
        ("topic: the generic list is passed in, not guessed at",
         _lk({"topic_id": "n", "wiki_titles": {"ar": "الزمالك"}},
             {"o": {"page_slug": "zamalek", "page_url": "https://x/zamalek/",
                    "wiki_titles": {"ar": "الزمالك"}}},
             generic={"الزمالك"}) == []),
        ("topic: a page with no address is not a link",
         _lk({"topic_id": "n", "wiki_titles": {"ar": "الزمالك"}},
             {"o": {"page_slug": "no-url", "wiki_titles": {"ar": "الزمالك"}}}) == []),
        # 29 Dec 08:05, main: the field alone gave three random links at the foot of every page. A link
        # now needs two shared content words or a shared subject, and a page with fewer than two real
        # links gets no section at all.
        ("topic: two related pages in the same field make the section",
         len(_lk({"topic_id": "n", "field": "ai", "title_ar": "أسعار الفراخ في بورصة الدواجن اليوم"},
                 {"a": {"page_slug": "a1", "page_url": "https://x/a1/", "field": "ai",
                        "page_title": "أسعار الفراخ في بورصة الدواجن اليوم الأحد",
                        "page_published_at": "2026-12-28T10:00:00Z"},
                  "a2": {"page_slug": "a2", "page_url": "https://x/a2/", "field": "ai",
                         "page_title": "أسعار الفراخ في بورصة الدواجن للمزارعين",
                         "page_published_at": "2026-12-27T10:00:00Z"}})) == 2),
        ("topic: one real link is not a section",
         _lk({"topic_id": "n", "field": "ai", "title_ar": "أسعار الفراخ في بورصة الدواجن اليوم"},
             {"a": {"page_slug": "a1", "page_url": "https://x/a1/", "field": "ai",
                    "page_title": "أسعار الفراخ في بورصة الدواجن اليوم الأحد",
                    "page_published_at": "2026-12-28T10:00:00Z"}}) == []),
        ("topic: the same field with unrelated titles is not a link",
         _lk({"topic_id": "n", "field": "money", "title_ar": "نيك كانون وديون ضريبية بملايين الدولارات"},
             {"a": {"page_slug": "a1", "page_url": "https://x/a1/", "field": "money",
                    "page_title": "منصور عبدالله: دبي ترسم ملامح مستقبل الاستثمار الرياضي",
                    "page_published_at": "2026-12-28T10:00:00Z"},
              "a2": {"page_slug": "a2", "page_url": "https://x/a2/", "field": "money",
                     "page_title": "الذكاء الاصطناعي استثمارات بمليارات الدولارات",
                     "page_published_at": "2026-12-27T10:00:00Z"}}) == []),
        ("topic: a neighbour never stands in for a thin field",
         _lk({"topic_id": "n", "field": "ai", "title_ar": "الفراخ في بورصة الدواجن اليوم"},
             {"b": {"page_slug": "b1", "page_url": "https://x/b1/", "field": "science",
                    "page_title": "الفراخ في بورصة الدواجن للمزارعين",
                    "page_published_at": "2026-12-28T11:00:00Z"}}) == []),
        ("topic: a page never links to itself",
         all(h.get("slug") != "self" for h in _lk({"topic_id": "n", "field": "ai", "page_slug": "self",
                                                   "title_ar": "الفراخ في بورصة الدواجن اليوم"},
                                                  {"s": {"page_slug": "self", "page_url": "https://x/self/",
                                                         "field": "ai",
                                                         "page_title": "الفراخ في بورصة الدواجن اليوم"}}))),
        ("topic: three links at most",
         len(_lk({"topic_id": "n", "field": "ai", "title_ar": "الفراخ في بورصة الدواجن اليوم"},
                 {"p%d" % i: {"page_slug": "s%d" % i, "page_url": "https://x/s%d/" % i, "field": "ai",
                              "page_title": "الفراخ في بورصة الدواجن %d" % i} for i in range(6)})) <= 3),
        ("topic: the same page twice in the ledger is one link",
         len([h for h in _lk({"topic_id": "n", "field": "ai", "title_ar": "الفراخ في بورصة الدواجن اليوم"},
                             {"k1": {"page_slug": "dup", "page_url": "https://x/dup/", "field": "ai",
                                     "page_title": "الفراخ في بورصة الدواجن اليوم"},
                              "k2": {"page_slug": "dup", "page_url": "https://x/dup/", "field": "ai",
                                     "page_title": "الفراخ في بورصة الدواجن اليوم"},
                              "k3": {"page_slug": "other", "page_url": "https://x/o/", "field": "ai",
                                     "page_title": "الفراخ في بورصة الدواجن الأسبوع الماضي"}})
              if h.get("slug") == "dup"]) == 1),
        ("topic: a story with no subjects has no link",
         _lk({"topic_id": "t9", "page_slug": "x"}, _ledger) == []),
        ("topic: three links at most",
         len(_lk({"topic_id": "new2", "wiki_titles": {"a": "S1", "b": "S2"}},
                 {"p%d" % i: {"page_slug": "s%d" % i, "wiki_titles": {"a": "S1", "b": "S2"}}
                  for i in range(6)})) <= 3),
    ]
    # 26 Dec, main: the source itself is measured before the row is served - and speed is the metric.
    _sv = ns["source_verdict"]
    _lm = ns["latency_minutes"]
    source_cases = [
        ("source: a loaded page with a body is usable", _sv({"status": 200, "words": 428}) == "loaded"),
        ("source: a body under 80 words is thin, not usable", _sv({"status": 200, "words": 40}) == "thin"),
        ("source: exactly 80 words is usable", _sv({"status": 200, "words": 80}) == "loaded"),
        ("source: a loaded page with no body is dropped", _sv({"status": 200, "words": 0}) == "drop"),
        ("source: a 403 is not a verdict on the story", _sv({"status": 403, "words": 0}) == "unverified"),
        ("source: an unreachable host is not a verdict either", _sv({"status": "unreachable", "words": 0}) == "unverified"),
        ("source: no probe means no verdict", _sv(None) is None),
        ("speed: 21:55:17 to 22:09:44 is 14.4-14.5 minutes",
         14.4 <= (_lm("2026-12-25T21:55:17Z", "2026-12-25T22:09:44Z") or 0) <= 14.5),
        ("speed: a negative gap is an impossible clock, not speed",
         _lm("2026-12-25T22:09:44Z", "2026-12-25T21:55:17Z") is None),
        ("speed: a missing clock is no number", _lm(None, "2026-12-25T21:55:17Z") is None),
        ("speed: the host is the domain without www",
         ns["source_host"]("https://www.space.com/x") == "space.com"),
    ]
    # --- page_exists: a story with a page under a different headline --------------------------------
    # 26 Dec: page_exists reported zero pages for two days. The URL route needs the same outlet, the
    # title route needs the same wording, and the instance route read a field the engine never writes.
    # The story-level match was added in 4ad90ca94 and merged in 0bd29c104, and was deleted twice from
    # this publisher - d6a6c81f8 at 04:47Z and 8ca4baa07 at 05:06Z, both committed from a working copy
    # that predated it.
    #
    # 26 Dec, main: detection is worth having, a feed outage is not. This test runs in trends.yml and
    # a red step there stops the feed, so a missing function WARNS instead of failing: the annotation
    # and the step summary carry it, the build stays green, and data/trends/pages.json keeps the
    # corrected view in the meantime. A gate that stops publishing to report a missing gate has the
    # priority backwards.
    page_ns = load_optional(os.path.join(HERE, "trends-publish.py"),
                            ("norm_title", "story_tokens", "story_page"), ("_STOP",))
    page_cases = []
    if page_ns is None:
        warn("the publisher no longer defines story_tokens/story_page - the story-level match for "
             "page_exists is gone again. data/trends/pages.json still carries the corrected map. "
             "Restore the functions from 4ad90ca94 when the publisher is next edited.")
    else:
        _st, _sp = page_ns["story_tokens"], page_ns["story_page"]
        records = [
            ("iss-cooling-loop-b-spacewalk-christmas",
             "مضخة تبريد واحدة أوقفت معدات 3 وحدات.. ورائدا فضاء يخرجان ليلة عيد الميلاد"),
            ("japan-mynaportal-breach-300k-id-bank-accounts",
             "اليابان: تسريب بيانات 300 ألف شخص من بوابة الحكومة — و9 آلاف رقم هوية و11 ألف حساب بنك"),
            ("korea-customs-ai-hack-860000-travelers",
             "كوريا: هجوم إلكتروني على الجمارك يكشف بيانات 860 ألف مسافر"),
        ]
        by_tokens = [(_st(title), slug) for slug, title in records]
        df = {}
        for toks, _ in by_tokens:
            for t in toks:
                df[t] = df.get(t, 0) + 1
        page_cases = [
            ("page: a rewritten headline finds the ISS page",
             _sp(_st("بدأ رواد الفضاء في ليلة عيد الميلاد إصلاح نظام تبريد محطة الفضاء الدولية "
                     "أثناء سيرهم في الفضاء"), by_tokens, df) == "iss-cooling-loop-b-spacewalk-christmas"),
            ("page: a Korean breach is not the Japanese leak, two shared words is not a story",
             _sp(_st("اختراقات إلكترونية تكشف بيانات أكثر من 1.1 مليون شخص في كوريا"),
                 by_tokens, df) is None),
            ("page: sharing only the country claims nothing",
             _sp(_st("اليابان تعلن موعد انتخاباتها العامة المقبلة"), by_tokens, df) is None),
            ("page: no words, no claim", _sp(_st(""), by_tokens, df) is None),
        ]

    extra = extra + dead_cases + brief_cases + num_cases + lang_cases + topic_cases + source_cases + page_cases
    for label, ok in extra:
        print("%s %s" % ("ok  " if ok else "FAIL", label))
        if not ok:
            failures.append(label)
    checks = checks + extra
    total = len(out) + len(checks)
    print("\n%d/%d passed" % (total - len(failures), total))
    if failures:
        print("failed: %s" % "; ".join(failures))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
