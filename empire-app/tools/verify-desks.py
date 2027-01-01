"""The daily desk verification pass: it reads the whole list and writes it back.

The hourly production run reads desks only. This pass is the other half of that rule: once a day it
opens every entry in desks.json, records whether it answered, how many items it returned and how old
its newest item is, and writes the file back so the next hourly run reads a list that was checked
rather than remembered. It also names what changed: a blocked desk that answers again is recovered, a
desk that stops answering or goes quiet is marked stale, and both are listed in the run's output.

Paced on purpose: four at a time with a pause. Fetching the whole list at once earns 429s, and a
throttled feed looks exactly like a dead one.

Usage: python3 verify-desks.py <path to desks.json> [--dry-run]
"""
import json, re, sys, time, datetime, gzip, urllib.request
from email.utils import parsedate_to_datetime

# 2027-01-01 (main): this probe decides what the gate believes, so it has to send what the engine
# sends. Measured 04:24Z with the old UA: almodon read ok here and answered 403 to the engine;
# arabnews read blocked here and answered 200 with 50 items to the engine. One tool measured, another
# read, and the difference was the tool. The UA and the headers below are trends.py's own, copied
# verbatim (UA line 41, headers line 357); gzip is accepted only because _get decompresses it now.
_ENGINE_UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/124.0 Safari/537.36 trend-engine/1.0 "
              "(+https://github.com/msalah3003-blip/trend-engine)")
UA = {"User-Agent": _ENGINE_UA, "Accept": "*/*", "Accept-Encoding": "gzip",
      "Api-User-Agent": _ENGINE_UA}
STALE_AFTER_HOURS = 72


def _get(url, timeout=15):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as f:
        raw = f.read()
        if (f.headers.get("Content-Encoding") or "").lower() == "gzip":
            raw = gzip.decompress(raw)
        return raw.decode("utf-8", "replace")


def _items(xml):
    """(title, published) for RSS, Atom and RDF. dc:date is the RDF date: without it a feed that
    answered with 145 dated items counts as zero, and a zero from a parser looks like a quiet world."""
    out = []
    for b in re.findall(r"<item[ >].*?</item>", xml, re.S) + re.findall(r"<entry[ >].*?</entry>", xml, re.S):
        t = re.search(r"<title[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", b, re.S)
        d = (re.search(r"<pubDate>(.*?)</pubDate>", b, re.S)
             or re.search(r"<published>(.*?)</published>", b, re.S)
             or re.search(r"<updated>(.*?)</updated>", b, re.S)
             or re.search(r"<dc:date>(.*?)</dc:date>", b, re.S)
             or re.search(r"<date>(.*?)</date>", b, re.S))
        if not t:
            continue
        pub = None
        if d:
            raw = d.group(1).strip()
            try:
                pub = parsedate_to_datetime(raw)
            except Exception:
                try:
                    pub = datetime.datetime.fromisoformat(raw.replace("Z", "+00:00"))
                except Exception:
                    pub = None
        if pub is not None and pub.tzinfo is None:
            pub = pub.replace(tzinfo=datetime.timezone.utc)
        out.append((re.sub(r"<[^>]+>", "", t.group(1)).strip(), pub))
    return out


def probe(entry, now):
    r = {"id": entry.get("id"), "kind": entry.get("kind")}
    try:
        xml = _get(entry.get("endpoint") or "")
    except Exception as e:  # noqa: BLE001
        r.update({"http": None, "error": str(e)[:90], "status": "blocked"})
        return r
    r["http"] = 200
    its = _items(xml)
    r["items"] = len(its)
    dated = [p for _, p in its if p is not None]
    if dated:
        newest = max(dated)
        r["newest_item"] = newest.strftime("%Y-%m-%dT%H:%M:%SZ")
        r["newest_age_hours"] = round((now - newest).total_seconds() / 3600.0, 1)
    if not its:
        r["status"] = "stale"
        r["note"] = "answered 200 with zero items"
    elif r.get("newest_age_hours") is None:
        r["status"] = "ok"
        r["note"] = "items carry no parseable date"
    elif r["newest_age_hours"] > STALE_AFTER_HOURS:
        r["status"] = "stale"
        r["note"] = "newest item is %.0f hours old" % r["newest_age_hours"]
    else:
        r["status"] = "ok"
    return r


