# Landing pages runbook

## Article sections
- Builder: `tools/rebuild_articles.py` in `msalah3003-blip/msalah3003-blip.github.io`.
- Run: `python3 rebuild_articles.py --out /tmp/landing_out` (needs network; run in the workspace box).
- It prints `unchanged` or `updated -> <path>` per page. Upload only the updated files.
- Page-to-blog mapping lives in the script's `PAGES` dict. `oneworld-explained` uses `list` mode (plain list, Arabic edition on an English page); the other nine use `arts` (card list).
- Weekly wake: Sunday 10:00 Cairo, uploads only what the script reports as changed.

## GitHub web editor: creating a new file
Known bug hit twice on this repo: putting a path in the *File name* field of `/new/main/<dir>/`
creates a nested tree (`tools/rebuild_articles.py/tools/tools/...`).

Workaround:
1. Navigate to `/new/main/<dir>` (no filename in the URL) and put **only the basename** in *File name*.
2. After the commit, read the tree back (`tools github get-file-content --path <dir> --json`; the error
   text lists the directory contents) instead of trusting the page you landed on.
3. To delete a stray file, use `/<owner>/<repo>/delete/main/<path>`, click *Commit changes...*, then the
   dialog's *Commit changes*. Empty directories disappear on their own.

## Commit mechanics that work
- Editor textbox: `textbox "Editing <file> file contents"` ref, filled with `--value-file`.
- The commit button is enabled only when the fill registered; a disabled button means the fill missed.
- Click the toolbar *Commit changes...* and the dialog's *Commit changes* by their bounding-box centres
  (`click-at --css-pixels`), not by ref.
- Verify with `current-url` ending in `blob/main/<file>`, then check the served page with a cache-buster.

## Pageviews (tools/pageviews.py)
- Blogger exposes pageviews only as three windows: `7DAYS`, `30DAYS`, `all`. There is no daily series, so a trend can only come from storing a snapshot each day. That is what this script does.
- Run: `python3 tools/pageviews.py` with `BLOGGER_TOKEN` in the environment, or `--token-file PATH`. `--dry-run` only resolves blog ids.
- Blog ids are read from the public feeds, so resolving them needs no token; the snapshot does.
- Writes `data/pageviews/blogs.json`, `history.json` (one entry per blog per date) and `latest.json` (newest snapshot plus network totals).
- With no token it records nothing, says so, and exits 0: a missing credential must never fail the daily job, and no number is invented.
- `refresh_counts.py` calls it at the end of every run and stages `data/pageviews`, so the existing daily workflow commits the snapshot in the same commit as the counts.
- The API scope is `https://www.googleapis.com/auth/blogger`, the same one posting needs, so any token that can publish can read pageviews.

## Cloudflare Web Analytics (tools/analytics_beacon.py, tools/analytics_read.py)
- Prepared, not installed. Needs a Cloudflare account and one site token, which is a decision, not a task.
- `analytics_beacon.py --check` reports which pages carry the beacon; `--token-file PATH --apply` inserts it before `</body>` on every page that lacks it, idempotently. One property covers the whole hostname, so the hub, preipo, ashum, awraq, akhbar, portfolio, empire-app and videos are one site. The other repos under the same hostname need the same line added in their own trees.
- `analytics_read.py --dry-run` prints the GraphQL query; with CF_API_TOKEN (Account Analytics Read) and CF_ACCOUNT_ID it writes data/analytics/latest.json and prints per-site and total page loads.
- Cookieless and consent-free, but blocked by some ad-blockers: the figure is page loads, undercounted, and never a count of people. Never add it to the Blogger pageviews total without labelling both sources.

## Counting what a site actually has
Two false defect reports in one day (8 Dec 2026) came from counting the wrong thing, not from a broken site:
- `/trends/latest.json` reported 404: the path was guessed. The page fetches `../data/trends/latest.json`, which is `https://msalah3003-blip.github.io/data/trends/latest.json` and returns 200.
- `/simple-science/` reported empty: its index builds the cards in JavaScript, so the raw HTML has no `.html` links to count. The repo has fifteen article pages, all live.

Method, before reporting a site missing, empty or broken:
1. Read the path the page itself fetches, not the path you expect it to fetch.
2. For a JS-built index, count from the repo or from a rendered page, never from `grep href` on the raw HTML.
3. Count matches, not lines: `grep -c '<loc>'` on a single-line sitemap returns 1 for any number of URLs.
4. A missing sitemap is not a missing site. Open the pages.
5. Say which of the two you did. "I counted the repo" and "I read the page" are different claims.

## Who writes which file (measured 2026-12-08)
Read this before hand-editing a page, and again before deciding a page "broke".
- `index.html`, `en/index.html`: `tools/hub_cards.py` rewrites the hub card rows, and
  `.github/workflows/refresh-counts.yml` rewrites the published counts every day at 07:17 Cairo
  and commits the result itself.
- `portfolio/index.html`, `portfolio/en/index.html`, the two CV PDFs: the same counts job owns
  the figures on all four.
- `shop/sitemap.xml`, `shop/robots.txt`: generated by `shop/_src/build.py` from `list(PAGES)`.
  Hand-written pages under `shop/ar/` are named explicitly in `AR_ONLY` (since abba273); add a
  hand-written shop page there or the next build drops it from the sitemap.
- `properties/index.html`, `akhbar/`, `namazij/`: written only by our own build scripts.
- Root `sitemap.xml`: no generator in the repo. Hand-maintained.

Rule that came out of the shop sitemap: **if a rebuild can undo a hand repair, the repair is not
done.** Fix the generator, not the output. And keep pushes off 07:00-08:00 Cairo, when the counts
job pushes.
