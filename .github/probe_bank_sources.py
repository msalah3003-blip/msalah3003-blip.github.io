#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_bank_sources.py — أي مصادر أسعار البنوك المصرية بترد فعلًا، وأيها بيرجّع رقم مقروء.

ليه: صفحة «سعر الدولار اليوم» عايزة جدول (المركزي + بنوك). قبل ما نبني أي scraper، لازم نعرف
مين بيرد من شبكة الـCI، ومين بيرجّع صفحة JS فاضية، ومين بيرفض. البروب ده **قراءة بس**:
GET واحد لكل مصدر، مفيش كتابة، مفيش تخزين، مفيش أي طلب بيعدّل حاجة.

المخرَج: JSON فيه لكل مصدر — http، الحجم، هل فيه صف دولار برقمين، وأول ٨٠ حرف من النص
اللي حواليه. القرار بيتاخد من الأرقام دي، مش من الإحساس.

    python3 .github/probe_bank_sources.py
    python3 .github/probe_bank_sources.py --json
"""
import json
import re
import sys
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

# 2026-12-30: الستة دول هم اللي اتجرّبوا من الساندبوكس وفشلوا كلهم. البروب بيعيد نفس المحاولة
# من شبكة الـCI، لأن شبكة جيت هَب مش شبكة الساندبوكس وممكن تفرق.
SOURCES = [
    ("cbe", "البنك المركزي المصري — المرجع اللي المولّد بيقرا منه فعلًا (شاهد)",
     "https://www.cbe.org.eg/ar/economic-research/statistics/cbe-exchange-rates"),
    ("nbe", "البنك الأهلي المصري",
     "https://www.nbe.com.eg/NBE/EBS/CurrencyExchange.aspx"),
    ("banquemisr", "بنك مصر",
     "https://www.banquemisr.com/en/currency-exchange-rates"),
    ("cib", "CIB",
     "https://www.cibeg.com/en/personal/currency-exchange-rates"),
    ("alexbank", "بنك الإسكندرية",
     "https://www.alexbank.com/ar/Currency-Exchange"),
    ("aaib", "البنك العربي الأفريقي الدولي",
     "https://www.aaib.com/en/currency-rates"),
]

USD_PATTERNS = [
    # صف جدول فيه كلمة الدولار وبعده رقمين (شراء وبيع)
    re.compile(r"(?:دولار|USD|US\s*Dollar)[^0-9]{0,40}(\d{2,3}\.\d{2,6})[^0-9]{0,20}(\d{2,3}\.\d{2,6})",
               re.I),
]


def probe(url, timeout=30):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
        "Accept-Language": "ar,en;q=0.8",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            code = r.getcode()
    except urllib.error.HTTPError as e:
        return {"http": e.code, "bytes": 0, "usd_row": None,
                "why": "HTTPError %s" % e.code}
    except Exception as e:
        return {"http": None, "bytes": 0, "usd_row": None,
                "why": "%s: %s" % (type(e).__name__, str(e)[:80])}
    text = raw.decode("utf-8", "ignore")
    flat = re.sub(r"<[^>]+>", " ", text)
    flat = re.sub(r"\s+", " ", flat)
    for pat in USD_PATTERNS:
        m = pat.search(flat)
        if m:
            return {"http": code, "bytes": len(raw), "usd_row": [m.group(1), m.group(2)],
                    "around": flat[max(0, m.start() - 20):m.start() + 80]}
    return {"http": code, "bytes": len(raw), "usd_row": None,
            "why": "مفيش صف دولار برقمين" + (" — الصفحة قصيرة (قشرة JS؟)" if len(raw) < 4000 else ""),
            "around": flat[:80]}


def main():
    as_json = "--json" in sys.argv
    out = []
    for key, name, url in SOURCES:
        res = probe(url)
        res.update({"key": key, "name": name, "url": url})
        out.append(res)
        if not as_json:
            print("%-12s http=%-6s bytes=%-7s usd=%s %s"
                  % (key, res.get("http"), res.get("bytes"),
                     res.get("usd_row") or "-", res.get("why") or ""))
    if as_json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
