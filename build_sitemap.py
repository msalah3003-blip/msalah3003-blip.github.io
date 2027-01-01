#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يبني sitemap.xml من مخرج الفاحص — الصفحات المؤهلة بس.

قاعدة الأمان (fail-open): لو الفاحص وقع، أو المخرج مش موجود، أو قديم، أو
مفيش ولا صفحة مؤهلة، الملف الحالي ميتلمسش أبدًا والسكربت يخرج بكود غير صفر.

  python3 build_sitemap.py --results results.json --site https://example.com --out sitemap.xml
"""
import argparse, json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = json.load(open(os.path.join(HERE, "standards.json"), encoding="utf-8"))
POL = SPEC["gate"]["sitemap_policy"]
FAIL = SPEC["gate"]["fail_open"]

def fail(code, msg):
    sys.stderr.write("رفض: %s\n" % msg)
    sys.stderr.write("السايت ماب الحالي ماتلمسش.\n")
    sys.exit(code)

def age_hours(ts):
    for f in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S"):
        try:
            t = time.strptime(ts.replace(":", "", 2) if False else ts, f)
            return (time.time() - time.mktime(t)) / 3600.0
        except Exception:
            continue
    return None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--site", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--indexnow", help="ملف قايمة IndexNow")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    if not os.path.exists(a.results):
        fail(2, "مخرج الفاحص مش موجود (%s)" % a.results)
    try:
        data = json.load(open(a.results, encoding="utf-8"))
    except Exception as e:
        fail(2, "مخرج الفاحص مش مقروء: %s" % e)
    if data.get("spec_version") != SPEC["schema_version"]:
        fail(2, "مخرج الفاحص لإصدار معايير مختلف (%s)" % data.get("spec_version"))
    site = None
    base = a.site.rstrip("/")
    for s in data.get("sites", []):
        if s.get("url", "").rstrip("/") == base:
            site = s
    if site is None:
        fail(2, "الموقع مش موجود في مخرج الفاحص")
    if site.get("error") or site.get("blocked"):
        fail(2, "الفحص نفسه فشل أو كان محجوب — مفيش قرار مؤهل")
    age = age_hours(site.get("checked_at") or data.get("generated_at") or "")
    if age is None:
        fail(3, "مش قادر أتأكد من عمر المخرج")
    if age > FAIL["max_output_age_hours"]:
        fail(3, "المخرج عمره %.1f ساعة (الحد %d)" % (age, FAIL["max_output_age_hours"]))

    pats = [re.compile(p) for p in POL["exclude_patterns"]]
    keep, dropped = [], 0
    for p in site.get("pages", []):
        u = p.get("url", "")
        if not p.get("eligible"):
            dropped += 1
            continue
        path = re.sub(r"^https?://[^/]+", "", u)
        if any(r.search(path or "/") for r in pats):
            dropped += 1
            continue
        keep.append(u)
    keep = sorted(set(keep))
    if len(keep) < POL["min_urls"]:
        fail(4, "مفيش ولا صفحة مؤهلة — ممنوع كتابة سايت ماب فاضي")

    xml = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in keep:
        xml.append("  <url><loc>%s</loc></url>" % u.replace("&", "&amp;"))
    xml.append("</urlset>")
    body = "\n".join(xml) + "\n"
    if a.dry_run:
        print(body)
        return 0
    tmp = a.out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(body)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, a.out)
    if a.indexnow:
        tmp2 = a.indexnow + ".tmp"
        with open(tmp2, "w", encoding="utf-8") as f:
            f.write("\n".join(keep) + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp2, a.indexnow)
    print("كتبت %d رابط · استبعدت %d صفحة · عمر المخرج %.1f ساعة" % (len(keep), dropped, age))
    return 0

if __name__ == "__main__":
    sys.exit(main())
