# ala-ras-kol-daqiqa — porting the new renderer into gen.py (Route A)

Applied and tested against the real gen.py from main @ de0ddf23. The patched `gen.py` in this
folder is the complete file; `gen.patch` is the same change as a unified diff against the
original (139 diff lines, four hunks).

## What changed in gen.py

1. **`sys.path` gets `tools/`** (one line after `HERE = ...`), so `render_new` is importable from
   inside the package.
2. **`check_image()` understands local images.** A source without `://` is resolved against
   `HERE/OUTDIR` and validated by magic bytes. Before this, every `img/<slug>-1200.webp` failed
   the image check as `no_url`-ish and the gate blocked every record.
3. **`cmd_build()` renders through `render_new.write_pages()`** instead of `render_page()`:
   article pages, `index.html`, the seven `qism/*/index.html`, `search.html`, `feed.xml`.
   Roundups still go through `render_roundup()`; non-Arabic languages still go through
   `render_page()`. If `render_new` cannot be imported the old renderer runs unchanged, so the
   file degrades instead of breaking.
4. **`index.html` comes from `render_new.home_html()`**, not `render_board()`.
5. **`run_layers()` runs inside `build`**, after the pages are written:
   `make_brand.sh` → `make_fallback.py` → `build_share.py` → `build_seo.py --compose --strict`
   → `check_seo.py` → `verify_stamp.py`. Any failure exits non-zero, so the Action fails and
   nothing is committed. This is the part that matters most: the Action commits exactly what
   `gen.py` writes, so if the share and SEO layers ran anywhere else the commit would carry
   pages with no share block and no SEO head. Layers are skipped when `--outdir` is used
   (preview mode).

The gate, the ledger (`data/published.json`), the live-page downgrade, `data/queue.json`,
`data/status.json`, the two commands and the exit codes are untouched.

## Two bugs found while testing, both fixed here

- **Duplicate meta growth.** `build_share.py` re-serialises the `<head>` with BeautifulSoup, which
  reorders attributes (`<meta content="…" name="description">`). `build_seo.py`'s strip patterns
  were attribute-order dependent, so on every run it failed to remove the block it had written
  the run before and appended another one. Three runs, three copies. Fixed in
  `tools/build_seo.py`: every pattern now matches by attribute name anywhere in the tag, and the
  `hreflang` alternates are stripped by `hreflang=` alone so the RSS `<link rel="alternate">`
  survives.
- **The stamp counted template files as pages.** In the repo, `tools/` lives inside the site
  folder, so `verify_stamp.py` walked `tools/pages_src/*.html` and `tools/brand/*.html` and
  reported "new page that has not passed the SEO layer", blocking every publish. Fixed in
  `tools/verify_stamp.py`: the walk skips `tools`, `docs` and `audio`, the same exclusions
  `build_seo.discover()` already used.
- **Non-deterministic stamp.** `write_stamp()` wrote `built_at = now()`, so the stamp file
  changed on every run and the Action would commit noise. It now records the newest
  `datePublished` instead.

## Proof

Simulated repo (`ala-ras-kol-daqiqa/` with the 28 editorial records, tools/, data/published.json
and a minimal `data/trends/latest.json`):

    python3 ala-ras-kol-daqiqa/gen.py all --feed data/trends/latest.json

- run 1: exit 0, 28 pages, share 56 cards, SEO strict pass, check 0 problems, stamp matches
- run 2: exit 0, **0 HTML files changed** (idempotent)
- `data/status.json`: `state: "ok"`, `state_reason: "الفيد جديد وفي صفحات بتتنشر"`,
  `pages_total: 28`

## Files

    gen.py                 patched, complete
    gen.patch              the same as a unified diff
    tools/render.py        the template engine (article, home, qism, search, feed)
    tools/render_new.py    the adapter gen.py calls
    tools/build_seo.py     patched (order-agnostic MANAGED, deterministic stamp)
    tools/verify_stamp.py  patched (skips tools/docs/audio)
    tools/build_share.py   patched (--force-render; skips cards that already exist)
    tools/make_fallback.py the designed no-licence panel
    tools/images.py        picture desk: licence filter, watermark/overlay rejection, 4-tier rule
    tools/fetch.py, cluster.py, brief.py, publish.py, cycle.py, sources.json
                           the writing desk's inputs and the local cycle
    tools/from_editorial.py, to_editorial.py, extract.py
                           editorial records ⇄ content.json
    tools/assets/          share.css, share.js (build_share needs them beside it)

## Still open

- The workflow does not need to change: `gen.py all` now does the whole chain. If you would
  rather the layers were a separate step, tell me and I will move them, but then the commit
  must happen after that step, not after `gen.py`.
- Blogger is not wired yet: same story, same hour, de-indexed copy.
- Full-site hourly verification of both hosts (linkcheck extended to Blogger) is not wired yet.
