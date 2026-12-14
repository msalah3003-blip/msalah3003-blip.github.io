#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""قياس تزايدي: الموقع اللي بصمته ونسخة الفاحص ونسخة المعايير زي آخر قياس ناجح بيتخطّى،
والتخطي بيتسجّل في النتيجة (confirmed_unchanged_at) ومبيغيّرش measured_at ولا checker_version القديمين.
الاستخدام:
  python3 incremental.py fingerprint URL
  python3 incremental.py stamp ONE.json FINGERPRINT
  python3 incremental.py skip URL RESULTS_DIR [--full]   (exit 0 = تخطّى، exit 1 = لازم يتقاس)"""
import sys, os, re, json, hashlib, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check
import split_results

MAX_AGE_HOURS = 168  # قياس كامل إجباري كل أسبوع حتى لو البصمة ثابتة (بتتغير تعديلات القالب والصفحات من غير lastmod)

def spec_hash():
    spec = {k: v for k, v in check.SPEC.items() if k != "change_control"}
    return hashlib.sha256(json.dumps(spec, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]

def _sitemap_lines(body):
    lines = []
    for blk in re.findall(r"<url>(.*?)</url>", body or "", re.S):
        loc = re.search(r"<loc>\s*([^<\s]+)\s*</loc>", blk)
        lm = re.search(r"<lastmod>\s*([^<\s]+)\s*</lastmod>", blk)
        if loc:
            lines.append("%s|%s" % (loc.group(1), lm.group(1) if lm else ""))
    return lines

def fingerprint(url):
    """بصمة قايمة الصفحات وآخر تعديل من sitemap الموقع (قراءة بس، مبنلمسوش). None لو مقدرناش نحسبها."""
    root = check.site_root(url)
    lines, seen, queue, n = [], set(), [root + "/sitemap.xml"], 0
    primary = True
    while queue and n < 30:
        u = queue.pop(0)
        if u in seen:
            continue
        seen.add(u); n += 1
        r = check.fetch(u)
        if r["status"] != 200 or r.get("blocked"):
            if primary:
                return None
            continue
        primary = False
        body = r["body"] or ""
        for blk in re.findall(r"<sitemap>(.*?)</sitemap>", body, re.S):
            m = re.search(r"<loc>\s*([^<\s]+)\s*</loc>", blk)
            if m:
                queue.append(m.group(1))
        got = _sitemap_lines(body)
        lines += got
        base = u.split("?")[0]
        if len(got) >= 150 and "page=" not in u:  # بلوجر: الصفحات التانية
            queue += ["%s?page=%d" % (base, p) for p in range(2, 12)]
        elif "page=" in u and len(got) >= 150:
            pg = int(u.split("page=")[1]) + 1
            if pg < 12:
                queue.append("%s?page=%d" % (base, pg))
    if not lines:
        return None
    return hashlib.sha256("\n".join(sorted(set(lines))).encode("utf-8")).hexdigest()[:16] + ":%d" % len(set(lines))

def stamp(one_json, fp):
    d = json.load(open(one_json, encoding="utf-8"))
    for s in d.get("sites", []):
        s["fingerprint"] = fp or None
        s["spec_hash"] = spec_hash()
    json.dump(d, open(one_json, "w", encoding="utf-8"), ensure_ascii=False)

def _age_hours(ts):
    try:
        t = time.mktime(time.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone
    except Exception:
        return 1e9
    return (time.time() - t) / 3600.0

def should_skip(url, outdir, full=False, fp_fn=None, now_age=None):
    """بيرجع (skip, السبب). السبب بيتطبع في لوج الـworkflow."""
    if full:
        return False, "قياس كامل مطلوب (full=true)"
    slug = split_results.slug_of(url)
    path = os.path.join(outdir, slug + ".json")
    if not os.path.exists(path):
        return False, "مفيش نتيجة محفوظة"
    try:
        s = json.load(open(path, encoding="utf-8"))
    except Exception:
        return False, "النتيجة المحفوظة مش مقروءة"
    if s.get("blocked"):
        return False, "آخر قياس كان محجوب"
    if s.get("checker_version") != check.CHECKER_VERSION:
        return False, "نسخة الفاحص اتغيرت (%s ← %s)" % (s.get("checker_version"), check.CHECKER_VERSION)
    if s.get("spec_hash") != spec_hash():
        return False, "المعايير اتغيرت (أو النتيجة قبل البصمة)"
    age = _age_hours(s.get("checked_at") or "") if now_age is None else now_age
    if age >= MAX_AGE_HOURS:
        return False, "آخر قياس كامل من %d ساعة (الحد %d)" % (age, MAX_AGE_HOURS)
    fp_old = s.get("fingerprint")
    if not fp_old:
        return False, "مفيش بصمة محفوظة"
    fp_new = (fp_fn or fingerprint)(url)
    if not fp_new:
        return False, "مقدرتش أحسب البصمة (محجوب أو sitemap مش متاح): بيتقاس"
    if fp_new != fp_old:
        return False, "الموقع اتغير (البصمة %s ← %s)" % (fp_old, fp_new)
    s["confirmed_unchanged_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    s["unchanged_runs"] = int(s.get("unchanged_runs") or 0) + 1
    json.dump(s, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    split_results.write_summary(outdir, slug, s)
    return True, "البصمة زي آخر قياس (measured_at=%s، checker=%s)" % (s.get("checked_at"), s.get("checker_version"))

def main(argv):
    if len(argv) >= 3 and argv[1] == "fingerprint":
        print(fingerprint(argv[2]) or "")
        return 0
    if len(argv) >= 4 and argv[1] == "stamp":
        stamp(argv[2], argv[3]); return 0
    if len(argv) >= 4 and argv[1] == "skip":
        ok, why = should_skip(argv[2], argv[3], full="--full" in argv)
        print(("SKIP " if ok else "MEASURE ") + why)
        return 0 if ok else 1
    print(__doc__); return 2

if __name__ == "__main__":
    sys.exit(main(sys.argv))
