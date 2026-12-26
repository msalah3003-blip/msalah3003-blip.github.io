# patches for other owners

A-14 does not own these repos (owners.json). These patches add three sibling article links to
every content page, the same block already live on the pages A-14 owns.

They are plain `git diff` output, so apply with `git apply` (not `git am`):

    curl -L -o /tmp/sib.patch https://raw.githubusercontent.com/msalah3003-blip/msalah3003-blip.github.io/main/patches/internal-links-<repo>.patch
    git apply /tmp/sib.patch
    git add -A && git commit -m "internal links: three sibling article links on every content page"

Nothing else changes: one `<div class="siblings">` block before `</body>` on each page, marked with
`<!-- siblings -->` so a second run is a no-op. Measured 26 Dec 2026: simple-science 112 pages,
mystery-puzzles 21, star-stories 12.
