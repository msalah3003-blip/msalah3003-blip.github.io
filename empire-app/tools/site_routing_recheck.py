#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Re-check the site's routing choice now that `why_not` exists.

Why this file exists at all. `trends-publish.py` picks the site's rows (SITE_TOP_N) before `why_not`
is computed, so it orders by standing+source only and then the page builder drops the rows that turn
out to be single-source or duplicate-check. Measured on the 09:10:16Z feed of 2027-01-01: the log said
`taking 5` and the site reported `1 eligible rows` - four rows were chosen and could not be built.

The fix was written into trends-publish.py twice on 2027-01-01 and deleted twice by commits from a
working copy that predated it (dadce173 survived 13 seconds, 052201f6 survived 4 minutes 48 seconds).
This script is the version that does not live in that file, so it cannot be deleted by accident: it
reads the published feed and writes one additive file nobody else writes.

It is a map, not a source of truth. It does not publish anything and it does not edit the feed. Once
trends-publish.py does this itself, this file is redundant - it is kept until then so the number stops
being wrong in the meantime, and its `note` field says so for whoever reads it next.

Usage: python3 empire-app/tools/site_routing_recheck.py [--root .] [--in data/trends/latest-full.json]
                                                        [--out data/trends/site-routing.json]
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

ROUTE_SITE = "ala-ras-kol-daqiqa"
PROPERTY_SITES = {"akhbar", "ala-ras-kol-daqiqa", "architecture-engineer", "ashum", "thikaa"}
BLOG_PROPERTIES = {"arabeytak", "alamaq-albihar", "hekayat-alnojoom", "little-hearts-world-tv",
                   "matbakh-elbait", "simple-science-explained", "mostaqbal-alalam",
                   "arabic-animal-world-ar", "sharh-bebasata"}
NO_SITE = ("tarikh-hadarat", "atlas-water", "mostaqbal-alalam")
SITE_TOP_N = int(os.environ.get("FEED_SITE_TOP_N") or 5)


def _route(it):
    return str(it.get("route_to") or "").strip()


def _standing_ok(it):
    """What trends-publish.py orders by before why_not exists: standing + source, not buildability."""
    return (not _route(it).startswith("excluded")
            and not it.get("exclusion")
            and not it.get("needs_new_site")
            and (it.get("standing") or {}).get("ok") is True
            and it.get("source_verdict") == "loaded")


def _slug(it):
    return str(it.get("page_slug") or it.get("slug") or (it.get("title_ar") or it.get("title") or ""))[:80]


def _row(it, why):
    return {"slug": _slug(it), "why_not": it.get("why_not"), "score": it.get("score"),
            "outlet_count": it.get("outlet_count"), "route_to": _route(it), "why": why}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--in", dest="inp", default="data/trends/latest-full.json")
    ap.add_argument("--out", default="data/trends/site-routing.json")
    a = ap.parse_args()

    path = os.path.join(a.root, a.inp)
    try:
        with open(path, encoding="utf-8") as fh:
            feed = json.load(fh)
    except Exception as e:  # noqa: BLE001
        print("site_routing_recheck: مش قادر أقرا %s (%s)" % (a.inp, e))
        return 2
    items = [it for it in (feed.get("items") or []) if isinstance(it, dict)]

    # what the publisher actually gave the site this cycle
    taken = [it for it in items
             if str(it.get("route_source") or "").startswith("site:") and _route(it) == ROUTE_SITE]
    taken_buildable = [it for it in taken if it.get("why_not") == "ready"]
    released = [it for it in taken if it.get("why_not") != "ready"]

    # rows that could take a freed seat: ready, has a home, and that home can actually publish
    pool = [it for it in items
            if it.get("why_not") == "ready" and not it.get("exclusion")
            and _route(it) not in ("", ROUTE_SITE)
            and not _route(it).startswith("excluded")
            and _route(it) not in NO_SITE]
    pool.sort(key=lambda it: -float(it.get("score") or 0))
    seats = max(0, SITE_TOP_N - len(taken_buildable))
    refill = pool[:seats]

    # the same number computed from scratch, so the file answers even when route_source is absent
    cands = [it for it in items
             if _route(it).lower() not in ("", "needs a new property")
             and _route(it) != ROUTE_SITE
             and not _route(it).startswith("excluded")
             and not it.get("exclusion")]
    cands.sort(key=lambda it: (0 if _standing_ok(it) else 1, -float(it.get("score") or 0)))
    blind_take = cands[:SITE_TOP_N]
    blind_buildable = [it for it in blind_take if it.get("why_not") == "ready"]

    out = {
        "note": ("Computed by empire-app/tools/site_routing_recheck.py from data/trends/latest-full.json. "
                 "Additive and read-only for everyone else: no other file is written. It re-answers the "
                 "site's SITE_TOP_N choice AFTER why_not exists, which trends-publish.py cannot do because "
                 "it chooses before why_not is computed. It is REDUNDANT once trends-publish.py does this "
                 "itself - at that point this file can be deleted. It is not the source of truth for "
                 "publishing, only a corrected view."),
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "feed_generated_at": feed.get("generated_at"),
        "items": len(items),
        "site_top_n": SITE_TOP_N,
        "taken": len(taken),
        "taken_buildable": len(taken_buildable),
        "released": len(released),
        "refilled": len(refill),
        "site_holds": len(taken_buildable) + len(refill),
        "blind_take_buildable": len(blind_buildable),
        "blind_take_wasted": len(blind_take) - len(blind_buildable),
        "released_rows": [_row(it, "why_not=%s" % it.get("why_not")) for it in released],
        "refill_rows": [_row(it, "ready") for it in refill],
        "taken_rows": [_row(it, "buildable" if it.get("why_not") == "ready"
                            else "why_not=%s" % it.get("why_not")) for it in taken],
    }
    outp = os.path.join(a.root, a.out)
    os.makedirs(os.path.dirname(outp) or ".", exist_ok=True)
    with open(outp, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
        fh.write("\n")

    print("site_routing_recheck: site took %d, buildable %d, released %d, refilled %d -> site holds %d"
          % (out["taken"], out["taken_buildable"], out["released"], out["refilled"], out["site_holds"]))
    print("site_routing_recheck: blind take would waste %d of %d seats"
          % (out["blind_take_wasted"], SITE_TOP_N))
    for r in out["released_rows"]:
        print("  released [%s] %s" % (r["why_not"], r["slug"]))
    for r in out["refill_rows"]:
        print("  refill   score=%s %s" % (r["score"], r["slug"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
