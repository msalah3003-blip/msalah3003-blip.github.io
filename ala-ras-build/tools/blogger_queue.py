#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""blogger_queue.py — توأم بلوجر بقى جزء من دورة النشر، مش خطوة يدوية.

    python3 tools/blogger_queue.py --status          # كام مستني وكام منشور
    python3 tools/blogger_queue.py --next            # أقدم slug مستني (سطر واحد)
    python3 tools/blogger_queue.py --emit <slug>     # payload جاهز: gzip+base64 على stdout
    python3 tools/blogger_queue.py --mark <slug>     # سجّل نجاح النشر على بلوجر
    python3 tools/blogger_queue.py --fail <slug> "السبب"   # سجّل فشل (بيتعاد الدورة الجاية)

الحالة في data/blogger-sync.json: {slug: {at, title, state}}. المصدر: editorial/*.json
(سجلات فيها langs.ar). اللي تاريخه قبل --since يعتبر منشور قبل النظام وبيتخطى.
"""
import argparse, base64, datetime, glob, gzip, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
STATE = os.path.join(ROOT, "data", "blogger-sync.json")
DEFERRED = os.path.join(ROOT, "data", "live-deferred.jsonl")
# أول مقال اتنسخ بتوأم بلوجر بالطريقة الحالية (main، ٢/١ ١٢:٠١). اللي قبله تاريخه قديم.
SINCE = "2026-12-30T09:06:00+02:00"


def load_state():
    if os.path.exists(STATE):
        try:
            return json.load(open(STATE, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return {}
    return {}


def save_state(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(st, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)


def records():
    out = []
    for p in glob.glob(os.path.join(ROOT, "editorial", "*.json")):
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        for r in (d if isinstance(d, list) else [d]):
            if not isinstance(r, dict):
                continue
            ar = (r.get("langs") or {}).get("ar") or {}
            if not ar.get("title"):
                continue
            ts = r.get("published_at") or r.get("first_published_at") or ""
            try:
                t = datetime.datetime.fromisoformat(ts)
            except Exception:  # noqa: BLE001
                continue
            if t.tzinfo is None:
                t = t.replace(tzinfo=datetime.timezone.utc)
            out.append((t, r["slug"], ar["title"]))
    out.sort()
    return out


def pending():
    since = datetime.datetime.fromisoformat(SINCE)
    st = load_state()
    return [(t, s, ti) for (t, s, ti) in records()
            if t > since and (st.get(s) or {}).get("state") != "published"]


def emit(slug):
    path = os.path.join(ROOT, "editorial", slug + ".json")
    if not os.path.exists(path):
        print("مفيش سجل: " + slug, file=sys.stderr)
        return 2
    subprocess.run([sys.executable, os.path.join(HERE, "blogger.py"),
                    "--story", path, "--payload-only"], check=True,
                   stdout=subprocess.DEVNULL)
    payload = os.path.join(ROOT, "out", "blogger", slug + ".json")
    d = json.load(open(payload, encoding="utf-8"))
    print(base64.b64encode(gzip.compress(d["content"].encode(), 9)).decode())
    return 0


def mark(slug, state="published", why=""):
    st = load_state()
    st[slug] = {"at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "title": next((ti for (_, s, ti) in records() if s == slug), ""),
                "state": state}
    if why:
        st[slug]["why"] = why
    save_state(st)
    if state != "published":
        with open(DEFERRED, "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": st[slug]["at"], "slugs": slug, "state": "deferred",
                                "why": why[:200]}, ensure_ascii=False) + "\n")
    print("%s -> %s" % (slug, state))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--next", action="store_true")
    ap.add_argument("--emit")
    ap.add_argument("--mark")
    ap.add_argument("--fail", nargs=2, metavar=("SLUG", "WHY"))
    a = ap.parse_args()
    if a.status:
        p = pending()
        st = load_state()
        print("منشور على بلوجر: %d · مستني: %d" % (
            sum(1 for v in st.values() if v.get("state") == "published"), len(p)))
        for t, s, ti in p[:5]:
            print("  مستني %s | %s" % (t.strftime("%m-%d %H:%M"), s))
        return 0
    if a.next:
        p = pending()
        print(p[0][1] if p else "")
        return 0
    if a.emit:
        return emit(a.emit)
    if a.mark:
        return mark(a.mark)
    if a.fail:
        return mark(a.fail[0], "failed", a.fail[1])
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
