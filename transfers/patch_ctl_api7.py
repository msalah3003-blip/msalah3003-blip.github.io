"""Run on the laptop in the repo root: python patch_ctl_api7.py <path to ctl_api7.py>. Adds the enrich call to GET /payouts.
Asserts the anchor occurs exactly once; keeps the file's line endings; writes ctl_api7.py.bak-before-ctl8 first."""
import sys, shutil
p = sys.argv[1]
b = open(p, "rb").read()
nl = b"\r\n" if b"\r\n" in b else b"\n"
old = b'    rows = _payout_rows()' + nl + b'    return {"platforms": rows, "crossed_any": any(r["crossed"] for r in rows)}'
new = (b'    rows = _payout_rows()' + nl + b'    try:' + nl + b'        from .ctl_api8 import enrich_payouts' + nl +
       b'        rows = enrich_payouts(rows)' + nl + b'    except Exception:' + nl + b'        pass' + nl +
       b'    return {"platforms": rows, "crossed_any": any(r["crossed"] for r in rows)}')
assert b.count(old) == 1, "anchor count %d" % b.count(old)
shutil.copyfile(p, p + ".bak-before-ctl8")
open(p, "wb").write(b.replace(old, new))
print("patched", p)
