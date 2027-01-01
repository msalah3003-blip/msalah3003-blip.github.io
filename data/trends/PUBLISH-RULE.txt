# Rule for everyone who writes to this repository

This branch has more than one automated writer. On 2026-12-12 that cost three rejected pushes in one
publish and one commit that was destroyed after it was made.

**The rule, for every writer:**

1. **Never `git reset --hard` and never clean the whole tree.** Fetch, then rebase onto `origin/main`.
   A reset throws away commits other writers made; a whole-tree clean deletes files other writers are
   working on.
2. **Restore only the files you write.** If a previous run left them dirty, check out those paths by
   name — not the tree.
3. **Clean only your own directories.** This publisher writes `empire-app/data/` and `data/trends/`, so
   that is the only place it cleans.
4. **On a rejected push:** fetch, rebase, push again. Do not force, and do not reset. The one
   exception, and its reason: the trends workflow's commit step does `git reset --hard origin/main`
   after a rejected push, which this rule forbids in general, but that reset discards only the commit
   it made seconds earlier on top of a head it had just fetched and then rebuilds only its own two
   directories, so there is no other writer's work in the tree for it to destroy.
5. **Commit before you publish.** Anything left uncommitted in this tree is at the mercy of the next
   writer, and files that arrive from another machine (such as the production line's
   `row-outcomes.jsonl`) must be committed by whoever receives them, or they disappear.

**Writers seen on this branch on 2026-12-12:** `one-world publisher`, `gapscan`, `trend-engine`,
`compliance-line`, and the owner's own account.

The trend publisher (`/downloads/trend-app-publish.sh`) follows this rule since 2026-12-12: fetch,
rebase, restore its own four files, clean `empire-app/data` and `data/trends` only.
