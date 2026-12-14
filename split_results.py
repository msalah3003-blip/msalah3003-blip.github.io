#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يقسّم مخرج الفاحص: results/<slug>.json لكل موقع + results/index.json فيه سطر لكل موقع."""
import json, os, re, sys

def slug_of(url):
    s = re.sub(r"^https?://", "", url).rstrip("/")
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s or "root"

def entry_of(slug, s):
    g = s.get("gate", {}) or {}
    return {
        "slug": slug, "url": s.get("url"), "platform": s.get("platform"),
        "blocked": bool(s.get("blocked")), "blocked_reason": s.get("blocked_reason", ""),
        "checked_at": s.get("checked_at"),
        "pages_discovered": s.get("pages_discovered"), "pages_checked": s.get("pages_checked"),
        "crawl": s.get("crawl", {}),
        "google_pct": (s.get("google") or {}).get("pct"),
        "band": ((s.get("google") or {}).get("band") or {}).get("label"),
        "overqualified_pct": (s.get("overqualified") or {}).get("pct"),
        "articles": g.get("articles"), "index_pages": g.get("index_pages"),
        "service_pages": g.get("service_pages"), "eligible_pages": g.get("eligible_pages"),
        "not_yet_article": (g.get("not_yet_article") or {}).get("count"),
        "file": "results/%s.json" % slug,
    }

def reindex(outdir):
    """يعيد بناء index.json من ملفات المواقع بعد مرحلة --cross-titles (من غير ما يمس ملفات المواقع)."""
    sites, spec_v, gen = [], None, None
    for f in sorted(os.listdir(outdir)):
        if not f.endswith(".json") or f == "index.json":
            continue
        try:
            s = json.load(open(os.path.join(outdir, f), encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(s, dict) or "url" not in s:
            continue
        spec_v = spec_v or s.get("spec_version")
        gen = gen or s.get("checked_at")
        sites.append(entry_of(f[:-5], s))
    index = {"spec_version": spec_v, "generated_at": gen, "mode": "reindex", "sites": sites}
    with open(os.path.join(outdir, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    print("أعدت بناء index.json لـ %d موقع في %s/" % (len(sites), outdir))
    return 0

def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--reindex":
        return reindex(sys.argv[2])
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
        g = s.get("gate", {}) or {}
        index["sites"].append({
            "slug": slug, "url": s.get("url"), "platform": s.get("platform"),
            "blocked": bool(s.get("blocked")), "blocked_reason": s.get("blocked_reason", ""),
            "checked_at": s.get("checked_at"),
            "pages_discovered": s.get("pages_discovered"), "pages_checked": s.get("pages_checked"),
            "crawl": s.get("crawl", {}),
            "google_pct": (s.get("google") or {}).get("pct"),
            "band": ((s.get("google") or {}).get("band") or {}).get("label"),
            "overqualified_pct": (s.get("overqualified") or {}).get("pct"),
            "articles": g.get("articles"), "index_pages": g.get("index_pages"),
            "service_pages": g.get("service_pages"), "eligible_pages": g.get("eligible_pages"),
            "not_yet_article": (g.get("not_yet_article") or {}).get("count"),
            "file": "results/%s.json" % slug,
        })
    with open(os.path.join(outdir, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    print("كتبت %d ملف موقع + index.json في %s/" % (len(index["sites"]), outdir))

if __name__ == "__main__":
    main()
