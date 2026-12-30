#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Price gate: no page ships a price number or priceCurrency without an approval stamp.

Rule (main, 30 Dec 2026): a number on a product page is a promise to a buyer. Any page
that carries a price-looking number or a schema priceCurrency must also carry an approval
stamp naming the message that approved it:

    <meta name="price-approval" content="agentmsg-01XXXXXXXX...">
    <!-- price-approval: agentmsg-01XXXXXXXX... -->

Pages that already shipped with a price before the gate existed are recorded in
data/price-baseline.json by `snapshot`; the gate fails only on pages that are NOT in that
baseline and have no stamp. Re-record the baseline only when the change is intended.

    python3 tools/price_gate.py check [root]      # exit 1 on unapproved price pages
    python3 tools/price_gate.py snapshot [root]   # record today's pages into the baseline
    python3 tools/price_gate.py list [root]       # print every page with a price
    python3 tools/price_gate.py selftest
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE = os.path.join(ROOT, "data", "price-baseline.json")
SKIP_DIRS = {"tools", ".github", "results", "patches", "node_modules", ".git", "_src", "data"}

PRICE = re.compile(r"\d[\d,\.]*\s*(?:جنيه|ج\.م|EGP|LE\b|USD|\$|ريال|درهم|دينار)")
STAMP = re.compile(r"price-approval[^>]{0,80}?(agentmsg-[0-9A-Za-z]{20,}|chatevent-[0-9A-Za-z]{20,})")
DIA = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]")

def pages(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            if fn.endswith(".html"):
                yield os.path.join(dirpath, fn)

def scan(text):
    """Return (has_price, has_currency, stamp) for one page's text."""
    t = DIA.sub("", text)
    return bool(PRICE.search(t)), ("priceCurrency" in t), bool(STAMP.search(t))

def offenders(root):
    out = []
    for p in pages(root):
        try:
            text = open(p, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        has_price, has_cur, stamp = scan(text)
        if (has_price or has_cur) and not stamp:
            out.append((os.path.relpath(p, root), has_price, has_cur))
    return sorted(out)

def load_baseline():
    try:
        return set(json.load(open(BASELINE, encoding="utf-8"))["pages"])
    except (OSError, ValueError, KeyError):
        return set()

def cmd_check(root):
    base = load_baseline()
    bad = [o for o in offenders(root) if o[0] not in base]
    total = len(offenders(root))
    print("price gate: %d page(s) carry a price, %d grandfathered, %d unapproved"
          % (total, len(base), len(bad)))
    for rel, hp, hc in bad[:60]:
        print("  UNAPPROVED %s%s" % (rel, " [priceCurrency]" if hc else ""))
    return 1 if bad else 0

def cmd_snapshot(root):
    rows = [o[0] for o in offenders(root)]
    os.makedirs(os.path.dirname(BASELINE), exist_ok=True)
    json.dump({"recorded": "2026-12-30", "pages": rows}, open(BASELINE, "w", encoding="utf-8"),
              ensure_ascii=False, indent=0, sort_keys=True)
    print("recorded %d page(s) -> %s" % (len(rows), BASELINE))
    return 0

def cmd_list(root):
    for rel, hp, hc in offenders(root):
        print("%s\tprice=%d\tpriceCurrency=%d" % (rel, hp, hc))
    return 0

def selftest():
    cases = [
        ("<p>السعر ٢٧٥ جنيه</p>", True, False, False),
        ("<p>275 جنيه</p>", True, False, False),
        ("<p>priceCurrency</p>", False, True, False),
        ('<meta name="price-approval" content="agentmsg-01MB26GG86460DRHHV8WDHG84S">', False, False, True),
        ("<p>السعر المخطّط</p>", False, False, False),
        ("<p>1,500 EGP</p>", True, False, False),
    ]
    ok = 0
    for text, hp, hc, st in cases:
        got = scan(text)
        if got == (hp, hc, st):
            ok += 1
        else:
            print("FAIL %r -> %r expected %r" % (text, got, (hp, hc, st)))
    print("selftest %d/%d" % (ok, len(cases)))
    return 0 if ok == len(cases) else 1

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    arg = sys.argv[2] if len(sys.argv) > 2 else ROOT
    sys.exit({"check": cmd_check, "snapshot": cmd_snapshot, "list": cmd_list,
              "selftest": lambda _r: selftest()}[cmd](arg))
