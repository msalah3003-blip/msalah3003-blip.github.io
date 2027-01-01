# -*- coding: utf-8 -*-
"""law-029: nothing opens by itself on any of our sites or apps.

Forbidden: popunder, interstitial, vignette, onclick, auto-redirect, any tab or window without a
visitor click. Allowed: banner, native, in-page push, and text the visitor asks for.

Two measurements, both on the served page:
  A. auto-open patterns inside the page's own scripts, and known pop-under vendors by domain
  B. an ad loader on a blog that has no gate line authorising it

A static pattern is a candidate, not a conviction: window.open can sit behind a click. The report
names the page and the line, and the browser check confirms the behaviour.
The run plants a breach first and must catch it, or it writes nothing.
"""
import concurrent.futures as cf, glob, json, os, re, subprocess, time

SITES = "/home/sandbox/pol/adsense_sites.json"
GATE_AUTH = "/home/sandbox/pol/adloader_auth.json"
AUTH_URL = os.environ.get("L29_AUTH_URL") or "https://msalah3003-blip.github.io/empire-app/pol/adloader_auth.json"
ALLOWED_FORMATS = {"banner", "native", "in-page-push"}
OUT = "/home/sandbox/out/law029.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

# patterns that open something without a click, matched inside inline scripts only
AUTO = [
    (r"window\s*\.\s*open\s*\(", "window.open"),
    (r"onbeforeunload", "onbeforeunload"),
    (r"location\s*\.\s*href\s*=\s*['\"]https?:", "auto-redirect (location.href)"),
    (r"location\s*\.\s*replace\s*\(", "auto-redirect (location.replace)"),
    (r"target\s*=\s*['\"]_blank['\"]", "target=_blank set from script"),
    (r"setAttribute\(\s*['\"]target['\"]\s*,\s*['\"]_blank['\"]", "target=_blank set from script"),
    (r"popunder|pop-under", "pop-under"),
    (r"new\s+Interstitial|createInterstitial|interstitial\s*\(|\.showInterstitial\s*\(", "interstitial"),
    (r"new\s+Vignette|createVignette|vignette\s*\(|\.showVignette\s*\(", "vignette"),
    (r"onclickads|popads|popcash|propellerads|adcash", "known pop-under vendor"),
]
LOADER = re.compile(r"nap5k\.com|dataset\.zone\s*=|tag\.min\.js|createElement\(\s*['\"]script['\"]\s*\)", re.I)


