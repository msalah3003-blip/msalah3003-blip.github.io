#!/usr/bin/env python3
"""Read one pageview number for the GitHub Pages estate from Cloudflare.

Runs after tools/analytics_beacon.py has put the beacon on the pages and the
site has had a day to collect. Cloudflare Web Analytics data lives in the
GraphQL Analytics API, so one query returns every site in the account and their
sums: that is the "single number" the network reports, beside the Blogger
pageviews, never mixed with them.

  python3 tools/analytics_read.py --dry-run
      Print the query and exit. Needs nothing.

  CF_API_TOKEN=... CF_ACCOUNT_ID=... python3 tools/analytics_read.py [--days 30]
      Query and print per-site and total pageviews.

The token needs Account -> Account Analytics -> Read. Nothing is written except
data/analytics/latest.json, so the same daily job can publish the figure.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

ENDPOINT = "https://api.cloudflare.com/client/v4/graphql"
QUERY = """query Pageviews($account: String!, $start: Time!, $end: Time!) {
  viewer {
    accounts(filter: { accountTag: $account }) {
      rumPageloadEventsAdaptiveGroups(
        filter: { datetime_geq: $start, datetime_leq: $end }
        limit: 100
        orderBy: [count_DESC]
      ) {
        count
        sum { visits }
        dimensions { siteTag }
      }
    }
  }
}"""


def main():
    days = 30
    for i, a in enumerate(sys.argv):
        if a == "--days" and i + 1 < len(sys.argv):
            days = int(sys.argv[i + 1])
    end = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    start = end - timedelta(days=days)
    variables = {"account": os.environ.get("CF_ACCOUNT_ID", "<account-id>"),
                 "start": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "end": end.strftime("%Y-%m-%dT%H:%M:%SZ")}
    if "--dry-run" in sys.argv:
        print(QUERY)
        print(json.dumps(variables, indent=1))
        return 0

    tok, acct = os.environ.get("CF_API_TOKEN"), os.environ.get("CF_ACCOUNT_ID")
    if not tok or not acct:
        print("CF_API_TOKEN and CF_ACCOUNT_ID are required; nothing was queried", file=sys.stderr)
        return 2
    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
    body = json.loads(urllib.request.urlopen(req, timeout=60).read().decode())
    if body.get("errors"):
        print("cloudflare returned errors: %s" % json.dumps(body["errors"])[:500], file=sys.stderr)
        return 1
    groups = (body.get("data", {}).get("viewer", {}).get("accounts") or [{}])[0] \
        .get("rumPageloadEventsAdaptiveGroups", []) or []
    per_site = {}
    for g in groups:
        tag = (g.get("dimensions") or {}).get("siteTag") or "unknown"
        per_site[tag] = per_site.get(tag, 0) + int(g.get("count") or 0)
    total = sum(per_site.values())
    os.makedirs("data/analytics", exist_ok=True)
    with open("data/analytics/latest.json", "w", encoding="utf-8") as f:
        json.dump({"date": end.date().isoformat(), "days": days, "per_site": per_site,
                   "total_pageloads": total,
                   "note": "page loads from the Cloudflare beacon; blocked by some ad-blockers, "
                           "so this undercounts, and it is not a count of people"},
                  f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    print("%d days to %s: %d page loads across %d site(s)" % (days, end.date(), total, len(per_site)))
    for tag, n in sorted(per_site.items(), key=lambda kv: -kv[1]):
        print("  %-40s %8d" % (tag, n))
    return 0


if __name__ == "__main__":
    sys.exit(main())
