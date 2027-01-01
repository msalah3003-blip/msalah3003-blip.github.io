# ala-ras engine — state (updated 2026-12-24 12:31 EET)

## Where things live (workspace box, persists)
- `/workspace/ala/site` — 28-page working build, all gates green
- `/workspace/ala/src/editorial/*.json` — 28 canonical records (gen.py schema)
- `/workspace/ala/src/content.json` — derived by `tools/from_editorial.py`, read by `tools/render.py`
- `/workspace/ala/tools/` — pipeline (fetch, cluster, brief, images, publish, render, render_new, cycle,
  verify_site, blogger, make_fallback, build_seo, check_seo, verify_stamp, build_share, linkcheck)
- `/workspace/ala/data/` — items.json, queue.json, briefs/, image-rejections.jsonl, breakouts.jsonl, blogger.json
- `/workspace/ala/out/` — cycles/*.json, verify.json, blogger/*.json
- `/downloads/ala-ras-engine.zip` — DELIVERED: patched gen.py, gen.patch, tools/, README-PORT.md
- Hourly wake: `wakeschedule-01MAKSAVKNBQG2G6Q5487MGKSS` (60 min, breakout exception in prompt)

## cycle.py steps (all required unless noted)
render → brand → fallback panel → build_share → build_seo --compose --strict → check_seo →
verify_stamp → verify_site → local serve check. `--live` adds the published host, `--blogger` adds
Blogger publish (payload built, publish needs credentials; missing keys are reported once and do not
fail the cycle) and Blogger verification (429 = warning, stops).

## Gates: last run 42 pages, 0 problems, stamp matches, verify_site 0 problems, serve check 6/6.

## Bugs fixed (must ship with the patch)
1. build_seo MANAGED patterns were attribute-order dependent → duplicate meta growth each run.
2. verify_stamp counted tools/**/*.html as unpublished pages → blocked every publish.
3. write_stamp non-deterministic → noise commits. Now newest datePublished; 2nd run = 0 HTML changes.
4. Local build had 8 copies of each meta from pre-fix runs; caught by verify_site, cleaned by
   `render.py --force` + one cycle.

## Image rule
4 tiers (same-event ≤21 days → neutral place frame with dated "صورة توضيحية" credit → designed
fallback panel → nothing), overlay rejection (metadata + corner OCR + edge density, logged),
brightness floor 70/255 (`img_lum_floor`).

