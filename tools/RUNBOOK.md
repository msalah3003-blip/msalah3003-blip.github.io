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
