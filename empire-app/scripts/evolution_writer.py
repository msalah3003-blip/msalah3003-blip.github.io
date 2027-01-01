#!/usr/bin/env python3
"""كاتب evolution.json وحارسه.

قواعد (أمر 2026-12-11 10:39):
1. تسجيل دورة بيقفل running=false في نفس الكتابة، مش كتابة تانية بعدها.
2. لو running=true وعدّى عمر الدورة العادية، الحارس بيقفله ويكتب في السجل إنه اتقفل أوتوماتيك وامتى.
3. أي دورة تفشل بتتسجل بفشلها في نفس الملف، مش بتختفي.

الاستخدام:
  python3 evolution_writer.py guard  <path/to/evolution.json>
  python3 evolution_writer.py record <path/to/evolution.json> --metric M --before B --after A --did TEXT [--status ok|failed]
"""
import argparse, json, sys
from datetime import datetime, timedelta, timezone

CAIRO = timezone(timedelta(hours=2))
CYCLE_MINUTES = 180
GRACE_MINUTES = 15
MAX_CYCLES = 20


def now():
    return datetime.now(CAIRO).replace(microsecond=0)


def iso(dt):
    return dt.isoformat()


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(path, doc):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")


def parse(ts):
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts)
    except ValueError:
        return None


def guard(path, at=None):
    at = at or now()
    doc = load(path)
    g = doc.setdefault("guard", {"last_check_at": None, "auto_closed": []})
    g["last_check_at"] = iso(at)
    closed = False
    last = parse(doc.get("last_run_at"))
    if doc.get("running") is True and last is not None:
        age = (at - last).total_seconds() / 60
        if age > CYCLE_MINUTES + GRACE_MINUTES:
            doc["running"] = False
            g["auto_closed"].append({
                "cycle_at": doc.get("last_run_at"),
                "closed_at": iso(at),
                "age_minutes": int(age),
                "note": "الدورة عدّت عمرها العادي وهي لسه مفتوحة، فالحارس قفلها أوتوماتيك.",
            })
            closed = True
    save(path, doc)
    return {"closed": closed, "running": doc.get("running"), "last_run_at": doc.get("last_run_at")}


def record(path, metric, before, after, did, status="ok", at=None):
    at = at or now()
    doc = load(path)
    entry = {"at": iso(at), "status": status, "did": did, "metric": metric, "before": before, "after": after}
    doc["cycles"] = [entry] + list(doc.get("cycles", []))
    # The file keeps the newest MAX_CYCLES only. Say so in the file: a reader who
    # sees "20" must not read it as the whole history.
    total = int(doc.get("cycle_count_total") or len(doc["cycles"])) + 1
    dropped = max(0, total - MAX_CYCLES)
    doc["cycles"] = doc["cycles"][:MAX_CYCLES]
    doc["cycle_count_total"] = total
    doc["history"] = {"kept": len(doc["cycles"]), "total_recorded": total,
                      "dropped": dropped, "truncated": dropped > 0,
                      "oldest_kept_at": doc["cycles"][-1]["at"] if doc["cycles"] else None,
                      "note_ar": "الملف بيحتفظ بأحدث 20 دورة بس. الرقم 20 مش تاريخ المشروع، والعدد الكلي في total_recorded."}
    doc["generated_at"] = iso(at)
    doc["last_run_at"] = iso(at)
    doc["running"] = False
    g = doc.setdefault("guard", {"last_check_at": None, "auto_closed": []})
    g["last_check_at"] = iso(at)
    save(path, doc)
    return {"cycle_at": entry["at"], "status": status, "cycles": len(doc["cycles"]), "running": doc["running"]}


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("guard"); g.add_argument("path")
    r = sub.add_parser("record"); r.add_argument("path")
    r.add_argument("--metric", required=True); r.add_argument("--before", required=True)
    r.add_argument("--after", required=True); r.add_argument("--did", required=True)
    r.add_argument("--status", default="ok", choices=["ok", "failed"])
    a = ap.parse_args(argv)
    out = guard(a.path) if a.cmd == "guard" else record(a.path, a.metric, a.before, a.after, a.did, a.status)
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
