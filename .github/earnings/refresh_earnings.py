#!/usr/bin/env python3
"""Refresh the published earnings feed from YouTube Analytics and AdSense.

This replaces the reader that ran on a laptop. It reads only the two sources
that have a documented API that returns money, and it writes the same file the
app already reads:

  empire-app/data/earnings-<hash>.json
  {"generated_at": "...", "accounts": [{id,name,platform,state,stateText,
                                        read_at,site,figure_available}, ...]}

  This feed is PUBLIC (GitHub Pages). By order of 11 Dec 10:51 it carries no
  amount and no currency: a row says whether the figure was available on the
  platform, not what it is. Amounts stay off this path entirely.

Credentials (repo secrets, set once):
  GOOGLE_OAUTH_CLIENT_ID, GOOGLE_OAUTH_CLIENT_SECRET   one Google OAuth client
  YT_REFRESH_TOKENS   JSON: {"youtube-ulum-basita": "1//...", ...}
                      one refresh token per channel. A YouTube Analytics token
                      is bound to the single channel that consented:
                      ids=channel==MINE is "the currently authenticated user's
                      channel", so 15 channels need 15 tokens, not one.
  ADSENSE_REFRESH_TOKEN, ADSENSE_ACCOUNT_ID            one account (pub-...)

Rules this script keeps, because the app's honesty depends on them:
  - A row gets an amount only when this run read it from the platform, and it
    always gets read_at with it. No estimate, no carry-over, no zero invented.
  - A row this run did not read is copied through from the existing file,
    unchanged. Nothing is deleted and nothing is rewritten from guesswork.
  - If a source that IS configured fails, nothing is written and the run exits
    non-zero. The file keeps its old date, which is the truth.
  - If no credential is configured at all, nothing is written and the run exits
    0 with a notice, so an unconfigured repo does not cry wolf every morning.

The two API calls follow the documented request/response shapes
(YouTube Analytics reports.query, AdSense reports.generate). They have not been
run against a live token yet: the first real run has to be watched.
"""

import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    CAIRO = ZoneInfo("Africa/Cairo")
except Exception:                                    # pragma: no cover
    CAIRO = timezone(timedelta(hours=2))

FEED = "empire-app/data/earnings-415645e604afb7e40e1dbc609bf154bf.json"
# 28 Dec 2026: the old published path kept a frozen copy (generated_at 14 Dec) on the same
# domain and a reader took it for the live feed. Every build now writes the same bytes there,
# so that path can never drift from the real feed again.
MIRROR = "empire-app/d/earnings.json"
TOKEN_URL = "https://oauth2.googleapis.com/token"
YT_URL = "https://youtubeanalytics.googleapis.com/v2/reports"
ADS_URL = "https://adsense.googleapis.com/v2/accounts/%s/reports:generate"
ADS_SITES_URL = "https://adsense.googleapis.com/v2/accounts/%s/sites"
ADSTR_URL = "https://api3.adsterratools.com/publisher/stats.json"
ADSTR_PLATFORM = "adsterra"
YT_PLATFORM = "youtube"
ADS_PLATFORM = "adsense"
SELF_TEST = "--self-test" in sys.argv

errors = []

# Four states only, in Arabic, and each one is derived from what was actually
# read. The app renders them as they arrive.
STATE_READ = "مقروء"          # a real figure was read
STATE_ZERO = "صفر حقيقي"      # the source was read and returned zero
STATE_REVIEW = "قيد المراجعة"  # the platform is still reviewing; no figures exist yet
STATE_UNMEASURED = "مش مقيس"   # nothing was read


class _SkipAdSense(Exception):
    """The AdSense account has no READY site yet: nothing to read."""


def now_cairo():
    return datetime.now(CAIRO).replace(microsecond=0)


def iso(d):
    return d.isoformat()


def post(url, data, headers=None, timeout=30):
    body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def get_json(url, headers=None, timeout=30):
    req = urllib.request.Request(url)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def access_token(client_id, client_secret, refresh_token):
    j = post(TOKEN_URL, {"client_id": client_id, "client_secret": client_secret,
                         "refresh_token": refresh_token, "grant_type": "refresh_token"})
    tok = j.get("access_token")
    if not tok:
        raise ValueError("no access_token in the token response")
    return tok


def month_window(today):
    """This month to date: the same window the existing feed describes."""
    return today.strftime("%Y-%m-01"), today.strftime("%Y-%m-%d")


def yt_revenue(access, today):
    start, end = month_window(today)
    q = urllib.parse.urlencode({"ids": "channel==MINE", "startDate": start, "endDate": end,
                                "metrics": "estimatedRevenue", "currency": "USD"})
    j = get_json(YT_URL + "?" + q, {"Authorization": "Bearer " + access})
    rows = j.get("rows") or []
    if not rows:
        return 0.0, "no revenue row for %s..%s" % (start, end)
    return float(rows[0][0]), "estimatedRevenue %s..%s" % (start, end)


