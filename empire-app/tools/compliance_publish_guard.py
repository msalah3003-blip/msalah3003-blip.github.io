#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""compliance_publish_guard.py - one line a publishing line drops in front of an insert.

It builds the corpus itself (from the blogs in the queue), fetches the rules from the published
register, runs the gate on the draft, prints the verdict and names the rules at risk.

  python3 compliance_publish_guard.py --platform blogger --draft draft.json
  python3 compliance_publish_guard.py --platform youtube --draft draft.json --json

Exit 0 = publish, 1 = publish with warnings, 2 = DO NOT PUBLISH (rule hit), 3 = rules could not
be read (treat as do not publish). Nothing is published, unlisted or edited by this script.

Draft fields: platform, asset_id, kind, title, body, links, ad_slots, published_today,
ai_generated, ai_disclosed, public_domain, differentiated, images_from_web, images_licensed,
self_click. Only `title` and `body` are required.
"""
import json
import re, os, re, sys, ssl, argparse, urllib.request, urllib.error

BASE = "https://msalah3003-blip.github.io/empire-app"
QUEUE = BASE + "/data/q-96d876d33df4a5694f901ea85c172fdf/queue-blogs.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
HERE = os.path.dirname(os.path.abspath(__file__))
GUARD_VERSION = "3"

def get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as r:
        return r.read()

def feed_corpus(sites, per_site=10):
    corpus = []
    for site in sites:
        try:
            d = json.loads(get("https://%s.blogspot.com/feeds/posts/default?max-results=%d&alt=json" % (site, per_site)).decode("utf-8", "replace"))
        except Exception:
            continue
        for e in d.get("feed", {}).get("entry", []):
            txt = e.get("content", {}).get("$t") or e.get("summary", {}).get("$t") or ""
            txt = re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", txt)).strip()
            corpus.append({"id": site + "|" + e.get("published", {}).get("$t", ""), "site": site,
                           "title": e.get("title", {}).get("$t", ""), "text": txt})
    return corpus

def estate_sites():
    try:
        q = json.loads(get(QUEUE).decode("utf-8", "replace"))
    except Exception:
        return []
    out = []
    for a in q.get("accounts", []):
        u = a.get("url") or ""
        m = re.match(r"https?://([a-z0-9-]+)\.blogspot\.com", u)
        if m: out.append(m.group(1))
    return sorted(set(out))

def check_youtube_description(text):
    """محمد: بلا هاشتاجات في وصف يوتيوب (main، 26/12 10:27).

    بترجع (True, '') لو الوصف نضيف، و(False, السبب) لو فيه أي '#'. الوصف الفاضي يعدّي:
    القاعدة عن الهاشتاج، مش عن طول الوصف.
    """
    hits = len(re.findall(r'#', text or ''))
    if not hits:
        return True, ''
    return False, 'الوصف فيه %d علامة # — قاعدة محمد: بلا هاشتاجات في وصف يوتيوب' % hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft", required=True, help="path to the draft JSON, or - for stdin")
    ap.add_argument("--platform", help="override the draft's platform")
    ap.add_argument("--rules", default=BASE + "/data/compliance.json")
    ap.add_argument("--corpus", help="use this corpus JSON instead of reading the estate's blogs")
    ap.add_argument("--no-corpus", action="store_true", help="skip the duplicate check (reported as manual)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    sys.path.insert(0, HERE)
    try:
        import compliance_check as cc
    except Exception as e:
        print("cannot import compliance_check.py from %s: %s" % (HERE, e), file=sys.stderr)
        return 3
    try:
        rules = cc.load_rules(a.rules)
    except Exception as e:
        print("RULES UNREADABLE: %s - do not publish on an unchecked draft" % e, file=sys.stderr)
        return 3
    raw = sys.stdin.read() if a.draft == "-" else open(a.draft, encoding="utf-8").read()
    draft = json.loads(raw)
    if a.platform: draft["platform"] = a.platform
    corpus = None
    if a.corpus:
        corpus = json.load(open(a.corpus, encoding="utf-8"))
    elif not a.no_corpus:
        corpus = feed_corpus(estate_sites())
    res = cc.run(rules, draft, corpus)
    # main 10:27: no '#' in a YouTube description, on every publish path.
    if str(draft.get('platform', '')).lower() == 'youtube':
        _ok, _why = check_youtube_description(draft.get('description') or draft.get('desc') or '')
        if not _ok:
            res['verdict'] = 'block'
            res.setdefault('findings', []).insert(0, {
                'level': 'block', 'rule_id': 'YT-NO-HASHTAG', 'why_ar': _why,
                'title_ar': 'بلا هاشتاجات في وصف يوتيوب', 'read_at': 'main 2026-12-26 10:27',
                'source_url': 'main message 2026-12-26'})
    res["corpus_posts"] = len(corpus or [])
    res["guard_version"] = GUARD_VERSION
    res["rules_generated_at"] = rules.get("generated_at")
    res["rules_verified"] = sum(1 for r in rules.get("rules", []) if r.get("verified"))
    res["similarity_threshold"] = next(((r.get("check") or {}).get("params", {}).get("similarity", 0.55)
                                        for r in rules.get("rules", []) if (r.get("check") or {}).get("kind") == "dup_text"), 0.55)
    res["laws"] = [{"id": l.get("id"), "title_ar": l.get("title_ar"), "status": l.get("status"),
                    "points": (l.get("interpretation_ar") or {}).get("points") or []}
                   for l in (rules.get("laws") or [])]
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print("VERDICT: %s  (guard v%s, rules of %s: %d verified, duplicate threshold %s, draft: %s, corpus: %d posts)" % (
            res["verdict"].upper(), GUARD_VERSION, res["rules_generated_at"], res["rules_verified"],
            res["similarity_threshold"], draft.get("title", "")[:70], res["corpus_posts"]))
        for f in res["findings"]:
            print("  [%s] %s - %s" % (f["level"], f["rule_id"], f["why_ar"]))
            print("     rule: %s\n     read %s from %s" % (f["title_ar"], f["read_at"], f["source_url"]))
        if res.get("stale_in_force"):
            print("  in force from an older copy (page not re-read today, still blocking): %s" % ", ".join(res["stale_in_force"]))
        if res.get("not_enforced"):
            print("  NOT ENFORCED - no verified rule behind these: %s" % ", ".join(res["not_enforced"]))
        if res["manual_rules"]:
            print("  manual, needs a human read: %s" % ", ".join(res["manual_rules"]))
        for l in res["laws"]:
            print("  قانون ساري %s - %s | الحدود: %s" % (l["id"], l["title_ar"], " · ".join(l["points"]) or "—"))
    return {"pass": 0, "warn": 1, "block": 2}[res["verdict"]]

if __name__ == "__main__":
    sys.exit(main())
