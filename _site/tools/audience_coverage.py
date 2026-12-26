#!/usr/bin/env python3
"""تغطية العدّاد: أي موقع من مواقع الدومين بيعَدّ فعلًا وأي واحد لأ.

السبب: ٢٦/١٢، ٩ مواقع بس من ٣٢ كانوا بيحمّلوا /i18n.js. الـ٢٣ الباقيين
(منهم الرئيسية و/ala-ras-kol-daqiqa/ و/molakhas/) مش بيبعتوا أي فتحة،
وأرقامهم القديمة في abacus بتتقري غلط كأنها تراف حالي.

الفحص على الصفحة **المخدومة** مش على الريبو: `curl` للصفحة وندوّر على
'الملف في الـHTML. صفحة ٤٠٤ أو صفحة حجب بتتكتب `unread` مش `no_counter`.

  python3 tools/audience_coverage.py [YYYY-MM-DD] [> coverage-YYYY-MM-DD.json]
"""
import json
import subprocess
import sys
import datetime

BASE = "https://msalah3003-blip.github.io"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")
MARK = "i18n.js"

# نفس قايمة المسارات المستخدمة في أدوات الجمهور (home = الجذر)
SLUGS = ["home", "ala-ras-kol-daqiqa", "shop", "akhbar", "awraq", "namazij", "en",
         "molakhas", "adawatik", "mozakra", "thikaa", "laab", "simple-explainers",
         "oneworld-explained", "discover-the-world", "simple-science", "deep-depths",
         "why-we-forget", "cairo-on-line", "water-atlas", "efham-elkora",
         "mukhtabar-alsuluk", "load-logic", "al-riyadh-tamshi", "qisas-al-anbiya",
         "al-aqeedah", "al-fiqh", "architecture-engineer", "gelecegin-dunyasi",
         "le-monde-du-futur", "die-welt-der-zukunft", "el-mundo-del-futuro"]


def url_of(slug):
    return BASE + "/" if slug == "home" else "%s/%s/" % (BASE, slug)


def check(slug):
    u = url_of(slug)
    p = subprocess.run(["curl", "-s", "-m", "20", "-A", UA, "-w", "\n%{http_code}", u],
                       capture_output=True, text=True)
    out = p.stdout or ""
    body, _, code = out.rpartition("\n")
    try:
        code = int(code.strip())
    except ValueError:
        code = 0
    row = {"slug": slug, "url": u, "http": code, "bytes": len(body)}
    if code != 200 or len(body) < 500:
        row["status"] = "unread"
    elif MARK in body:
        row["status"] = "counted"
    else:
        row["status"] = "no_counter"
    return row


def main():
    day = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()
    rows = [check(s) for s in SLUGS]
    counted = [r["slug"] for r in rows if r["status"] == "counted"]
    missing = [r["slug"] for r in rows if r["status"] == "no_counter"]
    unread = [r["slug"] for r in rows if r["status"] == "unread"]
    data = {"schema": "audience/coverage/1", "date": day,
            "source": "الصفحة المخدومة على github.io عبر curl، والعلامة '%s'" % MARK,
            "note": "counted = بيعَدّ · no_counter = مفيش عدّاد خالص · unread = الصفحة ما اتقريتش",
            "totals": {"pages": len(rows), "counted": len(counted),
                       "no_counter": len(missing), "unread": len(unread)},
            "counted": counted, "no_counter": missing, "unread": unread,
            "rows": rows}
    print(json.dumps(data, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
