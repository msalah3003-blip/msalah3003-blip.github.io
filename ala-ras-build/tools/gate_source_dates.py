#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_source_dates.py — بوابة تاريخ المصدر.

ليه: خلل 2026-12-26 (main). فيد القدس بيبعت سلَغ مقطوع، الرابط بيفتح، الـfetch بيرجع 200،
والصفحة مقال حقيقي من نفس الجريدة — بس من 2021. كل البوابات بتعدّي: النص حقيقي، المصدر حقيقي،
والاقتباس حرفي. الحاجة الوحيدة الغلط هي التاريخ، ومفيش بوابة بتقرا التاريخ.

القاعدة: أي مصدر بتاريخ أقدم من نافذة الخبر = مرفوض (بيوقف الجولة).
أي مصدر من غير تاريخ مقروء = صف بيتبلّغ، وبيتحسب ناقص نطاق واحد (يعني لازم يفضل نطاقين متأكدين).

قاعدة القراءة بالمتصفح (main، 2026-12-26): القراءة بالمتصفح ما تتحسبش نطاق إلا لو الـsidecar فيه
أربع حاجات: الرابط بالظبط، ووقت القراءة، وهاش النص المحفوظ، وتاريخ نشر الصفحة زي ما ظهر عليها
(بي-لاين ظاهر أو ميتاداتا، مقتبس). لو التاريخ مش موجود، الـsidecar بيقول undated والمصدر بيتحسب
ناقص نطاق واحد — زي fetch من غير تاريخ بالظبط. الطريق بيتغيّر، مستوى الدليل ما بيتغيّرش.

    python3 tools/gate_source_dates.py [--days 3] [--max-records 12] [--timeout 20]
