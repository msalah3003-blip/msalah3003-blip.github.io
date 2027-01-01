> **مقروء ٢٦/١٢ ١:٠٤ص — agent-01MANFBCRA9VW8YJQ9C8MMJCAC:** الكرون في الريبو ده بيسلّم **~٤٪** (gapscan: ٦ تشغيلات من ~١٤٤). التصميم الصح: **push + paths + بوابة حداثة**، مش كرون.
> نفس الليلة: ٧ workflows كانوا اتحوّلوا لكرون واترجعوا لـpush بـpaths — `ad tag guard` · `ad canary` · `indexnow` · `site registry` · `search-engines` · `gap scan` · `radar`.

# The clocks in this repository

One statement, so the schedules here are not three private opinions. Anything that declares a schedule
points at this file.

## The clock is the push

Every workflow that has work to do when the data changes is triggered by a push to `main`, filtered with
`paths-ignore` so its own commits cannot retrigger it, and gated by a freshness check so a push arriving
minutes after the last run costs a runner's start-up and nothing else. The push needs no credential of its
own: the app line's hourly refresh commit already starts workflow runs.

## Crons here are lottery tickets, not schedules

Scheduled delivery in this repository is best-effort and has been measured repeatedly:

| workflow | declared | measured |
|---|---|---|
| `gapscan.yml` | `7 */3 * * *` | 6 scheduled runs against ~144 expected slots, about 4%, one run per ~18 hours |
| `refresh-counts.yml` | `25 * * * *` | six scheduled runs by 12 December 2026, hours late each time: 8 Dec 16:49, 9 Dec 21:27, 10 Dec 10:33, 11 Dec 04:32, 11 Dec 22:10, 12 Dec 11:54 |
| `trends.yml` | none | the hourly line added 2026-12-13T00:47Z produced nothing at its 01:17Z and 02:17Z fires, and 300 runs across the repository between 01:18Z and 02:37Z contained no `event=schedule` at all. Deleted rather than left as reassurance. |

Both remaining crons stay because they have delivered, rarely and late, and their own headers record the
rate. Neither is a fallback anyone should plan around.

## A late cron must not publish as if it were on time

Every workflow gates on its own freshness check for every event type, not only for pushes:

- `gapscan.yml`: "Throttle against the last recorded run", reading the last `at` in
  `empire-app/data/gap-runs.json` and skipping under 55 minutes. No event-type exception.
- `refresh-counts.yml`: "Decide whether this run is needed", reading `.github/counts/last-run.txt` and
  skipping under 50 minutes. The only exception is `workflow_dispatch`, because a dispatch is a person
  asking. The marker is written only by a run that actually recomputed the figures, so a skipped run
  cannot make the next one look recent.
- `trends.yml`: the `gate` job reads `data/trends/latest.json` on `main` and holds a push back inside a
  30-minute window. A dispatch always runs, and a schedule would always run, because both are a person or
  a clock asking rather than a commit arriving.

## The alarm is external

Nothing in this repository can notice its own silence, so the published feed carries the deadline:

- `https://msalah3003-blip.github.io/data/trends/status.json` carries `next_expected_by` (the feed stamp
  plus `max_expected_age_minutes`, 120) and `feed_generated_at`.
- A check outside GitHub compares its own clock against `next_expected_by` and alarms past it.
- There is deliberately no `age` field: an age written at publish time is always zero and would read
  healthy forever. The deadline is the same idea in a form that can express the bad state.

120 minutes against a measured cadence of about ninety lets one missed cycle pass and catches the second.
