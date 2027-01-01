#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_redated.py — بوابة «المقال المعاد تأريخه» (main، ١ يناير ٠٣:٠٥).

ليه: ١ يناير ٢٠٢٧ لقيت `garaanews.com/article/407669` معلن ٣١/١٢/٢٠٢٦، وصورته في
`/assets/2026-06-10/` ونصه «مساء الثلاثاء» — يعني مقال ١٠ يونيو اتعاد نشره بتاريخ جديد.
ونفس الحكاية في `skynewsarabia.com/world/1882119` («إيران تحت القصف لليلة الـ١١» = ٢٢ يوليو).
`gate_source_dates` مش هيمسك ده: الميتاداتا بتعلن تاريخ جديد، والبوابة بتثق فيها.

القاعدة: **أقدم إشارة تاريخ في الصفحة هي التاريخ، مش التاريخ المعلن.**
الإشارات بترتيب القوة:
  1. تاريخ في مسار الأصول (`/assets/2026-06-10/`, `/uploads/2026/06/10/`, `/2026-06-10/`) — قوي.
  2. تاريخ مكتوب في نص المقال (١٠ يونيو ٢٠٢٦ · June 10, 2026 · 2026-06-10) — قوي.
  3. `article:published_time` · `datePublished` · `dateModified` · `<time datetime>` — ضعيف (ده اللي بيتزوّر).
  4. اسم اليوم في النص (الثلاثاء/الجمعة…) مقابل يوم التاريخ المعلن — تناقض = رفض.

الحكم:
  - إشارة قوية أقدم من النافذة (٧٢ ساعة افتراضي) → رفض، والسطر بيقول الإشارة اللي مسكته.
  - إشارة قوية متأخرة عن المعلن بأكتر من يومين → رفض (الصفحة بتناقض نفسها).
  - اسم يوم مخالف ليوم التاريخ المعلن → رفض (التناقض لوحده دليل).
  - إشارة ضعيفة لوحدها مبتوقفش حد: الميتاداتا هي الكذبة، مش الدليل.

    python3 tools/gate_redated.py                     # كل السجلات (بحد أقصى ١٢)
    python3 tools/gate_redated.py --days 3 --max-records 20
    REDATED_SLUGS=a,b python3 tools/gate_redated.py    # سجلات الدفعة بس (gates_push بيحطها)
