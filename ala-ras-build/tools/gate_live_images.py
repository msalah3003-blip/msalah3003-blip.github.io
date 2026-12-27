#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_live_images.py — الصفحة المخدومة هي الحكم: كل صورة فيها لازم ترجع 200.

    python3 tools/gate_live_images.py --url https://msalah3003-blip.github.io/ala-ras-kol-daqiqa/<slug>/
    python3 tools/gate_live_images.py --base-url https://msalah3003-blip.github.io/ala-ras-kol-daqiqa --slug a,b,c

السبب (٢٦/١٢، CYC28): صفحة `72-minutes-ai-hacking-agents-cyber-warnings` اتنشرت وصورة الهيرو
`...-1200.webp` رجعت 404، وفضلت كده لحد ما حد شافها بعينه. كل البوابات التانية بتقيس ملفات محلية
أو تسجيل صور، فمفيش حاجة قاست اللي القارئ بيطلبه فعلًا. البوابة دي بتقرا HTML المخدوم نفسه، تجمع
`src` و`srcset` من كل `<img>`، تجيب كل واحدة، وتفشل لو أي واحدة مش 200 — وتفشل كمان لو مالقيتش
صورة واحدة (مدخل فاضي = نجاح أبدي، وده نفس المرض اللي البوابة دي بتقفله).
"""
import argparse
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (compatible; ala-ras live image check)"
TIMEOUT = 20


def _wire(url):
    """اللي القارئ بيطلبه فعلًا: المتصفح بيعمل percent-encoding للبايتات اللي مش ASCII
    قبل ما يبعت. اسم ملف عربي في src مش 404 عند القارئ، لكن urllib بيبعته خام فبيرجع
    404 من Pages. بنعمل نفس اللي بيعمله المتصفح، ومن غير double-encoding لـ%XX موجود."""
    out = []
    for ch in url:
        out.append(ch if ord(ch) < 128 else urllib.parse.quote(ch, safe=""))
    return "".join(out)


def get(url):
    req = urllib.request.Request(_wire(url), headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.getcode(), r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception:
        return 0, b""


def image_urls(page_url, html):
    """كل صورة بيعرضها القارئ: src وsrcset من <img>، وأيضًا og:image للمشاركة."""
    out = []
    for tag in re.findall(r"<img\b[^>]*>", html, re.I):
        for attr in ("src", "data-src"):
            m = re.search(r'\b%s="([^"]+)"' % attr, tag, re.I)
            if m:
                out.append(urllib.parse.urljoin(page_url, m.group(1)))
        m = re.search(r'\bsrcset="([^"]+)"', tag, re.I)
        if m:
            for part in m.group(1).split(","):
                u = part.strip().split(" ")[0]
                if u:
                    out.append(urllib.parse.urljoin(page_url, u))
    for m in re.finditer(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', html, re.I):
        out.append(urllib.parse.urljoin(page_url, m.group(1)))
    seen, uniq = set(), []
    for u in out:
        if u not in seen:
            seen.add(u)
            uniq.append(u)
    return uniq


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", help="صفحة مخدومة واحدة")
    ap.add_argument("--base-url", help="أساس الموقع")
    ap.add_argument("--slug", help="slug أو قايمة slug مفصولة بفواصل")
    ap.add_argument("--timeout", type=int, default=TIMEOUT)
    a = ap.parse_args()

    pages = []
    if a.url:
        pages.append(a.url)
    if a.slug:
        if not a.base_url:
            raise SystemExit("--slug محتاج --base-url")
        for s in a.slug.split(","):
            s = s.strip()
            if s:
                pages.append("%s/%s/" % (a.base_url.rstrip("/"), s))
    if not pages:
        raise SystemExit("محتاج --url أو --base-url مع --slug")

    bad, checked = [], 0
    for page in pages:
        code, body = get(page)
        if code != 200:
            bad.append((page, "page_http_%s" % code))
            print("  ✗ page_http_%-4s %s" % (code, page))
            continue
        html = body.decode("utf-8", "replace")
        imgs = image_urls(page, html)
        if not imgs:
            bad.append((page, "no_images_found"))
            print("  ✗ no_images_found %s — صفحة من غير صورة واحدة: المدخل فاضي، والبوابة بتفشل" % page)
            continue
        page_bad = 0
        for u in imgs:
            checked += 1
            c, _ = get(u)
            if c != 200:
                page_bad += 1
                bad.append((page, "%s -> %s" % (u.rsplit("/", 1)[-1], c or "unreachable")))
                print("  ✗ %-12s %s" % (c or "unreachable", u))
        print("  · %-52s %d صورة · %d مش 200" % (page.rsplit("/", 2)[-2][:52], len(imgs), page_bad))

    print("· %d صفحة · %d صورة اتفحصت · %d مشكلة" % (len(pages), checked, len(bad)))
    if bad:
        raise SystemExit("بناء مرفوض: صورة في صفحة مخدومة مش بترجع 200 — الصفحة منشورة والقارئ شايف مربع مكسور")
    return 0


if __name__ == "__main__":
    sys.exit(main())
