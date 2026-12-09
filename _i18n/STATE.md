
## Canonical pass (13:00-13:16, run ended at 35min limit)
- 33 done / 25 pending / 2 skip. Lease L-yebevhxx2vtpn4ikkwdbi46vqlukcdqb reported and released 13:17.
- Skips: adawatik/404.html, mozakra/404.html (canonical on a 404 page is pointless).
- Re-check first in verification: simple-science/why-two-tides-a-day.html (marked done 13:02 but served no canonical).
- Next run: reacquire config-a, continue grep '^pending' /tmp/ow/canon-manifest.tsv in 4-page batches, then regenerate /tmp/ow/urls.txt from the plan and run python3 /tmp/ow/scan.py.
- Manifest: /tmp/ow/canon-manifest.tsv (pipe-delimited status|url|repo|path). Patched files: /tmp/ow/canon/<repo>/<path> in the workspace box.

## Handover note: the two 404 pages (parent agreed 13:17)
- adawatik/404.html and mozakra/404.html are skipped on purpose and must NOT be given a canonical later.
- Reason: a canonical on an error page points search engines at a page that should never be indexed. Parent's ruling: "no canonical on an error page".
- They are the only two entries with status `skip` in /tmp/ow/canon-manifest.tsv; anything else not done is genuinely outstanding.

## Canonical pass COMPLETE (13:28)
- 58 pages given a self-canonical, 2 skipped on purpose (adawatik/404.html, mozakra/404.html).
- Full sitewide HTTP sweep, 184 URLs (empire-app dropped): all 200; 182 serve a self-canonical; the only two without are the 404 pages. star-stories/ needed ~2 min of Pages lag before its tag appeared.
- Sweep files in the workspace box: /tmp/ow/sweepall.txt (all 184), /tmp/ow/sweep58.txt.
- NOTE: /tmp/ow/urls.txt has CRLF line endings - run `tr -d '\r'` before curl loops or every URL returns 000.
- Open item: three screenshots (English awraq guide, Arabic S-1 page, hub language bar). Attempted 13:29-13:31: config-a browser session wedged (navigate/current-url timeouts on a fresh lease). Leases released; nothing held.

## preipo/how-to-buy-anthropic - Arabic BUILT, not published (13:33)
- Translation: /tmp/ow/preipo2/site/i18n/preipo/how-to-buy-anthropic/index.html.ar.json (53 strings, 0 untranslated; only brands, the dot and RSS stay English).
- Built page: /tmp/ow/preipo2/site/ar/preipo/how-to-buy-anthropic/index.html - lang=ar dir=rtl, translated title/description, self-canonical /ar/preipo/how-to-buy-anthropic/index.html, hreflang ar/en/x-default, language bar, no English body text, absolute assets. Same shape as the live ar S-1 page.
- Source sha c0125993e8230ec68ed1aa8cf800ddd99627edc1d41a2805ed430d5569195315 (source already had a canonical, so built WITHOUT --patch-source).
- Build: python3 /tmp/ow/pkg/i18n-build.py --site-root /tmp/ow/preipo2/site --page .../site/preipo/how-to-buy-anthropic/index.html --out .../site --registry /tmp/ow/pkg/registry.json --base-url https://msalah3003-blip.github.io --langs ar --script-src https://msalah3003-blip.github.io/i18n.js --default-lang en
- Publish pending: estate browser pool full (5/5) at 13:34. Publish by creating ar/preipo/how-to-buy-anthropic/index.html in msalah3003-blip/msalah3003-blip.github.io via the web editor, then curl the ar URL for 200 + canonical.
- Tier-A languages de, fr, zh-Hans, ko not started for this page; ar/en is the pattern every other page has followed.

## Lease hygiene (both learned the hard way 13:29-13:34)
- An acquire that times out at the client may still have created the lease. Check before retrying or you hold two for one job.
- A release with a TRUNCATED lease id answers "released" without freeing anything. Always use the full id.

## Settled rollout order (parent, 13:35) - do not re-argue
- Every page goes ar/en FIRST, all 184, before any third language. Parent: "184 pages covered in two languages beats six pages covered in five."
- The other four tier-A languages (de, fr, zh-Hans, ko) are a SECOND pass, over the pages that matter most, once ar/en coverage is complete.
- So a tier-A page is not behind if it has only ar/en today.

## PUBLISH QUEUE (both pages built and verified locally, 13:37) - 4 files to write in msalah3003-blip/msalah3003-blip.github.io
1. preipo/how-to-buy-anthropic/index.html  <- /tmp/ow/preipo2/site/source/preipo/how-to-buy-anthropic/index.html   (existing page, gains the language bar + hreflang; body unchanged)
2. ar/preipo/how-to-buy-anthropic/index.html <- /tmp/ow/preipo2/site/ar/preipo/how-to-buy-anthropic/index.html     (new Arabic page)
3. akhbar/index.html                        <- /tmp/ow/akhbar/site/source/akhbar/index.html                         (existing page, gains the bar + hreflang)
4. en/akhbar/index.html                     <- /tmp/ow/akhbar/site/en/akhbar/index.html                             (new English page, 89 strings, 0 untranslated)
Then curl each: /ar/preipo/how-to-buy-anthropic/, /en/akhbar/ for 200 + self-canonical, and /akhbar/, /preipo/how-to-buy-anthropic/ for the hreflang trio.

## i18n-build.py --patch-source: how it actually behaves (learned 13:36)
- It does NOT edit the source in place. It writes a patched copy to <out>/source/<rel>, and THAT copy is what you publish as the original. Your pristine source stays clean, so the recorded source_sha256 keeps matching and the build never falsely reports STALE-SOURCE.
- Run it in the same invocation that builds the translation, from the pristine source. Do NOT patch first and rebuild: the rebuilt translation then carries two language bars.
- Pass --site-root . with a relative --page (cd into the site root first). Absolute paths made the patch write a filesystem path into the hreflang hrefs.
- The bar's class is ow-lang (not lang-bar). Count `class="ow-lang"` to check for duplicates; the right number is 1 per page.

## PUBLISH QUEUE (updated 13:38) - SIX files, all built and verified locally
In msalah3003-blip/msalah3003-blip.github.io:
1. preipo/how-to-buy-anthropic/index.html    <- /tmp/ow/preipo2/site/source/preipo/how-to-buy-anthropic/index.html   (replaces existing; adds bar + hreflang)
2. ar/preipo/how-to-buy-anthropic/index.html <- /tmp/ow/preipo2/site/ar/preipo/how-to-buy-anthropic/index.html     (NEW, Arabic, 53 strings)
3. akhbar/index.html                         <- /tmp/ow/akhbar/site/source/akhbar/index.html                         (replaces existing; adds bar + hreflang)
4. en/akhbar/index.html                      <- /tmp/ow/akhbar/site/en/akhbar/index.html                             (NEW, English, 89 strings)
5. preipo/openai-852bn-tender/index.html     <- /tmp/ow/preipo3/site/source/preipo/openai-852bn-tender/index.html   (replaces existing; adds bar + hreflang)
6. ar/preipo/openai-852bn-tender/index.html  <- /tmp/ow/preipo3/site/ar/preipo/openai-852bn-tender/index.html      (NEW, Arabic, 50 strings)
Verify after: /ar/preipo/how-to-buy-anthropic/, /en/akhbar/, /ar/preipo/openai-852bn-tender/ for 200 + self-canonical; the three originals for the hreflang trio.

## akhbar English wording (parent ruling 13:37)
- The English edition must NOT say "not a translation". Parent: on an English page that sentence is untrue of the page itself.
- Line now reads: "We read the original article in full, then write five lines in our own words. The summaries are written in Arabic first, and this page is their English edition." The meta description says the same. Zero occurrences of "not a translation" left on /en/akhbar/.
- The Arabic original keeps its own wording; only the English edition changed.
7. preipo/spacex-first-day-lesson/index.html  <- /tmp/ow/preipo4/site/source/preipo/spacex-first-day-lesson/index.html (replaces existing; adds bar + hreflang)
8. ar/preipo/spacex-first-day-lesson/index.html <- /tmp/ow/preipo4/site/ar/preipo/spacex-first-day-lesson/index.html (NEW, Arabic, 50 strings)
Verified locally: dir=rtl, self-canonical, 3 hreflang, 1 bar, no English left, 0 untranslated.

## Pages done so far (translation)
- hub / (en), awraq (en), preipo/anthropic-s1-filed (ar) - LIVE in both languages.
- preipo/how-to-buy-anthropic (ar), akhbar (en), preipo/openai-852bn-tender (ar), preipo/spacex-first-day-lesson (ar) - built, in the publish queue.
- Next in plan order: preipo/tender-price-vs-round-price, preipo/dxyz-explained, preipo/pre-ipo-scams, then the other sections.
9. preipo/tender-price-vs-round-price/index.html  <- /tmp/ow/preipo5/site/source/preipo/tender-price-vs-round-price/index.html (replaces existing; adds bar + hreflang)
10. ar/preipo/tender-price-vs-round-price/index.html <- /tmp/ow/preipo5/site/ar/preipo/tender-price-vs-round-price/index.html (NEW, Arabic, 49 strings)

## Standing decisions from parent (13:39)
- Shared furniture (nav, section labels, footer, "More from the desk", disclaimer) must read IDENTICALLY across every page of a desk. One publication, not one translation per page. Reuse the same wording.
- Do NOT start a new page's translation while the publish queue is unpublishable. Parent: rather than translate a fifth page that cannot go up, tell them and they will free a specific lease.

## NEW-FILE FLOW (cracked 13:48) - use this for every translated page
1. Navigate to https://github.com/msalah3003-blip/msalah3003-blip.github.io/new/main/<DIRECTORY>/  (trailing slash, NO filename).
2. Fill the "Name your file..." textbox with the BASENAME only ("index.html"). Do not type the full path: the page already carries the directory, so a full path doubles it.
3. Fill the code editor (the textbox whose text starts with "Editing") TWICE with the file content.
4. Click the button whose text starts with "Commit changes" (by ref), then fill the message in the dialog and click the LAST button whose text is exactly "Commit changes" (by coordinate).
5. After committing, the URL lands on /tree/main/<dir>, NOT /blob/main/<file>. That is normal - do not read it as a failure. Verify with a curl of the repo blob URL instead.
Doing step 2 wrong creates junk at doubled paths. I made four such files at 13:40-13:43 and deleted all four by 13:46 (verified 404). Delete flow: navigate to /delete/main/<path>, click "Commit changes...", fill the message, click the green "Commit changes".

