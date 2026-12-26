# BUILD.md — how this site is published

**The publishing source is the `gh-pages` branch.** GitHub Pages serves `gh-pages` / (root).
The `Deploy to GitHub Pages` Actions workflow is **disabled on purpose** (2026-12-26): it ran
`.github/strip_ads.py` on the artifact and removed the owner's ads on every deploy.
Nothing publishes from `main` any more. **A change on `main` is not live until `gh-pages` is rebuilt.**

## Rebuild and publish

Run from a clone of this repo, on `main`:

```bash
git fetch origin main && git reset --hard origin/main

# 1. alternate tags on every page (best effort, may warn)
python3 .github/lang_guard.py

# 2. the workstreams section, if the sources are present
if [ -f coordination/TRACKS.md ]; then cp coordination/TRACKS.md _src/TRACKS.md; fi
if [ -f .github/tracks.py ] && [ -f _src/TRACKS.md ]; then python3 .github/tracks.py; fi

# 3. stage the artifact — copy the `run:` block of the step
#    "Stage site files" in .github/workflows/pages.yml and run it here.
#    (It is an rsync of the repo into _site/ with the excludes that keep internal
#     material off the site. Keep it in one place: the workflow file.)

# 4. internal links index (rebuilds /all-pages*.html and the section lists)
python3 .github/internal_links.py _site --report

# 5. the two things the guards enforce, done by hand outside Actions
rm -rf _site/coordination
rm -f _site/sites*.txt
touch _site/.nojekyll
```

Then publish the artifact on top of `gh-pages`:

```bash
git fetch origin gh-pages
git checkout -B gh-pages origin/gh-pages
rsync -a --delete --exclude='.git' --exclude='_site' _site/ ./
git add -A && git commit -m "publish: rebuild from main <sha>"
git push origin gh-pages
```

**Never run `.github/strip_ads.py`.** It removes the owner's ads (Adsterra) from the artifact.

## What the site must look like after a build

- Every content page carries **3 Adsterra banner units** (728x90, 300x250, 728x90), inline in
  their own space. No floating, fixed or sticky ad elements.
- `/coordination/` must be **404** (the board is not published; it stays in the repo).
- `/all-pages.html` plus its paginated siblings index the whole site, and every page carries the
  `كل صفحات الموقع (N)` footer link.
- Measure live, not from the repo: `curl -s https://msalah3003-blip.github.io/darak/ | grep -o atOptions | wc -l`
  (count with `grep -o`, not `grep -c`: the ad scripts sit on one line).
