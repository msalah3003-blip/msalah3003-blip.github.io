#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""announce.py — سطر إعلان قبل كل عمل وسطر تأكيد بعده، في سجل §٢٦ اللي الخط التاني بيقراه.

    python3 tools/announce.py announce --line "نشر خبر كذا" --files "editorial/ · الموقع"
    python3 tools/announce.py confirm  --line "نشر خبر كذا" --files "editorial/" --commit abc123 --verify "200"

القاعدة (2026-12-25، §٢٦): مفيش عمل من غير سطرين. السطر الأول قبل أول تعديل أو دفعة، والتاني بعد ما
ينزل. الصفوف مرقّمة وبتتضاف في آخر الجدول، وبتتقرا كسطر واحد يتلزق في لوحة التنسيق.
"""
import argparse
import os
import re
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SITE = os.path.join(ROOT, "site")
COORD = os.path.join(os.path.dirname(ROOT), "ala-ras-kol-daqiqa", "COORDINATION.md")
CAIRO = timezone(timedelta(hours=2))
DIGITS = "٠١٢٣٤٥٦٧٨٩"
STATES = {"announce": "يبدأ", "confirm": "خلص", "fail": "فشل", "revert": "متراجع"}


def arabic_num(n):
    return "".join(DIGITS[int(d)] for d in str(n))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=sorted(STATES))
    ap.add_argument("--line", required=True)
    ap.add_argument("--files", default="—")
    ap.add_argument("--who", default="بناء")
    ap.add_argument("--commit", default="")
    ap.add_argument("--verify", default="")
    ap.add_argument("--at", default="", help="HH:MM لو عايز تسجّل وقت حصل فعلًا")
    a = ap.parse_args()

    if not os.path.exists(COORD):
        sys.exit("✗ مش لاقي COORDINATION.md في %s" % COORD)
    text = open(COORD, encoding="utf-8").read()
    if "## ٢٦)" not in text:
        sys.exit("✗ مفيش قسم §٢٦ في COORDINATION.md — السجل مالوش مكان")

    rows = re.findall(r"^\| [٠-٩]+ \|", text, re.M)
    nxt = len(rows) + 1
    when = a.at or datetime.now(CAIRO).strftime("%H:%M")
    check = " · ".join([p for p in [a.commit, a.verify] if p]) or "منتظر التحقق"
    row = "| %s | %s | %s | %s | %s | %s | %s |\n" % (
        arabic_num(nxt), when, STATES[a.mode], a.who, a.line.strip(), a.files.strip(), check)

    if not text.endswith("\n"):
        text += "\n"
    open(COORD, "w", encoding="utf-8").write(text + row)
    print(row.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
