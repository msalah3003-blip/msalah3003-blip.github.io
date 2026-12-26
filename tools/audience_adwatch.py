#!/usr/bin/env python3
"""كاناري إعلانات على GitHub Pages: بيدوّر على بصمات Adsterra/Monetag في الصفحات المخدومة.

السبب: القانون بيمنع الشبكتين على GitHub Pages، وفي ٢٦/١٢ ظهرت issues بتطلب ترجيعهم.
الشيل في الـbuild ملك مالك الريبو؛ الأداة دي **مش بديل** عنه — دي كاشف يومي لو الشيل اتكسر.

  python3 tools/audience_adwatch.py [YYYY-MM-DD]
  exit 1 لو لقى بصمة (يعني القانون اتكسر)
"""
import datetime
import json
import re
import subprocess
import sys

BASE = "https://msalah3003-blip.github.io"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")
PAT = re.compile(r"nap5k|bauval|atOptions|highperformanceformat|monetag|effectivegatecpm", re.I)

# عيّنة من الأقسام الكبيرة + الرئيسية + صفحة أخبار
PAGES = ["/", "/shop/", "/en/", "/adawatik/", "/mozakra/", "/thikaa/", "/simple-science/",
         "/ala-ras-kol-daqiqa/", "/al-aqeedah/", "/architecture-engineer/"]


def check(path):
    u = BASE + path
    p = subprocess.run(["curl", "-s", "-m", "20", "-A", UA, "-w", "\n%{http_code}", u],
                       capture_output=True, text=True)
    out = p.stdout or ""
    body, _, code = out.rpartition("\n")
    code = code.strip()
    hits = sorted(set(m.group(0).lower() for m in PAT.finditer(body)))
    return {"path": path, "http": code, "bytes": len(body), "hits": hits,
            "status": "unread" if code != "200" or len(body) < 500 else ("hit" if hits else "clean")}


def main():
    day = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()
    rows = [check(p) for p in PAGES]
    dirty = [r for r in rows if r["status"] == "hit"]
    unread = [r for r in rows if r["status"] == "unread"]
    data = {"schema": "audience/adwatch/1", "date": day,
            "source": "الصفحات المخدومة على github.io عبر curl",
            "note": "hit = بصمة إعلان ممنوع ظاهرة · unread = الصفحة ما اتقريتش (مش دليل نظافة)",
            "totals": {"pages": len(rows), "clean": sum(1 for r in rows if r["status"] == "clean"),
                       "hit": len(dirty), "unread": len(unread)},
            "dirty": dirty, "unread": [r["path"] for r in unread], "rows": rows}
    print(json.dumps(data, ensure_ascii=False, indent=1))
    if dirty:
        sys.exit(1)


if __name__ == "__main__":
    main()
