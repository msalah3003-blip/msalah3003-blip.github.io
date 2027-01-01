# -*- coding: utf-8 -*-
"""law-027: every correction is dated with its reason, and a replaced law is removed, not kept
beside the new one.

Each build fingerprints every law's text. A change appends one line to law-history.jsonl with the
date, the old and new fingerprint, and the reason field the law carries. A law that appears twice,
or two laws with the same text, is reported so the old one gets removed.
"""
import hashlib, json, os, time

PARTS = "/home/sandbox/out/parts.json"
SNAP = "/home/sandbox/pol/law_snapshot.json"
LOG = "/home/sandbox/out/law_history.jsonl"
SITE_LOG = "/home/sandbox/site/empire-app/data/law-history.jsonl"

def fp(text):
    return hashlib.sha256((text or "").strip().encode("utf-8")).hexdigest()[:12]

def main():
    d = json.load(open(PARTS, encoding="utf-8"))
    laws = d.get("laws", [])
    now = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    prev = json.load(open(SNAP, encoding="utf-8")) if os.path.exists(SNAP) else {"laws": {}}
    prev_laws = prev.get("laws", {})
    cur = {}
    lines = []
    for l in laws:
        cur[l["id"]] = {"fp": fp(l.get("text_ar")), "title": l.get("title_ar"), "issued_at": l.get("issued_at")}
        old = prev_laws.get(l["id"])
        if old and old.get("fp") != cur[l["id"]]["fp"]:
            lines.append({"at": now, "law": l["id"], "kind": "corrected",
                          "reason": l.get("change_reason_ar") or "تصحيح — السبب لازم يتكتب في change_reason_ar",
                          "from": old.get("fp"), "to": cur[l["id"]]["fp"], "title": l.get("title_ar")})
        if not old:
            lines.append({"at": now, "law": l["id"], "kind": "added",
                          "reason": l.get("source") or "", "from": None, "to": cur[l["id"]]["fp"],
                          "title": l.get("title_ar")})
    removed = [k for k in prev_laws if k not in cur]
    for k in removed:
        lines.append({"at": now, "law": k, "kind": "removed", "reason": "اتشال من السجل",
                      "from": prev_laws[k].get("fp"), "to": None, "title": prev_laws[k].get("title")})
    # the same rule written twice is the failure law-027 names
    seen_txt, seen_title, dup = {}, {}, []
    for l in laws:
        t = (l.get("text_ar") or "").strip()
        h = fp(t)
        if h in seen_txt:
            dup.append((l["id"], seen_txt[h], "نفس النص"))
        else:
            seen_txt[h] = l["id"]
        tt = (l.get("title_ar") or "").strip()
        if tt in seen_title:
            dup.append((l["id"], seen_title[tt], "نفس العنوان"))
        else:
            seen_title[tt] = l["id"]
    if lines:
        with open(LOG, "a", encoding="utf-8") as f:
            for row in lines:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        if os.path.isdir(os.path.dirname(SITE_LOG)):
            with open(SITE_LOG, "a", encoding="utf-8") as f:
                for row in lines:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
    json.dump({"at": now, "laws": cur}, open(SNAP, "w"), ensure_ascii=False, indent=1)
    print("law history (law-027): %d laws fingerprinted, %d new lines, %d duplicates"
          % (len(cur), len(lines), len(dup)))
    for a, b, why in dup:
        print("  DUPLICATE %s vs %s (%s) — القديم يتشال" % (a, b, why))
    for row in lines[:6]:
        print("  %s %s %s" % (row["kind"], row["law"], row.get("title")))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
