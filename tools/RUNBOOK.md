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
