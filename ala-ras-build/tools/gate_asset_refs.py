#!/usr/bin/env python3
"""بوابة: أي صفحة في الدفعة بتشاور على أصل (img/…) مش موجود في git → الدفع يقف.

السبب (main، ٢٩/١٢ ١١:٢٠): صفحة اتدفعت قبل صورها، فالقارئ شاف مربع مكسور
لحد ما الـdeploy لحق. الترتيب الصح: الأصول الأول، بعدها الصفحة اللي بتشاور عليها.

    python3 tools/gate_asset_refs.py --map /tmp/map.txt
خروج ٠ = كل الأصول موجودة في git · خروج ١ = فيه أصل ناقص (بيطبع اسمه والصفحة)
"""
import argparse
import os
import re
import subprocess
import sys

PAT = re.compile(r'(?:src|srcset|href)="([^"]*)"')   # السمة كاملة: srcset فيه أكتر من قيمة
IMG_EXT = re.compile(r'\.(?:webp|jpg|jpeg|png)$', re.I)
REF = re.compile(r'img/[A-Za-z0-9_\-\.\u0600-\u06FF%]+\.(?:webp|jpg|jpeg|png)')


def git_tracked(repo):
    # المرجع هو origin/main — ده اللي السيرفر بيخدم منه، مش HEAD المحلي
    # (HEAD المحلي بيبقى قديم بعد أي دفع، فالبوابة كانت هتوقف دفع سليم).
    subprocess.run(["git", "-C", repo, "fetch", "-q", "origin"], capture_output=True)
    for ref in ("origin/main", "HEAD"):
        # core.quotePath=false: git بيهرّب أسماء الملفات العربية (\331\205..) افتراضيًا،
        # فكل أصل عربي كان بيتحسب «مش في git» وهو موجود (قاسها ٢٩/١٢ ١٨:٣٦: ls-tree خام
        # بيسيب الاسم مقتبس، والملف اللي البوابة بتدور عليه مش موجود بالنص ده).
        out = subprocess.run(["git", "-c", "core.quotePath=false", "-C", repo, "ls-tree", "-r",
                              "--name-only", ref], capture_output=True, text=True).stdout
        if out.strip():
            return set(out.splitlines())
    return set()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--map", required=True)
    # المستودع الحقيقي هو اللي فوق ala-ras-build (ala-ras-build نفسه مستودع جيت فرعي)
    ap.add_argument("--repo", default=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    a = ap.parse_args()
    tracked = git_tracked(a.repo)
    missing = []
    checked = 0
    for line in open(a.map, encoding="utf-8"):
        line = line.strip()
        if not line or "=" not in line:
            continue
        local, repo_path = line.split("=", 1)
        if not repo_path.startswith("ala-ras-kol-daqiqa/") or not repo_path.endswith(".html"):
            continue
        if not os.path.exists(local):
            continue
        html = open(local, encoding="utf-8", errors="ignore").read()
        # ٣٠/١٢ ٠٣:٢٠ (main، أمر مباشر): مسار واحد بس — ala-ras-kol-daqiqa/img/.
        # البوابة القديمة كانت بتدور على الاسم تحت المجلد الصح، ولو الصورة اتدفعت في جذر
        # الريبو (img/…) الصفحة بتفضل تشاور عليها والبوابة بتقول «موجودة» لو الاسم هناك.
        # المهم مش إن الملف موجود، المهم إنه في المكان اللي المتصفح بيطلبه منه.
        # فالحساب بقى: الصفحة بتتحل من مكانها المخدوم، والقرار على المسار الناتج.
        from urllib.parse import unquote as _unq
        from posixpath import normpath as _norm, join as _join
        page_dir = "/" + repo_path.rsplit("/", 1)[0] + "/"   # /ala-ras-kol-daqiqa/<slug>/
        for val in set(PAT.findall(html)):
            if "img/" not in val:
                continue
            for part in val.split(","):
                ref = part.strip().split(" ")[0].split("?")[0].split("#")[0]
                if not ref or ref.startswith(("data:", "http://", "https://", "//")):
                    continue
                if not re.search(r"\.(?:webp|jpg|jpeg|png)$", ref, re.I):
                    continue
                if ref.startswith("/"):
                    resolved = _norm(ref).lstrip("/")
                else:
                    resolved = _norm(_join(page_dir, ref)).lstrip("/")
                if resolved.startswith("ala-ras-kol-daqiqa/img/og/"):
                    continue
                checked += 1
                # ٢٩/١٢ ١٨:٣٦: أسماء الصور العربية بتتكتب في الصفحة مُرمّزة (%D8..) والملف في git
                # باسمه الخام — فالبوابة كانت بتقول «أصل مش مدفوع» عن ملف موجود فعلًا.
                if not resolved.startswith("ala-ras-kol-daqiqa/img/"):
                    missing.append((repo_path, ref, "root_path" if resolved.startswith("img/")
                                    else "outside_site"))
                    continue
                if _unq(resolved) not in tracked and resolved not in tracked:
                    missing.append((repo_path, ref, "not_in_git"))
    if missing:
        print("gate_asset_refs: %d أصل مرفوض (من %d مرجع)" % (len(missing), checked))
        for page, ref, why in missing[:20]:
            print("  FAIL %s  %s  ←  %s" % (why, ref, page))
        print("gate_asset_refs: ادفع الأصول الأول، بعدها الصفحة")
        return 1
    print("gate_asset_refs: كل الأصول موجودة في git (%d مرجع)" % checked)
    return 0


if __name__ == "__main__":
    sys.exit(main())