def inline_scripts(html):
    return re.findall(r"(?is)<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html)


def scan_html(html):
    hits = []
    for block in inline_scripts(html):
        for pat, why in AUTO:
            m = re.search(pat, block, re.I)
            if m:
                a = max(0, m.start() - 60)
                hits.append({"why": why, "line": block[a:m.end() + 60].replace("\n", " ").strip()[:200]})
    for src in re.findall(r"(?i)<script[^>]+src=['\"]([^'\"]+)['\"]", html):
        if re.search(r"onclickads|popads|popcash|propellerads|adcash|popunder", src, re.I):
            hits.append({"why": "known pop-under vendor script", "line": src[:200]})
    return hits


def selftest():
    planted = ("<script>var x=1; window.open('https://example.com'); "
               "document.body.setAttribute('target','_blank'); "
               "new Interstitial().showInterstitial(); createVignette(); </script>"
               "<script src='https://cdn.popads.net/pop.js'></script>")
    got = {h["why"] for h in scan_html(planted)}
    need = {"window.open", "target=_blank set from script", "known pop-under vendor script",
            "interstitial", "vignette"}
    missing = set(need - got)
    # a register row that authorises a popunder must be caught as a violation of its own
    bad = [{"blog": "x", "network": "monetag", "zone_id": "1", "format": "popunder"}]
    if not [r for r in bad if (r.get("format") or "").strip() not in ALLOWED_FORMATS]:
        missing.add("auth row with a forbidden format")
    return sorted(missing)


def load_auth():
    """The served register is the reference. If it cannot be read, that is a violation: an
    unreadable register must never look like 'no authorisations'."""
    tmp = "/tmp/l29_auth.json"
    try:
        code = subprocess.run(["curl", "-sL", "--max-time", "25", "-A", UA, "--compressed",
                               "-o", tmp, "-w", "%{http_code}", AUTH_URL],
                              capture_output=True, text=True, timeout=35).stdout.strip()
    except Exception as e:
        return {}, "سجل التصاريح مش قابل للقراءة: %s" % type(e).__name__
    if code != "200" or not os.path.exists(tmp):
        return {}, "سجل التصاريح رجّع %s — الفشل مخالفة مش صفر تصاريح" % code
    try:
        data = json.load(open(tmp, encoding="utf-8"))
    except Exception:
        return {}, "سجل التصاريح مش JSON صالح — الفشل مخالفة مش صفر تصاريح"
    if not isinstance(data, list):
        return {}, "سجل التصاريح مش قايمة صفوف"
    out = {}
    for row in data:
        b = row.get("blog")
        if b:
            out[b] = row
    return out, None


def fetch(url):
    tmp = "/tmp/l29_%d.html" % (abs(hash(url)) % 10**9)
    for attempt in range(3):
        try:
            code = subprocess.run(["curl", "-sL", "--max-time", "25", "-A", UA, "--compressed",
                                   "-o", tmp, "-w", "%{http_code}", url],
                                  capture_output=True, text=True, timeout=35).stdout.strip()
        except Exception:
            code = "ERR"
        if code != "429":
            break
        time.sleep(3 + attempt * 3)
    html = ""
    if os.path.exists(tmp):
        html = open(tmp, "rb").read().decode("utf-8", "replace")
        os.remove(tmp)
    return code, html


def main():
    missing = selftest()
    if missing:
        print("SELFTEST FAILED: the scan misses a planted breach: %s" % ", ".join(missing))
        print("nothing was written; a clean result from this run would be meaningless")
        return 2
    print("selftest ok: planted window.open, scripted _blank and a pop vendor are all caught")

    sites = json.load(open(SITES, encoding="utf-8"))["sites"]
    violations = []
    auth, auth_problem = load_auth()
    if auth_problem:
        violations.append({"kind": "auth-register-unreadable", "site": "سجل التصاريح",
                           "url": AUTH_URL, "detail": [{"why": auth_problem, "line": AUTH_URL}]})
    for row in auth.values():
        fmt = (row.get("format") or "").strip()
        if fmt not in ALLOWED_FORMATS:
            violations.append({"kind": "auth-row-bad-format", "site": row.get("blog") or "?",
                               "url": AUTH_URL,
                               "detail": [{"why": "صيغة غير مسموحة في سجل التصاريح: %r — المسموح banner · native · in-page-push" % fmt,
                                           "line": json.dumps(row, ensure_ascii=False)[:200]}]})

    urls = [(s["id"], s["name"], "https://" + s["domain"] + "/") for s in sites]
    rows = []
    with cf.ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(fetch, u): (sid, name, u) for sid, name, u in urls}
        for f in cf.as_completed(futs):
            sid, name, u = futs[f]
            code, html = f.result()
            hits = scan_html(html) if html else []
            rows.append({"site": sid, "name": name, "url": u, "http": code,
                         "auto_open": hits, "loader": bool(LOADER.search(html)) if html else False})
    rows.sort(key=lambda r: r["site"])

    for r in rows:
        if r["auto_open"]:
            violations.append({"kind": "auto-open", "site": r["name"], "url": r["url"],
                               "detail": r["auto_open"][:3]})
        if r["loader"] and r["site"] not in auth:
            violations.append({"kind": "loader-without-gate-line", "site": r["name"], "url": r["url"],
                               "detail": [{"why": "لودر إعلاني على الصفحة من غير سطر بوابة بيصرّح بيه",
                                           "line": "nap5k.com / tag.min.js"}]})
    doc = {"checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "pages": len(rows),
           "answered": sum(1 for r in rows if r["http"] == "200"),
           "with_auto_open": sum(1 for r in rows if r["auto_open"]),
           "with_loader": sum(1 for r in rows if r["loader"]),
           "authorised_loaders": sorted(auth.keys()), "violations": violations, "rows": rows}
    json.dump(doc, open(OUT, "w"), ensure_ascii=False, indent=1)
    print("law-029: %d pages, %d answered, %d with an auto-open pattern, %d with a loader, %d violation(s)"
          % (doc["pages"], doc["answered"], doc["with_auto_open"], doc["with_loader"], len(violations)))
    for v in violations[:12]:
        print("  %s | %s | %s" % (v["kind"], v["site"], (v["detail"][0].get("line") or "")[:90]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
