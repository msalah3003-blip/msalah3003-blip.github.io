# -*- coding: utf-8 -*-
"""law-028: no quantity or design number is bent to fit a statistical range. The range describes.

Reads every project report in pol/projects/*.json and applies four rules:
  R1  a design value whose basis.type is "indicator" (the indicator describes, it does not decide)
  R2  status "محسوب" with basis.type "design_decision" and no written reason in basis.text
  R3  status "لم يُقرأ" carrying a number instead of null
  R4  basis.type "code" without both page and clause

Two indicators are legitimate by name (steel.ratio, steel.per_page) and are exempt from R1 only.
The run always self-tests on an injected violation first: a checker that cannot catch a planted
breach may not report a clean report.
"""
import glob, json, os, sys, time

DIR = "/home/sandbox/pol/projects"
OUT = "/home/sandbox/out/law028.json"
INDICATOR_OK = {"steel.ratio", "steel.per_area"}   # indicators that are meant to be indicators
STATUS = {"محسوب", "مفترض", "لم يُقرأ"}


def check_items(items):
    v = []
    for it in items:
        i = it.get("id") or "?"
        b = it.get("basis") or {}
        t = b.get("type")
        st = it.get("status")
        val = it.get("value")
        if st not in STATUS:
            v.append({"id": i, "rule": "R0", "why": "status مش من التلاتة: %r" % st})
        if t == "indicator" and i not in INDICATOR_OK:
            v.append({"id": i, "rule": "R1", "why": "المؤشر مستخدم كقيمة تصميم (%s = %s)" % (i, val)})
        if st == "محسوب" and t == "design_decision" and not (b.get("text") or "").strip():
            v.append({"id": i, "rule": "R2", "why": "قرار تصميم محسوب من غير سبب مكتوب"})
        if st == "لم يُقرأ" and isinstance(val, (int, float)) and not isinstance(val, bool):
            v.append({"id": i, "rule": "R3", "why": "حالة «لم يُقرأ» ومعاها رقم %r" % val})
        if t == "code" and not ((b.get("page") or "").strip() and (b.get("clause") or "").strip()):
            v.append({"id": i, "rule": "R4", "why": "بند كود من غير صفحة أو بند مرجعي"})
    return v


def selftest():
    """A planted breach of each rule must be caught, or the run is blind."""
    planted = [
        {"id": "x.r1", "value": 1, "status": "محسوب", "basis": {"type": "indicator", "text": ""}},
        {"id": "x.r2", "value": 1, "status": "محسوب", "basis": {"type": "design_decision", "text": ""}},
        {"id": "x.r3", "value": 5, "status": "لم يُقرأ", "basis": {"type": "calculation", "text": ""}},
        {"id": "x.r4", "value": 1, "status": "محسوب", "basis": {"type": "code", "page": "", "clause": ""}},
    ]
    got = {x["rule"] for x in check_items(planted)}
    need = {"R1", "R2", "R3", "R4"}
    return sorted(need - got)


def main():
    missing = selftest()
    if missing:
        print("SELFTEST FAILED: rules that did not fire on a planted breach: %s" % ", ".join(missing))
        print("a clean result from this run would be meaningless, so nothing was written")
        return 2
    print("selftest ok: all four rules fire on planted breaches")
    reports = sorted(glob.glob(os.path.join(DIR, "*.json")))
    if not reports:
        print("law-028: no project reports in %s" % DIR)
        return 0
    allv, per = [], []
    for rp in reports:
        d = json.load(open(rp, encoding="utf-8"))
        items = d.get("items") or []
        v = check_items(items)
        per.append({"report": os.path.basename(rp), "items": len(items), "violations": len(v)})
        for x in v:
            x["report"] = os.path.basename(rp)
        allv += v
    doc = {"checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "reports": per, "violations": allv}
    json.dump(doc, open(OUT, "w"), ensure_ascii=False, indent=1)
    print("law-028: %d report(s), %d item(s), %d violation(s)" % (len(per), sum(p["items"] for p in per), len(allv)))
    for x in allv[:20]:
        print("  %s %s — %s" % (x["report"], x["id"], x["why"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