def selftest(path, ids=("aljazeera_net", "arabnews_ar")):
    """2027-01-01 (main): after any change to this probe, two desks with known answers are measured -
    one that answers and one that refuses - and each result is printed next to the status the list
    carries. If the two disagree the tool is wrong, not the source: that is exactly how almodon read
    ok while it answered 403, and arabnews read blocked while it answered 200.

    rc 1 when a desk the list calls ok does not answer - the one disagreement that silently starves
    the feed. A desk the list calls blocked but that answers is reported and does not fail the run:
    the list is stale, and the pass will correct it.
    """
    d = json.load(open(path))
    by_id = {x.get("id"): x for x in (d.get("desks") or [])}
    rc = 0
    for sid in ids:
        ent = by_id.get(sid)
        if not ent:
            print("selftest: %s is not in %s" % (sid, path))
            rc = 1
            continue
        try:
            got = len(_items(_get(ent.get("endpoint"))))
            live = "ok" if got else "empty"
        except Exception as exc:  # noqa: BLE001
            got, live = 0, "failed: %s" % str(exc)[:60]
        said = ent.get("status")
        flag = "AGREE" if (said == "ok") == (live == "ok") else "DISAGREE"
        print("selftest: %-16s list=%-8s live=%-6s items=%-4s %s" % (sid, said, live, got, flag))
        if said == "ok" and live != "ok":
            rc = 1
    return rc


def main():
    path = sys.argv[1]
    dry = "--dry-run" in sys.argv
    if "--selftest" in sys.argv:
        return selftest(path)
    doc = json.load(open(path))
    now = datetime.datetime.now(datetime.timezone.utc)
    changed = {"recovered": [], "went_stale": [], "still_blocked": [], "new_blocks": []}
    probes = []
    entries = doc.get("desks") or []
    for i in range(0, len(entries), 4):
        for e in entries[i:i + 4]:
            p = probe(e, now)
            probes.append(p)
            before = e.get("status")
            after = p.get("status")
            if before in ("blocked", "stale") and after == "ok":
                changed["recovered"].append({"id": p["id"], "was": before, "now": after})
            elif before == "ok" and after in ("blocked", "stale"):
                changed["went_stale"].append({"id": p["id"], "was": before, "now": after,
                                              "why": p.get("note") or p.get("error")})
            elif before == "blocked" and after == "blocked":
                changed["still_blocked"].append(p["id"])
            elif before in (None, "unverified") and after == "blocked":
                changed["new_blocks"].append({"id": p["id"], "why": p.get("error")})
        time.sleep(0.5)
    by_id = {p["id"]: p for p in probes}
    for e in entries:
        p = by_id.get(e.get("id")) or {}
        e["status"] = p.get("status") or e.get("status")
        if p.get("items") is not None:
            e["items"] = p["items"]
        e["newest_age_hours"] = p.get("newest_age_hours")
        e["verified_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        if p.get("http") is None:
            e["last_error"] = p.get("error")
        else:
            e.pop("last_error", None)
        # a note a person wrote stays; the pass only adds the measurement that explains the status
        if p.get("note") and p["status"] != "ok":
            e["measured_note"] = p["note"]
        elif p.get("note"):
            e["measured_note"] = p["note"]
    ok = [p for p in probes if p.get("status") == "ok"]
    doc["verified_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    doc["counts"] = {
        "ok": len(ok),
        "blocked": len([p for p in probes if p.get("status") == "blocked"]),
        "stale": len([p for p in probes if p.get("status") == "stale"]),
        "desks_ok_ar": len([p for p in ok if p.get("kind") == "desk"]),
        "aggregators": len([p for p in probes if p.get("kind") == "aggregator"]),
        "niche": len([p for p in probes if p.get("kind") == "niche"]),
    }
    doc["last_pass"] = {"at": doc["verified_at"], "changed": changed}
    if not dry:
        with open(path + ".tmp", "w") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
        import os
        os.replace(path + ".tmp", path)
    print(json.dumps({"at": doc["verified_at"], "entries": len(entries),
                      "counts": doc["counts"], "changed": {k: len(v) for k, v in changed.items()}},
                     ensure_ascii=False))
    for k, v in changed.items():
        if v:
            print(" ", k, ":", v if isinstance(v, list) and len(v) < 8 else str(v)[:200])


main()
