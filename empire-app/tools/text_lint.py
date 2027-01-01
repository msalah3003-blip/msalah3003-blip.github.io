# -*- coding: utf-8 -*-
"""law-024: no < > ≥ ≤ in Arabic text, and no minus sign glued to a number.

It walks every Arabic string in the register and reports the exact field and the offending
fragment. A hit is a finding to fix, never an automatic rewrite: a machine that silently edits
text is how a wrong number survives.
"""
import json, re

PARTS = "/home/sandbox/out/parts.json"
BANNED = {"<": "أصغر من", ">": "أكبر من", "≥": "لا يقل عن", "≤": "لا يزيد عن"}
NEG = re.compile(r"(^|[\s(])-(\d)")
SELF_PATH = ".laws[-1]NEVER"   # no exemption: a law that needs one is a law that failed this check

def walk(node, path, out):
    if isinstance(node, dict):
        for k, v in node.items():
            walk(v, path + "." + str(k), out)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            walk(v, "%s[%d]" % (path, i), out)
    elif isinstance(node, str):
        if path.endswith(".quote") or not re.search(r"[\u0600-\u06FF]", node):
            return          # verbatim source text and non-Arabic strings are not Arabic prose
        if path.startswith(SELF_PATH):
            return          # law-024 names the banned symbols on purpose
        for ch, word in BANNED.items():
            if ch in node:
                out.append((path, ch, word, node[:90].replace("\n", " ")))
        m = NEG.search(node)
        if m:
            out.append((path, "-N", "منسوب سالب", node[:90].replace("\n", " ")))

def main():
    global SELF_PATH
    d = json.load(open(PARTS, encoding="utf-8"))
    for i, l in enumerate(d.get("laws", [])):
        if l.get("id") == "law-024":
            SELF_PATH = ".laws[%d]" % i
    hits = []
    walk(d, "", hits)
    seen = set()
    uniq = []
    for h in hits:
        if h[0] in seen:
            continue
        seen.add(h[0])
        uniq.append(h)
    print("text lint (law-024): %d fields with a banned symbol" % len(uniq))
    for path, ch, word, frag in uniq[:15]:
        print("  %s -> %s (اكتب «%s») | %s" % (path, ch, word, frag))
    json.dump({"checked_at": __import__("time").strftime("%Y-%m-%dT%H:%M:%S%z"), "hits": [{"field": p, "symbol": c, "fragment": f} for p, c, w, f in uniq]},
              open("/home/sandbox/out/text_lint.json", "w"), ensure_ascii=False, indent=1)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
