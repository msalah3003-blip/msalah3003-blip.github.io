#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sub_links.py — كل صفحة go/sub/<handle>/ لازم يكون فيها لينك youtube.com/@<handle>
بنفس الـhandle (مقارنة غير حساسة لحالة الحرف)، والـhandle لازم يطابق اسم الفولدر.

  python3 .github/sub_links.py     # exit 1 لو فيه صفحة غلط
"""
import os, re, sys

base = os.path.join("go", "sub")
# 26 Dec: the folder name is the short link published in video descriptions; three of them are not
# the channel handle (a handle cannot always be guessed from a slug). Reverting the pages to the real
# handles broke the "slug must equal handle" rule, so the pairs are declared here instead of guessed.
ALIASES = {
    "waraqatnahw": "waraqat_nahw",
    "efhamelkora": "efham",
    "behaviorlabar": "behaviorlab_ar",
    # 26 Dec 14:34: A-02's pinned-comment experiment needs its own counter per channel, so the
    # experiment pages carry a -cm suffix and the same channel handle behind it.
    "tarikhhikaya-cm": "TarikhHikaya",
    "architectureengineer-cm": "ArchitectureEngineer",
    "alqeedah-cm": "AlAqeedahBilDalil",
    # 28 Dec (main 14:36): two channels had no page under the slug their videos already use.
    # the-world-explained and ulum-basita are the short links in 78 video descriptions;
    # the handles are TheWorldExplainedAr and UlumBasitaScience.
    "the-world-explained": "TheWorldExplainedAr",
    "ulum-basita": "UlumBasitaScience",
}
bad = 0
# المسارات اللي مالهاش قناة: لازم توجّه لصفحة اختيار القناة.
# 2026-12-29 01:01 (main): a section route sends the reader to the section's own page, not to the
# channel chooser. The six are sites on this host, so the route points at its own site; the guard
# asks for its own site or the chooser, never another channel, and the page it sends to has to be
# in the built tree.
SECTION_ROUTES = {
    "ala-ras-kol-daqiqa": "/ala-ras-kol-daqiqa/",
    "shop": "/shop/",
    "petro": "/petro/",
    "market": "/market/",
    "dawak": "/dawak/",
    "namazij": "/namazij/",
}
CHOOSER = "/go/sub/"
BUILT = "_site"
if not os.path.isdir(base):
    print("::warning::go/sub missing")
    sys.exit(0)
for d in sorted(os.listdir(base)):
    p = os.path.join(base, d, "index.html")
    if not os.path.isfile(p):
        continue
    t = open(p, encoding="utf-8").read()
    # 2026-12-27 (A-14, coordination#1269): a section route is not a channel page. Six sections
    # carry subscribe links but have no channel of their own, so their /go/sub/<section>/ page
    # sends the reader to the chooser at /go/sub/. It has no youtube handle by design, and this
    # guard was failing the whole deploy over it (run 52102044897).
    m_rep = re.search(r"location\.replace\('([^']+)'\)", t)
    target = m_rep.group(1) if m_rep else ""
    if d in SECTION_ROUTES:
        want_site = SECTION_ROUTES[d]
        if target == CHOOSER:
            print("ok go/sub/%s -> chooser (مسار قسم)" % d)
            continue
        if target != want_site:
            print("::error::go/sub/%s: بيوجّه على %s — المفروض %s أو %s"
                  % (d, target or "لا حاجة", want_site, CHOOSER))
            bad = 1
            continue
        page = os.path.join(BUILT, want_site.strip("/"), "index.html")
        if not os.path.isfile(page):
            print("::error::go/sub/%s: بيوجّه على %s والصفحة دي مش في الشجرة المبنية (%s)"
                  % (d, want_site, page))
            bad = 1
            continue
        print("ok go/sub/%s -> %s (صفحة موجودة في الشجرة)" % (d, want_site))
        continue
    links = set(m.group(1) for m in re.finditer(r"youtube\.com/@([A-Za-z0-9_]+)", t))
    if not links:
        # 2026-12-27 (A-14, coordination#1269): a section route has no channel and sends the
        # reader to the chooser at /go/sub/. That redirect is the whole page - if it goes away the
        # page is a dead end again, and the failure is silent. So it is checked, not assumed.
        CHOOSER = "location.replace('/go/sub/')"
        if CHOOSER in t:
            print("ok go/sub/%s -> chooser (مسار قسم)" % d)
            continue
        if d in SECTION_ROUTES:
            print("::error::go/sub/%s: مسار قسم ومش بيوجّه لصفحة الاختيار (%s)" % (d, CHOOSER))
            bad = 1
            continue
        if "-" in d:
            print("skip go/sub/%s (صفحة خاصية مش قناة، مفيهاش لينك يوتيوب)" % d)
        else:
            print("::error::go/sub/%s: مفيش لينك youtube.com/@<handle>" % d)
            bad = 1
        continue
    want = ALIASES.get(d, d)
    wrong = [l for l in links if l.lower() != want.lower()]
    if wrong:
        print("::error::go/sub/%s: بيحوّل على @%s — المفروض @%s" % (d, ", @".join(sorted(wrong)), want))
        bad = 1
    else:
        print("ok go/sub/%s -> @%s" % (d, sorted(links)[0]))
sys.exit(1 if bad else 0)
