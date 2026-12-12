"""Feed-first rows: a feed item with a link and a date is a story with a page behind it.

The finding this exists for (2026-12-13): one engine pass fetched 5,735 items from 148 feed
sources and the builder made 58 rows from trend lists instead, of which exactly one carried an
article URL. The supply was already in the building and the door was shut on it.

This module takes the feeds the engine already reads (from latest.json's `sources` block), keeps
the items that have a direct article link and a date, dedupes them, and writes rows in the shape
the builder reads (demand_list rows), with source_url_kind "article" and event_age_hours set.

It does not invent demand. A row's number comes later, from the trend lists it matches or from a
YouTube search; without one the row still carries its page and its date, and the gates decide.

Usage: python3 feed-rows.py <engine data dir> <out file> [max_items]
"""
import json, os, re, sys, urllib.request
from email.utils import parsedate_to_datetime
import datetime

UA = {"User-Agent": "Mozilla/5.0 (compatible; instinct-trend-engine/1.0; +https://msalah3003-blip.github.io/)"}
FEEDISH = ("rss", "feed", "atom")
SKIP_HOST = ("news.google.com",)


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as f:
        return f.read().decode("utf-8", "replace")


def _items(xml):
    """(title, link, published, summary) for RSS and Atom."""
    out = []
    for block in re.findall(r"<item[ >].*?</item>", xml, re.S) + re.findall(r"<entry[ >].*?</entry>", xml, re.S):
        t = re.search(r"<title[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", block, re.S)
        l = re.search(r"<link[^>]*href=\"([^\"]+)\"", block) or re.search(r"<link>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</link>", block, re.S)
        d = re.search(r"<pubDate>(.*?)</pubDate>", block, re.S) or re.search(r"<published>(.*?)</published>", block, re.S) or re.search(r"<updated>(.*?)</updated>", block, re.S)
        s = re.search(r"<description>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</description>", block, re.S)
        if not (t and l):
            continue
        title = re.sub(r"<[^>]+>", "", t.group(1)).strip()
        link = l.group(1).strip()
        published = None
        if d:
            raw = d.group(1).strip()
            try:
                published = parsedate_to_datetime(raw)
            except Exception:
                try:
                    published = datetime.datetime.fromisoformat(raw.replace("Z", "+00:00"))
                except Exception:
                    published = None
        if published is not None and published.tzinfo is None:
            published = published.replace(tzinfo=datetime.timezone.utc)
        summary = re.sub(r"<[^>]+>", " ", s.group(1)).strip()[:400] if s else ""
        out.append((title, link, published, summary))
    return out


_STOP = set("""في من على إلى عن مع هذا هذه ذلك التي الذي الذين كما لكن وقد وكان كان كانوا
هو هي هم أن إن لا ما لم لن قد كل بعض بين بعد قبل حول ضد نحو منذ حتى أو ثم إذا""".split())


def _tok(t):
    import re as _r
    return {w for w in _r.findall(r"[\w\u0600-\u06ff]{4,}", (t or "").lower()) if w not in _STOP}


def _norm(title):
    t = re.sub(r"[\u064B-\u0652]", "", title or "")
    t = re.sub(r"[^\w\u0600-\u06ff ]+", " ", t)
    return " ".join(w for w in t.lower().split() if len(w) > 2)[:120]


