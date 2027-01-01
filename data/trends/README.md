# data/trends — what is here, and what is kept

Everything in this directory is written by `.github/workflows/trends.yml` through
`empire-app/tools/trends-publish.py`. Nothing here is edited by hand.

## Files

| File | What it is |
|---|---|
| `latest.json` | The served feed: the thin copy consumers read — the items plus the keys a reader actually uses. Kept under ~200 KB. |
| `latest-full.json` | The engine's whole payload for the same run (article_candidates, properties, production, handoff, watchlist, dupcheck…). The app build reads this one. |
| `status.json` | `feed_generated_at` and `next_expected_by`. An outside check compares its own clock against the deadline instead of subtracting two timestamps of unknown meaning. |
| `history/<stamp>.json` | One full snapshot per publish. |
| `history.json` | The index of snapshots (last 168 runs). An entry whose file has been pruned carries `snapshot: null`. |
| `topics.json` | The topic ledger: when each topic was first seen, across runs. |

## Retention

**Only the newest 24 snapshots in `history/` are kept. Older ones are deleted automatically on every publish** (`trends-publish.py`: `for f in sorted(...)[:-24]: os.remove`).

This is a retention policy on operational data the pipeline itself produced. It is not the deletion of published content, and it is not a licence to prune anything else: no other file in this repository is deleted automatically, and extending this policy to any other file type is a decision that gets said out loud first.