"""
import argparse, datetime as dt, glob, json, os, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor

# main، ١/١ ٠٣:١٤: الهيدرز الكاملة مش الـUA لوحده. قياس قبل: ١٩ من ٢٥ مقروءة (٧٦٪)
# وكل الستة المرفوضين (alarabiya · alaraby.com · alaraby.co.uk ×٢ · investing · alquds)
# اتقروا بالمجموعة الكاملة — ٢٥ من ٢٥. مفيش AMP ولا أرشيف ولا متصفح.
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
      "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
      "Accept-Language": "ar,ar-EG;q=0.9,en-US;q=0.8,en;q=0.7",
      "Referer": "https://www.google.com/",
      "Upgrade-Insecure-Requests": "1",
      "Sec-Fetch-Dest": "document", "Sec-Fetch-Mode": "navigate",
      "Sec-Fetch-Site": "cross-site", "Sec-Fetch-User": "?1"}
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EDIT = os.path.join(HERE, "editorial")
LOG = os.path.join(HERE, "data", "gate-redated.jsonl")

AR_MONTHS = {"يناير": 1, "فبراير": 2, "مارس": 3, "أبريل": 4, "ابريل": 4, "مايو": 5, "يونيو": 6,
             "يونيه": 6, "يوليو": 7, "يوليه": 7, "أغسطس": 8, "اغسطس": 8, "سبتمبر": 9,
             "أكتوبر": 10, "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12}
EN_MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"])}
WEEKDAYS = {0: ["الاثنين", "الإثنين", "monday"], 1: ["الثلاثاء", "tuesday"],
            2: ["الأربعاء", "الاربعاء", "wednesday"], 3: ["الخميس", "thursday"],
            4: ["الجمعة", "friday"], 5: ["السبت", "saturday"], 6: ["الأحد", "الاحد", "sunday"]}
# أصول مش مقالية: اللوجو والأيقونات بتفضل بمسار قديم سنين، ومش دليل على تاريخ الخبر.
ASSET_IGNORE = re.compile(r"logo|icon|favicon|sprite|placeholder|default|avatar|badge|watermark", re.I)


def fetch(url, timeout):
    try:
        rq = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(rq, timeout=timeout) as r:
            raw = r.read(900000)
        return raw.decode("utf-8", "ignore")
    except Exception as e:  # noqa: BLE001
        return ""


def parse_iso(s):
    if not s:
        return None
    s = s.strip().replace("Z", "+00:00")
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            d = dt.datetime.strptime(s[:len(dt.datetime.now().strftime(fmt))], fmt)
            return d.date() if "%H" not in fmt else d.date()
        except Exception:  # noqa: BLE001
            continue
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        try:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    return None


def ar_digits(s):
    return s.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))


ASSET_PREFIX = re.compile(
    r"/(?:assets?|uploads?|media|images?|img|photos?|files|storage|wp-content|cdn|thumb|thumbs)/"
    r"(20\d{2})[-_/\.](0?[1-9]|1[0-2])[-_/\.](0?[1-9]|[12]\d|3[01])(?:/|\\|\"|\?|_|-|$)", re.I)


def asset_dates(html):
    """تواريخ مسارات الأصول المقالية (مش اللوجو ولا الأيقونات).

    بعد قياس ١/١ ٠٣:٠٨ على youm7 (مقال جديد) — مسار `2020/2/26` طلع من أصل ثابت
    والمسار مش تحت مجلد أصول، فالقاعدة بقت: لازم المسار يكون تحت
    assets/uploads/media/images/... وساعتها التاريخ بيتحسب.
    """
    out = []
    for m in ASSET_PREFIX.finditer(html):
        ctx = html[max(0, m.start() - 120):m.start()]
        if ASSET_IGNORE.search(ctx):
            continue
        try:
            out.append((dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))),
                        "asset-path %s" % m.group(0).strip('/\\"?')))
        except ValueError:
            continue
    return out


def og_image(html):
    """(url, date, signal) لصورة المقال التمثيلية.

    تعديل main ١/١ ٠٣:١٠ بعد قياس وكيل الترند على ٥٩ مصدر: **مسار الصورة لوحده مش دليل** —
    ١٢ من ١٤ حالة كان تاريخها قديم لأنها صورة ستوك على خبر جديد. فالبوابة بقت تسأل كمان:
    الصورة دي مستخدمة في أكتر من مقال عند نفس المصدر؟
    """
    for pat in (r'property=["\']og:image["\'][^>]*content=["\']([^"\']+)',
                r'content=["\']([^"\']+)["\'][^>]*property=["\']og:image',
                r'name=["\']twitter:image["\'][^>]*content=["\']([^"\']+)'):
        m = re.search(pat, html, re.I)
        if not m:
            continue
        url = m.group(1).strip()
        dm = ASSET_PREFIX.search(url)
        if dm:
            try:
                return (url, dt.date(int(dm.group(1)), int(dm.group(2)), int(dm.group(3))),
                        "og:image path %s" % dm.group(0).strip('/\\"?'))
            except ValueError:
                return (url, None, "")
        return (url, None, "")
    return ("", None, "")


IMG_INDEX = os.path.join(HERE, "data", "redated-images.json")


def _load_index():
    try:
        return json.load(open(IMG_INDEX, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _save_index(idx):
    try:
        json.dump(idx, open(IMG_INDEX, "w", encoding="utf-8"), ensure_ascii=False)
    except OSError:
        pass


def _host(u):
    m = re.match(r"https?://([^/]+)", u or "")
    return (m.group(1).lower() if m else "")


def _registrable(host):
    h = host.split(":")[0]
    parts = h.split(".")
    if len(parts) >= 3 and parts[-2] in ("co", "com", "net", "org", "gov", "ac", "edu"):
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if len(parts) >= 2 else h


def same_site(img_url, article_url):
    """الصورة على دومين المصدر نفسه؟ (main، ١/١ ٠٣:١٣)

    الفرق الحقيقي مش حجم الفرق الزمني، هو مين مستضيف الصورة: مجلد أصول بتاريخ على
    دومين المصدر معناه إن الصورة اترفعت يوم الخبر. صورة على CDN أو دومين تالت
    (رويترز · static.independent) = ستوك اترفع قبل كده بأي مدة، فتاريخها مش دليل.
    """
    a, b = _registrable(_host(img_url)), _registrable(_host(article_url))
    return bool(a) and a == b


def image_is_stock(img_url, article_url, html, timeout):
    """True لو نفس الصورة مستخدمة في أكتر من مقال عند نفس المصدر.

    دليلين: (١) فهرس محلي للصور اللي شفناها قبل كده مع مقال تاني على نفس الدومين،
    (٢) اسم الملف بيظهر على صفحة المصدر الرئيسية مرتبط بأكتر من مقال.
    """
    if not img_url:
        return False
    idx = _load_index()
    dom = re.sub(r"^https?://([^/]+).*$", r"\1", img_url)
    seen = idx.get(img_url) or []
    if any(u != article_url for u in seen):
        return True
    base = img_url.split("?")[0].rstrip("/").split("/")[-1]
    if not base or len(base) < 6:
        return False
    home = "https://%s/" % dom
    hh = fetch(home, timeout)
    if hh:
        hits = re.findall(r'href=["\']([^"\']+)["\'][^>]*>[^<]{0,80}<[^>]*>?[^<]{0,200}' + re.escape(base), hh)
        links = set(re.findall(r'href=["\']([^"\']*20\d{2}[^"\']*)["\']', hh)) if base in hh else set()
        if base in hh and len(links) >= 2:
            return True
        if len(hits) >= 2:
            return True
    return False


def note_image(img_url, article_url):
    idx = _load_index()
    lst = idx.get(img_url) or []
    if article_url not in lst:
        lst.append(article_url)
    idx[img_url] = lst[-8:]
    _save_index(idx)


CUTOFF_WORDS = ("as of", "until", "through", "no later than", "thru",
                "لحد", "حتى", "اعتبارًا من", "اعتبارا من", "منذ", "بحلول")
SKIPPED_CUTOFF = []


def _is_cutoff_date(plain, start):
    """تاريخ بيحدد حد زمني («حتى ١٧ ديسمبر» / «as of December 17») مش تاريخ نشر.

    قياس ١/١ ١٠:١٢: بيان سبيس إكس بتاريخ ٢١ ديسمبر بيقول إن التوزيع شمل كل حساب
    «claimed as of December 17, 2026» — والبوابة قرأتها إعادة تأريخ ووقفت ١١ صفحة.
    """
    before = plain[max(0, start - 45):start].lower()
    return any(w in before for w in CUTOFF_WORDS)


def early_text(html):
    """أول فقرتين + أي عنصر شكله سطر بيانات — المكان الوحيد اللي التاريخ فيه إشارة.

    تعديل main ١/١ ٠٣:١٠: تاريخ في الفقرة التالتة أو أعمق = خلفية، مش تاريخ نشر.
    ده اللي كان بيرفض مقالات سليمة («الثلاثاء قال…» جوه المتن).
    """
    parts = []
    # بس أول ٢٠ ألف حرف: قياس ١/١ ٠٣:٣١ على elmaser — «14 أغسطس 2026» طلع من ويدجت
    # «تقارير وتحقيقات» في آخر الصفحة (حرف ٧١٩٣٩)، والفلاج وقف سجل سليم.
    head = html[:20000]
    for m in re.finditer(r'<(?:p|div|span|time)[^>]*(?:class|id)=["\'][^"\']*(?:date|dateline|publish|time|meta)[^"\']*["\'][^>]*>(.{0,400}?)</', head, re.I | re.S):
        parts.append(m.group(1))
    paras = re.findall(r"<p[^>]*>(.*?)</p>", html, re.S | re.I)[:2]
    parts.extend(paras)
    plain = ar_digits(re.sub(r"<[^>]+>", " ", " ".join(parts)))
    out = []
    for mon, num in AR_MONTHS.items():
        for m in re.finditer(r"(\d{1,2})\s*" + mon + r"\s*(20\d{2})", plain):
            try:
                _d = dt.date(int(m.group(2)), num, int(m.group(1)))
                if _is_cutoff_date(plain, m.start()):
                    SKIPPED_CUTOFF.append((_d.isoformat(), m.group(0).strip()))
                    continue
                out.append((_d, "text-date «%s»" % m.group(0).strip()))
            except ValueError:
                continue
    for mon, num in EN_MONTHS.items():
        for m in re.finditer(mon + r"\s+(\d{1,2}),?\s+(20\d{2})", plain, re.I):
            try:
                _d = dt.date(int(m.group(2)), num, int(m.group(1)))
                if _is_cutoff_date(plain, m.start()):
                    SKIPPED_CUTOFF.append((_d.isoformat(), m.group(0).strip()))
                    continue
                out.append((_d, "text-date «%s»" % m.group(0).strip()))
            except ValueError:
                continue
    return out


def declared_date(html):
    pats = [(r'"datePublished"\s*:\s*"([^"]+)"', "json-ld datePublished"),
            (r'property=["\']article:published_time["\'][^>]*content=["\']([^"\']+)', "meta published"),
            (r'content=["\']([^"\']+)["\'][^>]*property=["\']article:published_time', "meta published"),
            (r'<time[^>]+datetime=["\']([^"\']+)', "time-tag")]
    for pat, how in pats:
        m = re.search(pat, html, re.I)
        if m:
            d = parse_iso(m.group(1))
            if d:
                return d, how
    return None, ""


def weekday_conflict(html, declared):
    """تاريخ مكتوب بصيغة «يوم + رقم + شهر» لازم يومه يطابق الرقم.

    القاعدة الضيقة دي مقصودة: أول تنفيذ كان بيدوّر على أي ذكر ليوم في الصفحة،
    فرفض مقالات سليمة لأن المتن بيقول «الثلاثاء قال…» عن حدث أقدم (uk-fca ·
    us-warship في القياس الأول ١/١ ٠٣:٠٨). الفخ الحقيقي هو **عبارة تاريخ** فيها
    يوم غلط، مش كلمة يوم في أي مكان.
    """
    plain = ar_digits(re.sub(r"<[^>]+>", " ", html))
    issues = []
    for mon, num in AR_MONTHS.items():
        for wd, names in WEEKDAYS.items():
            for nm in names:
                for m in re.finditer(re.escape(nm) + r"\s*(\d{1,2})\s*" + mon + r"\s*(20\d{2})", plain):
                    try:
                        d = dt.date(int(m.group(2)), num, int(m.group(1)))
                    except ValueError:
                        continue
                    if d.weekday() != wd:
                        issues.append("«%s» — %s يوم %d مش %d" % (m.group(0).strip(), d.isoformat(), d.weekday(), wd))
                    # بس لو التاريخ أقدم من المعلن. الأحدث معناه إن الصفحة اتحدّثت،
                    # مش إن الخبر معاد تأريخه (قياس ١/١ ٠٣:١١ على ٢٥ سجل: «الجمعة 01
                    # يناير 2027» على سجل ٢٧/١٢ = تحديث، والفلاج كان غلط).
                    if declared and (declared - d).days > 1:
                        issues.append("«%s» أقدم من المعلن %s" % (m.group(0).strip(), declared.isoformat()))
    for mon, num in EN_MONTHS.items():
        for wd, names in WEEKDAYS.items():
            for nm in names:
                for m in re.finditer(re.escape(nm) + r",?\s*" + mon + r"\s*(\d{1,2}),?\s*(20\d{2})", plain, re.I):
                    try:
                        d = dt.date(int(m.group(2)), num, int(m.group(1)))
                    except ValueError:
                        continue
                    if d.weekday() != wd:
                        issues.append("«%s» — %s يوم %d مش %d" % (m.group(0).strip(), d.isoformat(), d.weekday(), wd))
    return issues[0] if issues else ""


def judge(url, days, timeout):
    html = fetch(url, timeout)
    if not html:
        return {"verdict": "unavailable", "why": "الصفحة مش متاحة للقراءة", "signals": []}
    decl, how = declared_date(html)
    img_url, img_date, img_sig = og_image(html)
    early = early_text(html)
    shown, reasons, notes = [], [], []
    if decl:
        shown.append({"date": decl.isoformat(), "signal": how, "kind": "weak"})
    if img_date and decl:
        gap = (decl - img_date).days
        stock = image_is_stock(img_url, url, html, timeout)
        shown.append({"date": img_date.isoformat(), "signal": img_sig + (" (ستوك)" if stock else ""), "kind": "strong"})
        if stock:
            notes.append("صورة ستوك (متكررة على أكتر من مقال) — تاريخها اتجاهل")
        elif gap >= 14 and same_site(img_url, url):
            reasons.append("صورة المقال في %s، والمعلن %s — فرق %d يوم (الصورة على دومين المصدر)"
                           % (img_date.isoformat(), decl.isoformat(), gap))
        elif gap >= 14:
            notes.append("فرق الصورة %d يوم لكنها مش على دومين المصدر (%s) — تقرير مش حاجز"
                         % (gap, _host(img_url)))
        elif gap >= 3:
            notes.append("فرق الصورة %d يوم — تقرير مش حاجز" % gap)
    if img_url:
        note_image(img_url, url)
    if decl:
        # سقف ٤٠٠ يوم: تاريخ ٢٠١٩ في ليد خبر ٢٠٢٦ خلفية تاريخية مش إعادة تأريخ.
        # قياس ١/١ ٠٣:١٥: turkey-s400 (الرابط alaraby.co.uk) اتوقف على «٢٥ نوفمبر ٢٠١٩»
        # وهو خبر ٢٤/١٢/٢٠٢٦ سليم. إعادة التأريخ اللي بنصطادها أسابيع/شهور، مش سنين.
        old_early = [(d, s) for d, s in early if 3 <= (decl - d).days <= 400]
        if old_early:
            d, sig = min(old_early, key=lambda x: x[0])
            shown.append({"date": d.isoformat(), "signal": sig, "kind": "strong"})
            reasons.append("تاريخ في سطر البيانات/أول فقرتين %s أقدم من المعلن %s بـ%d يوم"
                           % (d.isoformat(), decl.isoformat(), (decl - d).days))
    if SKIPPED_CUTOFF:
        notes.append("تاريخ حد زمني اتجاهل (مش تاريخ نشر): %s"
                     % ", ".join("%s «%s»" % (d, x) for d, x in SKIPPED_CUTOFF[:3]))
    wc = weekday_conflict(html, decl)
    if wc:
        reasons.append("تناقض يوم: " + wc)
    if reasons:
        return {"verdict": "redated", "why": " · ".join(reasons), "signals": shown,
                "declared": decl.isoformat() if decl else ""}
    return {"verdict": "ok", "why": " · ".join(notes), "signals": shown,
            "declared": decl.isoformat() if decl else ""}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=3)
    ap.add_argument("--max-records", type=int, default=12)
    ap.add_argument("--timeout", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    want = [s for s in (os.environ.get("REDATED_SLUGS") or "").split(",") if s.strip()]
    recs = []
    for f in sorted(glob.glob(os.path.join(EDIT, "*.json"))):
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(d, dict):
            continue
        slug = d.get("slug") or os.path.basename(f)[:-5]
        if want and slug not in want:
            continue
        ar = ((d.get("langs") or {}).get("ar") or {})
        srcs = [s.get("url") for s in (ar.get("sources") or []) if s.get("url")]
        if not srcs:
            continue
        recs.append((slug, srcs[0]))
    if not recs:
        print("gate_redated: مفيش سجلات بمسارات مصادر في النطاق المطلوب")
        return 0
    recs = recs[-args.max_records:]

    jobs = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = {pool.submit(judge, url, args.days, args.timeout): (slug, url) for slug, url in recs}
        for fut in futs:
            slug, url = futs[fut]
            try:
                res = fut.result()
            except Exception as e:  # noqa: BLE001
                res = {"verdict": "unavailable", "why": str(e)[:80], "signals": []}
            jobs.append((slug, url, res))

    bad = [j for j in jobs if j[2]["verdict"] == "redated"]
    unavail = [j for j in jobs if j[2]["verdict"] == "unavailable"]
    for slug, url, res in jobs:
        if res["verdict"] == "redated":
            print("  ✗ REDATED %s — %s" % (slug, res["why"]))
        elif res["verdict"] == "ok" and res.get("why"):
            print("  · %s — %s" % (slug, res["why"]))
        elif res["verdict"] == "unavailable":
            print("  · مش متاح %s — %s" % (slug, res["why"]))
    print("gate_redated: %d سجل · %d معاد تأريخه · %d مش متاح · النافذة %d يوم"
          % (len(jobs), len(bad), len(unavail), args.days))
    try:
        with open(LOG, "a", encoding="utf-8") as fh:
            now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            for slug, url, res in jobs:
                fh.write(json.dumps({"at": now, "slug": slug, "url": url,
                                     "verdict": res["verdict"], "why": res["why"],
                                     "declared": res.get("declared", ""),
                                     "signals": res.get("signals", [])}, ensure_ascii=False) + "\n")
    except OSError:
        pass
    if args.json:
        print(json.dumps([{"slug": s, "url": u, **r} for s, u, r in jobs], ensure_ascii=False))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
