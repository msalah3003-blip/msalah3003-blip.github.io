# Ad-block gate

The ad and subscribe blocks on our sites (Monetag pop-unders, the ad-slot units, the YouTube
subscribe sections) are injected into the built HTML by the ads line, not by the site
generators. A rebuild that regenerates a page from its template therefore wipes them, and the
page ships without ads and without anyone noticing.

`tools/ad_gate.py` is the check that stops that:

    python3 tools/ad_gate.py check <site-dir> data/ad-baseline/<site>.json

It compares every page against the count recorded in the baseline and exits 1 when any page
comes out with fewer blocks than recorded. Run it after any build, before publishing. If a
drop is intended, update the baseline in the same commit so the change is visible.

    python3 tools/ad_gate_all.sh          # every site that has a baseline
    python3 tools/ad_gate.py snapshot <site-dir> data/ad-baseline/<site>.json   # re-record
    python3 tools/ad_gate.py adsense <site-dir>     # AdSense + pop-under on the same page
    python3 tools/ad_gate.py blocks <site-dir>      # per-page counts

`shop/` additionally has the same check inside its own generator (`shop/_src/build.py`), which
carries the blocks from the page on disk and fails the build itself.

## Ads policy in force

Mohamed, 17 Dec 2026 23:46: «ايوه املاهم مونيتاج حتي بانرز كتير وبوبواندر كتيير». Pop-under and
in-page push are allowed on our sites. The rule that still holds is Google's: a page carrying
AdSense code must not carry a pop-under on the same page. `ad_gate.py adsense` lists any page
that breaks it.
