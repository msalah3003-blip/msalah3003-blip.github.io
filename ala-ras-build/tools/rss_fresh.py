#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rss_fresh.py — آخر ٦ ساعات من RSS المصادر نفسها، مش من الفيد.

أمر main (١/١ ٠٨:٠٦): «متستناش الفيد. كل دورة دوّر بنفسك على مصادر مصرية وخليجية
مباشرة (RSS بتاعها، مش جوجل نيوز) على آخر ٦ ساعات. الفيد بيجيب اللي السوق شايفه
مهم، وإحنا عايزين اللي لسه محدش لقطه.»

الاستخدام:
  python3 tools/rss_fresh.py [--hours 6] [--min-outlets 2] [--json]

المخرجات: بند لكل خبر حديث (العمر بالساعات · الجهة · العنوان · الرابط)، ومجموعات
(كلسترز) فيها أكتر من وسيلة بنفس الخبر — دي اللي بتعدّي بار «نطاقين».
الخبر الواحد في وسيلة واحدة بيطلع في قسم «مصدر واحد» ومش مرشح، إلا لو الجهة
المُصدِرة نفسها (بيان حكومي/بنك مركزي/شركة عن نفسها) — القرار ده ليّا مش للأداة.
"""
import argparse
import json
import re
import sys
import time
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone

# (الاسم، الرابط، النوع) — النوع rss أو html.
# القياس ١/١ ٠٨:٠٨: من ١٩ فيد، ٤ بس بيرجّعوا XML فعلي (سكاي نيوز · الجزيرة رئيسي · عاجل ·
# الشرق الأوسط)، واتنين تانيين (فيتو · الجزيرة اقتصاد). اليوم السابع والمصري اليوم ومصراوي
# و٢٤ والإمارات اليوم بترجّع HTML على مسار الـRSS، فبنقرا صفحاتهم الأولى مباشرة (المصدر نفسه،
# مش أجريكيتور) وبنعلّم البند إن عمره غير معلن.
FEEDS = [
    # RSS فعلي
    ("سكاي نيوز عربية", "https://www.skynewsarabia.com/rss", "rss"),
    ("الجزيرة نت", "https://www.aljazeera.net/aljazeerarss/", "rss"),
    ("الجزيرة نت", "https://www.aljazeera.net/aljazeerarss/1", "rss"),
    ("الجزيرة نت", "https://www.aljazeera.net/aljazeerarss/2", "rss"),
    ("الشرق الأوسط", "https://aawsat.com/feed", "rss"),
    ("فيتو", "https://www.vetogate.com/rss", "rss"),
    # صفحات أولى (مفيش RSS شغال)
    ("اليوم السابع", "https://www.youm7.com/", "html"),
    ("المصري اليوم", "https://www.almasryalyoum.com/", "html"),
    ("مصراوي", "https://www.masrawy.com/", "html"),
    ("الشروق", "https://www.shorouknews.com/", "html"),
    ("24.ae", "https://24.ae/", "html"),
    ("الإمارات اليوم", "https://www.emaratalyoum.com/", "html"),
    ("الاتحاد", "https://www.alittihad.ae/", "html"),
    ("الخليج", "https://www.alkhaleej.ae/", "html"),
]

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36")

AR_STOP = set("""في من على إلى عن مع أن إن كما قد لا ما هو هي هذا هذه ذلك التي الذي
بعد قبل بين خلال حول ضد عند لكن أو ثم حتى كل بعض أي كما كان كانت يكون تكون""".split())


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/rss+xml, application/xml, text/xml, */*",
        "Accept-Language": "ar,en;q=0.8",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
    except Exception as e:
        return None, "%s: %s" % (type(e).__name__, e)
    for enc in ("utf-8", "cp1256", "latin-1"):
        try:
            return raw.decode(enc), None
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace"), None


def strip_tags(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = (s.replace("&quot;", '"').replace("&#8220;", '"').replace("&#8221;", '"')
         .replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
         .replace("&nbsp;", " ").replace("&#8230;", "…"))
    return re.sub(r"\s+", " ", s).strip()


def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", s)  # تشكيل وتطويل
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def parse_html_home(text, base):
    """عناوين الصفحة الأولى لما مفيش RSS. مفيش وقت نشر، فالبند بيتعلّم كده."""
    out, seen = [], set()
    for m in re.finditer(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', text or "", re.S | re.I):
        href, inner = m.group(1), strip_tags(m.group(2))
        if len(inner) < 30 or len(inner) > 160:
            continue
        if not re.search(r"[\u0600-\u06FF]", inner):
            continue
        if href.startswith("/"):
            href = base.rstrip("/") + href
        if not href.startswith("http"):
            continue
        key = norm(inner)
        if key in seen:
            continue
        seen.add(key)
        out.append({"title": inner, "url": href, "date_raw": "", "desc": ""})
    return out


def parse_feed(text):
    """RSS 2.0 و Atom بدون مكتبات: عناصر <item> و<entry>."""
    out = []
    for block in re.findall(r"<(?:item|entry)\b.*?</(?:item|entry)>", text or "", re.S | re.I):
        def pick(*tags):
            for t in tags:
                m = re.search(r"<%s\b[^>]*>(.*?)</%s>" % (t, t), block, re.S | re.I)
                if m:
                    v = m.group(1)
                    v = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", v, flags=re.S)
                    return strip_tags(v)
            return ""
        title = pick("title")
        link = pick("link", "guid")
        if not link:
            m = re.search(r'<link[^>]*href="([^"]+)"', block, re.I)
            link = m.group(1) if m else ""
        date = pick("pubDate", "published", "updated", "dc:date")
        desc = pick("description", "summary", "content")
        if title:
            out.append({"title": title, "url": link, "date_raw": date, "desc": desc[:400]})
    return out


def parse_date(raw):
    if not raw:
        return None
    raw = raw.strip()
    # RFC822: Thu, 01 Jan 2027 05:30:00 +0200
    for fmt in ("%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S.%f%z"):
        try:
            d = datetime.strptime(raw, fmt)
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})", raw)
    if m:
        try:
            return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)),
                            int(m.group(4)), int(m.group(5)), tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def shingles(title, n=3):
    words = [w for w in norm(title).split() if len(w) > 2 and w not in AR_STOP]
    return {" ".join(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


def cluster(items, need=2):
    clusters = []
    for it in items:
        sh = shingles(it["title"])
        placed = False
        for c in clusters:
            if len(sh & c["shingles"]) >= need:
                c["items"].append(it)
                c["shingles"] |= sh
                placed = True
                break
        if not placed:
            clusters.append({"shingles": sh, "items": [it]})
    return clusters


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=6)
    ap.add_argument("--min-outlets", type=int, default=2)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    now = datetime.now(timezone.utc)
    cut = now - timedelta(hours=a.hours)
    items, dead = [], []
    for name, url, kind in FEEDS:
        text, err = fetch(url)
        if not text:
            dead.append((name, url, err))
            continue
        if kind == "html":
            for it in parse_html_home(text, url)[:40]:
                items.append({"outlet": name, "feed": url, "title": it["title"],
                              "url": it["url"], "at": "", "age_h": None})
            continue
        got = 0
        for it in parse_feed(text):
            d = parse_date(it["date_raw"])
            if not d or d < cut:
                continue
            items.append({"outlet": name, "feed": url, "title": it["title"],
                          "url": it["url"], "at": d.isoformat(),
                          "age_h": round((now - d).total_seconds() / 3600.0, 1)})
            got += 1
        if got == 0:
            dead.append((name, url, "مفيش بند أحدث من %g ساعة" % a.hours))
    # نفس الرابط من أكتر من فيد لنفس الوسيلة = بند واحد
    _seen, _uniq = set(), []
    for it in items:
        k = re.sub(r"[?#].*$", "", it["url"] or "")
        if k in _seen:
            continue
        _seen.add(k)
        _uniq.append(it)
    items = _uniq
    items.sort(key=lambda x: (x["age_h"] is None, x["age_h"] if x["age_h"] is not None else 0))
    items.sort(key=lambda x: (x["age_h"] is None, x["age_h"] if x["age_h"] is not None else 0))
    cl = [c for c in cluster(items) if len({i["outlet"] for i in c["items"]}) >= a.min_outlets]
    if a.json:
        print(json.dumps({"hours": a.hours, "items": items, "clusters": cl,
                          "dead_feeds": dead}, ensure_ascii=False, indent=1))
        return 0
    print("RSS مباشر · آخر %g ساعة · %d بند من %d مصدر · %d كلستر بـ%d وسيلة أو أكتر"
          % (a.hours, len(items), len(FEEDS) - len(dead), len(cl), a.min_outlets))
    for c in sorted(cl, key=lambda c: -len(c["items"]))[:12]:
        outlets = sorted({i["outlet"] for i in c["items"]})
        print("\n== كلستر · %d وسيلة: %s" % (len(outlets), " · ".join(outlets)))
        for i in sorted(c["items"], key=lambda x: x["at"])[:4]:
            print("   %6s  %-18s %s" % (("%.1fh" % i["age_h"]) if i["age_h"] is not None else "—", i["outlet"], i["title"][:90]))
            print("            %s" % i["url"][:120])
    solo = [i for i in items if not any(i in c["items"] for c in cl)]
    if solo:
        print("\n== مصدر واحد (%d) — مش مرشح إلا لو الجهة المُصدِرة هي نفسها صاحبة الخبر:" % len(solo))
        for i in solo[:12]:
            print("   %6s  %-18s %s" % (("%.1fh" % i["age_h"]) if i["age_h"] is not None else "—", i["outlet"], i["title"][:90]))
    if dead:
        print("\n== فيدات مش متاحة (%d):" % len(dead))
        for name, url, err in dead[:10]:
            print("   %-18s %s — %s" % (name, url[:60], str(err)[:60]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
