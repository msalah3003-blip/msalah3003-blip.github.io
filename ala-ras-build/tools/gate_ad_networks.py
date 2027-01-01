#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""بوابة شبكات الإعلان: أدسترا ممنوعة على دومين ala-ras.

قرار المالك 2026-12-26 (أمر مباشر): أدسترا تتشال من صفحات ala-ras — `atOptions`
و`bauval` ومفتاحها. السبب: أوفرلاي "System Warning Detected" بيطلب تركيب تطبيق
على 3 من 5 تحميلات موبايل؛ وأدسترا شغالة على 34 موقع، فتحذير واحد من جوجل
بيوقف الدومين كله.

٢٧/١٢ ٠٠:٠٤ — قرار المالك: مونيتاج (nap5k) كمان بيتشال من كل صفحة، بعد ما زون منها
خدم إعلان قمار، والقمار ممنوع قانونًا في مصر. الإعلانات بترجع زون زون بعد فحص اللي بيخدمه.

البوابة بتفشل البناء لو أي من الوسمين رجع في الشجرة — المصدر أو المخرج المبني —
وبتطبع اسم الملف والوسم. صفر ملفات مفحوصة = فشل (بوابة على مدخل فاضي بتنجح للأبد).
"""
import os
import sys

BANNED = ("atOptions", "bauval")
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".github"}
SELF_FILES = {"gate_ad_networks.py", "strip_adsterra_static.py"}
TEXT_EXT = {".py", ".html", ".htm", ".js", ".json", ".css", ".xml", ".txt", ".md", ".yml", ".yaml", ".sh", ".php"}


def scan(root):
    hits = []
    files = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if os.path.splitext(name)[1].lower() not in TEXT_EXT:
                continue
            if name in SELF_FILES:
                continue  # أدوات البوابة والستريب بتحمل أسماء الوسمين في الـregex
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
    """بيفشل على أي أثر لأدسترا في نطاق ala-ras (المصدر والمخرج المبني)،
    وبيبلّغ — من غير فشل — عن بقية الشجرة لأن مواقع تانية لسه شايلة الوسمين."""
    scope = [a for a in argv[1:] if not a.startswith("-")] or [".", os.path.join("..", "ala-ras-kol-daqiqa")]
    total_files = 0
    hits = []
    for root in scope:
        if not os.path.isdir(root):
            print("gate_ad_networks: missing root %s" % root)
            continue
        files, found = scan(root)
        total_files += files
        hits += found
        print("gate_ad_networks: %s — %d file(s) scanned, %d hit(s)" % (root, files, len(found)))
    for path, term, count in hits:
        print("  FAIL %s: %s x%d" % (path, term, count))
    if total_files == 0:
        print("gate_ad_networks: FAIL — 0 files scanned (empty input is not a pass)")
        return 1
    # تقرير عن بقية الشجرة: مواقع تانية مش في نطاقي، والرقم ده مش بيفشل البوابة.
    repo = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    others = 0
    if os.path.isdir(repo):
        o_files, o_hits = scan(repo)
        ala = os.path.abspath(os.path.join(repo, "ala-ras-build")), os.path.abspath(os.path.join(repo, "ala-ras-kol-daqiqa"))
        others = len({path for path, _t, _c in o_hits if not os.path.abspath(path).startswith(ala)})
        print("gate_ad_networks: note — %d file(s) outside ala-ras still carry a banned term (not this gate's failure; other properties)" % others)
    if hits:
        print("gate_ad_networks: %d file(s) under ala-ras carry a banned ad term — Adsterra must not return." % len(hits))
        return 1
    print("gate_ad_networks: 0 problems — %d file(s) scanned under ala-ras, 0 hits for %s" % (total_files, "/".join(BANNED)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
