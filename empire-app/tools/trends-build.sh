#!/usr/bin/env bash
# Assemble the builder's input directory, refuse stale or unreadable inputs, and build the four
# published artifacts. One implementation, called by the workflow and callable by hand, so the rebuild
# after a rejected push runs exactly the same code as the first attempt.
#
# The rule this script exists to enforce (2026-12-13): the repository is the only place an input may
# live. Anything not committed must be produced in the same run that consumes it. There is no third
# place, and the builder resolves nothing relative to itself, so DATA is assembled here and named in
# the log rather than inherited from whatever directory a person happened to be standing in.
set -euo pipefail

DATA="${DATA:-build-data}"
OUT="${OUT:-empire-app/data}"
LEDGER="${LEDGER:-data/trends/published.json}"
PAYLOAD_MAX_HOURS="${PAYLOAD_MAX_HOURS:-6}"
DESK_MAX_HOURS="${DESK_MAX_HOURS:-48}"
TOOLS="empire-app/tools"
# every desk must be read, or a story three desks carried cannot be seen as a triple: the producer
# stops at max_items, so the cap has to be above the whole desk list's output, not a round number.
MAX_ROWS="${MAX_ROWS:-2000}"

fail() { echo "::error::$*"; exit 1; }

rm -rf "$DATA"
mkdir -p "$DATA"

# --- assemble DATA, naming every file that goes in ---------------------------------------------------
# 25 Dec: the served feed is the thin copy now - items plus the few keys a reader uses. The app reads
# the engine's whole payload (article_candidates, properties, production, fit), so it takes
# latest-full.json when the publish step wrote one and falls back to the thin file on an older tree.
FEED_SRC=data/trends/latest-full.json
[ -f "$FEED_SRC" ] || FEED_SRC=data/trends/latest.json
cp "$FEED_SRC" "$DATA/latest.json" || fail "missing data/trends/latest.json"
# the engine writes a fresh demand list into .engine/data on every pass (trends.py:8636); the copy in
# data/trends is only ever as fresh as the last time somebody committed it, and it was 16 hours old on
# the morning of 13 Dec with the 24-hour refusal approaching. Prefer the engine's, fall back to the
# committed one, and say which was used.
if [ -f .engine/data/demand_list.json ]; then
  cp .engine/data/demand_list.json "$DATA/demand_list.json"
  echo "demand list: from .engine/data (this run)"
else
  cp data/trends/demand_list.json "$DATA/demand_list.json" || fail "missing data/trends/demand_list.json"
  echo "demand list: from data/trends (committed copy; the engine produced none this run)"
fi
cp "$TOOLS/desks.json" "$DATA/desks.json" || fail "missing $TOOLS/desks.json"
cp "$TOOLS/properties.json" "$DATA/properties.json" || fail "missing $TOOLS/properties.json (committed reference data)"
cp "$TOOLS/blocked_topics.json" "$DATA/blocked_topics.json" || fail "missing $TOOLS/blocked_topics.json (committed reference data)"
cp data/trends/backlog_measured.json "$DATA/backlog_measured.json" 2>/dev/null || : # optional, stamped below
if [ -f .engine/data/channel_backlog.json ]; then cp .engine/data/channel_backlog.json "$DATA/channel_backlog.json"; fi
[ -f "$DATA/channel_backlog.json" ] || cp data/trends/channel_backlog.json "$DATA/channel_backlog.json" 2>/dev/null || true
echo "DATA assembled at $DATA:"; ls -l "$DATA"

# --- the three refusals ------------------------------------------------------------------------------
python3 - "$DATA" "$LEDGER" "$PAYLOAD_MAX_HOURS" "$DESK_MAX_HOURS" <<'PY'
import json, os, sys, datetime
data, ledger, payload_max, desk_max = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
now = datetime.datetime.now(datetime.timezone.utc)

def stamp(path):
    try:
        d = json.load(open(path))
    except Exception as exc:
        return None, "unreadable (%s)" % type(exc).__name__
    return d, None

def age_hours(ts):
    if not ts:
        return None
    try:
        t = datetime.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except Exception:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=datetime.timezone.utc)
    return (now - t).total_seconds() / 3600.0

# 1. the payload the build is about to use. The app line once built from a two-day-old directory and
#    reported input_age_hours 42.76: a clean run against the wrong input looks exactly like a good one.
p, err = stamp(os.path.join(data, "latest.json"))
if err:
    print("::error::payload %s: %s" % (err, os.path.join(data, "latest.json"))); sys.exit(1)