## Publish progress 13:49
- IN REPO (repo blob 200): en/akhbar/index.html, ar/preipo/how-to-buy-anthropic/index.html. Live Pages URLs still 404 at 13:49 - Pages lag, re-check.
- STILL TO PUBLISH: ar/preipo/openai-852bn-tender/index.html, ar/preipo/spacex-first-day-lesson/index.html, ar/preipo/tender-price-vs-round-price/index.html (new-file flow), and the five originals (edit flow, unchanged): preipo/how-to-buy-anthropic, akhbar, preipo/openai-852bn-tender, preipo/spacex-first-day-lesson, preipo/tender-price-vs-round-price, each from its /source/ copy.
- Screenshots still owed.

## PUBLISHED AND VERIFIED 13:56 - five pages live in both languages
All ten writes are committed and live. Verified with cache-busted fetches:
- /ar/preipo/how-to-buy-anthropic/ , /en/akhbar/ , /ar/preipo/openai-852bn-tender/ , /ar/preipo/spacex-first-day-lesson/ , /ar/preipo/tender-price-vs-round-price/ : all 200, each with its own self-canonical, 3 hreflang links and one language bar.
- Originals /preipo/how-to-buy-anthropic/ , /akhbar/ , /preipo/openai-852bn-tender/ , /preipo/spacex-first-day-lesson/ , /preipo/tender-price-vs-round-price/ : all 200, self-canonical intact, and now carrying the language bar and the three hreflang links.

## Pages deploy: how it actually works (13:52) - IMPORTANT
- No deploy workflow of ours. GitHub's built-in "pages build and deployment" run fires on every commit to main.
- EACH NEW COMMIT CANCELS THE BUILD IN FLIGHT. A burst of commits is fine (the last build contains everything) but nothing is live until that last build finishes.
- Check status with: curl https://api.github.com/repos/msalah3003-blip/msalah3003-blip.github.io/actions/runs?per_page=3 - a run shows completed/success when the deploy landed.
- Then verify with a cache-busted fetch. A 404 straight after a commit usually means the build was cancelled or had not finished, NOT that the write failed.

## Screenshots: BLOCKED by an unstable browser session (13:57)
- The cloud browser kept replacing its session (CDP reconnect), invalidating tabs; captures came back blank (7.8 KB) or of the user's own YouTube tab.
- The profile is full of the user's real tabs (Blogger, AdSense, YouTube, studio). Retrying risks clicking in their live sessions, so I stopped.
- Three shots still owed: /en/awraq/ , /ar/preipo/anthropic-s1-filed/ , hub language bar at / .

## LANGUAGE-LAYER COUNT (measured 14:00, sweep of all 184 source URLs for hreflang)
- 11 of 184 URLs carry a language layer = 10 pages (portfolio counts as two rows, one pair). 173 without.
- Covered: / , /akhbar/ , /awraq/ , /laab/senet.html , /portfolio/ (+/portfolio/en/, pre-existing), /preipo/anthropic-s1-filed/ , /preipo/how-to-buy-anthropic/ , /preipo/openai-852bn-tender/ , /preipo/spacex-first-day-lesson/ , /preipo/tender-price-vs-round-price/.
- Sweep data: /tmp/ow/hl-sweep.txt (YES|url|langs or NO|url). urls.txt holds 184 SOURCE urls only, no /ar/ or /en/ entries - it is the right denominator.
- Next best by plan order: preipo/dxyz-explained (741w), preipo/index.html (738w, desk front), videos.html (712w), radon-home.html (684w), preipo/cap-table (666w), snow-forms.html (648w), preipo/pre-ipo-scams (638w), earthquake-magnitude.html (622w).
- Argument for finishing preipo first: it is the desk the user actually works in, 4 of its pages are done, and the rest would make one whole desk bilingual rather than five pages scattered across five sections.

## NEXT RUN: the pre-ipo desk (parent's order, 14:01)
Order: the remaining preipo pages first, preipo/index.html LAST so the desk front page switches over when everything behind it is already bilingual. Then videos.html, then radon-home.html. Then STOP and report the number - do not carry on down the list on my own judgement.
- Remaining preipo pages: preipo/index.html (front, do last), preipo/cap-table, preipo/lockup, preipo/pre-ipo-scams, plus any other preipo rows in pkg/i18n-plan.csv without a layer.
- dxyz-explained: BUILT AND PUBLISHED 14:01 (ar page + patched original), needs the usual HTTP check once Pages finishes.
- Report must include: (1) the count out of 184 measured by fetching and reading the served page for hreflang, (2) any page where the translation says LESS than the original - a shortened second version is worse than none, and the parent wants to know.

## Translation fidelity rule (parent, 14:01)
A second-language page that is shorter or vaguer than the original is worse than no second page. Translate the whole thing; if a sentence cannot carry over, keep its meaning even at the cost of length, and flag it in the report.

# ===== HANDOVER (written 16:02, 8 Dec 2026) - read this first =====

## COUNT: 55 of the 184 URLs carry a language layer (53 pages), measured by fetching the SERVED page at 20:23
Denominator: /tmp/ow/urls-clean.txt (184 source URLs). Mirrors are extra URLs, not rows.
Verify any single one with: bash /tmp/ow/check_one.sh <url>   (prints canonical / hreflang / x-default / title / body char counts)
Full sweep of all 184: re-run the fetch loop that wrote /tmp/ow/hl-sweep.txt.

### Done, live, verified
- Hub: / , /en/ ; /akhbar/ + /en/akhbar/ ; /videos.html + /en/videos.html ; /awraq/ + /en/awraq/ ; /portfolio/ + /portfolio/en/
- /laab/senet.html + /laab/en/senet.html
- pre-ipo desk (all 20 URLs rebuilt this session so x-default points at Arabic): preipo/index.html, preipo/cap-table, preipo/lockup, preipo/pre-ipo-scams, preipo/dxyz-explained, preipo/anthropic-s1-filed, preipo/how-to-buy-anthropic, preipo/openai-852bn-tender, preipo/spacex-first-day-lesson, preipo/tender-price-vs-round-price - each with its /ar/ mirror
- /simple-science/radon-home.html + /simple-science/en/radon-home.html
- TIER 1 FRONT DOORS COMPLETE (17 of 17): simple-science, adawatik, mozakra, thikaa, sharh-bebasata, ashum (16:07), laab (16:12), oneworld-explained (16:14), simple-explainers (16:22), architecture-engineer (16:22), english-bel-arabiyy (16:24), history-civilizations (16:25), mystery-puzzles (16:28), arabic-animal-world (20:03), future-world (20:06), little-hearts-world (20:08), star-stories (20:11)

## ASHUM DONE (16:07) - was the in-flight page, kept here for the route lesson
- Published and verified live: https://msalah3003-blip.github.io/ashum/en/index.html (12,137 B served, self-canonical, hreflang ar+en, x-default to the Arabic) and https://msalah3003-blip.github.io/ashum/index.html (13,722 B served).

### ROUTE LESSON (cost an hour at 16:00-16:07) - read before publishing anything
- THE ADDRESS IS NOT UNIFORM - CHECK IT PER PROPERTY with: curl -s -o /dev/null -w '%{http_code}' https://github.com/msalah3003-blip/<name>
  - ashum: a FOLDER inside the pages repo -> github.com/msalah3003-blip/msalah3003-blip.github.io/edit/main/ashum/index.html
  - laab, oneworld-explained, simple-explainers: their OWN repos -> github.com/msalah3003-blip/<name>/edit/main/index.html
- Publishing to the wrong address gives a GitHub 404 that renders as a near-empty page - that is what "the editor never loaded" looked like at 16:00. Check the URL before blaming the editor.
- The old assumption that every property is a folder in the pages repo:
  - edit:      https://github.com/msalah3003-blip/msalah3003-blip.github.io/edit/main/<path>
  - new file:  https://github.com/msalah3003-blip/msalah3003-blip.github.io/new/main/<dir>   (type the filename in the "File name" box)
- The old "empty shell page" was a 404, not a slow editor. Check the URL first: a 404 says "Page not found" in the accessibility tree.
- The code editor mounts after a few seconds ("Loading editor"). Fill the textbox whose label starts "Editing <file> file contents" with --value-file.
- The "Commit changes..." BUTTON IS OFFSHED at x=1741 and a plain click silently misses. Click it with execute-js (find the button whose text starts "Commit changes", .click()), then a dialog[open] appears and its own "Commit changes" button needs the same execute-js click. Then check current-url to confirm the commit landed.
- The editor is a div, so form-input works on it, but a truncated ref extraction picks the wrong element: match the line containing "Editing <file> file contents Use" and regex the [ref=nNN] off that line.
- After the en/ commit the edit page sometimes 404s on the first try and works on a retry; and the editor can take 6-7s to mount ("Loading editor"), so read the page again rather than filling too early.
- Deploy lag varies: laab went live in ~40s, simple-explainers was still serving the old page 2 minutes after both commits landed (raw.githubusercontent showed the new files immediately, so the commit was fine). Poll the served bytes, do not re-commit.

