#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sub_links.py — كل مسار في go/sub/ لازم يوجّه لحاجة معلنة، وممنوع يوجّه لقناة تانية.

main، ٢٩/١٢ ٠١:٠٠: الجارد كان بيفشل النشر كله لأن ستة مسارات أقسام بقت توجّه للموقع بدل صفحة
اختيار القناة (market · namazij · petro · shop · dawak · ala-ras-kol-daqiqa). الستة كانوا صح،
والجارد كان قديم. القاعدة الجديدة تلات شروط، وهي الباج الأصلي بس:

  1. كل مسار يوجّه لحاجة معلنة: هاندل قناته، أو مسار قناة (youtube.com/channel/UC…)، أو صفحة
     على الموقع (/go/sub/ أو صفحة قسم). مسار بلا هدف = فشل.
  2. ممنوع مسار يوجّه لهاندل قناة تانية — ده الباج اللي الجارد اتعمل عشانه.
  3. مسار قسم يوجّه لصفحة على الموقع: الصفحة لازم تكون موجودة ومش فاضية، وإلا فشل.

  python3 .github/sub_links.py     # exit 1 لو فيه مسار غلط
"""
import os
import re
import sys

base = os.path.join("go", "sub")
# 26 Dec: the folder name is the short link published in video descriptions; three of them are not
# the channel handle (a handle cannot always be guessed from a slug). Reverting the pages to the real
# handles broke the "slug must equal handle" rule, so the pairs are declared here instead of guessed.
ALIASES = {
    "waraqatnahw": "waraqat_nahw",
    "efhamelkora": "efham",
    "behaviorlabar": "behaviorlab_ar",
    "tarikhhikaya-cm": "TarikhHikaya",
    "architectureengineer-cm": "ArchitectureEngineer",
    "alqeedah-cm": "AlAqeedahBilDalil",
    "the-world-explained": "TheWorldExplainedAr",
    "ulum-basita": "UlumBasitaScience",
}
# مسارات أقسام: مالهاش قناة، والزائر بتاعها عايز الموقع. توجّه لصفحة القسم أو لصفحة الاختيار.
SECTION_ROUTES = {"ala-ras-kol-daqiqa", "shop", "petro", "market", "dawak", "namazij"}

LOC_RE = re.compile(r"location\.(?:replace|assign)\(\s*['\"]([^'\"]+)['\"]")
YT_HANDLE_RE = re.compile(r"youtube\.com/@([A-Za-z0-9_]+)")
YT_CHANNEL_RE = re.compile(r"youtube\.com/channel/(UC[A-Za-z0-9_-]+)")


def site_page_exists(path):
    """صفحة على الموقع: موجودة في _site (وقت النشر) أو في الشجرة، ومش فاضية."""
    p = path.split("#")[0].split("?")[0]
    if p in ("", "/"):
        candidates = ["index.html"]
    elif p.endswith("/"):
        candidates = [p.strip("/") + "/index.html"]
    else:
        candidates = [p.strip("/"), p.strip("/") + "/index.html", p.strip("/") + ".html"]
    for root in ("_site", "."):
        for c in candidates:
            f = os.path.join(root, c)
            if os.path.isfile(f):
                try:
                    if os.path.getsize(f) > 200:
                        return True
                except OSError:
                    pass
    return False


def main():
    if not os.path.isdir(base):
        print("::warning::go/sub missing")
        return 0
    bad = 0
    for d in sorted(os.listdir(base)):
        p = os.path.join(base, d, "index.html")
        if not os.path.isfile(p):
            continue
        t = open(p, encoding="utf-8").read()
        handles = sorted(set(YT_HANDLE_RE.findall(t)))
        channels = sorted(set(YT_CHANNEL_RE.findall(t)))
        locs = sorted(set(LOC_RE.findall(t)))
        # شرط ١: مسار بلا هدف = فشل
        if not (handles or channels or locs):
            print("::error::go/sub/%s: مسار بلا هدف (لا هاندل، لا مسار قناة، لا صفحة على الموقع)" % d)
            bad = 1
            continue
        # شرط ٢: ممنوع يوجّه لقناة تانية
        if handles:
            want = ALIASES.get(d, d)
            wrong = [h for h in handles if h.lower() != want.lower()]
            if wrong:
                print("::error::go/sub/%s: بيحوّل على @%s — المفروض @%s"
                      % (d, ", @".join(wrong), want))
                bad = 1
                continue
        # شرط ٣: مسار قسم يوجّه لصفحة على الموقع لازم تكون موجودة
        if d in SECTION_ROUTES and locs:
            dead = [x for x in locs if x.startswith("/") and not site_page_exists(x)]
            if dead:
                print("::error::go/sub/%s: بيوجّه لصفحة مش موجودة %s" % (d, ", ".join(dead)))
                bad = 1
                continue
            print("ok go/sub/%s -> %s (مسار قسم)" % (d, ", ".join(locs)))
            continue
        if handles:
            print("ok go/sub/%s -> @%s" % (d, handles[0]))
        elif channels:
            print("ok go/sub/%s -> channel %s" % (d, channels[0][:12] + "…"))
        else:
            print("ok go/sub/%s -> %s" % (d, ", ".join(locs)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
