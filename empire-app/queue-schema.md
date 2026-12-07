# queue.json - schema `empire.queue/1`

One row per account for the app's queue screen. Read by the app from the server
route first (`GET /api/ctl/queue`), then from the published file.

Published at: `empire-app/data/queue-96d876d33df4a5694f901ea85c172fdf.json`
Full URL: https://msalah3003-blip.github.io/empire-app/data/queue-96d876d33df4a5694f901ea85c172fdf.json

## Top level

| field | type | notes |
|---|---|---|
| `schema` | string | always `empire.queue/1` |
| `generated_at` | ISO8601 with offset | when this file was written |
| `stale_after_minutes` | int | default `1440`; a row read longer ago than this is silent |
| `note` | string or null | optional one-line Arabic note shown at the top |
| `accounts` | array | account objects, below |
| `platforms` | object | keyed by platform id, rollup below |

## Account object

| field | type | notes |
|---|---|---|
| `id` | string, required | the queue's own stable key for the account. It never changes between writes, and it is not derived from any other file |
| `earnings_property` | string or null | optional. When present it is the `property` string in `earnings.json`, which is how a queue row joins to a metrics row. Absent means this account has no earnings rows, which is normal and is not an error |
| `name` | string, required | display name |
| `platform` | string, required | `youtube`, `facebook`, `instagram`, `tiktok`, `bluesky`, `telegram`, `x`, `linkedin`, `pinterest`, `tumblr`, `mastodon`, `wordpress`, `blogger`, `adsense`, `affiliate`, `other`. Blogs are `blogger` or `wordpress`; `other` is only for something that fits nothing above, and an unknown value renders as its raw text |
| `url` | string or null | the account's own page |
| `mode` | string, required | `api` (unattended, official API), `browser` (daily browser line), `manual` (waiting on him), `unknown` (no line has declared it yet) |
| `read_at` | ISO8601 or null | when a line last read this account's queue; null = never read |
| `next` | object or null | null means nothing is queued |
| `last` | object or null | the last thing that actually published |
| `note` | string or null | optional short Arabic reason shown under the row |
| `last_state` | string or null | `published`, `empty` (checked, nothing published) or `unread` (checked, could not see). Absent means unknown |
| `last_reason` | string or null | the line's own words for an `empty` or `unread` last |
| `next_state` | string or null | `queued`, `empty` (checked, nothing queued) or `unread` (checked, could not see the queue). Absent means unknown |
| `next_reason` | string or null | the line's own words for an `empty` or `unread` next |
| `followers` | object or null | optional. `{value, read_at, source, note}`. `value` is an integer or null, `read_at` is when the line read it, `source` is how the line read it (its own words), `note` is why a null could not be read. A value without `read_at` is not shown, and a null never becomes a zero |

### `next`
| field | type | notes |
|---|---|---|
| `title` | string | what is next, one short line |
| `at` | ISO8601 or null | when it is due; null = not scheduled |
| `read_at` | ISO8601, required | when this `next` was read - **without it the `next` is dropped** |
| `state` | string | `queued`, `waiting_approval`, `blocked` |
| `url` | string or null | where the queued item will live. A queued item without one is a post with nowhere to go and the screen says so instead of showing it ready |

### `last`
| field | type | notes |
|---|---|---|
| `title` | string | what published |
| `url` | string or null | the live link; rendered only if it starts with `http` |
| `published_at` | ISO8601 or null | |
| `read_at` | ISO8601, required | when this `last` was read |

## Platform rollup

`platforms.<id>` = `{read_at, queued, next_at, next_account_id, last:{title,url,published_at}}`.
`queued` is an int or null (null = not read, never 0).

## Account list and ids

The account list is not the earnings list. An account belongs here because it is one
of his accounts, whether or not it has earnings rows.

`id` is the queue's own stable key. Nothing else in the system defines it and it must
not change between writes.

`earnings.json` is a metrics array keyed by `property`, not a list of accounts with
ids. A row that has earnings rows carries `earnings_property` with that exact
`property` string; that is the join. A row without `earnings_property` simply has no
earnings to show, and the screen shows the row quietly with no money on it. A missing
join is never an error and never a reason to hide the account.

## One file per line

No two lines touch the same file, so no line can clobber another. Each shard carries
this same schema inside it and holds only its own accounts.

| file | owner | accounts now |
|---|---|---|
| `data/q-96d876d33df4a5694f901ea85c172fdf/queue-youtube.json` | the YouTube line | 15 |
| `data/q-96d876d33df4a5694f901ea85c172fdf/queue-facebook.json` | the Facebook line | 10 |
| `data/q-96d876d33df4a5694f901ea85c172fdf/queue-blogs.json` | the blog and production line | 15 |
| `data/q-96d876d33df4a5694f901ea85c172fdf/queue-money.json` | the money line (AdSense, affiliate) | 16 |
| `data/q-96d876d33df4a5694f901ea85c172fdf/queue-social.json` | the social line (Bluesky, Telegram, X, LinkedIn, Pinterest, Tumblr) | 6 |

Full URLs are those paths under `https://msalah3003-blip.github.io/empire-app/`.

`data/queue-96d876d33df4a5694f901ea85c172fdf.json` stays as a merged snapshot, generated
by the Empire Control agent from the four shards, for anything that reads a single
file. The app reads the shards first and merges them in memory; it falls back to the
snapshot only when no shard answers.

`queue-blogs.json` holds blogs only. The AdSense and affiliate rows live in
`queue-money.json`, owned by the money line.

## Who writes them

For now the Empire Control agent is the only writer. Lines do not have write access
to the repository and there is no server route yet, so each line sends its row-set
and the agent commits it to that line's own file: `generated_at` moves, the path
stays the same, every account keeps its id. This becomes a server route later, and
then these files are the fallback rather than the source.

## Renderer rules (binding)

1. **No figure without a read time.** A `next` or `last` with no `read_at` is treated as absent.
2. `next` null or missing: the row says `لا شيء في الانتظار` and shows no time at all.
3. `read_at` older than `stale_after_minutes`: the row is **silent**. It says `صامت منذ <age>` and does not present the queued time as current.
4. `last.url` renders only if it starts with `http`; otherwise `لا رابط`.
5. Anything missing or unknown renders `غير متاح`. Never `0`, never a guess, never a stale time dressed as current.
6. `followers.value` renders only with `followers.read_at`, with its age beside it. A count read longer ago than `stale_after_minutes` is marked `قديم` and is never shown as current.
7. A reading whose `source` or `note` says it was read logged out, login-walled, hidden or not read is a reading that could not see the number. It renders as `تعذرت القراءة` with its reason and its read time, never as `0`. A zero that came from a measurement that could not see is a lie about the work.
8. `next.url` is the destination. A queued item without one renders as `بلا رابط: لن يجد أحد مكان المنشور`, never as ready.
9. Known-empty is not unread. `empty` says the line looked and there was nothing, in plain text. `unread` says the line looked and could not see, in the warning colour with its reason. A row that has neither says `غير متاح`.
6. Server route first, then this file. Both paths apply these rules identically.
