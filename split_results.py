#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يقسّم مخرج الفاحص: results/<slug>.json لكل موقع + results/index.json فيه سطر لكل موقع."""
import json, os, re, sys

def slug_of(url):
    s = re.sub(r"^https?://", "", url).rstrip("/")
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s or "root"

def write_summary(outdir, slug, s):
    """ملخص صغير مقروء لكل موقع: بنود الموقع كلها + أكتر بنود بتفشل + صفحات overqualified.
    السبب: ملف الموقع الكامل بيعدّي 1 ميجا فالـAPI بيرفضه."""
    from collections import Counter
    g = s.get("gate", {}) or {}
    rows = [r for r in s.get("pages", []) if r.get("type") == "article"]
    fails = Counter(x["id"] for r in rows for x in r.get("reasons", []) if x.get("status") == "fail")
    oq = [r["url"] for r in rows
          if not [x for x in r.get("reasons", []) if x.get("status") == "fail"]]
    out = {
        "url": s.get("url"), "checked_at": s.get("checked_at"), "measured_at": s.get("checked_at"), "checker_version": s.get("checker_version"), "confirmed_unchanged_at": s.get("confirmed_unchanged_at"), "unchanged_runs": s.get("unchanged_runs"),
        "pages_checked": s.get("pages_checked"), "pages_discovered": s.get("pages_discovered"),
        "crawl": s.get("crawl", {}),
        "gate": {"articles": g.get("articles"), "index_pages": g.get("index_pages"),
                 "by_type": g.get("by_type"), "service_pages": g.get("service_pages"),
                 "blocked_pages": g.get("blocked_pages")},
        "overqualified": s.get("overqualified", {}),
        "site_items": [{"id": it["id"], "title": it["title"], "status": it["status"], "evidence": it["evidence"]}
                       for it in s.get("items", []) if it["id"] in
                       ("1.1", "1.2", "1.4", "1.7", "1.8", "2.2", "2.4", "2.5", "2.6")],
        "top_failing": [{"id": k, "articles": v} for k, v in fails.most_common(12)],
        "no_failing_item_pages": oq[:150],
        "no_failing_item_total": len(oq), "no_failing_item_scope": "مقالات بس",
    }
    with open(os.path.join(outdir, slug + "-summary.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

def entry_of(slug, s):
    g = s.get("gate", {}) or {}
    return {
        "slug": slug, "url": s.get("url"), "platform": s.get("platform"),
        "blocked": bool(s.get("blocked")), "blocked_reason": s.get("blocked_reason", ""),
        "checked_at": s.get("checked_at"), "checker_version": s.get("checker_version"),
        "pages_discovered": s.get("pages_discovered"), "pages_checked": s.get("pages_checked"),
        "crawl": s.get("crawl", {}),
        "google_pct": (s.get("google") or {}).get("pct"),
        "band": ((s.get("google") or {}).get("band") or {}).get("label"),
        "overqualified_pct": (s.get("overqualified") or {}).get("pct"),
        "articles": g.get("articles"), "index_pages": g.get("index_pages"),
        "by_type": g.get("by_type"), "service_pages": g.get("service_pages"),
        "not_yet_article": (g.get("not_yet_article") or {}).get("count"),
        "file": "results/%s.json" % slug,
    }

def reindex(outdir, out_name="index.json"):
    """يعيد بناء ملف الفهرس من ملفات المواقع.

    index.json = الفهرس الرسمي، بيتكتب مرة واحدة في آخر التشغيل.
    live.json  = فهرس جزئي بيتكتب أثناء التشغيل، والشاشة بتستخدمه بس عشان تعرف
                 إن فيه تشغيل جاري — مش عشان تعرض منه أرقام.
    """
    sites, spec_v, gen = [], None, None
    for f in sorted(os.listdir(outdir)):
        if not f.endswith(".json") or f in ("index.json", "live.json") or f.endswith("-summary.json"):
            continue
        try:
            s = json.load(open(os.path.join(outdir, f), encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(s, dict) or "url" not in s:
            continue
        spec_v = spec_v or s.get("spec_version")
        # generated_at = آخر وقت قياس فعلي (مش أول ملف أبجديًا) — قرار Main 15 ديسمبر 09:43
        if s.get("checked_at") and (gen is None or s.get("checked_at") > gen):
            gen = s.get("checked_at")
        sites.append(entry_of(f[:-5], s))
    index = {"spec_version": spec_v, "generated_at": gen, "mode": "reindex", "sites": sites}
    with open(os.path.join(outdir, out_name), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    print("أعدت بناء %s لـ %d موقع في %s/" % (out_name, len(sites), outdir))
    return 0

def prune(sites_file, outdir):
    """بيمسح نتايج المواقع اللي مش في sites.txt (عشان index.json ميعرضش مواقع متوقفة)."""
    keep = set()
    for l in open(sites_file, encoding="utf-8"):
        l = l.strip()
        if l and not l.startswith("#"):
            keep.add(slug_of(l))
    gone = 0
    for f in sorted(os.listdir(outdir)):
        if f == "index.json" or not f.endswith(".json"):
            continue
        slug = f[:-13] if f.endswith("-summary.json") else f[:-5]
        if slug not in keep:
            os.remove(os.path.join(outdir, f)); gone += 1
    print("prune: مسحت %d ملف لمواقع مش في %s" % (gone, sites_file))
    return 0

def main():
    if len(sys.argv) > 3 and sys.argv[1] == "--prune":
        return prune(sys.argv[2], sys.argv[3])
    if len(sys.argv) > 2 and sys.argv[1] == "--reindex":
        return reindex(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "index.json")
    src = sys.argv[1] if len(sys.argv) > 1 else "results.json"
    outdir = sys.argv[2] if len(sys.argv) > 2 else "results"
    data = json.load(open(src, encoding="utf-8"))
    os.makedirs(outdir, exist_ok=True)
    index = {"spec_version": data.get("spec_version"), "generated_at": data.get("generated_at"),
             "mode": data.get("mode", ""), "sites": []}
    for s in data.get("sites", []):
        slug = slug_of(s["url"])
        with open(os.path.join(outdir, slug + ".json"), "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, separators=(",", ":"))
        write_summary(outdir, slug, s)
        g = s.get("gate", {}) or {}
        index["sites"].append({
            "slug": slug, "url": s.get("url"), "platform": s.get("platform"),
            "blocked": bool(s.get("blocked")), "blocked_reason": s.get("blocked_reason", ""),
            "checked_at": s.get("checked_at"), "checker_version": s.get("checker_version"),
            "pages_discovered": s.get("pages_discovered"), "pages_checked": s.get("pages_checked"),
            "crawl": s.get("crawl", {}),
            "google_pct": (s.get("google") or {}).get("pct"),
            "band": ((s.get("google") or {}).get("band") or {}).get("label"),
            "overqualified_pct": (s.get("overqualified") or {}).get("pct"),
            "articles": g.get("articles"), "index_pages": g.get("index_pages"),
            "by_type": g.get("by_type"), "service_pages": g.get("service_pages"),
            "not_yet_article": (g.get("not_yet_article") or {}).get("count"),
            "file": "results/%s.json" % slug,
        })
    with open(os.path.join(outdir, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    print("كتبت %d ملف موقع + index.json في %s/" % (len(index["sites"]), outdir))

if __name__ == "__main__":
    main()