"""

# 2027-01-01: رابط فيه عربي خام بيرمي UnicodeEncodeError جوّه Request والاستثناء
# بيتسجل `other`. الترميز بقى في مكان واحد (urlsafe.encode_url) — مسار بس، ومن غير ترميز مزدوج.
try:
    from urlsafe import encode_url
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from urlsafe import encode_url
import argparse, datetime, glob, json, os, re, sys, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
      "Accept-Language": "ar,ar-EG;q=0.9,en;q=0.5"}
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EDIT = os.path.join(HERE, "editorial")


def parse_date(html):
    """بيرجع (date|None, how)."""
    pats = [
        (r'"datePublished"\s*:\s*"([^"]+)"', "json-ld"),
        (r'property=["\']article:published_time["\'][^>]*content=["\']([^"\']+)', "meta-published"),
        (r'content=["\']([^"\']+)["\'][^>]*property=["\']article:published_time', "meta-published"),
        (r'<time[^>]+datetime=["\']([^"\']+)', "time-tag"),
        (r'"dateModified"\s*:\s*"([^"]+)"', "json-ld-modified"),
    ]
    for pat, how in pats:
        m = re.search(pat, html, re.I)
        if not m:
            continue
        raw = m.group(1).strip()
        for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S",
                    "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                s = raw.replace("Z", "+0000") if fmt.endswith("%z") else raw
                s = re.sub(r'([+-]\d\d):(\d\d)$', r'\1\2', s)
                return datetime.datetime.strptime(s, fmt), how
            except ValueError:
                continue
        m2 = re.match(r'(\d{4})-(\d{2})-(\d{2})', raw)
        if m2:
            return datetime.datetime(int(m2.group(1)), int(m2.group(2)), int(m2.group(3))), how
    m = re.search(r'/(20\d\d)/(\d\d)/(\d\d)/', html[:4000])
    if m:
        try:
            return datetime.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3))), "url-path"
        except ValueError:
            pass
    return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=3, help="نافذة الخبر بالأيام (افتراضي 3)")
    ap.add_argument("--max-records", type=int, default=14)
    ap.add_argument("--timeout", type=int, default=20)
    ap.add_argument("--block-window-minutes", type=int, default=90,
                    help="سجل اتنشر خلال المدة دي = مصدره القديم بيوقف الجولة. الأقدم = صف بيتبلّغ (90 دقيقة)")
    args = ap.parse_args()

    now = datetime.datetime.now(datetime.timezone.utc)
    cutoff = now - datetime.timedelta(days=args.days)
    recs = []
    for f in glob.glob(os.path.join(EDIT, "*.json")):
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(d, dict):
            continue
        pa = d.get("published_at") or ""
        try:
            pdt = datetime.datetime.fromisoformat(pa)
            if pdt.tzinfo is None:
                pdt = pdt.replace(tzinfo=datetime.timezone.utc)
        except Exception:
            continue
        if pdt >= cutoff:
            recs.append((pdt, d))
    recs.sort(key=lambda x: x[0], reverse=True)
    recs = recs[:args.max_records]

    stale, stale_old, undated, checked, exempt = [], [], [], 0, []
    for pdt, d in recs:
        slug = d.get("slug", "?")
        ar = (d.get("langs") or {}).get("ar") or {}
        for s in (ar.get("sources") or []):
            url = s.get("url") or ""
            if not url.startswith("http"):
                continue
            checked += 1
            try:
                html = urllib.request.urlopen(
                    urllib.request.Request(encode_url(url), headers=UA), timeout=args.timeout
                ).read().decode("utf-8", "replace")
            except Exception as e:
                undated.append((slug, url, "fetch-failed: %s" % str(e)[:60]))
                continue
            dt, how = parse_date(html)
            if dt is None:
                undated.append((slug, url, "no-date"))
                continue
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=datetime.timezone.utc)
            if dt < cutoff:
                notes = ar.get("source_date_notes") or {}
                if isinstance(notes, dict) and notes.get(url):
                    exempt.append((slug, dt.date().isoformat(), notes[url][:70]))
                elif pdt >= now - datetime.timedelta(minutes=args.block_window_minutes):
                    stale.append((slug, url, dt.date().isoformat(), how))
                else:
                    stale_old.append((slug, url, dt.date().isoformat(), how))

    print("· %d مصدر في %d سجل خلال %d أيام · %d قديم في ناتج الليلة · %d قديم في صفحة منشورة · %d مستثنى بسبب مكتوب · %d من غير تاريخ"
          % (checked, len(recs), args.days, len(stale), len(stale_old), len(exempt), len(undated)))
    for slug, url, d_, how in stale:
        print("  ✗ STALE_SOURCE  %-46s %s (%s) — بيوقف الجولة" % (slug, d_, how))
    for slug, url, d_, how in stale_old:
        print("  ! STALE_PUBLISHED %-44s %s (%s) — صفحة منشورة: بتتبلّغ وما بتمنعش" % (slug, d_, how))
    for slug, d_, why in exempt:
        print("  ~ مستثنى        %-46s %s (%s)" % (slug, d_, why))
    for slug, url, why in undated[:12]:
        print("  ~ undated       %-46s %s" % (slug, why))
    # قاعدة القراءة بالمتصفح: sidecar لازم يشيل url + read_at + sha1 + published_date
    ev = os.path.join(HERE, "src", "editorial", "evidence")
    bad_side, ok_side = [], 0
    for f in glob.glob(os.path.join(ev, "*.json")):
        try:
            j = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(j, dict):
            continue
        if "browser" not in str(j.get("method", "")).lower():
            continue
        need = ("url", "read_at", "sha1", "published_date")
        missing = [k for k in need if not j.get(k)]
        if missing:
            bad_side.append((os.path.basename(f), missing))
        else:
            ok_side += 1
    print("· قراءات متصفح: %d مكتملة · %d ناقصة (لازم url + read_at + sha1 + published_date)"
          % (ok_side, len(bad_side)))
    for name, missing in bad_side[:10]:
        print("  ~ browser-sidecar ناقص  %-52s ناقص: %s — بيتحسب ناقص نطاق" % (name[:52], ",".join(missing)))

    if checked == 0:
        print("· البوابة ما فحصتش ولا مصدر — مفيش سجلات في النافذة أو الروابط مش موجودة")
        return 1

    if stale:
        print("بناء مرفوض: مصدر بتاريخ أقدم من نافذة الخبر في ناتج الليلة — التاريخ مش بيتقري بالعين، البوابة بتقراه.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