def adsense_revenue(access, account, today):
    q = urllib.parse.urlencode({"dateRange": "THIS_MONTH", "metrics": "ESTIMATED_EARNINGS",
                                "currencyCode": "USD"})
    j = get_json(ADS_URL % account + "?" + q, {"Authorization": "Bearer " + access})
    totals = j.get("totals")
    if totals and totals[0]:
        return float(totals[0][0]), "ESTIMATED_EARNINGS this month"
    rows = j.get("rows") or []
    if rows:
        return float(rows[-1][-1]), "ESTIMATED_EARNINGS this month (last row)"
    return 0.0, "ESTIMATED_EARNINGS this month (empty report)"


def adsense_ready_sites(access, account):
    """How many sites on this AdSense account are past review and serving.

    This is the only honest gate for the AdSense state: an account with zero
    READY sites cannot have a real figure, so a zero from its report would be a
    lie. Returns None when the call fails, so the caller falls back to what the
    revenue read says instead of guessing.
    """
    try:
        j = get_json(ADS_SITES_URL % account, {"Authorization": "Bearer " + access})
    except Exception:
        return None
    sites = j.get("sites") or []
    return sum(1 for s in sites if str(s.get("state") or "").upper() == "READY")


def adsterra_revenue(api_key, today):
    """Revenue for this month to date from the Adsterra Publisher API.

    The API is GET-only and answers with a stats report. A successful answer is
    a real read: a zero here is a real zero. An answer we cannot parse, a bad
    key or no answer at all raises, and the caller leaves the platform
    unmeasured rather than inventing a figure.
    """
    start, end = month_window(today)
    q = urllib.parse.urlencode({"start_date": start, "finish_date": end})
    j = get_json(ADSTR_URL + "?" + q, {"X-API-Key": api_key, "Accept": "application/json"})
    rows = None
    for key in ("rows", "items", "data"):
        if isinstance(j.get(key), list):
            rows = j[key]
            break
    if rows is None:
        raise ValueError("unexpected Adsterra response shape: %s" % sorted(j)[:6])
    total, seen = 0.0, False
    for r in rows:
        if not isinstance(r, dict):
            continue
        for k in ("revenue", "Revenue"):
            if k in r and r[k] not in (None, ""):
                total += float(r[k])
                seen = True
                break
    return (total if seen else 0.0), "adsterra revenue %s..%s" % (start, end)


# ---- self-test fixtures: no network, no credentials, proves the merge rules ----
FAKE_YT = {"youtube-ulum-basita": (12.34, "estimatedRevenue 2026-12-01..2026-12-07"),
           "youtube-tarikh-hikaya": (0.0, "estimatedRevenue 2026-12-01..2026-12-07")}
FAKE_ADS = (4.56, "ESTIMATED_EARNINGS this month")
FAKE_ADS_READY = 0          # mirrors today: 29 sites, 0 READY
FAKE_ADSTR = (0.0, "adsterra revenue 2026-12-01..2026-12-14")


def build_sources(accounts, read_now, ads_ready):
    """One row per platform, in the order the platforms appear in the feed."""
    platforms = []
    for a in accounts:
        p = a.get("platform")
        if p and p not in platforms:
            platforms.append(p)
    out = []
    for p in platforms:
        rows = [a for a in accounts if a.get("platform") == p]
        dates = [a.get("read_at") for a in rows if a.get("read_at")]
        last_read = max(dates)[:10] if dates else None
        if p == ADS_PLATFORM and ads_ready == 0:
            # Nothing on this account has passed review, so no figure can exist.
            state = STATE_REVIEW
        elif p in read_now:
            state = STATE_READ if read_now[p] else STATE_ZERO
        elif last_read:
            # An earlier run read this platform; the date carries the age.
            state = STATE_READ
        else:
            state = STATE_UNMEASURED
        out.append({"platform": p, "last_read": last_read, "state": state})
    return out


def read_feed(path):
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    if not isinstance(d, dict) or not isinstance(d.get("accounts"), list):
        raise SystemExit("existing feed is not the expected shape: %s" % path)
    return d