def build(data_dir, out_path, max_items=200, max_age_hours=36):
    latest = json.load(open(os.path.join(data_dir, "latest.json")))
    now = datetime.datetime.now(datetime.timezone.utc)
    sources = [s for s in (latest.get("sources") or [])
               if s.get("status") == "ok" and any(k in (s.get("endpoint") or "").lower() for k in FEEDISH)]
    rows, seen, stats = [], {}, []
    groups = {}   # story key -> outlets, so a story carried by several feeds counts them
    for s in sources:
        if len(rows) >= max_items:
            break
        url = s.get("endpoint") or ""
        try:
            items = _items(_get(url))
        except Exception as e:  # noqa: BLE001
            stats.append({"source": s.get("id"), "endpoint": url, "error": str(e)[:90]})
            continue
        kept = 0
        for title, link, published, summary in items:
            if len(rows) >= max_items:
                break
            if not link.startswith("http") or any(h in link for h in SKIP_HOST):
                continue
            if published is None:
                continue
            age_h = (now - published).total_seconds() / 3600.0
            if age_h > max_age_hours:
                continue
            k = _norm(title)
            if not k:
                continue
            # Two outlets almost never word a headline the same way, so an exact key finds no shared
            # story at all. The same story is recognised by shared distinctive words: three or more,
            # and half of the shorter headline's words. That is a match, and the row records which
            # words carried it so the pairing can be checked.
            _t = _tok(title)
            key, _hit = None, 0
            for _k, _g in groups.items():
                if _g.get("lang") != s.get("lang"):
                    continue
                _o = _g["toks"]
                _n = len(_t & _o)
                if _n >= 3 and _n >= 0.5 * min(len(_t), len(_o)) and _n > _hit:
                    key, _hit = _k, _n
            if key is not None:
                groups[key]["outlets"].append((s.get("id"), link))
                continue
            # every new story needs its own key. The first version left key None and every unmatched
            # story overwrote the same slot, so 199 of 200 rows never got an outlet count at all.
            key = "story-%d" % len(groups)
            seen[k] = True
            kept += 1
            _row = {
                "source": "feed_first",
                "seed_source": s.get("id"),
                "topic": title,
                "title_ar": None,
                "field": None,
                "score": None,
                "rank": None,
                "route_to": None,
                "target_blog": None,
                "fit": {"verdict": "unrouted", "basis": "a feed item with its own page; no property verdict yet",
                        "route_to": "needs routing", "confidence": "unrouted"},
                "source_url": link,
                "source_url_kind": "article",
                "event_age_hours": round(age_h, 1),
                "published_at": published.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "summary": summary,
                "demand_volume": None,
                "demand_metric": None,
                "demand_note": "no number yet: this row came from a feed, not a trend list",
                "validity_path": "feed",
                "validity_source": "outlet_count",
            }
            groups[key] = {"outlets": [(s.get("id"), link)], "row": _row,
                           "toks": _t, "lang": s.get("lang")}
            rows.append(_row)
        stats.append({"source": s.get("id"), "endpoint": url, "items": len(items), "kept": kept})
    # --- the pairing: a feed item that matches a trend topic inherits that topic's demand number and
    # field. The trend list ranks, the feed supplies; where they overlap the row has both a page and a
    # number, which is the only kind of row that can pass the validity gate today.
    import re as _re
    def toks(t):
        return {w for w in _re.findall(r"[\w\u0600-\u06ff]{4,}", (t or "").lower())}
    trend = [it for it in (latest.get("items") or []) if it.get("title")]
    matched = 0
    for r in rows:
        rt = toks(r["topic"])
        if not rt:
            continue
        best, best_n = None, 0
        for it in trend:
            for cand in (it.get("title_ar"), it.get("title")):
                n = len(rt & toks(cand))
                if n > best_n:
                    best, best_n = it, n
        if best is not None and best_n >= 3:
            matched += 1
            r["field"] = best.get("field")
            r["demand_volume"] = best.get("demand_volume") or best.get("volume")
            r["demand_metric"] = "inherited from the trend topic this feed item matches"
            r["demand_phrase"] = best.get("title")
            r["demand_scope"] = "subject"
            r["trend_topic_id"] = best.get("slug") or best.get("topic_id")
            r["trend_match_words"] = best_n
            r["demand_note"] = "paired with a trend topic on %d shared words" % best_n
    stats.append({"pairing": {"feed_rows": len(rows), "matched_to_trend": matched}})
    # --- the outlet count: how many independent feeds carried this story, and which ones. The gate
    # reads these two fields; a story only one feed carried is a fresh single-outlet row and is refused
    # however fresh it is.
    for _k, _g in groups.items():
        _r = _g["row"]
        _names = []
        for _src, _ in _g["outlets"]:
            if _src and _src not in _names:
                _names.append(_src)
        _r["outlets"] = _names
        _r["outlet_count"] = len(_names)
        _r["outlet_basis"] = "%d independent feed(s) carried this story inside the window: %s" % (
            len(_names), ", ".join(_names))
    # --- the routing: each property declares the words a matcher can look for (properties.json
    # match_terms). A feed row goes to the property whose own terms the title matches, and records
    # which terms matched so the choice can be checked rather than trusted.
    props = []
    try:
        _pj = json.load(open(os.path.join(data_dir, "properties.json")))
        props = [p for p in (_pj.get("properties") or []) if p.get("match_terms")]
    except Exception as _e:
        props = []
    routed = 0
    for r in rows:
        if r.get("field"):
            continue
        t = (r.get("topic") or "").lower()
        best, best_terms = None, []
        for pr in props:
            hit = [w for w in pr["match_terms"] if w and w.lower() in t]
            if len(hit) > len(best_terms):
                best, best_terms = pr, hit
        if best is None or not best_terms:
            r["fit"] = {"verdict": "unrouted",
                        "verdict_basis": "no property's declared match_terms appear in the title"}
            continue
        routed += 1
        r["field"] = best.get("slug")
        r["route_to"] = best.get("slug")
        r["target_blog"] = best.get("slug")
        r["fit"] = {"verdict": "property", "route_to": best.get("slug"),
                    "verdict_basis": "matched the property's own match_terms: %s" % ", ".join(best_terms),
                    "declared_fields": best.get("match_terms")}
    stats.append({"routing": {"feed_rows": len(rows), "routed": routed, "unrouted": len(rows) - routed}})
    json.dump({"generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "rows": rows, "sources": stats},
              open(out_path, "w"), ensure_ascii=False)
    return rows, stats


if __name__ == "__main__":
    data_dir = sys.argv[1]
    out_path = sys.argv[2]
    cap = int(sys.argv[3]) if len(sys.argv) > 3 else 200
    rows, stats = build(data_dir, out_path, cap)
    ok = [s for s in stats if s.get("kept")]
    print("feeds read: %d ok, %d failed | rows: %d | sources contributing: %d"
          % (len(stats) - len([s for s in stats if s.get("error")]), len([s for s in stats if s.get("error")]),
             len(rows), len(ok)))
    for s in sorted(ok, key=lambda x: -x["kept"])[:8]:
        print("   %-34s items=%-4s kept=%s" % (s["source"], s["items"], s["kept"]))
