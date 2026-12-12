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
            return {"id": item_id, "state": "resolved", "value": it.get("value"), "unit": it.get("unit"),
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
    """What the engine will actually apply for a project in this country."""
    out = {"apply": [], "missing": [], "not_applied": [], "not_read": []}
    for i in item_ids:
        r = resolve(country, i)
        if r["state"] == "resolved":
            out["apply"].append(r)
        elif r["state"] == "missing":
            out["missing"].append(r)
        elif r["state"] == "not_read":
            out["not_read"].append(r)
        else:
            out["not_applied"].append(r)
    return out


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
    moved, lost, extra = [], [], []
    for i, it in src.items():
        c = code.get(i)
        if not c:
            lost.append(i)
            continue
        if (c.get("value"), c.get("unit"), c.get("clause"), c.get("page")) != \
           (it.get("value"), it.get("unit"), it.get("clause"), it.get("page")):
            moved.append({"id": i, "library": [it.get("value"), it.get("clause"), it.get("page")],
                          "code": [c.get("value"), c.get("clause"), c.get("page")]})
    for i in code:
        if i not in src:
            extra.append(i)
    return {"library_items": len(src), "code_items": len(code),
            "numbers_moved": moved, "lost": lost, "extra": extra}


if __name__ == "__main__":
    eg, sa = load("EG"), load("SA")
    print("مصر: %d بند (%d مقروء) · أكواد: %s" % (len(eg["items"]), eg["counts"]["read"], ", ".join(eg["codes"])))
    print("السعودية: %d بند مقروء · %d بند مسمى «مش في المرجع»" % (len(sa["items"]), len(sa["missing"])))
    v = verify_split()
    print("فصل الكود عن المحرك: %d بند في المكتبة، %d في ملف الكود، أرقام اتحركت: %d، ضاع: %d، زاد: %d"
          % (v["library_items"], v["code_items"], len(v["numbers_moved"]), len(v["lost"]), len(v["extra"])))
    for m in v["numbers_moved"][:5]:
        print("  MOVED", m)