age = age_hours(p.get("generated_at"))
print("payload generated_at=%s age=%.2f h (limit %.1f)" % (p.get("generated_at"), age if age is not None else -1, payload_max))
if age is None or age > payload_max:
    print("::error::payload is %s hours old (limit %.1f). Refusing to build: a fresh stamp on a stale "
          "input is how a frozen queue reads as a live one." % (age, payload_max)); sys.exit(1)

# 2. the desk list. The outlet count is only as honest as the list behind it: the same feed set gave 0
#    triple-outlet stories with an unverified mixed list and 10 with a verified desk list.
d, err = stamp(os.path.join(data, "desks.json"))
if err:
    print("::error::desk list %s" % err); sys.exit(1)
dage = age_hours(d.get("verified_at"))
print("desk list verified_at=%s age=%.1f h (limit %.1f)" % (d.get("verified_at"), dage if dage is not None else -1, desk_max))
if dage is None or dage > desk_max:
    print("::error::desk list is %s hours old (limit %.1f). Refusing to build: an unverified list "
          "silently reverts the outlet count to counting any feed as a newsroom." % (dage, desk_max)); sys.exit(1)

# 3. the ledger. A scratch or missing ledger means the duplicate check never ran, so duplicate
#    suppression silently stops while every counter reads healthy (a local run reported ledger_unchecked 212).
l, err = stamp(ledger)
if err:
    print("::error::ledger %s: %s. Refusing to build with an empty memory." % (err, ledger)); sys.exit(1)
if not isinstance(l.get("taken"), list):
    print("::error::ledger %s has no taken list: %s. Refusing to build." % (ledger, ledger)); sys.exit(1)
print("ledger %s: %d taken entries" % (ledger, len(l["taken"])))

# 3b. the demand list. It is what ranks one row above another, so a stale one ranks by yesterday's
#     world without saying so. It lags the payload (the payload is minutes old, the demand list is
#     written a few times a day), so its limit is 24 hours rather than 6.
dm, err = stamp(os.path.join(data, "demand_list.json"))
if err:
    print("::error::demand list %s: %s" % (err, os.path.join(data, "demand_list.json"))); sys.exit(1)
dage2 = age_hours(dm.get("generated_at"))
print("demand list generated_at=%s age=%.1f h (limit 24)" % (dm.get("generated_at"), dage2 if dage2 is not None else -1))
if dage2 is None or dage2 > 24:
    print("::error::demand list is %s hours old (limit 24). Refusing to build: a stale demand number "
          "ranks rows by yesterday's world without saying so." % dage2); sys.exit(1)

# 4. the channel backlog. It is a daily figure, not an hourly one, so its limit is 48 hours rather than
#    6 - but it is checked, because a backlog from three in the morning is a stale input by the same
#    argument as the payload, and the script already takes it from .engine without looking at it.
b, err = stamp(os.path.join(data, "channel_backlog.json"))
if err:
    print("::error::channel backlog %s: %s" % (err, os.path.join(data, "channel_backlog.json"))); sys.exit(1)
bage = age_hours(b.get("generated_at"))
print("channel backlog generated_at=%s age=%.1f h (limit 48)" % (b.get("generated_at"), bage if bage is not None else -1))
# 27 Dec: this used to refuse the whole build. The channel backlog feeds the "new sites" handoff, not
# the feed, and channel-backlog-measure.py has failed every run since 2026-12-14 - so a stale internal
# handoff input froze the user-visible feed for hours (03:34Z onwards). The feed's own inputs are still
# checked above and stay fatal; this one is labelled and the build continues.
backlog_stale = bage is None or bage > 48
if backlog_stale:
    print("::warning::channel backlog is %s hours old (limit 48); building anyway and labelling the "
          "handoff. The measurement script is failing - that is the thing to fix." % bage)
PY

# --- produce and build --------------------------------------------------------------------------------
# Hourly production reads desks only. Niche and aggregator feeds are enrichment and are read by the
# daily verification pass, not here. The filter is applied to the payload copy in DATA so the producer
# needs no flag, and so the log names what was read.
python3 - "$DATA" <<'PY'
import json, os, sys
data = sys.argv[1]
p = os.path.join(data, "latest.json")
d = json.load(open(p))
desks = json.load(open(os.path.join(data, "desks.json")))
desks_ok = [e for e in (desks.get("desks") or []) if e.get("kind") == "desk" and e.get("status") == "ok"]
# The hourly run reads the desk list, not the engine's feed list. The engine names its own feeds and
# carries only seven of the eighteen desks, so filtering its list silently halved the read. The desk
# list is the source of endpoints for production; the engine's list stays the source of trend items.
d["sources"] = [{"id": e.get("id"), "name": e.get("name"), "endpoint": e.get("endpoint"),
                 "status": "ok", "language": e.get("language")} for e in desks_ok]
