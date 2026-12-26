# patches for other owners

A-14 does not own these repos (owners.json). These patches add three sibling article links to
every content page, the same block already live on the pages A-14 owns. Apply on the current main:

    git am patches/internal-links-<repo>.patch

Nothing else changes: one `<div class="siblings">` block before `</body>` on each page, marked with
`<!-- siblings -->` so a second run is a no-op. Measured 26 Dec 2026: simple-science 112 pages,
mystery-puzzles 21, star-stories 12.
