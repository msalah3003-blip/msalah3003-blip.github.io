#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Builds plan4.json - the design service (خطة 4).

The ladder is his: plot and idea, execution sheets, BIM, energy study. What each
package includes, what it costs and whether it is offered anywhere are facts
that have to be written down before they can be shown. This file reads them from
plan4-packages.json and says plainly what is still missing, instead of dressing
an empty package up as a finished one.

Run: python3 tools/build_plan4.py <out.json> [packages.json]
"""
import json, sys, os, datetime, urllib.request

NOW = datetime.datetime.now(datetime.timezone.utc)
PROFILES_URL = "https://msalah3003-blip.github.io/empire-app/status/plan2-profiles.json"


def offered_now():
    """What is actually on sale today, read from the profile registry - not a package."""
    try:
        req = urllib.request.Request(PROFILES_URL, headers={"User-Agent": "empire-plan4/1"})
        with urllib.request.urlopen(req, timeout=20) as r:
            reg = json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return {"state": "unavailable", "items": [],
                "reason_ar": "ملف الملفات الشخصية لم يُقرأ، فمافيش قائمة بالمعروض حاليا."}
    items = []
    for key, pr in (reg.get("profiles") or {}).items():
        obs = pr.get("observed") or {}
        if not obs.get("read_at"):
            continue
        for g in (obs.get("gigs") or []):
            items.append({"platform": pr.get("label") or key, "what": g.get("title"),
                          "price": g.get("from"), "url": pr.get("url"),
                          "read_at": obs.get("read_at")})
        if not (obs.get("gigs") or []) and obs.get("rate"):
            items.append({"platform": pr.get("label") or key,
                          "what": "سعر ساعة على الملف: " + str(obs.get("headline") or ""),
                          "price": obs.get("rate"), "url": pr.get("url"),
                          "read_at": obs.get("read_at")})
    return {"state": "live" if items else "unavailable", "items": items,
            "reason_ar": None if items else "الملفات مقروءة لكن مفيش خدمة منشورة عليها."}


def iso(dt):
    return dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "plan4.json"
    src = sys.argv[2] if len(sys.argv) > 2 else "plan4-packages.json"
    reg = {}
    if os.path.exists(src):
        try:
            reg = json.load(open(src, encoding="utf-8"))
        except Exception:
            reg = {}

    rows, defined, offered = [], 0, 0
    for p in sorted(reg.get("packages") or [], key=lambda x: int(x.get("order") or 0)):
        inc = p.get("includes")
        price = p.get("price")
        off = bool(p.get("offered_at") and p.get("offer_url"))
        if inc:
            defined += 1
        if off:
            offered += 1
        missing = []
        if not inc:
            missing.append("المحتوى")
        if not price:
            missing.append("السعر")
        if not off:
            missing.append("صفحة العرض")
        if off:
            state, state_ar = "offered", "معروض"
            reason = None
        elif inc:
            state, state_ar = "defined_not_offered", "متحدد وغير معروض"
            reason = "الباقة متحددة المحتوى، لكن مفيش صفحة عرض منشورة لها."
        else:
            state, state_ar = "undefined", "مش متحددة"
            reason = "المحتوى والسعر لسه ما اتحددوش، فمافيش حاجة تتعرض للعميل."
        rows.append({
            "id": p.get("id"), "order": p.get("order"),
            "title_ar": p.get("title_ar"), "subtitle_ar": p.get("subtitle_ar"),
            "includes": inc, "price": price,
            "state": state, "state_ar": state_ar, "state_reason_ar": reason,
            "missing_ar": missing,
            "offer_url": p.get("offer_url"),
        })

    feed = {
        "schema": "empire.plan4/1",
        "generated_at": iso(NOW),
        "refresh_seconds": 3600,
        "ladder_from": reg.get("order_from"),
        "summary": {"packages": len(rows), "defined": defined, "offered": offered},
        "packages": rows,
        "offered_now": offered_now(),
        "note_ar": ("السلم جاي من كلامه. المحتوى والسعر وصفحة العرض بيانات في plan4-packages.json، "
                    "فتتكتب هناك وتظهر هنا من غير أي تغيير في الكود. واللي مش مكتوب يظهر غير متاح."),
    }
    json.dump(feed, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote %s | packages %d | defined %d | offered %d" % (out, len(rows), defined, offered))
    for r in rows:
        print("  %d %-34s %-18s missing=%s" % (r["order"], r["title_ar"], r["state"], ",".join(r["missing_ar"])))


if __name__ == "__main__":
    main()