d["sources_note"] = ("hourly production reads the desk list only: %d desks. Niche and aggregator feeds "
                     "are read by the daily verification pass, never here." % len(desks_ok))
json.dump(d, open(p, "w"), ensure_ascii=False)
print("sources read this run: %d desks (the desk list, not the engine feed list)" % len(d["sources"]))
PY

python3 "$TOOLS/feed-rows.py" "$DATA" "$DATA/feed_rows.json" "$MAX_ROWS"
python3 "$TOOLS/trend-app.py" "$DATA" "$OUT/trends.json" "$LEDGER" "$OUT/trends-log.json" "$OUT/trends/production.json"

# The four artifacts, asserted rather than announced. Until 2026-12-13 this line was an echo that named
# four paths and checked none of them, so a build that wrote nothing read as a build. Each file must
# exist, be non-empty, parse, and carry a stamp no older than the payload it was built from.
python3 - "$DATA/latest.json" "$OUT/trends.json" "$OUT/trends-log.json" "$OUT/trends/production.json" "$OUT/trends/queue-export.json" <<'PY'
import datetime, json, os, sys
payload_path, paths = sys.argv[1], sys.argv[2:]

def age_s(ts):
    t = datetime.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=datetime.timezone.utc)
    return (datetime.datetime.now(datetime.timezone.utc) - t).total_seconds()

def stamp(d):
    if not isinstance(d, dict):
        return None
    for k in ("generated_at", "source_payload_generated_at"):
        if d.get(k):
            return str(d[k])
    return None

payload_stamp = json.load(open(payload_path)).get("generated_at")
bad = []
for path in paths:
    if not os.path.exists(path):
        bad.append("%s: missing" % path)
        continue
    size = os.path.getsize(path)
    if size == 0:
        bad.append("%s: empty (0 bytes)" % path)
        continue
    try:
        with open(path) as f:
            d = json.load(f)
    except Exception as exc:
        bad.append("%s: not valid JSON (%s, %d bytes)" % (path, type(exc).__name__, size))
        continue
    ts = stamp(d)
    if not ts:
        bad.append("%s: no generated_at stamp" % path)
        continue
    if payload_stamp:
        try:
            behind = age_s(ts) - age_s(payload_stamp)
        except Exception:
            bad.append("%s: unreadable generated_at %r" % (path, ts))
            continue
        if behind > 60:
            bad.append("%s: generated_at %s is %.0f s older than the payload it was built from (%s)"
                       % (path, ts, behind, payload_stamp))
            continue
    print("artifact ok: %s (%d bytes, generated_at %s)" % (path, size, ts))
if bad:
    for b in bad:
        print("::error::build output %s" % b)
    sys.exit(1)
print("all four artifacts exist, parse, and carry a stamp no older than the payload")
PY

# --- the input-side assertion -------------------------------------------------------------------------
# The four artifacts can be internally perfect and still be built from the wrong payload. On 2026-12-13 a
# green run did exactly that: the push was rejected, the commit step reset onto the hub head, the reset
# reverted data/trends/latest.json to the previous payload, and this script then built every artifact from
# it while .engine/data/latest.json still held the fresh one. The output-side check above passed correctly,
# because the artifacts did match the payload they were built from. Only this comparison sees the mistake.
ENGINE_PAYLOAD="${ENGINE_PAYLOAD-.engine/data/latest.json}"
python3 - "$DATA/latest.json" "$ENGINE_PAYLOAD" <<'PY'
import json, os, sys
built_from, engine_path = sys.argv[1], sys.argv[2]
if not engine_path:
    print("input check skipped: ENGINE_PAYLOAD is empty, so there is no engine payload to compare against")
    raise SystemExit(0)
if not os.path.exists(engine_path):
    print("::error::input check cannot run: no engine payload at %s. A build whose input cannot be "
          "traced to the engine's own output is not a build." % engine_path)
    raise SystemExit(1)
built = json.load(open(built_from)).get("generated_at")
engine = json.load(open(engine_path)).get("generated_at")
if built != engine:
    print("::error::the build used the wrong payload: it built from %s (%s) while the engine produced %s "
          "(%s). A rejected push must republish from the engine payload before rebuilding, never rebuild "
          "from the hub's copy." % (built_from, built, engine_path, engine))
    raise SystemExit(1)
print("input ok: the build used the payload the engine produced (%s)" % engine)
PY
