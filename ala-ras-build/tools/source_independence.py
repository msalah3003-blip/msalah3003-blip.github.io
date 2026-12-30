#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""source_independence.py — عدد المصادر المستقلة، مش عدد النسخ.

ليه (main، ٣١/١٢ ٠٠:١١): `outlet_count` في الفيد بيعدّ **نسخ منقولة** كأنها منافذ مستقلة،
فخبر بمصدر واحد بيعدّي على إنه «مصدرين». أي قاعدة مبنية على الرقم ده بتبقى وهمية.

القاعدة هنا:
- الناشر الأصلي = النطاق القابل للتسجيل (example.com)، مش اسم المنفذ ولا عدد الروابط.
- نفس النطاق = نسخة واحدة مهما اتكرر.
- نفس العنوان (تشابه ≥ 0.85 بعد التطبيع) على نطاقين = نسخة منقولة، مش مصدر تاني.
- مواقع الفيديو والمجمّعات (youlyou، يوتيوب، جوجل نيوز، MSN، تيليجرام…) مش تغطية أصلًا.

الاستخدام:
    from source_independence import classify
    r = classify([{"url": "...", "outlet": "..."}, ...], title="عنوان الخبر")
    r["independent_sources"]  # عدد المصادر المستقلة
    r["copies"]               # عدد النسخ المنقولة
    r["domains"]              # نطاقات المصادر المستقلة