## TIER 1 IS FINISHED - all 17 front doors carry ar+en, self-canonical, reciprocal hreflang, x-default to the Arabic.
## TIER 3 COMPLETE (10 of 10): ashum/broker-check (20:13), ashum/diversification (20:17), ashum/first-account (20:19), ashum/five-questions (20:23), ashum/guaranteed-profit (9 Dec 02:00), ashum/index-fund-or-stock (02:18), ashum/read-report (02:21), ashum/real-cost (02:47), sharh-bebasata/heat-index.html (02:51), sharh-bebasata/uv-index.html (02:53)
## TIER 2 IN PROGRESS (24 of 46 done). simple-science COMPLETE 16 of 16; mozakra 8 of 12 (all 05:33, cell 05:50, circuits 05:52, circulation 05:54, curriculum 05:56, density 05:58, digestion 06:00, equations 06:03). simple-science list: climate-evidence (9 Dec 03:19), earthquake-magnitude (03:19), fridge-safety (03:23), handwashing-20-seconds (03:23), how-many-oceans (03:25), how-planes-fly (03:25), lightning-thunder (03:48), longer-summer-days (03:48), recycling-line (03:51), sky-blue (03:51), radon-home (04:47), snow-forms (05:24), water-ice (05:26), why-ocean-salty (05:28), why-two-tides-a-day (05:30). Next property: mozakra (12).
- simple-science: nothing left. mozakra (4 left): light, primes, python, ratio.
- Then mozakra (12): all, cell, circuits, circulation, curriculum, density, digestion, equations, light, primes, python, ratio.
- Then adawatik (10): age, bmi, currency, hijri, loan, pregnancy, units, vat, words, zakat.
- Then thikaa (10): canva-ai, chatgpt, claude, copilot, gemini, midjourney, notebooklm, perplexity, tarjama, whisper.
- All four tier-2 properties are OWN repos (github.com/msalah3003-blip/<name> = 200), so the mirror goes at <repo>/en/<file>.html, published at /new/main/en then the patched Arabic at /edit/main/<file>.html.
- simple-science / mozakra / adawatik / thikaa pages are plain <name>.html files, not folders: pass --page <name>.html and --base-url https://msalah3003-blip.github.io/<property>.
- ashum/* are FILES inside the ashum folder of the pages repo (msalah3003-blip/msalah3003-blip.github.io), not a separate repo - check the address per property as the route lesson says.
- Then TIER 2: 46 posts (simple-science 14, mozakra 12, adawatik 10, thikaa 10).
Then tier 3 money pages, then tier 2 posts - full lists above.

## PER-PAGE NOTES ADDED 16:07-16:26
- laab: front door at /laab/ (repo laab). Game names translated (Backgammon, Fifteen, Mancala, Damma, Senet, Nine men's morris, Dominoes, Hex, Snakes and ladders); the property name لعب stays Arabic. Short strings of 2-3 characters (لعب, نيم) are DROPPED by an extractor that filters len<=3 - /tmp/ow/extract.py now keeps everything.
- oneworld-explained: its front page IS the English edition of عالم واحد, half English half Arabic, with no pure Arabic page to pair with. The /en/ mirror is the same page fully in English (Arabic article titles, services block, dates translated; the brand عالم واحد stays). LIMIT: that page pulls its article list live from the Arabic blog's feed, so those titles arrive in Arabic in both versions. An English edition needs an English feed - its own item, not a translation job.
- simple-explainers: Egyptian colloquial source, translated to plain English; the property name شروحات ببساطة stays Arabic in the title and footer, the tagline translates. Its Pages build queued ~7 minutes behind a serialized run - the files were in the repo the whole time, so wait rather than re-commit.
- architecture-engineer: 76 strings, network channel names kept in Arabic, everything else English.
- english-bel-arabiyy and history-civilizations: their article titles mix Latin and Arabic fragments (For و Since, Much/Many/A lot of). Translate ONLY the Arabic fragments and leave the English words alone, or the titles come out half-translated. The build flags the split Latin fragments as "untranslated" - map them to themselves to clear it.
- mystery-puzzles: CORRECTED 16:34 by the parent. The Blogger post was never broken - the stored title carries real quotation marks. What was broken was OUR static article list on the GitHub Pages mirror: the list is generated by scraping the post page's innerHTML, which already contains &amp;quot;, and the ampersand was escaped a second time, so the entity doubled and the browser printed it literally. The parent fixed index.html and en/index.html at 16:33; both were re-fetched and verified at 16:34 (Arabic: إشارة "واو": اثنتان وسبعون ثانية من الصمت الكوني ; English: The "Wow" signal: seventy-two seconds of cosmic silence). RULE for any scraper that builds a list from a post page: take textContent, never innerHTML, or the next rebuild doubles the entity again.
- LOCAL SNAPSHOT IS STALE: /tmp/ow/fe-mp/site/index.html and its en/ build predate that fix and still carry the doubled entity. Re-fetch mystery-puzzles before touching it again - do NOT rebuild from that snapshot.
- ENTITY SWEEP (16:34, all 326 estate URLs fetched): zero pages render a doubled entity (&amp;quot;, &amp;amp;, &amp;#39;, &amp;lt;, &amp;gt;). 15 pages use innerHTML: 13 channel fronts + trends + oneworld-explained + sharh-bebasata + adawatik/units.html + empire-app/affiliate-offers-preview.html. Checked the front doors: their runtime list is the Blogger JSONP feed (title $t -> esc() -> iso() -> box.innerHTML), which escapes exactly once and is safe. The doubling came from the build-time generator that writes the STATIC fallback list, which is not in /tmp/ow/pkg and is not mine.
- A helper worth keeping: /tmp/ow/extract.py <file.html> prints the unique text nodes as a JSON array; /tmp/ow/check_one.sh <url> prints served bytes, canonical, hreflang, x-default, title and body counts.

## ORIGINAL IN-FLIGHT NOTE (superseded, kept for the ashum content detail)
- /tmp/ow/fe-ashum/site/index.html fetched (12,940 B); /tmp/ow/fe-ashum/strings.json = 52 strings
- /tmp/ow/fe-ashum/site/i18n/index.html.en.json WRITTEN and the build RAN CLEAN: /tmp/ow/fe-ashum/site/en/index.html (12,138 B) and patched source (13,723 B), untranslated 0
- NOT PUBLISHED. Two commits still owed: ashum/index.html (edit existing) and ashum/en/index.html (new file).
- BLOCKER seen at 16:00: on github.com/.../edit/main/index.html the code editor (.cm-content) never rendered within 10s and every find for the textbox came back empty, so nothing was typed and no commit landed. Try the edit page again (read-page first, look for the "file contents" textbox ref) before assuming a site block.
- ashum keeps a live "what moved today / last engine run" block and the date 8 December 2026 - dates stay the date of the read (parent 15:57).

## TIER ORDER (parent, 15:31 approved as ranked)
1. Tier 1 is complete (17 of 17). (The 13 done are listed under COUNT above.)
2. Then tier 3, the 10 money pages: ashum/broker-check, diversification, first-account, five-questions, guaranteed-profit, index-fund-or-stock, read-report, real-cost + sharh-bebasata/heat-index.html + uv-index.html
3. Then tier 2, the 46 posts: simple-science 14, mozakra 12, adawatik 10, thikaa 10
CUT by the parent: 32 satellite blog posts; the 25 /brands/ pages (bilingual by hand - needs hreflang + reciprocal canonical as its own template job, only after the 73); all 404 pages. About/privacy/terms only on properties that already have one.

## STANDING RULES ADDED AFTER 14:01 (all parent rulings, do not re-argue)
- x-default = Arabic everywhere, applied once in the build (pkg/i18n-build.py, done 14:32), not per page.
- The "·" separator in generated titles is still NOT dropped in i18n-build.py - cosmetic, fix it next time you are in that file, not as its own run.
- A "last checked" date, a price, or a count of tools stays the date/price/count of the real read on EVERY language version. Never re-date a translated page.
- Shared furniture (nav, section labels, footer, "More from the desk", disclaimer) must read identically across every page of a property - one publication, not one translation per page.
- A translated page must not say less than its original.
- A switcher link hands off through ?lang= (a plain link leaves no stored choice and the next page auto-flips the reader back).

## ALSO DONE THIS SESSION (context, not todos)
- Three /docs/ duplicate pages deleted, 404 confirmed, originals 200. Content-hash sweep of all 326 estate pages (estate-urls2.txt) found exactly those three duplicates and no others.
- Three laab canonicals added.
- Sweep measured: 326 pages across 19 repos; 10 without a canonical (parent retired 60 of the candidates as out of scope).

## BUILD RECIPE - every property is a FOLDER in msalah3003-blip/msalah3003-blip.github.io
1. fetch <repo>/index.html into /tmp/ow/fe-<name>/site/index.html ; extract strings to strings.json
2. write site/i18n/index.html.en.json  {lang, source_sha256, title, description, strings}
3. cd site && python3 /tmp/ow/pkg/i18n-build.py --site-root . --page index.html --out . --registry /tmp/ow/pkg/registry.json --base-url https://msalah3003-blip.github.io/<repo> --langs en --script-src https://msalah3003-blip.github.io/i18n.js --default-lang ar --patch-source
4. publish site/en/index.html as <path>/en/index.html (new file) FIRST, then site/source/index.html over <path>/index.html (edit) - that order means the Arabic page never points at a missing mirror
5. wait for the LAST Pages build to show completed/success, then verify with check_one.sh on both URLs
- Each new commit CANCELS the build in flight; nothing is live until the last run finishes.
- Deploy status: curl -s 'https://api.github.com/repos/msalah3003-blip/msalah3003-blip.github.io/actions/runs?per_page=2' (the runs endpoint returned null for a few minutes at 16:07 while the deploy was in flight - the served page is the real check)
- Jekyll drops paths starting with _ ; .nojekyll at repo root wherever a translated path could start with _.

## HOUSEKEEPING
- No wake schedule and no wake subscription is active as of 16:02. Work continues on parent messages; create a cadence wake only if it should run autonomously.
- No browser lease held. Acquire a fresh one before the next publish.
- Screenshots still owed (browser session was unstable at 13:57): /en/awraq/ , /ar/preipo/anthropic-s1-filed/ , hub language bar at / .

## SCHEDULE (set 9 Dec 01:57, parent's order: run unattended)
- CADENCE: wakeschedule-01M9C1EKRG10BA3F2RF406RMY6, every 30 minutes. Trigger: STATE.md still lists an unbuilt tier-3 or tier-2 page. Prompt carries the tier order and the publish rule (en file first, Arabic source second).
- ONE-SHOT REPORT: wakeschedule-01M9C1EM6DVFB0C5FNSVFVXS8Q at 09:15 Cairo (threshold 10 min) for the 09:30 report to main.
- Both are the only wakes; check tools wake_schedule list before adding another.

## VISITOR-FACING MEASURE (the only number that counts, parent 9 Dec 01:56)
- /tmp/ow/visitor-count.py (workspace box) fetches every URL in /tmp/ow/urls-clean.txt, parses <link hreflang> in any attribute order, and requires the alternate URL to return 200. A mirror that does not load is NOT counted.
- MEASURED 9 Dec 03:53 (after ten simple-science posts): 55 of 184 pages serve a second language (ar+en, x-default on 53). simple-science 12 of 16.
- MEASURED 9 Dec 03:26 (after six simple-science posts): 51 of 184 pages serve a second language (ar+en, x-default on 49). simple-science 8 of 16.
- MEASURED 9 Dec 03:20 (after the first two simple-science posts): 47 of 184 pages serve a second language (ar+en, x-default on 45). simple-science 4 of 16.
- MEASURED 9 Dec 02:54 (after the two sharh-bebasata money pages, tier 3 complete): 45 of 184 pages serve a second language (ar+en, x-default on 43). ashum 9 of 12, sharh-bebasata 3 of 13.
- MEASURED 9 Dec 02:48 (after ashum/real-cost): 43 of 184 pages serve a second language (ar+en, x-default on 41). ashum 9 of 12.
- MEASURED 9 Dec 02:22 (after ashum/read-report): 42 of 184 pages serve a second language (ar+en, x-default on 40). ashum 8 of 12.
- MEASURED 9 Dec 02:18 (after ashum/index-fund-or-stock): 41 of 184 pages serve a second language (ar+en, x-default on 39). ashum 7 of 12.
- MEASURED 9 Dec 02:00 (after ashum/guaranteed-profit): 40 of 184 pages serve a second language (ar+en, x-default on 38). ashum now 6 of 12.
- BASELINE 9 Dec 01:57: 39 of 184 pages serve a second language (ar+en, x-default on 37 of them). 23 of 29 properties have at least one bilingual page; none at all: about, brands, privacy-meta.html, privacy.html, terms.html, tiktok-privacy.html.
- Languages live today: ar and en only. The other nine in pkg/registry.json are configured, not live, and must never be reported as live.
- NOTE the difference from the "COUNT" line above: that counts URL rows including mirrors; this counts source pages a visitor can switch from. Report the visitor number.

## PER-PAGE NOTE: ashum/guaranteed-profit (9 Dec 02:00)
- Both files live: /ashum/guaranteed-profit/en/index.html (9,932 B) and /ashum/guaranteed-profit/index.html (11,032 B, Arabic source over the original). check_one.sh: en and ar each list ar,en, with x-default to the Arabic. Pages took ~2 min after the second commit (three polls of 9,379/10,178, then 9,933/11,033).
- Same build recipe as the other four ashum money pages; the ashum folder is inside the pages repo, so publish through /new/main/ashum/guaranteed-profit/en/ first, then /edit/main/ashum/guaranteed-profit/index.html.

## PER-PAGE NOTE: ashum/index-fund-or-stock (9 Dec 02:18)
- /ashum/index-fund-or-stock/en/index.html (9,934 B) + /ashum/index-fund-or-stock/index.html (11,412 B, patched Arabic source). Served bytes diffed byte-for-byte against the local builds: identical on both. check_one.sh: ar,en + x-default to the Arabic on both pages, one ow-lang bar each.
- 50 strings, 0 untranslated. Shared nav/footer strings reused verbatim from guaranteed-profit so the furniture reads the same across the desk.
- Pages lag: the /en/ URL was still serving the old 9,379-byte 404-ish body for ~40s after the second commit, then the real 9,934-byte page. Poll, do not re-commit.

## PER-PAGE NOTE: ashum/read-report (9 Dec 02:21)
- /ashum/read-report/en/index.html (9,347 B) + /ashum/read-report/index.html (10,632 B). Served bytes diffed against the local builds: identical both sides. hreflang ar,en + x-default to the Arabic, one ow-lang bar each.
- 47 strings, 0 untranslated. Known cosmetic gap (reported to main): the build does not translate meta tags, so og:site_name stays "دليل الأسهم" on English pages. Invisible to a visitor, visible in a link preview. Fix would be in i18n-build.py, not per page.

## og:site_name fix (parent's order 9 Dec 02:22, done 02:28)
- Problem: the ashum template carries <meta property="og:site_name" content="دليل الأسهم"> and i18n-build.py translated og:title and og:description but NOT the site name, so all 8 ashum English pages showed an Arabic site name over an English title in a link preview. No other property's template has this tag (checked all 42 English pages: 34 have no og:site_name, the 8 ashum ones did).
- Fix in the build: after the description patch, i18n-build.py now maps the og:site_name content through the page's own strings dict (strings.get(content, content)). Backup of the old script: /tmp/ow/pkg/i18n-build.py.bak-0223. Future pages are correct automatically.
- Rule applied (parent): change the meta tag only, never the visible wording, and verify the served bytes on one page before rolling out. read-report was the test page: the diff against the previous live version was exactly one line.
- The other 7 pages were patched from their LIVE bytes (fetch served -> replace that one meta -> commit), so nothing visible could move. All 8 verified served and byte-identical to what was committed: /ashum/en/, broker-check, diversification, first-account, five-questions, guaranteed-profit, index-fund-or-stock, read-report. Patched files: /tmp/ow/ogfix/.
- A new English page on another property that ever gains an og:site_name tag gets the same treatment for free.

## PER-PAGE NOTE: ashum/real-cost (9 Dec 02:47)
- /ashum/real-cost/en/index.html (9,579 B) + /ashum/real-cost/index.html (11,011 B). Served bytes diffed against the local builds: identical both sides. hreflang ar,en + x-default to the Arabic, one ow-lang bar each. First page built with the og:site_name fix, so its preview reads "The shares guide".
- 47 strings, 0 untranslated (16 new, the rest reused from the desk's shared nav/footer strings).

## PER-PAGE NOTES: sharh-bebasata money pages (9 Dec 02:51 / 02:53)
- heat-index.html: /sharh-bebasata/en/heat-index.html (8,464 B) + patched source (9,436 B). 42 strings, 0 untranslated.
- uv-index.html: /sharh-bebasata/en/uv-index.html (8,059 B) + patched source (9,038 B). 40 strings, 0 untranslated.
- sharh-bebasata is its OWN repo (github.com/msalah3003-blip/sharh-bebasata returns 200), so the mirror is en/<file>.html in that repo, not en/ inside the pages repo. Publish en first at /new/main/en, then the patched Arabic at /edit/main/<file>.html.
- The property name شروحات ببساطة stays Arabic on the English pages (parent ruling for this property); taglines and body translate. It appears three times in the English page and that is correct.
- Both verified: served bytes identical to the builds, hreflang ar,en + x-default to the Arabic, one ow-lang bar each.

## PER-PAGE NOTES: first tier-2 posts (9 Dec 03:19)
- simple-science/climate-evidence.html: en 6,875 B + patched source 7,958 B. 28 strings, 0 untranslated. The Arabic keeps its own date and read-date lines (14 January 2026, 6 December 2026, 29 January 2026); those are the source's real read dates and must not be re-dated in English.
- simple-science/earthquake-magnitude.html: en 8,684 B + patched source 9,789 B. 30 strings, 0 untranslated. The USGS URL inside the source line is copied unchanged.
- Both verified: served bytes identical to the builds, hreflang ar,en + x-default to the Arabic, one ow-lang bar each. علوم بسيطة stays Arabic on the English pages (property name).

## PER-PAGE NOTES: simple-science posts 3-6 (9 Dec 03:23-03:25)
- fridge-safety.html: en 5,549 B + source 6,586 B, 28 strings. handwashing-20-seconds.html: en 5,684 B + source 6,616 B, 28 strings. how-many-oceans.html: en 6,676 B + source 7,618 B, 32 strings. how-planes-fly.html: en 6,437 B + source 7,628 B, 25 strings.
- All four: 0 untranslated, served bytes identical to the builds, hreflang ar,en + x-default to the Arabic, one ow-lang bar each.
- BUILD LESSON: a bare source URL that sits in its own text node counts as an untranslated string. Map it to itself in the strings dict (url -> url) and the build reports 0 untranslated instead of 1.
- handwashing-20-seconds keeps every figure of the original: 20 seconds, the five steps, 60% alcohol, the four-day leftovers rule is fridge-safety's. No number was rounded or reworded.
## LEASE LESSON (9 Dec 03:28, learned the hard way twice)
- Never run a filler `cloud_browser_scheduler acquire` (even with a throwaway task description) just to "wait". It creates a REAL lease and holds a browser slot; two of mine survived as L-zocitoscsqcgpaf4sfed4a2ocjvgr4oq / task "x" and had to be released later.
- If a dummy acquire already happened, release it by id at the end of the run. Check with the release reminder or the acquire output, not by guessing.

## PER-PAGE NOTES: simple-science posts 7-10 (9 Dec 03:48-03:51)
- lightning-thunder.html: en 8,218 B + source 9,158 B, 29 strings. longer-summer-days.html: en 6,819 B + source 7,706 B, 29 strings. recycling-line.html: en 6,873 B + source 7,926 B, 34 strings. sky-blue.html: en 7,512 B + source 8,431 B, 32 strings.
- All four: 0 untranslated, served bytes identical to the builds, hreflang ar,en + x-default to the Arabic, one ow-lang bar each.
- sky-blue carries "Read next" links to three pages that are now all bilingual (climate-evidence, how-many-oceans, recycling-line) - those link titles were translated with the same wording used on their own pages, so the titles match across pages.
- Figures kept verbatim: 25 million flashes, 50,000 F, 5 seconds per mile, 91.4/94.5 million miles, 322 gallons, 152 million BTU, 1,024 gallons, 21 barrels, 25 hours, 2018.

## GENERATOR FOLD-IN: the layer is now emitted by every build (9 Dec 05:20)
Before this, canonical + the ow-lang bar + the i18n.js script lived only in the published files. Running any build deleted them (laab lost 20 lines across 10 files that way, and it was reverted). Each generator now emits the layer itself, so a rebuild reproduces it instead of erasing it, and each one fails loudly instead of silently dropping a block.
- laab/build.py (repo msalah3003-blip/laab): I18N_SRC absolute, LANG_BAR, lang_layer(page) gated on en/<page> existing, wired into shell(); guard raises SystemExit listing any page missing canonical, or missing bar/hreflang/script when its mirror exists. Rebuild is byte-identical to 9 of 10 committed pages; index.html now uses /laab/ and /laab/en/ alternates, and both index.html and senet.html load the absolute i18n.js URL (verified served).
- mozakra/build.py (repo msalah3003-blip/mozakra): same layer + guard. It was also deleting the "· عالم واحد" title suffix, the footer disclaimer link and the whole #ow-network block; all three are folded back. All ten committed lesson pages rebuild byte-identical.
- pages repo: akhbar/build.py (full shell folded: ESTATE, OW, LD_ABOUT, alts(), bar(), ld_index(), decorate(), guard), thughrat/build.py, namazij/build.py, shop/_src/build.py (English at root, Arabic hand-written under ar/, so alts() emits hreflang only where the ar/ counterpart exists), ai-sehha/_src/build.py (layerize() for the five AR_MAP pages; reads fragments/nav.html and fragments/ow.html from the repo, no longer from /tmp/ais), ai-sehha/_src/build_en.py (its post-build hreflang rewrite block deleted).
- awraq/build.py: GUARD ONLY, on purpose. The served index has been restructured into an الأوراق section with <ul class="docs"> and <ul class="nums"> that build.py does not generate, so folding it now would fight the page. To do later: rebuild the doc-list from the served page and prove it by diffing the rebuild against the served index.
- ai-sehha/_src/fragments/{nav.html,ow.html} are now in the repo (they used to be read from /tmp/ais, which would have broken the first build on any other machine).
- One URL form per site: the absolute https://msalah3003-blip.github.io/i18n.js?v=7443d7a2 everywhere. No mix of absolute and root-relative within a site.

## PER-PAGE NOTES: simple-science snow-forms (9 Dec 05:24)
- snow-forms.html: en 7,575 B + patched source 9,592 B, 30 strings, 0 untranslated. Both served bytes identical to the builds, hreflang ar,en + x-default to the Arabic, one ow-lang bar, absolute i18n.js URL.
- Figures kept verbatim: below zero Celsius, 0.76 cm for sleet, 46 million square kilometres of annual snow cover, 25 December 2017, 152 cm at Erie in two days. The NSIDC URL is copied unchanged.
- Property name علوم بسيطة stays Arabic inside the English sentence that says where the article was published.
- REPO LESSON (cost two commits and a delete): simple-science is its OWN repo (github.com/msalah3003-blip/simple-science), NOT a folder in the pages repo. I first committed en/snow-forms.html into the pages repo by mistake and had to delete it. Check the property's address before publishing, as the route lesson already says.

## PER-PAGE NOTES: simple-science water-ice, why-ocean-salty, why-two-tides-a-day (9 Dec 05:26-05:30)
- water-ice.html: en 6,754 B + patched source 8,406 B, 28 strings. USGS figures copied as written: 0.99987 / 1.00000 / 0.95865 g per cubic centimetre, 0.9998395 g per millilitre at 4.0 degrees, the 9 percent density drop on freezing, 10.6 percent for heavy water D2O.
- why-ocean-salty.html: en 5,867 B + patched source 7,083 B, 30 strings. NOAA figures kept: 85 percent chloride and sodium, 10 percent magnesium and sulphate, 35 parts per thousand (3.5 percent), the 240-foot seep at Flower Garden Banks.
- why-two-tides-a-day.html: en 7,283 B + patched source 8,593 B, 30 strings. Figures kept: 12 hours 25 minutes, 24 hours 50 minutes, 50 extra minutes, 6 hours 12 minutes, half the moon's tidal force, cube of distance, 31 thousand miles, 2 January and 2 July. Its source block is three separate strings ("Source:", "NOAA - Tides and Water Levels", the companion-page line), so the English keeps the NOAA title as-is and translates only the companion line.
- All three: 0 untranslated, served bytes identical to the builds, hreflang ar,en + x-default to the Arabic, one ow-lang bar each, absolute i18n.js URL.
- simple-science is now 16 of 16 pages bilingual. Tier 2 total: 15 of 46.

## PER-PAGE NOTES: mozakra/all.html (9 Dec 05:33)
- mozakra/all.html: en 5,903 B + patched source 6,476 B, 47 strings, 0 untranslated. Served bytes identical to the builds, hreflang ar,en + x-default to the Arabic, one ow-lang bar.
- The property name مذاكرة stays Arabic in the title, in the footer tagline and in the sentence that says where the article was published. Subject names, level labels (Primary, Preparatory, Secondary) and lesson titles are translated; the level and question-count metadata on each lesson is unchanged.
- "Last updated: 6 December 2026" is copied as the page's own date on both versions, not re-dated.
- mozakra is its own repo (github.com/msalah3003-blip/mozakra), mirror at en/all.html. Its build.py already emits the layer, so the guard will not fight this publish.

## PER-PAGE NOTES: mozakra/cell.html (9 Dec 05:50) - and the quiz problem, which affects all 12 lessons
- cell.html: en 10,013 B + patched source 12,198 B, 49 strings, 0 untranslated. Served bytes match the builds, hreflang ar,en + x-default to the Arabic, one ow-lang bar.
- THE QUIZ IS NOT IN THE EXTRACTED STRINGS. Each mozakra lesson carries its five questions, options and explanations inside a script as window.Quiz({"id":...,"questions":[{"q","opts","a","why"},...]}). extract.py only sees the HTML text, so the first build produced an English page with an Arabic quiz. For every remaining lesson: pull the blob, translate q / opts / why, keep "a" and the option order untouched, and substitute the rebuilt JSON into en/<page>.html before publishing. Answer indexes are 0 for every question in cell, so check each page rather than assuming.
- The quiz widget's own UI text (Check my answers, Why:, Your score, the unanswered warning, Try again) lives in /mozakra/app.js, which was Arabic-only. app.js is now language-aware: Arabic when <html lang> starts with ar, English otherwise, Arabic strings unchanged byte for byte. Bumped to app.js?v=4 in mozakra/build.py and on the pages that reference it; the Arabic pages keep working either way because the default path is unchanged. node --check passes.
- Figures kept: 46 chromosomes, 70-80 percent water in the cytosol, 6 December 2026 as the source read date.
- The "next lesson" arrow is written left-pointing for RTL; on the English page it is a right-pointing arrow, the same meaning in LTR.

## PER-PAGE NOTES: mozakra circuits, circulation, curriculum, density, digestion (9 Dec 05:52-06:00)
- All five: 0 untranslated, served bytes match the builds, hreflang ar,en + x-default to the Arabic, one ow-lang bar, app.js?v=4.
- circuits.html: 64 strings, en 9,621 B + source 10,712 B. The lesson is built around formulas that arrive as their own strings (V = I × R, 1/R = 1/R1 + 1/R2, P = V × I, and bare units like "A." and "Ω."), so those are identity-mapped and only the prose around them is translated. Quiz answers are all index 0; the wrong options are the interesting ones and they carry their own explanations (2 A comes from dividing the wrong way round), which are translated as written.
- circulation.html: 50 strings, en 9,809 B + source 11,168 B. The path line is written with left-pointing arrows in Arabic and becomes right-pointing in English. The two exceptions (pulmonary artery carries deoxygenated blood, pulmonary vein carries oxygenated) are the point of the lesson and are kept exactly.
- curriculum.html: 45 strings, en 6,257 B + source 7,112 B. No quiz on this page, so no app.js. Stage names are Primary, Preparatory, Secondary; every lesson title matches the wording used on that lesson's own page.
- density.html: 50 strings, en 9,667 B + source 11,151 B. Figures kept: 780 g / 100 cm3 -> 7.8, 160 g / 200 cm3 -> 0.8, water 1, alcohol 0.79, oil 0.92, cork 0.24, iron 7.8, the 3 newton example.
- digestion.html: 49 strings, en 9,537 B + source 10,984 B. Figures: the five stops of the journey, the bread example, NIDDK as the source.
- STRING-SPLITTING TRAP: the NIDDK source line sits inside a link whose text contains a bare "&". The builder splits that text at " & ", so the single extracted key never matches and the build reports 2 untranslated even though the translation is there. Fix: after writing the strings map, also add the split halves as their own keys. Worth checking the build's untranslated count on every page rather than trusting the file size.
- New file deploy lag: a fresh en/<page>.html can 404 for 30-60 seconds before Pages picks it up. Do not re-commit; poll again. Seen twice today (curriculum, density).

## PER-PAGE NOTES: mozakra/equations.html (9 Dec 06:03)
- 70 strings, en 9,950 B + source 11,097 B, 0 untranslated, quiz in English, app.js?v=4.
- This page is mostly formulas interleaved with prose: the worked solutions arrive as separate strings (4x − 4, 2x − 4 = 6, 2x = 10, x = 5) plus two multi-line blocks holding the whole solution path. Every one of those is identity-mapped; only the words between them are translated. The numbers in the checks (16 on both sides, 17 in both) are as written.
- The quiz's wrong options carry their own explanations (225 comes from multiplying instead of dividing), translated as written.

## OPEN ITEM (parent, 9 Dec 06:02): the /en/ pages do not use the shared stylesheet
- The English pages carry one inline <style> block and no external stylesheet; the index also pulls Google Fonts. The single-file rule (style.css / article.css) was applied to the Arabic only, so the two versions of every page are not the same thing.
- Why it matters: if Arabic is unified and English is not, every future style change has to be made twice and one of the two will be forgotten.
- Plan: after mozakra is finished, or in a 10-minute gap between pages. Check one property at a time, starting with simple-science (16 pages) since it is complete, then mozakra. For each: find the inline block in the en build, point it at the same stylesheet the Arabic page uses, and rebuild through i18n-build.py so the change lives in the build rather than in hand-edited files.
- Not started. Nothing changed yet.

## FIXED (9 Dec 06:05, from the parent's list of /simple-science/en/ defects)
- /en/index.html REBUILT from the current Arabic index rather than patched: 83 strings, 0 untranslated. Its nine cards are local now (climate-evidence, earthquake-magnitude, how-many-oceans, lightning-thunder, radon-home, recycling-line, sky-blue, snow-forms, water-ice) and the old blogspot feed block that filled the cards at runtime is gone, so no card sends a visitor off the site. The Arabic "و" that sat between AutoCAD and Revit is now "and". The page loads the shared ../style.css (200), so the index matches the Arabic one in structure.
- One post-process step is needed on any rebuilt index: the builder rewrites same-folder links to ../<slug>.html, which from /en/ points at the ARABIC page. Rewrite those back to <slug>.html after the build. Same for the JS template href="../' + link + '".
- /en/climate-evidence.html: the three Arabic semicolons «؛» are now ";". Served page has 0.
- Brand «علوم بسيطة» and the «العربية» switcher are correct on the English pages; leave them alone.

## ITEM 2 (found 9 Dec 06:06, FIXED on the one page that has them, 9 Dec 06:07): "Read next" links on English pages point at the Arabic page
- Example: /simple-science/en/sky-blue.html links to /simple-science/climate-evidence.html (Arabic) rather than /simple-science/en/climate-evidence.html. An English reader is dropped into Arabic without asking for it. Same class of defect as the off-site cards.
- Scope measured: only /simple-science/en/sky-blue.html has a Read next block (3 links: climate-evidence, how-many-oceans, recycling-line). Every other en page's only links to the Arabic are the hreflang ar and x-default tags in the head, which are correct and must not be touched.
- Fixed on that page: the three links now point at the en versions, published and verified served. If an en counterpart ever does not exist, the link should stay on the Arabic page rather than 404, and be recorded here.
- STILL OWED at build level: i18n-build.py should do this rewrite itself, so the next rebuild of any en page keeps pointing at en. Do it with the stylesheet pass.

## OPEN ITEM 3 (decision, not a defect): the six pages missing from the index card list
- fridge-safety, handwashing-20-seconds, how-planes-fly, longer-summer-days, why-ocean-salty, why-two-tides-a-day are not cards on the English index. They are not cards on the Arabic index either: both list the same nine articles plus black-holes-light, which only exists on the blogspot blog.
- Adding them to one index only would make the two versions differ again. Needs cards in both at once, and a decision on black-holes-light, which has no local page yet. Left alone on purpose.

## PER-PAGE NOTES: mozakra/light.html (9 Dec 06:18)
- 53 strings, en 9,989 B + patched source 11,292 B, 0 untranslated, quiz in English (all five answers index 0), app.js?v=4.
- Figures kept: 30 degrees incidence and reflection, 60 degrees between the two rays, 120 degrees for the surface-measured version, the quiz options 40/50/80/140 and 25/50/65/155, and 6 December 2026 as the date the source was read.
- The formula `f = R ÷ 2` is identity-mapped in both places it appears (the paragraph and the summary list). "virtual" already sat in Latin inside the Arabic sentence and stays as is.
- The quiz explanations carry their own arithmetic inside <bdi dir="ltr"> blocks; those are copied unchanged and only the words around them are translated. The "Check my answers" wording in the lesson text matches the button label in app.js.
- mozakra is now 9 of 12. Remaining: primes, python, ratio. Tier 2 total: 25 of 46.

## DONE (9 Dec 06:19): Google site verification meta tag on the hub index
- Requested by the parent: one line in the <head> of index.html in msalah3003-blip/msalah3003-blip.github.io, nothing else in the file changed. The line is the google-site-verification meta with the token from the Google page.
- Done by fetching the repo file, inserting the line directly after <meta charset="utf-8">, and committing the whole file. The committed file was read back from the repo and compared byte for byte with the intended file: identical, 69,637 B, one line added.
- The hub index already carries an older <meta name="mitgo-verification"> line from before today. Left untouched. No other verification line added anywhere.

## PER-PAGE NOTES: mozakra/primes.html (9 Dec 06:24)
- 59 strings, en 9,834 B + patched source 10,970 B, 0 untranslated, quiz in English, app.js?v=4.
- The quiz answer positions are NOT all the first option on this page: [2, 2, 0, 0, 1]. Every other lesson so far had index 0 everywhere, so read each page's own blob instead of assuming.
- The lesson splits mid-sentence in six places (the 12 divided by 3 example, the square-root paragraph, the 97 worked example, and the factorisation line). Those fragments are translated as fragments and the formulas between them are identity-mapped, so the English sentence reads straight through.
- Figures kept: the factors of 12, 91 = 7 x 13, the square roots 9.5 and 9.8 and 7.3, 97 prime, 60 = 2 squared x 3 x 5, the wrong options 30/40/45, and 6 December 2026 as the date the source was read.
- This is the first lesson in the curriculum, so it has no "previous lesson" link; the note that says so is translated in both languages.
- mozakra is now 10 of 12. Remaining: python, ratio. Tier 2 total: 26 of 46.

## DEPLOY NOTE (9 Dec 06:25): mozakra Pages builds queued for 6-7 minutes
- Four commits went in back to back (light en + ar, primes en + ar) and the served pages stayed on the old bytes for about seven minutes. The repo files were right the whole time: each was read back through the GitHub API and compared byte for byte with the build, all four identical.
- The mozakra Pages settings page said "currently being built" throughout, and Actions showed one run in progress with another pending behind it. Nothing was re-committed.
- So on mozakra, verify with a cache-busted fetch and allow several minutes before suspecting a bad commit. A 404 on a fresh en file is not evidence of a missing commit.

## PER-PAGE NOTES: mozakra/python.html (9 Dec 06:27)
- 68 strings, en 9,143 B + patched source 10,029 B, 0 untranslated, quiz in English (all answers index 0), app.js?v=4.
- The code samples are identity-mapped with one deliberate exception: the first program prints "Hello" on the English page instead of "مرحبا". It is the same one-line program, and an English reader should see a greeting they can read. Recorded here because it is the only place a code string changed.
- The lesson splits mid-sentence around every inline code tag (int, float, str, /, //, %, while, for). Those tags are identity-mapped and the prose fragments read continuously in English. The fragment "، و" is one key used twice, before // and before %.
- Figures kept: 8/5 = 1.6, 17//3 = 5, 17%3 = 2, 2**7 = 128, the range(1, 6) sum = 15, and 6 December 2026 as the read date.
- It is the last lesson in the curriculum, so its second link is "Back to the curriculum" rather than a next lesson.
- mozakra 11 of 12 at that point. Tier 2 total: 27 of 46.

## PER-PAGE NOTES: mozakra/ratio.html (9 Dec 06:28)
- 59 strings, en 9,445 B + patched source 10,622 B, 0 untranslated, quiz in English (answers [0, 1, 0, 0, 0], so the second question's right answer is the second option), app.js?v=4.
- Money: the Arabic says جنيه, meaning Egyptian pounds. The English page writes the unit as EGP throughout (EGP 12, EGP 3 per pen, EGP 27) so it cannot be misread as pounds sterling. Every number is unchanged: 12 ÷ 4 = 3, 9 × 3 = 27, 4 × 2.25 = 27, 12 × 2.25 = 27, 3 kilos for EGP 45, 7 kilos for EGP 105.
- The worked example has three methods, each its own string; the cross-multiplication formulas are identity-mapped.
- mozakra is now 12 of 12, COMPLETE. Tier 2 total: 28 of 46.

## NEXT STEP (9 Dec 06:31): mozakra is finished, so the stylesheet pass is now due
- Order from here: (1) the /en/ stylesheet pass, with the i18n-build.py read-next rewrite carried in the same change, because both live in the builder; (2) adawatik, 10 pages; (3) thikaa, 10 pages. That leaves tier 2 at 28 of 46 today.
- The stylesheet work: the English pages carry one inline <style> block and no external stylesheet, while the Arabic pages use the shared style.css / article.css. Start with simple-science since all 16 of its pages are already bilingual, then mozakra's 12. For each, find the inline block in the en build, point it at the same stylesheet the Arabic page uses, and rebuild through i18n-build.py so the change lives in the builder and not in hand-edited files. Verify each property before moving on: the served page must still return 200, the hreflang pair must be intact, and the page must look the same as before in a screenshot.
- Do not rebuild an Arabic page as part of this: the point is to change the builder, not the Arabic bytes.

## DONE (9 Dec 06:57): the /en/ stylesheet pass on simple-science, all 11 pages that needed it
- Scope measured, smaller than the open item said: 11 pages, not 16. index, snow-forms, water-ice, why-ocean-salty and why-two-tides-a-day already load ../article.css, because they were rebuilt from the current Arabic source. All 12 mozakra en pages already load /mozakra/style.css. So mozakra needed nothing.
- What was wrong: those 11 en pages carried an inline <style> block instead of a stylesheet link, in four different variants, while every one of their Arabic counterparts loads article.css. The two versions of the same page were styled from different sources.
- Fix: the inline block is replaced by <link rel="stylesheet" href="../article.css"> on each page. Before publishing, checked that article.css covers every selector the inline block used (zero selectors lost on all 11), that the font stack is identical, and that the en and ar pages use the same class set.
- THE WARM PALETTE: article.css has body.warm rules, and the Arabic fridge-safety, handwashing-20-seconds and how-planes-fly pages carry <body class="warm">. Their en pages held the warm colours inline instead. Those three now carry class="warm" too, so they keep the warm look instead of falling back to the cool default.
- All 11 verified served byte-identical to the published file, each loading ../article.css with zero inline style blocks, and the three warm pages serving <body class="warm">.
- OWED: no screenshot check yet. The cloud browser session dropped and was moved to a fresh browser twice during this pass (CDP reconnect failures, then a daemon timeout), so the evidence is structural rather than visual. Take one screenshot of /simple-science/en/climate-evidence.html and one of /simple-science/en/fridge-safety.html (warm) on a healthy lease, compare each against its Arabic counterpart, and only then call this closed.
- The /en/ pages on the other properties have not been measured yet (adawatik, thikaa, awraq, akhbar, the rest). Run the same check per property before changing anything: inline style block vs stylesheet link, and the body class.

## MEASURED (9 Dec 07:00): adawatik's /en/ pages — the stylesheet is fine, the calculator is the work
- adawatik is its own repo. Every Arabic page loads /adawatik/style.css with no inline style block, so a new en page inherits the same stylesheet from the head. There is nothing to unify here. index already has an en page.
- The 10 pages (age, bmi, currency, hijri, loan, pregnancy, units, vat, words, zakat) have no en page at all, so this is straight translation work, not a stylesheet fix.
- BUT they are not shaped like mozakra's lessons. Each page carries its calculator output inside an inline <script>, with the result sentences and the weekday names written in Arabic there (age.html alone has 228 Arabic characters in that script), and the shared /adawatik/app.js holds the Arabic month names plus dateAr and hijriAr. Translating only the HTML would publish a page whose buttons are English and whose answers come back Arabic.
- So the adawatik stage needs, in this order:
  1. app.js made language-aware the way mozakra's quiz app.js was: read document.documentElement.lang, keep every Arabic string byte-identical, add English month names plus an English date formatter and an English Hijri formatter (en-u-ca-islamic-umalqura), and bump the ?v= on the pages that load it. Run node --check, and confirm the Arabic pages still print the same output.
  2. Per page, translate the inline script's result sentences and weekday names behind the same language check.
  3. Then the HTML strings, the JSON-LD name and its inLanguage, and the hreflang pair, through i18n-build.py.
- Do not publish a page whose HTML is English while its calculator still answers in Arabic. That is the same "looks translated, is not" defect the quiz blob caused on mozakra.

## PER-PAGE NOTES: adawatik/age.html (9 Dec 07:03) — and app.js is now language-aware
- 45 strings, en 10,507 B + patched source 9,417 B, 0 untranslated. The only Arabic left on the en page is the brand «أدواتك», «عالم واحد» and the «العربية» switcher.
- /adawatik/app.js is now language-aware the way mozakra's quiz app.js is: it reads document.documentElement.lang, keeps every Arabic literal byte-identical (checked: 12 Arabic literals and 79 Arabic characters, identical set before and after), and adds EN_MONTHS, dateEn, hijriEn plus date/hijri/lang on window.Adawatik. node --check passes.
- Functional test in node against the SERVED app.js: with lang=en, date() gives "6 December 2026" and hijri() gives "Jumada II 26, 1448 AH"; with lang=ar, date() gives "6 ديسمبر 2026" and hijri() gives "26 جمادى الآخرة 1448 هـ", and dateAr/hijriAr are unchanged. The Arabic pages keep their output.
- The page's own inline script builds the calculator's result. The English page carries an English version of it (English result sentences, English weekday names, A.date/A.hijri instead of A.dateAr/A.hijriAr). The Arabic page's script is untouched. The JSON-LD name and inLanguage are translated by the builder.
- The shared script reference is bumped to /adawatik/app.js?v=2 on both pages.
- HREFLANG BUG CAUGHT AFTER THE FIRST PUBLISH: the first build of en/age.html emitted hreflang ar and x-default pointing at the ENGLISH url, so the pair was wrong. A clean rebuild in a fresh copy of the same inputs produced the right cluster; that rebuilt file was re-published and verified served. The cause is not pinned down, so on every remaining adawatik page: after the build, read the three hreflang lines and the canonical in en/<page>.html and confirm ar and x-default point at the Arabic URL before publishing. The same check passed on mozakra and simple-science pages, so it is not known to affect other properties, but check it there when touching them.

## PER-PAGE NOTES: adawatik/bmi.html (9 Dec 07:14)
- 51 strings, 0 untranslated. en https://msalah3003-blip.github.io/adawatik/en/bmi.html (served 9,824 B, canonical en/bmi.html, hreflang ar -> bmi.html, x-default -> bmi.html). ar https://msalah3003-blip.github.io/adawatik/bmi.html
- The page has its own inline calculator script (weight/height -> BMI plus the category sentence). The English page carries an English twin of that script: the category labels and the "to be in the healthy range you would need to weigh between X and Y kg" sentences are English, the numbers are the same numbers.
- Categories and limits are kept exactly as the WHO writes them (under 18.5 underweight, 18.5-24.9 healthy, 25-29.9 overweight, 30 and over obese). The healthy range in the calculator uses 18.5 and 24.9, not 25, so the range sentence agrees with the category table on the same page.
- Both pages reference /adawatik/app.js?v=2 (the language-aware app.js from the age page).
- hreflang cluster read and checked before publishing, per the age-page note. Clean on the first build.

## DONE (9 Dec 07:19): simple-science/en/archive.html
- https://msalah3003-blip.github.io/simple-science/en/archive.html - served 7,636 B at publish time, byte-identical to the build. canonical en/archive.html, hreflang ar -> archive.html, hreflang en -> itself, x-default -> archive.html.
- Built from the spec the parent attached (15 articles, verbatim English titles and dates, newest first, the why-two-tides-a-day card with no date). Order is the Arabic archive's exact order, water-ice first and why-two-tides-a-day last.
- LINK REWRITE: the builder rewrites same-folder links upward (../<slug>.html), which is right for /en/<article>.html but wrong for a page that lives in /en/ and links to its siblings. All 17 links on the archive were rewritten from ../<slug>.html to <slug>.html after the build. Any future archive-shaped page needs the same post-process, so it belongs in the builder eventually.
- Content check the parent asked for: all 15 articles exist in both languages. Nothing in the Arabic archive is missing from the English one, so nothing was added or dropped.

## DONE (9 Dec 07:21): the English index links the archive
- /simple-science/en/index.html carries a p.more block linking archive.html ("All articles on one page - newest first") immediately before <div class="arts" id="feed-arts">, the same place the Arabic index puts it. Served page verified: 200, the link is present, hreflang cluster intact.

## DONE (9 Dec 07:22): the Arabic archive's head was carrying the index's tags
- Found while building the English archive: the live /simple-science/archive.html had TWO canonical links (its own, plus https://msalah3003-blip.github.io/simple-science/ inherited from the index) and an hreflang cluster pointing at index.html instead of at the two archives. The local build copy already had this fixed; the Arabic page had simply never been republished.
- Republished the corrected archive.html from that build copy. The committed file is right: one canonical (archive.html) and hreflang ar -> archive.html, en -> en/archive.html, x-default -> archive.html.
- Pages was still serving the old bytes at 07:23 (7,885 B, the double canonical still present) while the repo file was already correct. Known queue lag; not re-committed. Re-check with a cache-busted fetch later.
- Lesson: the head of an Arabic page can carry stale canonical/hreflang from whatever it was cloned off. When a page's head is touched, read every canonical and alternate line on the SERVED page, not just the ones the build emits.

## PER-PAGE NOTES: adawatik/hijri.html (9 Dec 07:27)
- 62 strings, en 11,353 B + patched source 12,353 B, 0 untranslated. en https://msalah3003-blip.github.io/adawatik/en/hijri.html , ar https://msalah3003-blip.github.io/adawatik/hijri.html . Both on app.js?v=2, hreflang pair + x-default verified on the served pages.
- The twelve month names in the <select> are translated (Muharram ... Dhu al-Hijjah) and the values stay 1-12, so the calculator's month index is untouched. The day names come from the inline script's DAYS array, which the English page carries in English.
- The page text said "with the day name in Arabic"; the English page says "with the day of the week named", because the English page shows English day names. Everything else is a straight translation: 1900-2100 range, 1320-1520 Hijri year range, 1-30 day check, Umm al-Qura arithmetic calendar, Dar al-Ifta sighting note, 6 December 2026 as the read date.
- en/hijri.html was in the repo at 07:29 but the served URL 404'd for about two minutes (Pages lag on a brand-new file). Verified after: 200 and byte-identical to the build.
- adawatik is 4 of 10: age, bmi, currency, hijri. Remaining: loan, pregnancy, units, vat, words, zakat.

## AUDIT (9 Dec 07:29): canonical and hreflang across all 184 published pages
- Requested by the parent after the Arabic archive head was found carrying the index's tags. Method: a script that reads the SERVED html of every URL in /tmp/ow/all-urls.txt and checks (a) exactly one canonical, (b) canonical is the page itself, (c) ar/en/x-default point at the right pages, (d) the two pages of a pair point at each other, (e) each target returns 200 and is self-canonical. The reciprocity check is the one that catches the archive-style defect; (c) alone does not.
- Scripts kept at /tmp/audit3.py (canonical/hreflang/reciprocity) and /tmp/audit4.py (pages with no hreflang at all but a live English twin). Results in /tmp/audit3.txt and /tmp/audit4.txt.
- RESULT: 178 of 184 clean. Six pages with problems, three groups:
  1. brands: /brands/, /brands/ar/, /brands/ar/{about,contact,privacy,terms}/ each have a live English twin under /brands/en/ and NO hreflang in either direction. 12 lines to fix, not done (outside the assigned pages, waiting for the parent).
  2. portfolio: /portfolio/ and /portfolio/en/ have a correct reciprocal ar/en pair but no x-default. 2 lines.
  3. adawatik/hijri.html had a dead en target for two minutes during its own publish; resolved.
- NOT defects: /brands/ is a 1,385-byte redirect stub whose canonical is the relative "/brands/ar/" (intentional, resolves correctly; the only relative canonical in the estate). /adawatik/404.html and /mozakra/404.html carry no canonical and are noindex error pages.
- URL FORM TRAP: preipo, awraq and akhbar keep their English pages under /en/<property>/ and Arabic under /ar/<property>/, not /<property>/en/. A check that assumes one URL shape reports those as broken when they are correct. Always verify the actual target (200 + self-canonical + reciprocity) instead of constructing the expected URL.

## PENDING (9 Dec 07:34): brands and portfolio hreflang — patches ready, NOT committed
- The parent approved the fix. The 12 patched files are written and verified locally in /tmp/fix:
  brands_ar_index.html, brands_en_index.html, brands_ar_{about,contact,privacy,terms}_index.html, brands_en_{about,contact,privacy,terms}_index.html, portfolio_index.html, portfolio_en_index.html.
- brands is its own repo (msalah3003-blip/brands, served at /brands/ because the repo is named brands). Its pages have NO generator in the repo: the heads come from whatever produced them elsewhere, so a regeneration will drop the hreflang lines again. The generator has to emit them.
- portfolio lives in the hub repo: portfolio/index.html and portfolio/en/index.html.
- Each patch adds three lines right after the canonical: hreflang ar, en, x-default (x-default always the Arabic URL). Portfolio only needed x-default (its ar/en pair was already right).
- BLOCKED BY SPEED, not by the browser: committing through the GitHub web editor costs about 30 s per file (navigate, find the editor, fill, open the dialog, confirm), and a single bash call is capped at 120 s. Two attempts with 4 files per call both hit the cap with zero commits landing. Land them 2 files per call in the next run, and verify each pair is complete before moving to the next one: a one-sided cluster (ar pointing at en, en with nothing) is worse than none.
- After landing: re-run /tmp/audit3.py restricted to the 6 URLs, per the parent's instruction, and confirm the pair is reciprocal both ways.

## ORDER FROM THE PARENT (9 Dec 07:34): adawatik first, brands in its own round later
- "brands قبل adawatik؟ لأ. brands موقع ثانوي و6 صفحات، وadawatik فيه 6 صفحات فاضلة من موقع شغال. اخلص adawatik الأول - الستة الباقيين - وبعدين brands في جولة لوحده." Reason given: if the brands fix is a patch that can be removed, it is worth less than work that is built once.
- So the queue is: adawatik loan, pregnancy, units, vat, words, zakat; then thikaa; then one dedicated round for brands and portfolio (patches already prepared in /tmp/fix).
- The brands hreflang fix must be recorded as a patch, not a repair, in these words: brands has no generator inside its repo, so any regeneration of those pages will drop the hreflang lines again until the generator itself is found and changed. The parent said do not spend time hunting the generator today.
- STILL TO DO when the browser is next available: commit this STATE.md block (it was appended locally after the 07:29 commit, so the repo copy is one block behind).

## PER-PAGE NOTES: adawatik/loan.html (9 Dec 07:49)
- 41 strings, en 9,567 B + patched source 10,398 B, 0 untranslated. en https://msalah3003-blip.github.io/adawatik/en/loan.html , ar https://msalah3003-blip.github.io/adawatik/loan.html . Both app.js?v=2, hreflang pair + x-default checked before publishing.
- The inline calculator script has an English twin: the three validation messages, the four result labels and the flat-rate note. The numbers are untouched: 1,000 EGP minimum, rate 0-100, term 1-360 months, and the annuity formula itself is identical code.
- The currency unit is written EGP on the English page, the same call made on ratio.html, so it cannot be misread as pounds sterling.
- Every figure in the worked example is unchanged: 200,000 EGP, 21% a year, 60 months, monthly rate 0.0175, instalment about 5,411, total about 324,640, interest 124,640. The "flat rate" warning is translated in full, including the point that a flat-rate instalment comes out higher by the same proportion.
- adawatik is 5 of 10: age, bmi, currency, hijri, loan. Remaining: pregnancy, units, vat, words, zakat.

## PER-PAGE NOTES: adawatik/vat.html, words.html, zakat.html (9 Dec 07:57) — adawatik is 10 of 10
- vat: 51 strings, en 10,692 B, ar 11,840 B. Two calculators on one page (VAT add/extract and discount); the English script carries the two validation messages, the VAT result block and the discount block. Kept exactly: 14% default, the worked 1,140 → 1,000 + 140 example (and the point that the tax is NOT 14% of 1,140), the 25% on 500 example, Law 67 of 2016 and eta.gov.eg, 6 December 2026.
- words: 43 strings, en 8,504 B, ar 9,433 B. The counter script has no Arabic literals at all (it only prints numbers), so the English page reuses it unchanged; the only edit was the textarea placeholder, which is an attribute and therefore invisible to extract.py: "اكتب أو الصق النص هنا..." → "Type or paste your text here...". CHECK PLACEHOLDERS BY HAND on every page, they never appear in the string list.
- zakat: 51 strings, en 10,992 B, ar 12,342 B. English script carries the two errors, the nisab line, the reached/below branches and the lunar-year condition. Kept: 20 mithqal = 85 g of 21-carat, 2.5%, the worked example (150,000 − 20,000 against a 527,000 nisab at 6,200/g, needing 397,000 more), Dar al-Ifta and dar-alifta.org, 6 December 2026.
- All six files verified served byte-identical with the correct cluster and app.js?v=2.
- adawatik is COMPLETE: age, bmi, currency, hijri, loan, pregnancy, units, vat, words, zakat, plus the index.

## DONE (9 Dec 08:00): the English adawatik index was linking to the Arabic tools
- /adawatik/en/ linked every tool as /adawatik/<page>.html, i.e. the Arabic page. i18n.js redirects a human back to English from there, so a visitor did not notice, but the link graph from the English index pointed at the Arabic pages and every click cost a redirect hop.
- Rewrote the ten tool links to /adawatik/en/<page>.html in en/index.html. about, contact, privacy and disclaimer stay on the Arabic URLs because no English versions of those four exist yet; that is a separate gap, not something to invent.
- This is the same class of defect as a head that points at the wrong URL: the page is translated, the way into it is not.

## LANGUAGE LAYER COMPLETE (9 Dec 09:10): the legal pages are all bilingual, and the i18n.js loop is fixed
- i18n.js at the hub root (10,648 B) no longer bounces an English browser between /page.html and /en/page.html: rule 2b returns no target when any explicit choice is stored, and rules 2 and 4 carry alreadyThere() plus a 5-second ow_hop session guard. ?lang= is stripped by cleanUrl with a one-shot navigation guarded by ow_q, and a BOOTED flag makes a page that includes the script twice boot once. banner() never stacks a second bar when the page already has .ow-lang.
- Proof is the node test against the SERVED bytes, not a browser run: isBot() catches navigator.webdriver, so an automated browser skips the very rule under test. The parent ruled the node test the only accepted proof.
- simple-science/en/index.html and en/archive.html each carried a duplicate ow-lang nav AND a duplicate i18n.js tag hard-coded in the page (not injected by the script). Removed, plus the rtl bar that wrongly marked العربية as current on an English page. Both verified byte-identical when served. The other 10 simple-science EN pages and 9 sampled pages elsewhere were clean.
- Twenty pages are live in both languages, each pair verified on served bytes (self-canonical, three alternates, reciprocity both ways, x-default to the Arabic, one bar, one i18n.js), Arabic/English bytes: thikaa about 4,755/4,386, contact 3,925/3,782, privacy 4,157/3,958, disclaimer 5,188/4,648; mozakra about 6,766/6,028, contact 5,685/4,996, privacy 6,490/5,576, disclaimer 4,925/4,472; ashum about 6,850/6,200, disclaimer 6,353/5,891, privacy 6,204/5,719; laab about 5,616/5,010, disclaimer 5,216/4,676, privacy 5,236/4,578; akhbar about 5,484/5,236, disclaimer 4,673/5,396; awraq about 5,709/5,310, disclaimer 4,798/5,477; thughrat about 4,407/4,070 and its English home 10,769/8,793.
- Four English indexes had legal links pointing at the Arabic pages (thikaa, mozakra and ashum used ../about.html; awraq and akhbar used absolute /awraq/... and ../../akhbar/...). All now relative to their own English pages.
- CORRECTED SCOPE: oneworld-explained and preipo are English-only sites (lang=en, no Arabic legal pages, /ar/preipo/... 404), so the earlier 33-page estimate was inflated. The real set was 19 legal pages on 7 properties; thughrat's English home was added at the parent's order so its legal page would not be orphaned.
- URL FORM, measured again: thikaa keeps English under /en/ in its own repo; mozakra, laab and ashum under /<property>/en/; akhbar, awraq and thughrat under /en/<property>/. Never construct the expected twin URL - fetch it and check 200 plus self-canonical.
- BUILD METHOD for the web editor (faster than local files): the served HTML lives in the workspace box and cannot reach the tools box, so build in the page itself. execute-js fetches the raw file from raw.githubusercontent.com (CORS is open) plus a template page for the language bar, applies the transform, then focuses .cm-content and runs execCommand selectAll + insertText. Commit with the toolbar Commit changes... button, then the dialog button, both clickable from execute-js. Two traps: never nest await (use Promise.all with .then, or two plain awaits) and avoid backslash-heavy regex literals (use split/join and indexOf).
- raw.githubusercontent.com can lag a second behind a commit: fetch, check the length and canonical, and only then transform. Writing back a stale copy silently reverted the thughrat home canonical once; the served-bytes check caught it.
- STILL PENDING from earlier: the brands and portfolio hreflang patches in /tmp/fix (parent approved, blocked by the 120 s bash cap, land 2 files per call), and thikaa's ten tool pages, which have no English yet.

## LANGUAGE LAYER COMPLETE (9 Dec 09:10): the legal pages are all bilingual, and the i18n.js loop is fixed
- i18n.js at the hub root (10,648 B) no longer bounces an English browser between /page.html and /en/page.html: rule 2b returns no target when any explicit choice is stored, and rules 2 and 4 carry alreadyThere() plus a 5-second ow_hop session guard. ?lang= is stripped by cleanUrl with a one-shot navigation guarded by ow_q, and a BOOTED flag makes a page that includes the script twice boot once. banner() never stacks a second bar when the page already has .ow-lang.
- Proof is the node test against the SERVED bytes, not a browser run: isBot() catches navigator.webdriver, so an automated browser skips the very rule under test. The parent ruled the node test the only accepted proof.
- simple-science/en/index.html and en/archive.html each carried a duplicate ow-lang nav AND a duplicate i18n.js tag hard-coded in the page (not injected by the script). Removed, plus the rtl bar that wrongly marked العربية as current on an English page. Both verified byte-identical when served. The other 10 simple-science EN pages and 9 sampled pages elsewhere were clean.
- Twenty pages are live in both languages, each pair verified on served bytes (self-canonical, three alternates, reciprocity both ways, x-default to the Arabic, one bar, one i18n.js), Arabic/English bytes: thikaa about 4,755/4,386, contact 3,925/3,782, privacy 4,157/3,958, disclaimer 5,188/4,648; mozakra about 6,766/6,028, contact 5,685/4,996, privacy 6,490/5,576, disclaimer 4,925/4,472; ashum about 6,850/6,200, disclaimer 6,353/5,891, privacy 6,204/5,719; laab about 5,616/5,010, disclaimer 5,216/4,676, privacy 5,236/4,578; akhbar about 5,484/5,236, disclaimer 4,673/5,396; awraq about 5,709/5,310, disclaimer 4,798/5,477; thughrat about 4,407/4,070 and its English home 10,769/8,793.
- Four English indexes had legal links pointing at the Arabic pages (thikaa, mozakra and ashum used ../about.html; awraq and akhbar used absolute /awraq/... and ../../akhbar/...). All now relative to their own English pages.
- CORRECTED SCOPE: oneworld-explained and preipo are English-only sites (lang=en, no Arabic legal pages, /ar/preipo/... 404), so the earlier 33-page estimate was inflated. The real set was 19 legal pages on 7 properties; thughrat's English home was added at the parent's order so its legal page would not be orphaned.
- URL FORM, measured again: thikaa keeps English under /en/ in its own repo; mozakra, laab and ashum under /<property>/en/; akhbar, awraq and thughrat under /en/<property>/. Never construct the expected twin URL - fetch it and check 200 plus self-canonical.
- BUILD METHOD for the web editor (faster than local files): the served HTML lives in the workspace box and cannot reach the tools box, so build in the page itself. execute-js fetches the raw file from raw.githubusercontent.com (CORS is open) plus a template page for the language bar, applies the transform, then focuses .cm-content and runs execCommand selectAll + insertText. Commit with the toolbar Commit changes... button, then the dialog button, both clickable from execute-js. Two traps: never nest await (use Promise.all with .then, or two plain awaits) and avoid backslash-heavy regex literals (use split/join and indexOf).
- raw.githubusercontent.com can lag a second behind a commit: fetch, check the length and canonical, and only then transform. Writing back a stale copy silently reverted the thughrat home canonical once; the served-bytes check caught it.
- STILL PENDING from earlier: the brands and portfolio hreflang patches in /tmp/fix (parent approved, blocked by the 120 s bash cap, land 2 files per call), and thikaa's ten tool pages, which have no English yet.
