#!/usr/bin/env python3
"""Publish the engine's payload into data/trends/, or say why it will not.

One implementation, called by the workflow's publish step and again by the commit step after a rejected
push. Until 2026-12-13 the publish logic lived inline in the workflow, so the rebuild after a rejection
could not call it: it reset onto the hub head, which reverted data/trends/latest.json to the previous
payload, and then built the four artifacts from that copy. Run 49039708801 did exactly that at 23:45Z:
"published 2026-12-12T23:30:22Z with 45 items", rejected push, rebuild "payload generated_at=
2026-12-12T22:42:21Z", a green run, and a feed that did not move. The builder's own header already asked
for this shape: one implementation, so the rebuild runs the same code as the first attempt.

Exit codes, because the caller has to tell three outcomes apart:
  0   published
  78  nothing published, the hub already carries this payload or newer (fresh: warning + step summary)
  1   refused: the payload is stale past PAYLOAD_MAX_HOURS, has no items, or an engine state file is missing
"""
import json, os, shutil, sys, datetime
src = ".engine/data/latest.json"
pub = "data/trends"
# The same limit trends-build.sh enforces on the payload (PAYLOAD_MAX_HOURS, default 6). Two numbers for
# one idea is how a stale payload passes one gate and fails another, so this reads the same variable.
MAX_HOURS = float(os.environ.get("PAYLOAD_MAX_HOURS") or 6)
os.makedirs(os.path.join(pub, "history"), exist_ok=True)
os.makedirs(os.path.join(pub, "state"), exist_ok=True)
payload = json.load(open(src))
new = payload["generated_at"]

def age_hours(ts):
    t = datetime.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=datetime.timezone.utc)
    return (datetime.datetime.now(datetime.timezone.utc) - t).total_seconds() / 3600.0

old = None
if os.path.exists(os.path.join(pub, "latest.json")):
    try:
        old = json.load(open(os.path.join(pub, "latest.json"))).get("generated_at")
    except Exception:
        old = None
if old and old >= new:
    # Unchanged payload: no commit, no artifact. Whether that is a quiet hour or a dead engine is decided
    # by the payload's age, not by the equality alone: a fresh stamp on a payload the engine never
    # refreshed is exactly what a deadline fallback looks like, and it used to read as a green publish.
    age = age_hours(new)
    line = ("payload has not moved: hub already has %s and the engine emitted %s (payload age %.2f h)"
            % (old, new, age))
    if age > MAX_HOURS:
        print("::error::%s. That is past the %.0f-hour staleness limit the build enforces, so this is a "
              "possible dead engine, not a quiet hour: nothing new was produced and the feed is frozen."
              % (line, MAX_HOURS))
        sys.exit(1)
    print("::warning::%s. Nothing published; still inside the %.0f-hour limit." % (line, MAX_HOURS))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write("### No new payload, nothing published\n\n%s\n\nGreen on purpose: the payload is "
                    "%.2f h old, inside the %.0f-hour limit. The same skip with a payload older than "
                    "%.0f h is red here.\n" % (line, age, MAX_HOURS, MAX_HOURS))
    raise SystemExit(78)
if not payload.get("items"):
    raise SystemExit("payload has no items, refusing to publish")
# The two state artifacts used to be copied only if the engine left a file behind, so a missing one left
# the previous copy in place and the step still printed "published ... with N items". A missing state file
# is a named failure now, checked before anything is written.
state = {f: os.path.join(".engine/data", f) for f in ("topics.json", "translations.json")}
missing = [p for p in state.values() if not os.path.exists(p)]
if missing:
    for p in missing:
        print("::error::engine state file missing: %s. Refusing to publish: the previous %s would ride "
              "along under a green publish." % (p, os.path.basename(p)))
    sys.exit(1)
shutil.copyfile(src, os.path.join(pub, "latest.json"))
stamp = new.replace("-", "").replace(":", "")
shutil.copyfile(src, os.path.join(pub, "history", stamp + ".json"))
hdir = os.path.join(pub, "history")
for f in sorted(f for f in os.listdir(hdir) if f.endswith(".json"))[:-24]:
    os.remove(os.path.join(hdir, f))
have = set(os.listdir(hdir))
ipath = os.path.join(pub, "history.json")
try:
    runs = json.load(open(ipath)).get("runs") or []
except Exception:
    runs = []
items = payload.get("items") or []
entry = {"generated_at": new, "items": len(items), "snapshot": "history/" + stamp + ".json",
         "top": [{"title": i.get("title"), "score": i.get("score")} for i in items[:5]]}
runs = [r for r in runs if r.get("generated_at") != new]
runs.insert(0, entry)
runs = runs[:168]
for r in runs:
    if (r.get("snapshot") or "").split("/")[-1] not in have:
        r["snapshot"] = None
json.dump({"updated_at": runs[0]["generated_at"] if runs else None, "runs": runs},
          open(ipath, "w"), ensure_ascii=False, indent=1)
for f, p in state.items():
    shutil.copyfile(p, os.path.join(pub, "state", f))
print("published", new, "with", len(items), "items")