"""
import re
import urllib.parse

# مواقع مش تغطية: فيديو بلا نص، مجمّعات، شبكات اجتماعية، محرّكات أخبار
VIDEO_OR_AGG = {
    "youlyou.com", "youtube.com", "youtu.be", "facebook.com", "instagram.com",
    "tiktok.com", "x.com", "twitter.com", "t.me", "telegram.me",
    "news.google.com", "google.com", "msn.com", "marsad.app", "news.yahoo.com",
    "youtube-nocookie.com", "dailymotion.com", "vimeo.com",
}

_COPY_SIM = 0.85


def registrable(url):
    """example.com من أي رابط. بيرجع '' لو مش رابط.

    بيقبل dict كمان (صفوف الفيد بتحط المنفذ قاموس فيه name/url/domain).
    """
    if isinstance(url, dict):
        url = url.get("url") or url.get("domain") or url.get("name") or ""
    if not isinstance(url, str):
        return ""
    url = url.strip()
    if not url:
        return ""
    if "://" not in url:
        url = "https://" + url
    host = urllib.parse.urlparse(url).netloc.lower()
    host = host.split("@")[-1].split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    parts = [p for p in host.split(".") if p]
    if len(parts) < 2:
        return host
    # نطاقات مركّبة معروفة (co.uk، com.eg، com.sa…)
    two = ".".join(parts[-2:])
    if parts[-2] in ("co", "com", "net", "org", "gov", "edu", "ac") and len(parts) >= 3:
        return ".".join(parts[-3:])
    return two


def norm_title(text):
    text = (text or "").lower()
    text = re.sub(r"[\u064B-\u0652]", "", text)          # تشكيل
    text = re.sub(r"[^\w\u0600-\u06FF]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def similar(a, b, threshold=_COPY_SIM):
    """تشابه عنوانين: Jaccard على الكلمات."""
    A, B = set(norm_title(a).split()), set(norm_title(b).split())
    if not A or not B:
        return False
    return len(A & B) / float(len(A | B)) >= threshold


def classify(sources, title=""):
    """sources: قايمة من dicts فيها url و/أو outlet (أو قايمة روابط نصية).

    بيرجع dict: independent_sources · copies · domains · ignored · detail
    """
    rows = []
    for s in sources or []:
        if isinstance(s, str):
            rows.append({"url": s, "outlet": ""})
        elif isinstance(s, dict):
            rows.append({"url": s.get("url") or "", "outlet": s.get("outlet") or ""})
    detail, domains, ignored = [], [], []
    copies = 0
    seen_titles = []
    for r in rows:
        url = r["url"]
        # اسم المنفذ ممكن يكون دومين أو اسم؛ بنجرّب نطلّع منه دومين
        dom = registrable(url) or registrable(r["outlet"]) or ""
        label = r["outlet"] or dom or url
        if not dom:
            ignored.append({"outlet": label, "why": "مفيش نطاق — مش قابل للتصنيف"})
            detail.append({"outlet": label, "domain": "", "role": "ignored"})
            continue
        if dom in VIDEO_OR_AGG:
            ignored.append({"outlet": label, "domain": dom, "why": "فيديو/مجمّع — مش تغطية"})
            detail.append({"outlet": label, "domain": dom, "role": "ignored"})
            continue
        if dom in domains:
            copies += 1
            detail.append({"outlet": label, "domain": dom, "role": "copy"})
            continue
        # عنوان المصدر نفسه فقط: عنوان الموضوع مشترك بين كل الصفوف، فلو استخدمناه
        # هيخلي كل مصدر «نسخة» من التاني.
        src_title = r.get("title") or ""
        dup_of = None
        for d, t in seen_titles:
            if src_title and t and similar(src_title, t):
                dup_of = d
                break
        if dup_of:
            copies += 1
            detail.append({"outlet": label, "domain": dom, "role": "copy", "same_title_as": dup_of})
            continue
        domains.append(dom)
        seen_titles.append((dom, src_title))
        detail.append({"outlet": label, "domain": dom, "role": "independent"})
    return {
        "independent_sources": len(domains),
        "copies": copies,
        "domains": domains,
        "ignored": ignored,
        "detail": detail,
    }


if __name__ == "__main__":  # فحص سريع
    demo = [
        {"outlet": "youlyou", "url": "https://www.youlyou.com/"},
        {"outlet": "اليوم السابع", "url": "https://www.youm7.com/story/2026/12/30/x/7673569"},
        {"outlet": "مقالات نيوز", "url": "https://ar.mqalat.nl/a"},
        {"outlet": "صوت الدولار", "url": "https://sawt.news/news/37865"},
        {"outlet": "نسخة", "url": "https://www.youm7.com/story/2026/12/30/y/7673570"},
    ]
    print(classify(demo, title="عودة لجنة فحص قلب الأطفال بالمنيا"))


# ------------------------------------------------------------------ نسخ بالمتن
def _shingles(text, n=8):
    words = norm_title(text).split()
    if len(words) < n:
        return set(words)
    return {" ".join(words[i:i + n]) for i in range(len(words) - n + 1)}


def body_similar(a, b, threshold=0.55):
    """تشابه متنين بالـshingles — بيكشف النسخة المنقولة اللي عنوانها اتغيّر."""
    A, B = _shingles(a), _shingles(b)
    if not A or not B:
        return 0.0
    return len(A & B) / float(len(A | B))


def classify_live(sources, title="", fetch=None, max_sources=5):
    """زي classify، بس بيقرا نص كل مصدر ويحسب النسخ المنقولة بالمتن كمان.

    fetch: دالة (url) -> نص. الافتراضي quotecheck.fetch_text.
    المصدر اللي فشل جلبه بيتحسب «مش مقروء» ومايتعدّش مصدر مستقل.
    """
    if fetch is None:
        import quotecheck
        def fetch(u):
            return quotecheck.fetch_text(u, lang="ar") or ""
    base = classify(sources, title=title)
    rows = [d for d in base["detail"] if d["role"] == "independent"]
    texts = {}
    for d in rows[:max_sources]:
        url = next((s.get("url") for s in sources
                    if isinstance(s, dict) and registrable(s.get("url") or "") == d["domain"]), "")
        if not url:
            continue
        try:
            texts[d["domain"]] = fetch(url)
        except Exception:
            texts[d["domain"]] = ""
    kept, copies = [], base["copies"]
    for d in rows:
        t = texts.get(d["domain"], "")
        dup = None
        for k in kept:
            if t and texts.get(k) and body_similar(t, texts[k]) >= 0.55:
                dup = k
                break
        if dup:
            copies += 1
            d["role"] = "copy"
            d["same_body_as"] = dup
        else:
            kept.append(d["domain"])
    unreadable = [d["domain"] for d in rows if not texts.get(d["domain"])]
    # ٣١/١٢ ٠١:٣٦ (main): الفيد بقى بيبعت **نطاقات متحققة** (outlet_count = news_outlets_n).
    # فالمصدر اللي معندوش لينك في صف الفيد بيتحسب مستقل بالاعتماد على تحقق الفيد،
    # وبيتسجل في `unverified_read` للمتابعة. النسخ بتتكشف لما نقرا المتنين فعلاً.
    readable_kept = kept
    return {
        "independent_sources": len(readable_kept),
        "unverified_read": unreadable,
        "copies": copies,
        "domains": list(readable_kept),
        "unreadable": unreadable,
        "ignored": base["ignored"],
        "detail": base["detail"],
    }
