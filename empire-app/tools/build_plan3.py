#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Builds plan3.json - the commission line (خطة 3).

What this file will not do:
  * print a commission rate nobody read from the programme's own page;
  * print a pending balance the sources do not carry;
  * print a placement (which product sits where) without a row saying so.

Money comes from the published earnings file and keeps that file's read time.
Rates come from plan3-programs.json, one entry per programme, written when
someone reads the rate off the programme's page.

Run: python3 tools/build_plan3.py <out.json> [programs.json] [earnings.json]
"""
import json, sys, os, datetime, urllib.request

NOW = datetime.datetime.now(datetime.timezone.utc)
EA_URL = "https://msalah3003-blip.github.io/empire-app/data/earnings-415645e604afb7e40e1dbc609bf154bf.json"
PROG_URL = "https://msalah3003-blip.github.io/empire-app/status/plan3-programs.json"

STATE_AR = {
    "connected": "مقروء",
    "needs_login": "يحتاج دخول",
    "no_data": "بلا بيانات",
    "error": "خطأ في القراءة",
}
PLAT_AR = {"affiliate": "تسويق بالعمولة", "adsense": "إعلانات", "other": "أخرى", "youtube": "يوتيوب", "facebook": "فيسبوك"}
MONEY_PLATFORMS = ("affiliate", "adsense", "other")


def iso(dt):
    return dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "empire-plan3/1"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read().decode("utf-8", "replace")), r.status
    except Exception as e:
        return None, getattr(e, "code", 0)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "plan3.json"
    progs_path = sys.argv[2] if len(sys.argv) > 2 else None
    ea_path = sys.argv[3] if len(sys.argv) > 3 else None

    reg = {}
    src = "Pages"
    if progs_path and os.path.exists(progs_path):
        try:
            reg = json.load(open(progs_path, encoding="utf-8"))
            src = progs_path
        except Exception:
            reg = {}
    else:
        reg, _ = get_json(PROG_URL) or {}
    print("registry:", src, "| entries:", len(reg.get("programs") or {}))

    ea = None
    if ea_path and os.path.exists(ea_path):
        ea = json.load(open(ea_path, encoding="utf-8"))
    else:
        ea, _ = get_json(EA_URL)

    rows = []
    for a in ((ea or {}).get("accounts") or []):
        plat = str(a.get("platform") or "").lower()
        if plat not in MONEY_PLATFORMS:
            continue
        st = str(a.get("state") or "")
        rate = (reg.get("programs") or {}).get(str(a.get("id"))) or {}
        earned = None
        if a.get("amount") is not None and a.get("read_at"):
            earned = {"amount": a.get("amount"), "currency": a.get("currency") or None,
                      "read_at": a.get("read_at")}
        rows.append({
            "id": a.get("id"),
            "name": a.get("name") or a.get("id"),
            "platform": plat,
            "platform_ar": PLAT_AR.get(plat, plat),
            "state": st or "no_data",
            "state_ar": STATE_AR.get(st, "غير متاح"),
            "note_ar": a.get("stateText") or None,
            "url": a.get("url") or None,
            "rate": {"pct": rate.get("pct"), "text": rate.get("text"),
                     "source": rate.get("source"), "read_at": rate.get("read_at")} if rate else None,
            "rate_checked": (reg.get("rate_checked") or {}).get(str(a.get("id"))),
            "earned": earned,
            "pending": None,
        })

    order = {"connected": 0, "error": 1, "needs_login": 2, "no_data": 3}
    rows.sort(key=lambda r: (order.get(r["state"], 9), str(r["name"])))

    tot = {}
    for r in rows:
        e = r.get("earned")
        if e and e.get("currency") and e.get("amount") is not None:
            tot[e["currency"]] = tot.get(e["currency"], 0) + float(e["amount"])
    counts = {}
    for r in rows:
        counts[r["state"]] = counts.get(r["state"], 0) + 1

    placements = reg.get("placements") or []
    feed = {
        "schema": "empire.plan3/1",
        "generated_at": iso(NOW),
        "refresh_seconds": 3600,
        "sources": {
            "earnings": {"url": EA_URL, "generated_at": (ea or {}).get("generated_at")},
            "rates": {"url": PROG_URL, "updated_at": reg.get("updated_at")},
        },
        "summary": {
            "programs": len(rows),
            "by_state": counts,
            "earned_by_currency": [{"currency": k, "amount": round(v, 2)} for k, v in sorted(tot.items())],
            "earned_reads": sum(1 for r in rows if r.get("earned")),
            "rates_read": sum(1 for r in rows if (r.get("rate") or {}).get("pct") is not None),
            "pending": None,
            "pending_reason_ar": "ولا مصدر بيرسل رصيد معلّق لكل برنامج، فمافيش رقم معلّق هنا.",
        },
        "programs": rows,
        "placements": {
            "state": "live" if placements else "unavailable",
            "items": placements,
            "reason_ar": None if placements else
            "مفيش مصدر بيقول أي منتج اتحط فين. لما يتسجل موضع كل رابط في plan3-programs.json، الصفوف تظهر هنا.",
        },
    }
    json.dump(feed, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote %s | programs %d | earned reads %d | rates read %d | placements %d" % (
        out, len(rows), feed["summary"]["earned_reads"], feed["summary"]["rates_read"], len(placements)))
    for r in rows[:4]:
        print("  %-28s %-12s earned=%s rate=%s" % (r["name"][:28], r["state"],
              (r.get("earned") or {}).get("amount"), (r.get("rate") or {}).get("pct")))


if __name__ == "__main__":
    main()
