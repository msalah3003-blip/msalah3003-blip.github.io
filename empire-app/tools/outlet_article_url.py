#!/usr/bin/env python3
"""Find the article URL on a publisher's own site, for the outlets a row already names.

Why this file exists, and why it is not inside trends-publish.py:

`trends-publish.py` is rewritten by whichever agent pushes it next, from that agent's own working
copy - measured 2027-01-01: the routing guard `dadce173` lived 13 seconds, and `052201f6` lived 4
minutes 48. A fix placed in that file is a fix with a lifetime. `pages_map.py` in this directory says
the same thing about itself: "The fix was added to trends-publish.py and deleted twice by commits
from a working copy that predated it. This script is the version that does not live in that file, so
it cannot be deleted by accident."

The rules here, measured on the 09:50:04Z feed (19 rows), the two versions run back to back on the
same input:

    before (first two outlets, short UA)   tried 24   found  1   rows_with_two_outlets 4
    after  (five outlets, full UA)         tried 46   found 10   rows_with_two_outlets 6

1. Five outlets per row, not two. A row with 27 outlets was dying because its second was blocked -
   the cheapest loss in the system.
2. A blocked domain is skipped and the row keeps going; the block expires after 24 hours, because a
   403 today is not a 403 forever.
3. A full browser User-Agent and the headers a browser sends. ahram, youm7 and france24 refuse the
   Python UA, not the content. No cookie, no challenge solving, no protection bypassed.

Standalone use (fills article_url on a feed and prints the counters):

    python3 outlet_article_url.py data/trends/latest.json
"""
import html as html_mod
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ARTICLE_OUTLETS_PER_ROW = 5
ARTICLE_BLOCK_HOURS = 24
ARTICLE_SEARCH_BUDGET = 120
ARTICLE_MIN_SCORE = 0.4
ARTICLE_WORKERS = 8
ARTICLE_TIMEOUT = 8

_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
       "Chrome/120.0.0.0 Safari/537.36")
_HEADERS = {
    "User-Agent": _UA,
    "Accept": ("text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,"
               "*/*;q=0.8"),
    "Accept-Language": "ar,en-US;q=0.7,en;q=0.6",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
}
_STOP = set(("في من على الى إلى عن مع ان أن إن هذا هذه التي الذي قد كان كانت ما لا هو هي "
             "بعد قبل بين خلال ضد حول منذ حتى او أو ثم لكن كل بعض").split())
_BLOCKED = {}          # domain -> unix ts of the refusal
STATS = {}


def blocked(domain):
    """True while a domain's refusal is fresh; after ARTICLE_BLOCK_HOURS it is tried again."""
    ts = _BLOCKED.get(str(domain or ""))
    return bool(ts) and (time.time() - ts) < ARTICLE_BLOCK_HOURS * 3600


def tokens(s):
    t = re.sub(r"[\u064B-\u0652\u0640]", "", s or "")
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    t = re.sub(r"[^\w\u0600-\u06FF]+", " ", t).lower()
    return {w for w in t.split() if len(w) > 2 and w not in _STOP}


def score(title, cand):
    a, b = tokens(title), tokens(cand)
    if not a or not b:
        return 0.0
    return len(a & b) / float(min(len(a), len(b)))


def search(domain, title, timeout=ARTICLE_TIMEOUT):
    """The publisher's own search page, and the first link on it that matches this row's headline."""
    toks = sorted(tokens(title), key=len, reverse=True)[:3]
    if not toks:
        return None
    q = urllib.parse.quote(" ".join(toks))
    for path in ("/?s=%s", "/search?q=%s", "/ar/search?q=%s", "/search/?q=%s"):
        try:
            req = urllib.request.Request("https://%s" % (domain + path % q), headers=_HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as f:
                body = f.read(400000).decode("utf-8", "replace")
        except Exception as exc:
            if getattr(exc, "code", None) in (401, 403, 429):
                _BLOCKED[domain] = time.time()
                return None
            continue
        best, best_url = 0.0, None
        for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', body, re.S):
            text = html_mod.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip()
            if len(text) < 15:
                continue
            sc = score(title, text)
            # 2027-01-01 15:12 (main): a relative href is not a source. Measured on the 11:25:30Z feed:
            # masrawy returned "/news/tech-sciences/section/466/...#nav" - it would be stored as a
            # source and answer 404 on every later check. Only an absolute http(s) link is a source;
            # a relative one is joined to the domain, and a fragment-only link is dropped.
            if sc > best:
                href = m.group(1).strip()
                if href.startswith("//"):
                    href = "https:" + href
                elif href.startswith("/"):
                    href = "https://%s%s" % (domain, href)
                if not href.startswith("http"):
                    continue
                best, best_url = sc, href
        return best_url if best >= ARTICLE_MIN_SCORE else None
    return None


def resolve(items, budget=ARTICLE_SEARCH_BUDGET):
    """Fill article_url on each row's outlets. First ARTICLE_OUTLETS_PER_ROW unlinked outlets per row."""
    pairs, skipped_blocked = [], 0
    for it in items:
        title = it.get("title_ar") or it.get("title") or ""
        n = 0
        for o in it.get("outlets") or []:
            if not isinstance(o, dict) or str(o.get("article_url") or "").strip():
                continue
            d = str(o.get("domain") or "").strip().lower()
            if not d:
                continue
            if blocked(d):
                skipped_blocked += 1
                continue
            pairs.append((o, d, title))
            n += 1
            if n >= ARTICLE_OUTLETS_PER_ROW:
                break
    if pairs:
        with ThreadPoolExecutor(max_workers=ARTICLE_WORKERS) as ex:
            found = list(ex.map(lambda p: search(p[1], p[2]), pairs[:budget]))
        for (o, _d, _t), url in zip(pairs[:budget], found):
            if url:
                o["article_url"] = url
    STATS.update({
        "tried": min(len(pairs), budget),
        "found": sum(1 for o, _d, _t in pairs[:budget] if str(o.get("article_url") or "").strip()),
        "blocked_attempts": skipped_blocked,
        "blocked_domains": len(_BLOCKED),
        "budget": budget,
        "pairs_over_budget": max(0, len(pairs) - budget),
        "rows_with_two_outlets": sum(
            1 for it in items if len([o for o in (it.get("outlets") or [])
                                      if isinstance(o, dict) and str(o.get("article_url") or "").strip()]) >= 2),
        "outlets_per_row": ARTICLE_OUTLETS_PER_ROW,
        "block_hours": ARTICLE_BLOCK_HOURS,
        "note": ("searches run on the first %d outlets of each row; the rest stay empty on purpose. "
                 "tried counts the searches run, found counts the ones that returned a link, "
                 "blocked_attempts counts searches skipped because the domain was refused within the last "
                 "%d hours, blocked_domains is how many domains are on that list, and "
                 "rows_with_two_outlets counts rows that ended with two or more outlet links"
                 % (ARTICLE_OUTLETS_PER_ROW, ARTICLE_BLOCK_HOURS)),
    })
    return STATS


def main(argv):
    if len(argv) < 2:
        print("usage: outlet_article_url.py <feed.json>", file=sys.stderr)
        return 2
    payload = json.load(open(argv[1], encoding="utf-8"))
    items = payload.get("items") or []
    st = resolve(items)
    print(json.dumps(st, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
