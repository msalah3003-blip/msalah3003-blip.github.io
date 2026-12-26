#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""بوابة شبكات الإعلان: أدسترا ممنوعة على دومين ala-ras.

قرار المالك 2026-12-26 (أمر مباشر): أدسترا تتشال من صفحات ala-ras — `atOptions`
و`bauval` ومفتاحها. السبب: أوفرلاي "System Warning Detected" بيطلب تركيب تطبيق
على 3 من 5 تحميلات موبايل؛ وأدسترا شغالة على 34 موقع، فتحذير واحد من جوجل
بيوقف الدومين كله. مونيتاج (nap5k) يفضل شغال.

البوابة بتفشل البناء لو أي من الوسمين رجع في الشجرة — المصدر أو المخرج المبني —
وبتطبع اسم الملف والوسم. صفر ملفات مفحوصة = فشل (بوابة على مدخل فاضي بتنجح للأبد).
"""
import os
import sys

BANNED = ("atOptions", "bauval")
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".github"}
TEXT_EXT = {".py", ".html", ".htm", ".js", ".json", ".css", ".xml", ".txt", ".md", ".yml", ".yaml", ".sh", ".php"}


def scan(root):
    hits = []
    files = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if os.path.splitext(name)[1].lower() not in TEXT_EXT:
                continue
            if os.path.abspath(os.path.join(dirpath, name)) == os.path.abspath(__file__):
                continue  # البوابة نفسها بتحمل أسماء الوسمين
            path = os.path.join(dirpath, name)
            files += 1
            try:
                with open(path, encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except OSError as exc:
                print("gate_ad_networks: cannot read %s: %s" % (path, exc))
                continue
            for term in BANNED:
                if term in text:
                    hits.append((path, term, text.count(term)))
    return files, hits


def main(argv):
    roots = [a for a in argv[1:] if not a.startswith("-")] or [".", os.path.join("..", "ala-ras-kol-daqiqa")]
    total_files = 0
    total_hits = []
    for root in roots:
        if not os.path.isdir(root):
            print("gate_ad_networks: missing root %s" % root)
            continue
        files, hits = scan(root)
        total_files += files
        total_hits += hits
        print("gate_ad_networks: %s — %d file(s) scanned, %d hit(s)" % (root, files, len(hits)))
    for path, term, count in total_hits:
        print("  FAIL %s: %s x%d" % (path, term, count))
    if total_files == 0:
        print("gate_ad_networks: FAIL — 0 files scanned (empty input is not a pass)")
        return 1
    if total_hits:
        print("gate_ad_networks: %d file(s) carry a banned ad term — Adsterra must not return." % len(total_hits))
        return 1
    print("gate_ad_networks: 0 problems — %d file(s) scanned, 0 hits for %s" % (total_files, "/".join(BANNED)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
