#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Builds plan3.json - the commission line (خطة 3).

His spec, 08:20 on 8 Dec: how many sites we open and how many more are planned,
what we sell, who we sell it to, how many products sold, the profit, the minimum
payout per programme, and the next development - kept current as a standing
routine rather than written once.

What this file will not do:
  * print a commission rate nobody read from the programme's own page;
  * print a pending balance, a sales count or a planned site count the sources
    do not carry;
  * print a placement (which product sits where) without a row saying so.

Money comes from the published earnings file and keeps that file's read time.
Sites and audience come from the published queue file and keep its read time.
Rates and minimum payouts come from plan3-programs.json, written when someone
reads them off the programme's page.

Run: python3 tools/build_plan3.py <out.json> [programs.json] [earnings.json]
"""
import json, sys, os, datetime, urllib.request

NOW = datetime.datetime.now(datetime.timezone.utc)
EA_URL = "https://msalah3003-blip.github.io/empire-app/data/earnings-415645e604afb7e40e1dbc609bf154bf.json"
PROG_URL = "https://msalah3003-blip.github.io/empire-app/status/plan3-programs.json"
QUEUE_URL = "https://msalah3003-blip.github.io/empire-app/data/queue-96d876d33df4a5694f901ea85c172fdf.json"

STATE_AR = {
    "connected": "مقروء",
    "needs_login": "يحتاج دخول",
    "no_data": "بلا بيانات",
    "error": "خطأ في القراءة",
}
PLAT_AR = {"affiliate": "تسويق بالعمولة", "adsense": "إعلانات", "other": "أخرى",
           "youtube": "يوتيوب", "facebook": "فيسبوك"}
MONEY_PLATFORMS = ("affiliate", "adsense", "other")
SITE_PLATFORMS = ("blogger", "wordpress")


def iso(dt):
    return dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "empire-plan3/1"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return None


def site_facts():
    """Sites that exist and an audience that was actually read, from the queue file."""
    q = get_json(QUEUE_URL)
    if not q:
        return None
    accts = q.get("accounts") or []
    kinds = {}
    for a in accts:
        p = str(a.get("platform") or "").lower()
        if p in SITE_PLATFORMS and a.get("url"):
            kinds[p] = kinds.get(p, 0) + 1
    fol = [a["followers"] for a in accts
           if isinstance(a.get("followers"), dict) and a["followers"].get("value") is not None]
    newest = None
    for f in fol:
        r = f.get("read_at")
        if r and (newest is None or str(r) > newest):
            newest = str(r)
    return {
        "sites_open": sum(kinds.values()),
        "site_kinds": kinds,
        "sites_read_at": q.get("generated_at"),
        "channels_read": len(fol),
        "followers_total": int(sum(float(f.get("value") or 0) for f in fol)),
        "followers_read_at": newest,
        "queue_generated_at": q.get("generated_at"),
    }


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "plan3.json"
    progs_path = sys.argv[2] if len(sys.argv) > 2 else None
    ea_path = sys.argv[3] if len(sys.argv) > 3 else None

    reg, src = {}, "Pages"
    if progs_path and os.path.exists(progs_path):
        try:
            reg = json.load(open(progs_path, encoding="utf-8"))
            src = progs_path
        except Exception:
            reg = {}
    else:
        reg = get_json(PROG_URL) or {}
    print("registry:", src, "| entries:", len(reg.get("programs") or {}))

    ea = None
    if ea_path and os.path.exists(ea_path):
        ea = json.load(open(ea_path, encoding="utf-8"))
    else:
        ea = get_json(EA_URL)

    minp = reg.get("min_payout") or {}
    rows = []
    for a in ((ea or {}).get("accounts") or []):
        plat = str(a.get("platform") or "").lower()
        if plat not in MONEY_PLATFORMS:
            continue
        st = str(a.get("state") or "")
        key = str(a.get("id"))
        rate = (reg.get("programs") or {}).get(key) or {}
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
            "rate_checked": (reg.get("rate_checked") or {}).get(key),
            "min_payout": minp.get(key),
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
    sf = site_facts()
    nd = reg.get("next_development") or []
    printed_payouts = sum(1 for r in rows if r.get("min_payout"))

    feed = {
        "schema": "empire.plan3/1",
        "generated_at": iso(NOW),
        "refresh_seconds": 3600,
        "sources": {
            "earnings": {"url": EA_URL, "generated_at": (ea or {}).get("generated_at")},
            "queue": {"url": QUEUE_URL, "generated_at": (sf or {}).get("queue_generated_at")},
            "rates": {"url": PROG_URL, "updated_at": reg.get("updated_at")},
        },
        "sites": {
            "open": (sf or {}).get("sites_open"),
            "open_kinds": (sf or {}).get("site_kinds") or {},
            "read_at": (sf or {}).get("sites_read_at"),
            "planned": None,
            "planned_reason_ar": "مفيش سجل بيقول كام موقع ناويين نفتحه بعد كده، فمفيش رقم مكتوب من عندنا.",
            "note_ar": "المواقع المفتوحة = صفحات ليها رابط عام في ملف الطابور.",
        },
        "audience": {
            "channels_read": (sf or {}).get("channels_read"),
            "followers_total": (sf or {}).get("followers_total"),
            "read_at": (sf or {}).get("followers_read_at"),
        },
        "sales": {
            "value": None,
            "reason_ar": "مفيش مصدر بيرسل عدد المنتجات المبيعة. اللي عندنا فلوس مقروءة من الحسابات، مش عدد.",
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
        "min_payout": {
            "printed": printed_payouts,
            "of": len(rows),
            "note_ar": "الحد الأدنى للتحويل بيتكتب لما يتقرأ من صفحة البرنامج نفسه، ومعه تاريخ القراءة.",
        },
        "programs": rows,
        "placements": {
            "state": "live" if placements else "unavailable",
            "items": placements,
            "reason_ar": None if placements else
            "مفيش منتج مسجل ولا موضع. لما يتسجل المنتج والموضع في plan3-programs.json، الصفوف تظهر هنا.",
        },
        "next_development": {
            "state": "live" if nd else "unavailable",
            "items": nd,
            "reason_ar": None if nd else
            "مفيش بند تطوير مسجل. السجل مفتوح، وأي بند يتكتب فيه يظهر هنا في التحديث اللي بعده.",
        },
    }
    json.dump(feed, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote %s | programs %d | earned reads %d | rates %d | min payouts %d | sites %s | placements %d | dev %d" % (
        out, len(rows), feed["summary"]["earned_reads"], feed["summary"]["rates_read"],
        printed_payouts, feed["sites"]["open"], len(placements), len(nd)))


if __name__ == "__main__":
    main()
