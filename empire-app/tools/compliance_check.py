#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""compliance_check.py - the pre-publish gate for empire.compliance/1.

Reads the rules feed and one draft, and decides whether the draft may publish.
Exit 0 = pass, 1 = warnings only, 2 = BLOCKED, 3 = the rules could not be read.

A rule whose check this script cannot run is reported as `manual`, never as a pass. A rule whose
excerpt was not read from the platform's own page is reported as `unverified` and does not block.

  python3 compliance_check.py --rules compliance.json --draft draft.json [--corpus corpus.json] --json
  python3 compliance_check.py --self-test
"""
import json, re, sys, unicodedata, argparse, os, time, urllib.request

AUTO_KINDS = {"dup_text","ad_density","affiliate_density","link_spam","clickbait","engagement_bait",
              "ai_disclosure","public_domain","prohibited_content","quality_low",
              "copyright_claim","self_click","link_flood","reward_bait","foreign_link_promise","repeat_publish"}
OWNED_HOSTS = ("blogspot.com","msalah3003-blip.github.io","facebook.com","fb.com","t.me",
               "telegram.me","bsky.app","youtube.com","instagram.com","threads.net")
CLICK_CMD = ["اضغط هنا","اضغط","click here","click now","سجل هنا","sign up here","claim now"]
PROHIBITED = ["porn","xxx","torrent","pirat","casino","betting","escort","nude","sex video",
              "اباحي","إباحي","عاري","مراهنات","كازينو","تورنت","مقامرة"]
BAIT = ["اشترك","لايك","subscribe","like and share","share and win","comment below"]
PROMISE = ["هتقبض","مليون","مضمون","free money","guaranteed","secret","اربح","مجانا","1000 دولار"]

def norm(t):
    t = re.sub(r"(?s)<[^>]+>", " ", t or "")
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^\w\u0600-\u06FF ]+", " ", t.lower())
    return re.sub(r"\s+", " ", t).strip()

def shingles(t, n=5):
    w = norm(t).split()
    return {" ".join(w[i:i+n]) for i in range(max(0, len(w)-n+1))}

def jaccard(a, b):
    if not a or not b: return 0.0
    return len(a & b) / float(len(a | b))

def _same_article(draft, c):
    # The exclusion is for the FIRST publish of our own article, never for a repeat of it.
    if draft.get("first_publish") is not True:
        return False
    """A post that IS one of our own articles is not a copy of it: sharing our own page is the point."""
    own = {str(draft.get("url") or "").split("#")[0].rstrip("/")}
    own |= {str(l).split("#")[0].rstrip("/") for l in (draft.get("links") or [])}
    cu = str(c.get("url") or "").split("#")[0].rstrip("/")
    return bool(cu) and cu in own

def dup_check(draft, corpus, thr):
    d = shingles((draft.get("body","") or "") + " " + (draft.get("title","") or ""))
    best, hit = 0.0, None
    for c in corpus or []:
        if c.get("id") and c.get("id") == draft.get("id"): continue
        if _same_article(draft, c): continue
        s = jaccard(d, c.get("_sh") or shingles((c.get("text","") or "") + " " + (c.get("title","") or "")))
        if s > best: best, hit = s, c
    return best, hit

SOCIAL_PLATFORMS = ("facebook", "telegram", "bluesky")

def missing_fields(draft):
    """A field the caller never sent is a block, not a pass: no verdict can be trusted without it."""
    miss = []
    for k in ("title", "body", "platform"):
        v = draft.get(k)
        if not isinstance(v, str) or not v.strip():
            miss.append(k)
    if not isinstance(draft.get("links"), list):
        miss.append("links")
    if (draft.get("platform") or "").lower() in SOCIAL_PLATFORMS:
        if "first_publish" not in draft and "published_before" not in draft:
            miss.append("first_publish|published_before")
        if not draft.get("target"):
            miss.append("target")
    return miss

def run(rules_doc, draft, corpus=None):
    miss = missing_fields(draft)
    if miss:
        return {"verdict": "block", "findings": [], "manual_rules": [], "unverified_rules": [],
                "could_not_run": [], "missing_fields": miss,
                "rules_total": len(rules_doc.get("rules", [])),
                "error": "the request is missing required fields: " + ", ".join(miss)}
    findings, manual, unverified = [], [], []
    plat = (draft.get("platform") or "").lower()
    # Our own web pages: Google Search and AdSense rules govern the page whatever the host is.
    WEB_OWN = ("blogger", "wordpress", "github", "site", "facebook", "telegram", "bluesky")
    SOCIAL = ("facebook", "telegram", "bluesky")
    words = len(norm(draft.get("body","")).split())
    if not norm(draft.get("body","")):
        return {"verdict": "cannot-check", "findings": [], "manual_rules": [], "unverified_rules": [],
                "could_not_run": [], "rules_total": len(rules_doc.get("rules", [])),
                "error": "the draft has no body to check"}
    title = draft.get("title") or ""
    body = draft.get("body") or ""
    raw_links = draft.get("links")
    links = raw_links if isinstance(raw_links, list) else None
    degraded = []
    text = norm(title + " " + body)
    for r in rules_doc.get("rules", []):
        rp = r.get("platform")
        if rp != plat and not (rp in ("google", "adsense") and plat in WEB_OWN):
            continue
        if not r.get("verified"):
            unverified.append(r["id"]); continue
        chk = r.get("check") or {}
        kind, p = chk.get("kind"), (chk.get("params") or {})
        if kind not in AUTO_KINDS:
            manual.append(r["id"]); continue
        if links is None and kind in ("affiliate_density","link_spam","link_flood","foreign_link_promise"):
            degraded.append(r["id"]); continue
        level, why = None, None
        if kind == "dup_text":
            if not isinstance(corpus, list) or len(corpus) == 0:
                degraded.append(r["id"]); continue
            best, hit = dup_check(draft, corpus, p.get("similarity", 0.55))
            if best >= p.get("similarity", 0.55):
                level = r["severity"]; why = "تشابه %.0f%% مع «%s» على %s" % (best*100, (hit or {}).get("title","")[:60], (hit or {}).get("site",""))
        elif kind == "ad_density":
            if words < 400 and int(draft.get("ad_slots") or 0) >= 3:
                level = r["severity"]; why = "%s إعلان على %d كلمة" % (draft.get("ad_slots"), words)
        elif kind == "affiliate_density":
            aff = [l for l in links if re.search(r"(\?|&)(tag|ref|aff|affid|utm_source)=|awin|impact\.com|clickbank|admitad|digistore", l)]
            if words and len(aff) * 1000.0 / max(words,1) > p.get("max_affiliate_links_per_1000_words", 6):
                level = r["severity"]; why = "%d رابط أفلييت على %d كلمة" % (len(aff), words)
        elif kind == "link_spam":
            if len(links) > p.get("max_links_per_post", 8):
                level = r["severity"]; why = "%d رابط في منشور واحد" % len(links)
        elif kind == "clickbait":
            if len(title) > p.get("title_max", 100) or title.count("!") + title.count("؟") > 3:
                level = r["severity"]; why = "عنوان %d حرف و%d علامة تعجب" % (len(title), title.count("!")+title.count("؟"))
        elif kind == "engagement_bait":
            hit = [b for b in BAIT if b in norm(title + " " + body)]
            if hit:
                level = r["severity"]; why = "صيغة طلب تفاعل: " + ", ".join(hit[:3])
        elif kind == "ai_disclosure":
            if draft.get("ai_generated") and not draft.get("ai_disclosed"):
                level = r["severity"]; why = "المحتوى مولّد بالـAI ومفيش إفصاح"
        elif kind == "public_domain":
            if draft.get("public_domain") and not draft.get("differentiated"):
                level = r["severity"]; why = "ملكية عامة من غير تمييز"
        elif kind == "prohibited_content":
            hit = [k for k in PROHIBITED if k in text]
            if hit:
                level = r["severity"]; why = "كلمات محتوى ممنوع: " + ", ".join(hit[:3])
        elif kind == "quality_low":
            if plat in SOCIAL:
                manual.append(r["id"]); continue
            if words and words < p.get("min_words", 800):
                level = r["severity"]; why = "%d كلمة" % words
        elif kind == "bulk_generated":
            if int(draft.get("published_today") or 0) > p.get("max_pages_per_topic_per_day", 3):
                level = r["severity"]; why = "%s منشور في اليوم على نفس الموقع" % draft.get("published_today")
        elif kind == "copyright_claim":
            if draft.get("images_from_web") and not draft.get("images_licensed"):
                level = r["severity"]; why = "صور من الويب من غير ترخيص"
        elif kind == "self_click":
            if draft.get("self_click"):
                level = r["severity"]; why = "نقر ذاتي معلن"
        elif kind == "link_flood":
            cap = p.get("max_links_per_post", 3)
            if len(links) > cap:
                level = r["severity"]; why = "%d رابط في البوست (الحد %d)" % (len(links), cap)
        elif kind == "reward_bait":
            hit = [b for b in PROMISE if b in text] + [b for b in BAIT if b in text]
            if hit:
                level = r["severity"]; why = "وعد بكسب أو طلب تفاعل: " + ", ".join(sorted(set(hit))[:4])
        elif kind == "repeat_publish":
            if draft.get("published_before") is True or draft.get("first_publish") is False:
                level = r["severity"]; why = "المقال اتنشر قبل كده على نفس الهدف (%s)" % (draft.get("target") or "نفس الصفحة")
        elif kind == "foreign_link_promise":
            foreign = [l for l in links if not any(h in l for h in OWNED_HOSTS)]
            cmd = [c for c in CLICK_CMD if c in text]
            if foreign and cmd:
                level = r["severity"]; why = "%d رابط خارج نطاقاتنا مع صيغة «%s»" % (len(foreign), cmd[0])
        if level:
            findings.append({"rule_id": r["id"], "level": level, "category": r.get("category"),
                             "why_ar": why, "title_ar": r.get("title_ar"),
                             "source_url": r.get("source_url"), "quote": r.get("quote"),
                             "read_at": r.get("read_at"), "stale": bool(r.get("stale")),
                             "days_stale": r.get("days_stale") or 0})
    block_rules = {r["id"] for r in rules_doc.get("rules", []) if r.get("severity") == "block" and r.get("verified")}
    unrun = [i for i in degraded if i in block_rules]
    if any(f["level"] == "block" for f in findings): verdict = "block"
    elif unrun: verdict = "cannot-check"
    elif findings: verdict = "warn"
    else: verdict = "pass"
    stale_in_force = [r["id"] for r in rules_doc.get("rules", []) if r.get("verified") and r.get("stale")]
    not_enforced = [r["id"] for r in rules_doc.get("rules", []) if not r.get("verified")]
    return {"verdict": verdict, "findings": findings, "manual_rules": manual, "unverified_rules": unverified,
            "could_not_run": degraded,
            "error": ("a blocking rule could not run: " + ", ".join(unrun)) if unrun else None,
            "stale_in_force": stale_in_force, "not_enforced": not_enforced,
            "rules_total": len(rules_doc.get("rules", [])), "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}

def load_rules(src):
    if src.startswith("http"):
        with urllib.request.urlopen(src, timeout=30) as r: return json.loads(r.read().decode("utf-8"))
    return json.load(open(src, encoding="utf-8"))

CASES = [
 ("duplicate post blocks", {"platform":"blogger","title":"19 كيلومتر و17 محطة","body":"كلمة " * 300,
   "corpus":[{"id":"a","title":"19 كيلومتر و17 محطة هيربطوا غرب الجيزة","text":"كلمة " * 300}]}, "block"),
 ("clean post passes", {"platform":"blogger","title":"عنوان جديد تماما","body":"نص أصلي مختلف تماما عن غيره " * 200,
                        "links":[], "corpus":[{"title":"مقال قديم","text":"كلام قديم مختلف كليا عن النص الجديد","site":"test"}]}, "pass"),
 ("affiliate flood blocks", {"platform":"blogger","title":"عرض","body":"كلمة " * 100,
   "links":["https://x.com/?tag=a"]*12}, "block"),
 ("ad heavy page blocks", {"platform":"blogger","title":"صفحة","body":"كلمة " * 50, "ad_slots":4}, "block"),
 ("ai book without disclosure blocks", {"platform":"kdp","title":"كتاب","body":"نص " * 900,
   "ai_generated":True,"ai_disclosed":False}, "block"),
 ("ai book with disclosure passes", {"platform":"kdp","title":"كتاب","body":"نص " * 900,
   "ai_generated":True,"ai_disclosed":True}, "pass"),
 ("prohibited vertical blocks", {"platform":"monetag","title":"casino bonus","body":"torrent " * 60}, "block"),
 ("engagement bait warns", {"platform":"youtube","title":"فيديو","body":"اشترك ولايك " * 40,
                            "corpus":[{"title":"فيديو تاني","text":"محتوى مختلف تماما","site":"test"}]}, "warn"),
 ("copied post with an empty corpus is not a pass", {"platform":"facebook","title":"منشور",
   "body":"نص منشور طويل بما يكفي للحكم عليه، لكن مفيش كوربس أقرنه بيه فمش هنقدر نقول إنه مش مكرر.",
   "links":[], "corpus":[], "target":"1", "first_publish":True}, "cannot-check"),
 ("no body is not a pass", {"platform":"facebook","title":"منشور بلا نص","body":"", "links":[],
                            "target":"1", "first_publish":True}, "block"),
 ("social draft without target or first_publish blocks", {"platform":"facebook","title":"منشور",
   "body":"نص كافي للحكم على البوست", "links":[]}, "block"),
]

def self_test(rules_doc):
    ok = True
    for name, draft, expect in CASES:
        d = dict(draft); corpus = d.pop("corpus", None)
        d.setdefault("links", [])          # an explicit empty list means "this post has no links"
        res = run(rules_doc, d, corpus)
        got = res["verdict"]; good = got == expect; ok = ok and good
        print(("PASS " if good else "FAIL ") + "%s: expected %s, got %s %s" % (name, expect, got,
              "" if good else [f['rule_id'] for f in res["findings"]]))
    print("SELF-TEST", "OK" if ok else "FAILED")
    return 0 if ok else 1

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rules", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "compliance.json"))
    ap.add_argument("--draft"); ap.add_argument("--corpus"); ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    try:
        rules_doc = load_rules(a.rules)
    except Exception as e:
        print("could not read the rules feed: %s" % e, file=sys.stderr); return 3
    if a.self_test: return self_test(rules_doc)
    if not a.draft:
        print("give --draft <json> or --self-test", file=sys.stderr); return 3
    draft = json.loads(a.draft) if a.draft.strip().startswith("{") else json.load(open(a.draft, encoding="utf-8"))
    corpus = json.load(open(a.corpus, encoding="utf-8")) if a.corpus else None
    res = run(rules_doc, draft, corpus)
    if a.json: print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print("VERDICT: %s" % res["verdict"].upper())
        for f in res["findings"]:
            print("  [%s] %s - %s\n     %s" % (f["level"], f["rule_id"], f["why_ar"], f["source_url"]))
        print("  manual: %d rules need a human read; unverified: %d" % (len(res["manual_rules"]), len(res["unverified_rules"])))
    # cannot-check is a stop, not a warning: the documented exit code for "the check could not
    # run" is 3, and a missing key here raised KeyError and exited 1 - which reads as warn.
    return {"pass":0,"warn":1,"block":2,"cannot-check":3}[res["verdict"]]

if __name__ == "__main__":
    sys.exit(main())
