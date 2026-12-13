# -*- coding: utf-8 -*-
"""التحقق من adjacency.json: كل زوج بيشاور على نوع موجود، وكل نوع مستخدم، والملف مقروء ومحفوظ."""
import json, hashlib, os

R = "/downloads/space-programming/"
raw = open(R + "adjacency.json", "rb").read()
adj = json.loads(raw)
priv = json.load(open(R + "privacy.json", encoding="utf-8"))
types = set(priv["space_types"])
pairs = adj.get("pairs", [])
pref = adj.get("preferred", [])

def key(p):
    return tuple(sorted((p["a"], p["b"])))

problems = []
seen = {}
for p in pairs:
    for side in ("a", "b"):
        if p[side] not in types:
            problems.append("نوع مش موجود: %s في الزوج %s↔%s" % (p[side], p["a"], p["b"]))
    k = key(p)
    if k in seen:
        problems.append("زوج مكرر: %s↔%s (مع %s↔%s)" % (p["a"], p["b"], seen[k]["a"], seen[k]["b"]))
    seen[k] = p
    if not p.get("verdict"):
        problems.append("زوج بلا حكم: %s↔%s" % (p["a"], p["b"]))
    if not (p.get("reason") or p.get("rule")):
        problems.append("زوج بلا سبب: %s↔%s" % (p["a"], p["b"]))

pref_keys = {key(p) for p in pref}
dup_pref = pref_keys & set(seen)
if dup_pref:
    problems.append("أزواج مكررة بين pairs و preferred: %d" % len(dup_pref))

verdicts = {}
for p in pairs:
    verdicts[p["verdict"]] = verdicts.get(p["verdict"], 0) + 1

print("pairs", len(pairs), "| preferred", len(pref), "| أنواع في privacy", len(types))
print("أحكام:", verdicts)
print("sha256:", hashlib.sha256(raw).hexdigest())
print("bytes:", len(raw), "| path:", R + "adjacency.json")
print("مشاكل:", len(problems))
for x in problems[:10]:
    print("   ", x)
