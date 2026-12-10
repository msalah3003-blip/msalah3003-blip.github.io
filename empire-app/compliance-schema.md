# compliance.json - schema `empire.compliance/1`

The rules register and the pre-publish gate. Read by the app's compliance screen, by the
publishing lines, and by `tools/compliance_check.py`.

Published at: `empire-app/data/compliance.json`
Full URL: https://msalah3003-blip.github.io/empire-app/data/compliance.json
Gate: `empire-app/tools/compliance_check.py`

## The one rule that makes this file worth anything

A rule exists here only if its text was read from the platform's own published policy **today**,
and the row carries that page's URL, the HTTP status, the time it was read, and a verbatim
excerpt cut out of that page by the script that fetched it. Nothing is entered from memory and
nothing is carried over from an older reading.

A platform whose policy could not be read is **not** filled in. Its sources are listed with the
HTTP status that stopped us and a plain reason, its rules list is empty, and the screen shows
`غير متحقق`. A wrong rule is worse than a missing one: a missing rule leaves the asset where it
was, a wrong rule gives false confidence and gets an account closed.

## Top level

| field | type | notes |
|---|---|---|
| `schema` | string | always `empire.compliance/1` |
| `generated_at` | ISO8601 with offset | when this file was written |
| `feed` | string | this file's public URL |
| `note_ar` | string | what the file is, and the unverified rule |
| `method_ar` | string | how the pages were read and how the excerpts were taken |
| `register` | object | `{generation, counts, read_at}` copied from `status/register.json` - counts only, never the account list |
| `counts` | object | sources read/unverified, rules, rules auto/manual, platforms, assets, assets without verified coverage, risks, posts checked |
| `gate` | object | the script URL, how to run it, exit codes, the self-test result, the draft fields it reads |
| `sources` | array | one row per policy page attempted |
| `platforms` | array | one row per platform we hold an account on or have rules for |
| `rules` | array | one row per rule |
| `asset_coverage` | array | per platform: `{platform, name_ar, accounts, rules_verified, coverage}`. The account names are **not** in this public file, the same way the register keeps them out: one merged list of every account is a map of the estate. Names and URLs stay in the queue shards that already carry them, and the full list lives in the private File screen. |
| `risks` | array | what the gate found when it was run over live content |
| `gate_run` | object | `{posts_checked, verdicts, when, what_ar}` - the run behind `risks` |

## `sources[]`

| field | notes |
|---|---|
| `id` | stable key, e.g. `adsense_content` |
| `platform` | platform id |
| `url` | the page we asked for |
| `final_url` | where the request landed |
| `http` | status code, or null when the request failed |
| `read_at` | when it was fetched |
| `chars` | readable characters extracted |
| `sha256` | first 16 hex of the page, so a later change is detectable |
| `state` | `read`, `failed` or `unverified` |
| `reason` | why it is not `read` |

## `rules[]`

| field | notes |
|---|---|
| `id` | `platform.slug`, stable |
| `platform` | the platform whose policy this is. `google` rules also apply to `blogger` and `wordpress`; `adsense` rules also apply to them |
| `category` | `accept`, `remove`, `limit`, `terminate`, `payout_hold` - what the rule decides |
| `severity` | `block` or `warn` when the gate hits it |
| `source_id`, `source_url`, `read_at` | the page it came from and when |
| `title_ar`, `what_ar` | what the rule says, in our words |
| `quote` | verbatim excerpt cut from that page |
| `verified` | true only when `quote` was found on the page read today |
| `check` | `{kind, params}` - the machine check, or a kind the gate cannot run |
| `gate` | `auto` (the script decides) or `manual` (a human must read it) |

## `assets[]`

One row per account, taken from the queue shards, not rebuilt here.

| field | notes |
|---|---|
| `id`, `name`, `platform`, `url`, `line`, `mode`, `read_at` | from the queue row |
| `standing` | the queue's own last state in words: `شغال`, `شغال، مفيش جديد`, `تعذرت القراءة`, `بانتظار محمد`, `غير مقروء`, `غير معروف` |
| `rules_verified` | how many verified rules apply to its platform |
| `coverage` | `verified` or `unverified` - unverified means we have no rule read from that platform today |
| `risks` | how many open risks point at this asset |

## `risks[]`

`{id, asset_id, site, post, rule_id, level, why_ar, source_url, quote, read_at}`

A risk is a finding from a real run of the gate, not a warning someone typed. `why_ar` names the
match (for a duplicate, the similarity and the post it matched).

## Running the gate

```
python3 empire-app/tools/compliance_check.py --rules empire-app/data/compliance.json \
        --draft draft.json --corpus corpus.json --json
```

Exit `0` pass, `1` warnings only, `2` **blocked**, `3` the rules could not be read (a pipeline that
treats `3` as `0` has no gate). `--self-test` runs eight cases and must print `SELF-TEST OK`.

`--corpus` is a list of `{id, site, title, text}` of what is already published; without it every
duplicate rule is reported as `manual`, never as a pass.

Draft fields: `platform`, `asset_id`, `kind`, `title`, `body`, `links`, `ad_slots`,
`published_today`, `ai_generated`, `ai_disclosed`, `public_domain`, `differentiated`,
`images_from_web`, `images_licensed`, `self_click`.

## Who writes this file

The compliance line. It is rebuilt by `build_compliance.py`, which re-fetches every source page
and refuses to emit a rule it could not read. Nothing else in the estate writes this path, so a
line that wants a rule changed sends the row and the source URL, and the register is rebuilt.
