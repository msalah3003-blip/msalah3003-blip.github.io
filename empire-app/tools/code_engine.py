# -*- coding: utf-8 -*-
"""The engine: it holds no code of its own. A project names a country, the engine loads that
country's code file, and every rule resolves to a clause from that file or to an explicit gap.

Two rules of the house, both from the owner:
  - a clause missing from a country's file is reported as "مش في المرجع — محتاج مصدر", never skipped;
  - a rule that exists in one country and not another is not applied to the other. A rule applied
    where it does not belong is worse than a missing rule.
"""
import json, os

DIR = "/home/sandbox/site/empire-app/data/codes"
FILES = {"EG": "code-eg.json", "SA": "code-sa.json"}


def load(country):
    f = os.path.join(DIR, FILES.get(country, ""))
    if not FILES.get(country) or not os.path.exists(f):
        raise SystemExit("مفيش ملف كود للبلد %r — والافتراضي ممنوع: مفيش تخمين" % country)
    return json.load(open(f, encoding="utf-8"))


def resolve(country, item_id):
    """Return the clause for a rule in that country, or an explicit gap."""
    doc = load(country)
    for it in doc.get("items", []):
        if it["id"] == item_id:
            if it.get("status") != "مقروء":
                return {"id": item_id, "state": "not_read", "detail": "البند موجود بس حالته %r" % it.get("status")}
            state = it.get("state") or "resolved"
            return {"id": item_id, "state": state, "value": it.get("value"), "unit": it.get("unit"),
                    "code": it.get("code"), "edition": it.get("edition"),
                    "clause": it.get("clause"), "page": it.get("page")}
    for m in doc.get("missing", []):
        if m["id"] == item_id:
            return {"id": item_id, "state": "missing", "detail": m.get("why")}
    if item_id in (doc.get("no_counterpart") or []):
        return {"id": item_id, "state": "no_counterpart",
                "detail": "القاعدة دي مالهاش مقابل في كود البلد ده — مش بتتطبق"}
    return {"id": item_id, "state": "unknown", "detail": "المعرّف مش موجود في ملف كود %s" % country}


def applicable(country, item_ids):
    """What the engine will actually apply for a project in this country.

    A gap is never skipped and never turned into a rule: it is announced, and it blocks the
    verdict for that country. That is what stops an Egyptian rule from quietly judging Riyadh.
    """
    out = {"apply": [], "missing": [], "not_applied": [], "not_read": [], "plan_governed": []}
    for i in item_ids:
        r = resolve(country, i)
        if r["state"] == "plan_governed":
            out["plan_governed"].append(r)
        elif r["state"] == "resolved":
            out["apply"].append(r)
        elif r["state"] == "missing":
            out["missing"].append(r)
        elif r["state"] == "not_read":
            out["not_read"].append(r)
        else:
            out["not_applied"].append(r)
    out["blocked"] = bool(out["missing"] or out["not_read"] or out["not_applied"])
    out["blocked_by"] = [x["id"] for x in out["missing"] + out["not_read"] + out["not_applied"]]
    return out


def verdict(country, item_ids):
    """The verdict never says 'compliant' while a requested rule is a gap."""
    r = applicable(country, item_ids)
    if r["blocked"]:
        return {"verdict": "blocked", "country": country,
                "reason_ar": "بنود مش في المرجع — محتاج مصدر: %s. الحكم على البلد ده متوقف لحد ما تتقرأ"
                             % ", ".join(r["blocked_by"]),
                "applied": [x["id"] for x in r["apply"]]}
    if r["plan_governed"]:
        return {"verdict": "needs_plan", "country": country,
                "reason_ar": "بنود بيحددها المخطط/الاشتراطات المعتمدة للمنطقة: %s — الحكم بيتوقف على نسخة المخطط المعتمد"
                             % ", ".join(x["id"] for x in r["plan_governed"]),
                "applied": [x["id"] for x in r["apply"]]}
    return {"verdict": "checked", "country": country, "applied": [x["id"] for x in r["apply"]]}


def verify_split():
    """The split must not move a single number: every item in the code file has to match the
    library it came from, id by id and value by value."""
    lib = json.load(open("/home/sandbox/site/empire-app/data/design-bases.json", encoding="utf-8"))
    src = {}
    for bt in lib["building_types"].values():
        for items in (bt.get("categories") or {}).values():
            for it in items:
                src[it["id"]] = it
    code = {i["id"]: i for i in load("EG")["items"]}
    moved, lost, extra, filled = [], [], [], []
    for i, it in src.items():
        c = code.get(i)
        if not c:
            lost.append(i)
            continue
        empty = all(it.get(k) in (None, "", []) for k in ("value", "unit", "clause", "page"))
        if empty and c.get("value") not in (None, ""):
            filled.append(i)          # a row that was empty in the library and is now sourced
            continue
        if (c.get("value"), c.get("unit"), c.get("clause"), c.get("page")) != \
           (it.get("value"), it.get("unit"), it.get("clause"), it.get("page")):
            moved.append({"id": i, "library": [it.get("value"), it.get("clause"), it.get("page")],
                          "code": [c.get("value"), c.get("clause"), c.get("page")]})
    for i in code:
        if i not in src:
            extra.append(i)
    added_ok = [i for i in extra if i.startswith("urban.")]
    unexpected = [i for i in extra if not i.startswith("urban.")]
    return {"library_items": len(src), "code_items": len(code),
            "numbers_moved": moved, "lost": lost, "filled_from_source": filled,
            "added_from_law_144": len(added_ok), "unexpected_extra": unexpected}


def selftest():
    """A gap must block the verdict; a fully sourced set must pass."""
    bad = verdict("SA", ["urban.setbacks", "urban.lighting_room"])
    good = verdict("SA", ["urban.setbacks", "urban.far"])
    plan = verdict("EG", ["urban.height_cities"])
    problems = []
    if bad["verdict"] != "blocked":
        problems.append("a missing clause did not block the verdict")
    if good["verdict"] != "checked":
        problems.append("a fully sourced set was blocked")
    if plan["verdict"] != "needs_plan":
        problems.append("a plan-governed rule did not ask for the approved plan")
    return problems


if __name__ == "__main__":
    probs = selftest()
    if probs:
        print("SELFTEST FAILED: " + " · ".join(probs))
        raise SystemExit(2)
    print("selftest ok: a gap blocks the verdict, a sourced set passes")

    eg, sa = load("EG"), load("SA")
    print("مصر: %d بند (%d مقروء) · أكواد: %s" % (len(eg["items"]), eg["counts"]["read"], ", ".join(eg["codes"])))
    print("السعودية: %d بند مقروء · %d بند مسمى «مش في المرجع»" % (len(sa["items"]), len(sa["missing"])))
    v = verify_split()
    print("فصل الكود عن المحرك: %d بند في المكتبة، %d في ملف الكود، أرقام اتحركت: %d، ضاع: %d، "
          "زوّدنا %d بند بمصدرهم من اللائحة 144/2009، و%d صف كان فاضي في المكتبة واتقري بمصدره، "
          "وزايد غير متوقع: %d"
          % (v["library_items"], v["code_items"], len(v["numbers_moved"]), len(v["lost"]),
             v["added_from_law_144"], len(v["filled_from_source"]), len(v["unexpected_extra"])))
    for m in v["numbers_moved"][:5]:
        print("  MOVED", m)
