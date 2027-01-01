# Ad-block gate

The subscribe blocks on our sites (the YouTube subscribe sections) are injected into the built HTML by the ads line, not by the site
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

**No ad network on the GitHub sites.** main, 27 Dec 2026: Adsterra is forbidden on every property
under `msalah3003-blip.github.io` — the units were stripped from the whole tree that day, source
and output, because one Safe Browsing warning on the shared domain takes every property down
together. The trigger was Adsterra's own overlay, «System Warning Detected», asking for an app
install: measured on 3 of 5 mobile loads at 390px on the news property, and Adsterra runs on 34
properties on the network.

Monetag is forbidden too: commit `8c8c7fbd9` (27 Dec 00:04) removed every Monetag tag from 1485
pages after one of its zones served a gambling ad, and gambling is illegal in Egypt. Ads come
back zone by zone, only after someone checks what the zone serves.

So a page here carries no ad unit, and `python3 tools/ad_gate.py forbidden .` is the check that
keeps it that way: it fails on the network fingerprints (`atOptions=`, `bauval.org`,
`highperformanceformat.com`, `nap5k.com`, `tag.min.js`, `dataset.zone=`, `onbeforeunload`) in the
source tree and in the built output. It skips `tools/`, `.github/`, `results/` and `patches/`:
a checker and a saved measurement are not pages that ship a unit.

`tools/check_ads.py` carries the same two rules for pages (no AdSense, no network) and no longer
requires a site folder to carry an ad — a folder with no ad is the correct state now.

The AdSense rule that still holds is Google's: a page carrying AdSense code must not carry a
pop-under on the same page. `ad_gate.py adsense` lists any page that breaks it.

## A filled .ad-slot is not an empty one

The `.ad-slot` containers in the served pages carry **live Adsterra units** (728x90 and one
300x250 on the front door). Their HTML comments still say they are empty until a zone id
arrives. That text is stale, and on 22 Dec 2026 it cost a day of revenue: `assets/adsense.js`
treated every `.ad-slot` as empty, put an AdSense unit inside the Adsterra one, and collapsed
the host when AdSense reported unfilled, which it always does while the account is unapproved.
Four live units were hidden by our own script until the guard below was added.

`assets/adsense.js` now fills only slots that hold nothing of their own. A slot that already
contains an iframe, or a script from `bauval.org`, `adsterra`, `highperformanceformat`,
`profitablecpmgate` or `monetag`, is marked `data-ow-third-party="1"` and left entirely alone:
no unit, no watch, no collapse. AdSense stays the fallback for empty slots and returns the day
the account is approved.

So, for anyone editing a page:

- Never treat a `.ad-slot` as empty without looking inside it.
- Never delete a slot because its comment says it is empty. Check the unit first.
- The 1,199 pages carrying that stale comment were left alone on purpose: a thousand edits to
  change a comment is a thousand chances to break a page. The correction lives here, and the
  comment gets fixed in any file that is touched for another reason.

## adsense.js does more than its name says

`assets/adsense.js` is not only AdSense. Until 22 Dec 2026 it also loaded the Adcash library,
called `runPop` on zone 12579022 on every page load, and wrote `runBanner` 12579038 and
`runInPagePush` 12579030 into the first two slots at runtime. That is why those zones appear in
no page's HTML: searching the templates for them finds nothing, and they are still running.

That block is gone. Adcash rejected this site on 21 Dec 2026, so nothing in it could earn, every
call was wrapped in a try/catch that swallowed the failure, and the pop-under was the most
intrusive thing on the page for no return. Do not re-add it without a live, approved zone.

What the file still does, and must keep doing: fills empty `.ad-slot` containers with AdSense as
a fallback, leaves third-party slots (Adsterra) alone, and relocates Monetag's in-page cards.
Adsterra and Monetag serve and are the only things that do.

Lesson for the next file: read the whole file before trusting its name, and search for what a
script injects at runtime, not only for what a template contains.

## Price gate

A price number on a page is a promise to a buyer, so a page may not ship one — nor a schema
`priceCurrency` — without an approval stamp naming the message that approved it:

    <meta name="price-approval" content="agentmsg-…">

    python3 tools/price_gate.py check      # exit 1 on an unapproved page carrying a price
    python3 tools/price_gate.py snapshot   # record today's pages as grandfathered
    python3 tools/price_gate.py list       # every page with a price
    python3 tools/price_gate.py selftest   # 6/6

`data/price-baseline.json` holds the 304 pages that already shipped with a price when the gate
was introduced on 30 Dec 2026; they pass until someone re-records the baseline. Any page not in
that file needs a stamp. Wiring this into CI touches `.github/workflows/`, which is a SENSITIVE
path and needs an `Order:` id.