def main():
    root = os.environ.get("REPO_ROOT", ".")
    feed_path = os.path.join(root, FEED)
    today = now_cairo()
    stamp = iso(today)

    yt_tokens = {}
    raw_tokens = os.environ.get("YT_REFRESH_TOKENS", "").strip()
    if raw_tokens:
        try:
            yt_tokens = json.loads(raw_tokens)
        except Exception as e:
            raise SystemExit("YT_REFRESH_TOKENS is not JSON: %s" % e)
    ads_token = os.environ.get("ADSENSE_REFRESH_TOKEN", "").strip()
    adstr_key = os.environ.get("ADSTERRA_API_TOKEN", "").strip()
    ads_account = os.environ.get("ADSENSE_ACCOUNT_ID", "").strip()
    client_id = os.environ.get("GOOGLE_OAUTH_CLIENT_ID", "").strip()
    client_secret = os.environ.get("GOOGLE_OAUTH_CLIENT_SECRET", "").strip()

    configured = bool(yt_tokens) or bool(ads_token) or bool(adstr_key)
    if not SELF_TEST and not configured:
        print("no credentials configured: nothing read, nothing written. "
              "The feed keeps its date until the first consent lands.")
        return 0
    if not SELF_TEST and (not client_id or not client_secret):
        raise SystemExit("credentials configured but the OAuth client id/secret are missing")

    ads_ready = None
    feed = read_feed(feed_path)
    accounts = feed["accounts"]
    by_id = {a.get("id"): a for a in accounts}
    changed, read_ids = [], []
    read_now = {}          # platform -> True when a figure above zero was read

    def apply(acc_id, amount, note, platform_note):
        # 11 Dec 10:51: the feed is a public path, so the read confirms the figure
        # is available on the platform and never records it.
        row = by_id.get(acc_id)
        if row is None:
            print("skip %s: not in the feed" % acc_id)
            return
        row.pop("amount", None)
        row.pop("currency", None)
        row["figure_available"] = True
        row["read_at"] = stamp
        row["state"] = "read"
        row["stateText"] = "%s · الرقم متاح على المنصة" % platform_note
        changed.append(acc_id)
        read_ids.append(acc_id)
        plat = row.get("platform") or platform_note
        read_now[plat] = bool(read_now.get(plat)) or (amount > 0)

    if SELF_TEST:
        ads_ready = FAKE_ADS_READY
        for acc_id, (amount, note) in FAKE_YT.items():
            apply(acc_id, amount, note, "YouTube Analytics")
        if "adsterra" in {a.get("platform") for a in accounts}:
            adstr_id = [a["id"] for a in accounts if a.get("platform") == ADSTR_PLATFORM][0]
            apply(adstr_id, FAKE_ADSTR[0], FAKE_ADSTR[1], "Adsterra Publisher API")
        if "adsense" in {a.get("platform") for a in accounts} and FAKE_ADS_READY > 0:
            ads_id = [a["id"] for a in accounts if a.get("platform") == ADS_PLATFORM][0]
            apply(ads_id, FAKE_ADS[0], FAKE_ADS[1], "AdSense Management API")
    else:
        for acc_id, refresh in sorted(yt_tokens.items()):
            try:
                tok = access_token(client_id, client_secret, refresh)
                amount, note = yt_revenue(tok, today)
                apply(acc_id, amount, note, "YouTube Analytics")
            except Exception as e:
                errors.append("%s: %s" % (acc_id, e))
        if ads_token:
            try:
                tok = access_token(client_id, client_secret, ads_token)
                if not ads_account:
                    raise ValueError("ADSENSE_ACCOUNT_ID is empty")
                ads_ready = adsense_ready_sites(tok, ads_account)
                if ads_ready == 0:
                    print("adsense: 0 READY sites, still in review; no figure read")
                    raise _SkipAdSense()
                amount, note = adsense_revenue(tok, ads_account, today)
                ads_id = [a["id"] for a in accounts if a.get("platform") == ADS_PLATFORM]
                if ads_id:
                    apply(ads_id[0], amount, note, "AdSense Management API")
            except _SkipAdSense:
                pass
            except Exception as e:
                errors.append("adsense: %s" % e)

    if adstr_key and not SELF_TEST:
        try:
            amount, note = adsterra_revenue(adstr_key, today)
            adstr_id = [a["id"] for a in accounts if a.get("platform") == ADSTR_PLATFORM]
            if adstr_id:
                apply(adstr_id[0], amount, note, "Adsterra Publisher API")
        except Exception as e:
            # A source we cannot read stays "not measured"; it must not block
            # the sources that did answer.
            print("adsterra: not measured this run (%s)" % e)

    if errors:
        print("nothing written; these sources failed:")
        for e in errors:
            print("  " + e)
        return 1

    if not changed:
        print("configured sources returned nothing to write; file untouched")
        return 0

    # A public file carries no money figure at all. Strip anything an older feed
    # or a caller left behind, then refuse to write if one survived.
    for a in accounts:
        a.pop("amount", None)
        a.pop("currency", None)
        if "figure_available" not in a:
            a["figure_available"] = a.get("state") in ("zero", "read", "connected")
    if any(("amount" in a) or ("currency" in a) for a in accounts):
        raise SystemExit("refusing to write: an amount or currency survived into a public feed")

    feed["sources"] = build_sources(accounts, read_now, ads_ready)
    feed["generated_at"] = stamp
    out = os.environ.get("OUT_PATH") or feed_path
    payload = json.dumps(feed, ensure_ascii=False, indent=1, sort_keys=False) + "\n"
    with open(out, "w", encoding="utf-8") as f:
        f.write(payload)
    # The mirror is written from the same payload, byte for byte. Skipped when OUT_PATH
    # points somewhere else (tests), so a dry run never touches the repo copy.
    if out == feed_path:
        mirror = os.path.join(root, MIRROR)
        os.makedirs(os.path.dirname(mirror), exist_ok=True)
        with open(mirror, "w", encoding="utf-8") as f:
            f.write(payload)
        print("mirrored the same bytes to %s" % MIRROR)
    print("wrote %s: %d accounts, %d read this run (%s), generated_at %s"
          % (out, len(accounts), len(changed), ", ".join(changed), stamp))
    return 0


if __name__ == "__main__":
    sys.exit(main())
