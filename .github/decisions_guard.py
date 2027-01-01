#!/usr/bin/env python3
"""The decision guard: a decision that arrives and never becomes a record.

The wire breaks between "a decision was delivered to an agent" and "someone wrote
`editorial/<slug>.json`". Nothing in this repository watched that gap: `radar.yml`
writes candidates to `data/queue.json`, `gate-failures.json` tracks records that
already exist, and `cycle.py` starts from the record. So a decision can vanish
silently.

`data/decisions.json` is written by the agent that **receives** the decision, at the
moment it arrives, because the sender cannot write to this repository. Each entry:
  id, sent_at, slug_hint, owner, status ("open" | "published" | "dropped"), note
A decision that is deliberately not published moves to "dropped" with its reason;
otherwise this guard would flag it forever. The guard reports forgetting, not
decisions that were made on purpose.

Run from the repository root:  python3 .github/decisions_guard.py
An open decision older than 30 minutes with no record is written to
`data/decision-gaps.json`; the workflow fails loudly after committing the report.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.join(ROOT, "ala-ras-build", "data")
DEC = os.path.join(DATA, "decisions.json")
SEED = os.path.join(ROOT, ".github", "decisions-seed.json")
GAPS = os.path.join(DATA, "decision-gaps.json")
EDITORIAL = os.path.join(ROOT, "ala-ras-build", "editorial")
SITE = os.path.join(ROOT, "ala-ras-kol-daqiqa")
LIMIT = timedelta(minutes=30)
CAIRO = timezone(timedelta(hours=2))


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def main():
    if not os.path.exists(DEC):
        seed = load(SEED, [])
        os.makedirs(DATA, exist_ok=True)
        with open(DEC, "w", encoding="utf-8") as f:
            json.dump(seed, f, ensure_ascii=False, indent=1)
        print("seeded %d decisions into data/decisions.json" % len(seed))

    decisions = load(DEC, [])
    slugs = {f[:-5] for f in os.listdir(EDITORIAL) if f.endswith(".json")}
    pages = set(os.listdir(SITE)) if os.path.isdir(SITE) else set()
    now = datetime.now(CAIRO)

    gaps = []
    for d in decisions:
        if d.get("status") != "open":
            continue
        hint = (d.get("slug_hint") or "").strip()
        has_record = any(hint and hint in s for s in slugs) if hint else False
        has_page = any(hint and hint in p for p in pages) if hint else False
        try:
            sent = datetime.fromisoformat(d.get("sent_at") or "")
        except ValueError:
            gaps.append(dict(d, why="bad_sent_at"))
            continue
        if sent.tzinfo is None:
            sent = sent.replace(tzinfo=CAIRO)
        age = now - sent
        if not has_record and age > LIMIT:
            gaps.append(dict(d, age_minutes=int(age.total_seconds() // 60),
                             why="no_record" if not has_page else "page_without_record"))

    out = {"checked_at": now.isoformat(timespec="seconds"),
           "open": len([d for d in decisions if d.get("status") == "open"]),
           "gaps": gaps}
    with open(GAPS, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print("decisions: %d · open: %d · gaps: %d" % (len(decisions), out["open"], len(gaps)))
    if gaps:
        for g in gaps:
            print("gap: %s (%s) — %s minutes" %
                  (g.get("id"), g.get("slug_hint") or "?", g.get("age_minutes", -1)))
    # the workflow fails loudly in its own last step, after the report is committed


if __name__ == "__main__":
    main()
