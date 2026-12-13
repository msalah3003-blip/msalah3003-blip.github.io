#!/usr/bin/env python3
"""The products the app carries, each one a link that opens inside it.

Mohamed's instruction: products go on the app, not on Telegram, and anything with a link has to open
from inside the app - a product that needs copy and paste is not a product in an app.

So every link in the output was opened at build time and only kept if it answered 200; the byte size
written next to it is the size that answer carried. A link that does not answer is left out and named
in `missing` with its reason, because a dead link inside the app is worse than a missing one.

Usage: build_products.py [--out empire-app/data/products-live.json]
"""

import argparse
import json
import pathlib
import urllib.request
from datetime import datetime, timedelta, timezone

ROOT = "https://msalah3003-blip.github.io/empire-app/construction/artefacts/"
CAIRO = timezone(timedelta(hours=2))

VILLA = [
    ("A-100 معماري — r8", "A-100-arch_revF_6007319f_2026-12-13_r8.pdf"),
    ("A-108 القطاع — r8", "A-108-section_revF_6007319f_2026-12-13_r8.pdf"),
    ("ورقة الكميات — r8", "BOQ_revF_6007319f_2026-12-13_r8.pdf"),
    ("تقرير الفيلا — r8", "villa_report_revF_6007319f_2026-12-13_r8.pdf"),
    ("العرض التقديمي — pdf", "VILLA-DECK_r7_6007319f_2026-12-13.pdf"),
    ("العرض التقديمي — pptx", "VILLA-DECK_r7_6007319f_2026-12-13.pptx"),
]

FILES = [
    ("الموسوعة — ٣٥ مجلد", "https://files.instinct.com/csqhusnp31wc"),
    ("سجل الأطلس — ٢٠٥ منصة", "https://files.instinct.com/gijer1e96s9b"),
    ("ملف المشروع", "https://files.instinct.com/6o5zehw7hwmw"),
]


def head(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "oneworld-products/1"})
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, len(r.read())
    except Exception as e:
        return 0, str(e)[:60]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="empire-app/data/products-live.json")
    a = ap.parse_args()
    now = datetime.now(CAIRO)

    links, missing = [], []
    for title, f in VILLA:
        url = ROOT + f
        st, n = head(url)
        if st == 200:
            links.append({"t": title, "u": url, "bytes": n})
        else:
            missing.append({"t": title, "u": url, "why": "HTTP %s" % st})

    files = []
    for title, url in FILES:
        st, n = head(url)
        if st == 200:
            files.append({"t": title, "u": url})
        else:
            missing.append({"t": title, "u": url, "why": "HTTP %s" % st})

    villa = {
        "id": "villa-r8",
        "title": "حزمة الفيلا r8",
        "sub": "شاليه الساحل الشمالي · LOD 400 · بصمة الموديل 6007319f",
        "state_ar": "عدّت الأوديت المستقل، والحزمة متسقة على بصمة 6007319f. r7 اتأرشف ومابيتعرضش.",
        "links": links,
    }
    items = [villa]
    if files:
        items.append({"id": "files", "title": "ملفات المشروع", "sub": "بتفتح من جوه التطبيق", "links": files})

    out = {
        "schema": "empire.products-live/1",
        "generated_at": now.isoformat(timespec="seconds"),
        "note_ar": "كل لينك هنا اتفتح وقت البناء ورجع ٢٠٠، والحجم المكتوب جنبه هو اللي رجع فعلًا. اللي ماردّش اتشال واتسمى في missing.",
        "items": items,
    }
    if missing:
        out["missing"] = missing

    p = pathlib.Path(a.out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("wrote %s · %d items · %d links · %d missing" % (p, len(items), sum(len(i["links"]) for i in items), len(missing)))
    for i in items:
        print(" ", i["title"], "→", len(i["links"]), "links")
    for m in missing:
        print("  MISSING", m["t"], m["why"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