## Deploy state (12:44 EET)
- Deploy LANDED: live sitemap 41 URLs, all 200; share.css, share-cards.html, img/*.webp all 200.
- verify_site --live: 41 pages, 0 problems. Site is healthy.
- ala-ras-kol-daqiqa Action run 51567628364 FAILED at 10:40:09Z at the build step. Cause reproduced:
  make_fallback.py needs Pillow (and build_share.py needs beautifulsoup4); neither is on the runner,
  the layer exits 1, and a layer failure stops the build. Logs are 403 (needs admin), so this is a
  reproduction, not a log quote.
- Fix written and delivered (ala-ras-engine-fix.zip): run_layers now tries pip install for bs4/PIL,
  and skips those two layers with a loud warning if they cannot be installed. Verified both paths
  (installed → all layers ok; blocked → exit 0 with skips). Waiting for the deploy agent to apply it.
- Wake wakeschedule-01MAKTD6MVXA2FZKG87W01CNES checks every 12 min for the fix landing + the next run.

## Live defects fixed (12:49 EET) — fix2 delivered
- Card/lead images fell back to the panel on the live site: render.py looked up the site path through a
  module global that gen.py never sets. Now the site dir is threaded through card/card_grid/lead_block.
  Local front page: 23 <img>, 0 fallback panels.
- Empty section pages: not published, not in nav, not in sitemap; stale empty section files removed.
- Branded Arabic 404 added (noindex, out of sitemap; check_seo now skips noindex pages in sitemap coverage).
- Old-design `starship-flight-16-ship-catch/en/index.html` deadlock: the run that would delete it is the run
  it fails. gen.py now prunes unknown page dirs and stale language subdirs BEFORE the SEO layer. No workflow
  references ala-ras (all 30 checked), so nothing re-adds it.
- Delivered: ala-ras-engine-fix2.zip (gen.py + gen.patch + render.py + check_seo.py + seo.json).
- Local: 43 pages, 0 problems, stamp matches, verify_site 0 problems, serve 6/6.

## Image provenance pass (12:56 EET) — the last image tuning
- audit_images.py: 23 of 28 failed. Only 1 was a poster; 22 were publisher images (credit «صورة الناشر»)
  that my to_editorial converter had mislabelled "wikimedia-commons". Provenance is now check #1.
- Rule: free licence only (CC0/PD/CC BY/CC BY-SA) and no publisher credit; not-a-photograph signals
  (flat regions, whole-frame OCR text block, saturation+flat, social dims) reject on 2 signals or 1 hard;
  relevance guard on place frames (Commons title/categories must mention the searched place); else the panel.
- Re-picked 23 from Commons: 12 CC BY-SA, 5 PD, 2 CC BY, 9 designed panels. Audit now 0/28 failing.
- images.py gained --force-fallback; cycle green (43 pages, 0 problems).

## Per-story typographic cards (12:57 EET)
- tools/story_card.py: one 1200x800 card per photo-less story in the site's Arabic face (kicker, headline
  auto-sized 68/58/50/44px, dek, date, faint ع, small «بطاقة مصممة» line) → img/<slug>-400/800/1200.webp.
- Share cards and og regenerate from it automatically (stale ones deleted and re-rendered to prove it).
- images.py draws the story card at pick time; the generic panel is only the no-Chrome fallback.
- 9 stories on cards: 12 CC BY-SA, 5 PD, 2 CC BY, 9 designed. Audit 0/28. Cycle green (43 pages).

## Apply package delivered (12:58 EET)
- /downloads/ala-ras-apply.zip — 203 files: story_card.py, images.py, make_fallback.py, audit_images.py,
  verify_site.py, blogger.py + 27 editorial records + their img/share/og files + APPLY.md (path→path table).
- render.py, check_seo.py, gen.py deliberately excluded (repo already identical / already applied).
- Hezbollah story record excluded on purpose: new content goes through the cycle, not a fix package.
- Local green before packing: 43 pages, 0 problems, stamp matches, verify_site 0, serve 6/6.

## Hourly cycle 13:00 EET (2026-12-24)
- Gate: yes. c006 Turkey/S-400 — 3 domains (العربي الجديد 12:52, سكاي نيوز 12:43, القدس العربي 11:29), newest 8 min,
  not published. No breakout fired (no cluster had breakout=true; data/breakouts.jsonl still absent = no fires).
- Published locally: turkey-s400-ownership-transfer. Angle: «التخلص» = transfer of ownership, not dismantling;
  buyer unnamed, Moscow's consent missing, so the bottleneck moved from Washington to Moscow.
  Image: designed typographic card (no free-licence photo passed audit) → 10 card stories of 29.
- publish.py first rejected it: dek 238 chars (limit 110–165). Rewritten to 156 and republished. 29 records.
- Gates: 44 pages local, 0 problems, 2 warnings (short meta descriptions on search.html/share-cards.html),
  stamp matches, verify_site local 44 / GitHub 41 / Blogger 19 (429 at blog-post.html, check stopped), serve 6/6.
- LIVE GAP: both new stories 404 on the live host — they are not in the repo (editorial/ there has 28, local 29
  plus hezbollah = 30 local-only pages). I do not push.
- /downloads/ala-ras-content.zip — 14 files: hezbollah + turkey records, 3 hero widths each, 2 share cards, og,
  APPLY.md. Content only; no engine file. Built by tools/make_content_zip.py (compares against the repo listing).
- Design note for main: a typographic card repeats the headline that is already the page h1 / lead headline,
  so the lead slot shows it twice side by side. Pre-existing for all card stories; not changed.

## Gate drift fixed (13:17 EET) — the local cycle now runs the repo's gate
- Root cause: the repo gates records in gen.py gate_record(), which reads QUOTE_AUDIT built by
  quotecheck.py. My local loop ran neither; it ran publish.py's length/structure checks only.
  Two different gates, both printing green. No disabled flag, no second copy: the audit was absent.
- Ported tools/quotecheck.py (repo file, paths → src/editorial, data/quote-audit.json).
- New tools/gate_quotes.py: runs it and exits 1 on NOT_FOUND / unverified_fetch / BODY_OVERLAP.
- cycle.py step 1 is now «بوّابة الاقتباس». A cycle cannot go green with an unpublishable record.
- Rewrites: turkey body overlap 17 → 0, quote re-cited to القدس العربي → verbatim;
  hezbollah 21 → 19 → 0 (two passes); starship quote declared translated (Arabic over an English
  space.com page) with translation_of to the same cited URL.
- Now: 58 checks, 0 problems; cycle 44 pages, 0 SEO, stamp matches, verify_site 0, serve 6/6.

## Picture desk (13:16 EET) — 10 of 10 now carry a real photo
- tools/image_hunt.py: tiers same_event → subject → place; per-story must-list of core terms;
  every attempt logged to data/image-hunt/<slug>.json (query, candidates, rejections, winner).
- First pass produced four clean-but-wrong picks (V-1 missile for S-400, Alexandria Virginia library,
  Cairo Georgia traffic sign, Colombian MFO officer). Relevance now requires a core subject term.
- Openverse is throttled without a registered key; Flickr CC needs a key. Official press pages not
  started yet — that is the next widening, best for statement stories.
- Sisi portrait verified by name from the file description (Kremlin.ru, CC BY 4.0); caption fixed
  (it had taken the story label, not the picture's subject). Retinal plate still to replace.

## Caption bug fixed + audit (13:19 EET)
- Code: images.caption_from() builds a caption only from the picture's own title/date/artist/licence,
  empty if the picture has none. render.py no longer falls back to the article headline.
- Live audit (tools/caption_audit.py --source repo): 19 label-built captions, 10 bands, 1 ok.
  Two live captions literally read «صورة توضيحية لـصورة توضيحية».
- BIGGER: 11 live pages carry a photo that is not the story's subject — nebula for starship and musk,
  Polish theatre stage for Mounir and Sherine, Hungarian Parliament for Gaza children, Atari controller
  for GTA6, Astrakhan Stock Exchange for EGX30 and the biotech-lab story, Italian cooling vents for five
  AI stories, Serbian stadium for ahli-nassr. Waiting on main: band or re-pick.
- Sisi pushed: 7 files via tools/push_files.py (contents API, one commit per file), token from
  tools vault write-file read inside the command and shredded after. Deploy run queued.
- For the loop: use the git trees API to make one commit instead of seven.

## Push mechanics (learned)
- The vault file lands at a WORKSPACE path (/home/sandbox/.vault/...), not in the tools sandbox.
- Push from the workspace box with curl/python; token via $(cat "$ALA_TOKEN_FILE"); shred after.

## Band swap + publish mechanism (13:26 EET)
- 14 records on the typographic band (headline + section + ع + date), sensitive two first.
  One commit 08aa7a84d3, 98 files, git trees API. Token from the vault, shredded after.
- The repo build DID rewrite those pages: commit 74fa4988 changed 23 files including 8 story pages.
  The live page is stale because Pages serves a snapshot stamped 11:23:37Z (before the build commit),
  x-origin-cache HIT, max-age 600, expires 11:35:44Z. Publish lag, not ledger, not the build.
- Hard image gate added: tools/gate_images.py = cycle step 2. A photo needs its own Commons title,
  description or categories to name the record's curated img_subject_must terms; bands always pass;
  a photo with no curated terms fails. Title+description alone missed the Cairo/Egypt case; categories
  settle it. 29 images, 0 problems.
- Wake wakeschedule-01MAKWT1G83B61C907MP8XRGBH (one-shot 13:37) re-checks the two sensitive live pages.
- Still open: subject-first re-pick for the 14; enforce record+ledger in one commit in the push helper.

## RUNBOOK — rules learned the hard way (read before diagnosing anything)
1. **A page is not verifiable for ten minutes after a push.** This host serves HTML with
   `cache-control: max-age=600` and `x-origin-cache: HIT`, so the live URL can keep serving a
   snapshot taken *before* the build commit even while the workflow is green. A stale live page in
   that window is not a broken build. Wait out the window, then fetch.
2. **Never call a page live on a green workflow.** Fetch it and quote what it says. Compare against
   `raw.githubusercontent.com/.../main/...` in the same command: if the raw file has the change and
   the live URL does not, it is the publish/cache, not the build.
3. **A record and its ledger row move in one commit.** A record without its ledger row is a silent
   no-op for anything keyed on the ledger. (Was not the cause of the 13:22 stale-page case, but it is
   the rule.)
4. **The local cycle and the repo must run the same gates.** The repo's gate is gen.py `gate_record()`
   fed by `quotecheck.py`. Local `tools/gate_quotes.py` and `tools/gate_images.py` are cycle steps 1
   and 2 for exactly this reason. A green local build against a weaker gate is worse than a red one.
5. **A picture needs its own subject.** `tools/gate_images.py`: the file's Commons title, description
   or categories must name the record's curated `img_subject_must` terms. Title and description alone
   are not enough (the Cairo traffic photo only proves Egypt through its categories), and a photo with
   no curated terms fails. Bands always pass.
6. **A caption is built from the picture, never from the story.** `images.caption_from()`; if the
   picture has no title and no author, there is no caption.
7. **One door into the repo: `tools/push_and_verify.sh`.** It writes the files with the git trees
   API (`tools/push_tree.py`), dispatches the build, and schedules the live check for after the
   cache window — one action, three steps, nothing can land unbuilt. The workflow only builds by
   itself on `data/trends/latest.json` and `ala-ras-kol-daqiqa/editorial/**`; a push to `tools/`,
   `img/`, `share/` or `style.css` is a silent no-op for the site unless the build is dispatched.
   Token from the vault, read inside the command, shredded after. Never write to the repo another way.
8. **A two- or three-letter subject term never passes.** «GTA» matched a category on a bike rack at Grand Army Plaza. Spell the subject out («grand theft auto»); the gate cannot tell an acronym from a coincidence.
9. **A picture of the right subject at the wrong moment is still a wrong picture** unless the caption's first words say which moment it is (flight number, date, «ليست لحظة…»). If the caption reads like a generic credit, cut the picture and keep the band.

## Motion merge (13:50 EET) — integrated locally, not pushed
- site/: app.js, motion.js added; the three motion CSS blocks appended to style.css (not regenerated
  by the renderer, so the append survives cycles).
- render.py: head snippet before the stylesheet, app.js+motion.js before </body>, .w>.wi masks on the
  article h1, data-reveal on cards + hero figure, view-transition-name vt-<slug> / vtt-<slug>.
- Headless reports prefers-reduced-motion:reduce, so the reveal cannot be observed there. Verified by
  forcing html.mo in a copy: html ends up «mo ready», content visible. Added a fail-safe in the head
  snippet: after 1.6s any [data-reveal] without .in gets it, so no block can stay invisible if app.js
  never runs.
- data.html deliberately NOT in the site yet: it needs a nav entry and a sitemap line or check_seo
  rejects it (45 pages, 1 problem). Goes in with that work, not with the merge.
- tools/pictures deleted from the repo (commit bf6a39e792) + chain.json cleaned (a28aaafe87).
- Gates: quote 58/0, images 29/0, 44 pages 0 SEO, stamp matches, verify_site 0, serve 6/6.
- Screenshots: /downloads/motion-{home,article,section}-{1440,390}-{before,after}.png

## Band redesign + retina + mask fix (13:55 EET)
- story_card.py redrawn: double frame, hatch filling the frame, large ع as a real mark, section +
  brand + date + «لوحة مصممة — بدون صورة مرخّصة», and NO story text (at card size it was illegible
  and read as a broken thumbnail). 13 records redrawn.
- The package's word-rise targets `.ahead h1 .wi`; our markup is `.post h1`. Added the same animation
  on `.post h1 .wi`, `.lead h1 .wi`, `.secblk h2 .wi` (tools/motion_ourmarkup.css appended) or the masks
  would have been inert.
- Reveal frames cannot be captured in headless (prefers-reduced-motion: reduce → identical frames).
  tools/reveal_states.py pins opacity/translate/clip-path at 0/35/70/100% on the real page instead.
- ai-eye: no clean licensed retina photo found; the annotated clinical figure is gone, the record is on
  the plate. "fundus" matched a Prague film studio's backdrop (Latin for base) → subject terms tightened.
- Gates: quote 58/0, images 29/0, 44 pages 0 SEO, stamp matches, verify_site 0, serve 6/6. Not pushed.

## Free stock tier wired (14:09 EET) — waiting on the three vault keys
- tools/stock.py: Pexels, Unsplash, Pixabay against their documented endpoints; candidates carry the
  photo's own metadata (Pexels alt, Unsplash description+tags, Pixabay tags) as the subject blob.
- image_hunt tier order is now same_event → subject → place → stock → plate; the stock tier runs the
  same must-term test and the same probe.
- gate_images accepts the three stock licences as free-for-commercial and checks the subject against
  the record's credit/alt instead of a Commons page.
- tools/stock_hunt.sh reads «Pexels API key», «Unsplash API key», «Pixabay API key» from the vault inside
  the command, runs the desk, shreds on exit; a missing item is reported, not fatal (tested).
- Split now 17 photo / 13 plate of 30: Nadella's Commons portrait (MS-Exec-Nadella-Satya-2017-08-31-22-2,
  CC BY-SA 4.0) was missed by an earlier pass and passes the gate.
- The 13 plates and why each one has no free photograph:
  ahli-nassr (1976 final), ai-eye (clinic procedure), ai-lab-equipment (named company), egx30 (the exchange),
  gta6 (named game), gulf-ai-datacenters (specific projects), musk (named person), openai-codex and
  openai-eim1 (named company), roblox (named company), starship (specific flight), sudan (named army/general),
  unicef-gaza (children in a current war).

## Motion renderer fix + picture treatment (14:17 EET)
- WHY MOTION WAS NOT LIVE: gen.py imports render_new, and render_new wraps tools/render.py — the real
  page renderer. Patching gen.py's templates changed almost nothing. tools/render.py + story_card.py +
  images.py + motion_ourmarkup.css pushed in a333f90940; verify on the live page after the cache window.
- tools/treat.py: 3:2 crop around a focus point, then one tone (contrast +4%, saturation −6%, 7% warm).
  The licence door is INSIDE treat(): refuses NC/ND, ©, «صورة الناشر», all-rights-reserved, and anything
  not CC0/PD/CC BY/CC BY-SA/Pexels/Unsplash/Pixabay. A publisher's photo can never reach treatment.
  Attribution untouched.
- tools/retreat.py re-downloads each original from Commons and re-treats: 17 treated, 0 refused.
  Pushed 5412815f76 (102 files).
- Wake wakeschedule-01MAKZRGGWBX7FB3Z4JZ4TD7VD (14:30) verifies the motion hooks on the live page.

## Open
1. Deploy not visible: live site still the old build (16 sitemap URLs, 15 cards) as of 12:31 EET.
   Watch `/repos/msalah3003-blip/msalah3003-blip.github.io/actions/runs`; when the push lands, run
   `tools/verify_site.py --live --blogger` and confirm the next trend-feed Action does not break the site.
2. Blogger publish needs `BLOGGER_BLOG_ID` + `BLOGGER_ACCESS_TOKEN` (OAuth, scope blogger). Without them
   every post is built in out/blogger/ and waits. This is the only thing blocking "both hosts, same hour".
3. Nothing has been pushed from here; gh is unauthenticated.

## Next action
Poll the live host + Actions API for the deploy; verify after it lands. Report the Blogger credential gap.

## Runbook — الفخ اللي وقعنا فيه تلات مرات في يوم واحد (15:20 EET)
كل مرة كان الشكل مختلف والسبب واحد: **كاتبين، ورقمين، وكل واحد شايف إنه صح.**
1. **ديسكين بيكتبوا نفس السجلات.** الحل: الدورة بتكتب editorial/ وبس، والبناء بيقرا منها.
2. **محرّكين للصفحات.** gen.py عنده قوالبه، والماركب الحقيقي في tools/render.py — وباتش على
   قوالب gen.py مش بيوصل للصفحة. الحل: render_new → render_design، وستايل واحد وماركب واحد.
3. **زنادين للبناء.** الوركفلو بيبني لوحده على data/trends/latest.json و editorial/** بس؛ أي دفع
   لـtools/ أو img/ أو style.css مش بيبني حاجة. والحالة الأوحش: `gen.py all` كان بيشغّل sources
   الأول، فيعيد اشتقاق المرشحين من الفيد ويبني منهم بدل ما يبني اللي الدورة كتبته — فبقى فيه
   رأي تاني في «مين ينشر»، والعداد قال 16 والخريطة قالت 28.
   الحل: `tools/push_and_verify.sh` هو الباب الوحيد (ملفات + dispatch + تحقق بعد الكاش)،
   والوركفلو بقى `gen.py build` (يقرا editorial/ وبس)، وstatus.json بيتكتب قبل الكوميت.
**القاعدة:** لو رقمين بيوصفوا نفس الحاجة، فيه كاتبين. واحد بس يكتب، والتاني يقرا.

## الطول: الباني عنده حد أدنى 1000 حرف (15:20 EET)
14 سجل مكتوبين قبل القاعدة (590–900 حرف) الباني بيرفضهم، فصفحاتهم فضلت قديمة والعداد مختلف عن
الخريطة. القرار: **مفيش حذف** (404 أسوأ من صفحة رقيقة)، والصفحات بتفضل حيّة، والـ14 على رأس
قائمة الشغل للتوسيع، وtools/gate_depth.py بقى بوّابة في الدورة: أي سجل جديد تحت الحد بيوقف الجولة،
والـ14 اسمهم في MIGRATION وبينزلوا منها واحد واحد وهما بيتوسّعوا.

**الفحص اليومي بيعيش على طول ما الوكيل ده عايش:** جدول الـ05:30 هو wake على الوكيل (cron على المنصة)،
مش GitHub Action — الوركفلو بيقول إن الـcron في الريبو بيوصل 4% من المواعيد. يعني لو حد مسح الوكيل
ده، الفحص اليومي بيموت معاه والموقع مش هيطوّر نفسه. السطر ده مكتوب هنا عشان محدش يمسحه وهو فاكر
إن الموقع بيدير نفسه.
