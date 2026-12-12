# -*- coding: utf-8 -*-
"""Every temporary exception carries a clock. This says when one has run out, so the cycle
reports it without anyone having to remember the date."""
import json, datetime

FEED = "/home/sandbox/out/parts.json"
now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2)))
d = json.load(open(FEED, encoding="utf-8"))
out = []
for law in d.get("laws", []):
    ex = law.get("exception_ar")
    if not ex:
        continue
    if ex.get("closed_at"):
        out.append("closed: %s on %s — %s" % (ex["id"], law["id"], ex.get("closed_reason_ar") or "اتقفلت"))
        continue
    dl = datetime.datetime.strptime(ex["deadline"], "%Y-%m-%dT%H:%M:%S%z")
    left = dl - now
    if left.total_seconds() <= 0:
        out.append("EXPIRED: %s (%s) — %s" % (ex["id"], law["id"], ex.get("on_expiry_ar")))
    else:
        out.append("exception %s on %s still inside its clock: %d hours left (ends %s)"
                   % (ex["id"], law["id"], int(left.total_seconds() // 3600), dl.strftime("%Y-%m-%d %H:%M")))
print("\n".join(out) if out else "no temporary exceptions on the books")
